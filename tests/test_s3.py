import hashlib
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from typer.testing import CliRunner

from opslayer import cli, config
from opslayer.config import Config
from opslayer.operations import s3 as s3_mod
from opslayer.operations.s3 import S3Store

TEST_BUCKET = "test-bucket"
TEST_REGION = "test-region-1"
CFG = Config(s3_bucket=TEST_BUCKET, aws_region=TEST_REGION)


class _Paginator:
    def __init__(self, pages, calls):
        self.pages = pages
        self.calls = calls

    def paginate(self, **kwargs):
        self.calls.append(kwargs)
        return iter(self.pages)


class StubS3Client:
    def __init__(self):
        self.pages = []
        self.paginate_calls = []
        self.uploads = []
        self.downloads = []
        self.deletes = []
        self.presigns = []
        self.objects = {}

    def get_paginator(self, method):
        assert method == "list_objects_v2"
        return _Paginator(self.pages, self.paginate_calls)

    def upload_file(self, Filename, Bucket, Key, **kwargs):
        self.uploads.append((Bucket, Key, Filename))

    def download_file(self, Bucket, Key, Filename, **kwargs):
        self.downloads.append((Bucket, Key, Filename))
        with open(Filename, "wb") as fh:
            fh.write(self.objects.get(Key, b"remote-bytes"))

    def delete_object(self, Bucket, Key):
        self.deletes.append((Bucket, Key))
        return {}

    def generate_presigned_url(self, ClientMethod, Params=None, ExpiresIn=None):
        self.presigns.append((ClientMethod, Params, ExpiresIn))
        return (
            f"https://example.invalid/{Params['Bucket']}/{Params['Key']}"
            f"?X-Amz-Expires={ExpiresIn}"
        )


def _listing(key, content):
    return {
        "Key": key,
        "Size": len(content),
        "ETag": f'"{hashlib.md5(content).hexdigest()}"',
    }


@pytest.fixture()
def events(monkeypatch):
    recorded = []

    def fake_record(event, target, result, detail=None):
        entry = {
            "event": event,
            "target": target,
            "result": result,
            "detail": detail or {},
        }
        recorded.append(entry)
        return entry

    monkeypatch.setattr(s3_mod, "record", fake_record)
    return recorded


@pytest.fixture()
def stub(monkeypatch):
    client = StubS3Client()
    monkeypatch.setattr(S3Store, "_client", client)
    return client


def test_config_exposes_s3_keys():
    assert "s3_bucket" in config.WRITABLE_KEYS
    assert "aws_region" in config.WRITABLE_KEYS
    assert Config().aws_region == "us-east-1"


def test_config_set_writes_s3_env_names(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    monkeypatch.setattr(config, "_ENV_FILE", env_file)

    config.set_value("s3_bucket", TEST_BUCKET)
    config.set_value("aws_region", TEST_REGION)

    text = env_file.read_text(encoding="utf-8")
    assert f"OPSLAYER_S3_BUCKET={TEST_BUCKET}" in text
    assert f"OPSLAYER_AWS_REGION={TEST_REGION}" in text


def test_config_load_reads_s3_env(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "_ENV_FILE", tmp_path / ".env")
    monkeypatch.setenv("OPSLAYER_S3_BUCKET", TEST_BUCKET)
    monkeypatch.setenv("OPSLAYER_AWS_REGION", TEST_REGION)

    cfg = Config.load()

    assert cfg.s3_bucket == TEST_BUCKET
    assert cfg.aws_region == TEST_REGION


def test_client_is_lazy_and_uses_configured_region(monkeypatch):
    calls = []
    client_obj = object()

    def fake_client(service, region_name=None):
        calls.append((service, region_name))
        return client_obj

    monkeypatch.setattr(S3Store, "_client", None)
    monkeypatch.setattr(s3_mod, "boto3", SimpleNamespace(client=fake_client))
    store = S3Store(CFG)

    assert calls == []
    assert store.client is client_obj
    assert store.client is client_obj
    assert calls == [("s3", TEST_REGION)]


def test_put_defaults_key_to_basename(tmp_path, stub, events):
    local = tmp_path / "dump.sql"
    local.write_bytes(b"abc")

    result = S3Store(CFG).put(str(local))

    assert result["bucket"] == TEST_BUCKET
    assert result["key"] == "dump.sql"
    assert result["size"] == 3
    assert stub.uploads == [(TEST_BUCKET, "dump.sql", str(local))]
    assert events[-1]["event"] == "s3.put"
    assert result["event"]["target"] == f"s3://{TEST_BUCKET}/dump.sql"


def test_put_explicit_key(tmp_path, stub, events):
    local = tmp_path / "dump.sql"
    local.write_bytes(b"abc")

    result = S3Store(CFG).put(str(local), "backups/dump.sql")

    assert result["key"] == "backups/dump.sql"
    assert stub.uploads == [(TEST_BUCKET, "backups/dump.sql", str(local))]
    assert events[-1]["event"] == "s3.put"


def test_put_missing_file_records_error(tmp_path, stub, events):
    with pytest.raises(FileNotFoundError):
        S3Store(CFG).put(str(tmp_path / "missing.sql"))

    assert stub.uploads == []
    assert events[-1]["event"] == "s3.put"
    assert events[-1]["result"] == "error"


def test_get_downloads_object(tmp_path, stub, events):
    stub.objects["backups/dump.sql"] = b"payload"
    dest = tmp_path / "nested" / "dump.sql"

    result = S3Store(CFG).get("backups/dump.sql", str(dest))

    assert dest.read_bytes() == b"payload"
    assert result["size"] == 7
    assert stub.downloads == [(TEST_BUCKET, "backups/dump.sql", str(dest))]
    assert events[-1]["event"] == "s3.get"


def test_get_records_error(tmp_path, stub, events, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("download failed")

    monkeypatch.setattr(stub, "download_file", fail)

    with pytest.raises(RuntimeError, match="download failed"):
        S3Store(CFG).get("backups/dump.sql", str(tmp_path / "dump.sql"))

    assert events[-1]["event"] == "s3.get"
    assert events[-1]["result"] == "error"


def test_ls_paginates(stub, events):
    stub.pages = [
        {
            "Contents": [
                {
                    "Key": "pre/a.txt",
                    "Size": 1,
                    "ETag": '"aa"',
                    "LastModified": datetime(2026, 1, 1, tzinfo=timezone.utc),
                }
            ]
        },
        {"Contents": [{"Key": "pre/b.txt", "Size": 2, "ETag": '"bb"'}]},
    ]

    result = S3Store(CFG).ls("pre/")

    assert [obj["key"] for obj in result["objects"]] == ["pre/a.txt", "pre/b.txt"]
    assert result["count"] == 2
    assert result["objects"][0]["last_modified"] == "2026-01-01T00:00:00+00:00"
    assert stub.paginate_calls == [{"Bucket": TEST_BUCKET, "Prefix": "pre/"}]
    assert events[-1]["event"] == "s3.ls"


def test_ls_records_error(stub, events, monkeypatch):
    def fail(method):
        raise RuntimeError("list failed")

    monkeypatch.setattr(stub, "get_paginator", fail)

    with pytest.raises(RuntimeError, match="list failed"):
        S3Store(CFG).ls()

    assert events[-1]["event"] == "s3.ls"
    assert events[-1]["result"] == "error"


def test_rm_deletes_object(stub, events):
    result = S3Store(CFG).rm("backups/dump.sql")

    assert result["key"] == "backups/dump.sql"
    assert stub.deletes == [(TEST_BUCKET, "backups/dump.sql")]
    assert events[-1]["event"] == "s3.rm"
    assert result["event"]["target"] == f"s3://{TEST_BUCKET}/backups/dump.sql"


def test_sync_uploads_changed_and_skips_unchanged(tmp_path, stub, events):
    local = tmp_path / "local"
    local.mkdir()
    (local / "same.txt").write_bytes(b"same")
    (local / "changed.txt").write_bytes(b"new")
    (local / "new.txt").write_bytes(b"new-file")
    stub.pages = [
        {
            "Contents": [
                _listing("backup/same.txt", b"same"),
                _listing("backup/changed.txt", b"old"),
            ]
        }
    ]

    result = S3Store(CFG).sync(str(local), "backup")

    assert result["uploaded"] == ["backup/changed.txt", "backup/new.txt"]
    assert result["unchanged"] == ["backup/same.txt"]
    assert result["deleted"] == []
    assert stub.uploads == [
        (TEST_BUCKET, "backup/changed.txt", str(local / "changed.txt")),
        (TEST_BUCKET, "backup/new.txt", str(local / "new.txt")),
    ]
    assert stub.deletes == []
    assert stub.paginate_calls == [{"Bucket": TEST_BUCKET, "Prefix": "backup/"}]
    assert events[-1]["event"] == "s3.sync"


def test_sync_delete_removes_missing_remote_keys(tmp_path, stub, events):
    local = tmp_path / "local"
    local.mkdir()
    (local / "keep.txt").write_bytes(b"keep")
    stub.pages = [
        {
            "Contents": [
                _listing("backup/keep.txt", b"keep"),
                _listing("backup/old.txt", b"old"),
            ]
        }
    ]

    result = S3Store(CFG).sync(str(local), "backup/", delete=True)

    assert result["uploaded"] == []
    assert result["unchanged"] == ["backup/keep.txt"]
    assert result["deleted"] == ["backup/old.txt"]
    assert stub.deletes == [(TEST_BUCKET, "backup/old.txt")]
    assert events[-1]["event"] == "s3.sync"


def test_sync_missing_directory_records_error(tmp_path, stub, events):
    with pytest.raises(NotADirectoryError):
        S3Store(CFG).sync(str(tmp_path / "missing"), "backup")

    assert events[-1]["event"] == "s3.sync"
    assert events[-1]["result"] == "error"


def test_presign_returns_url(stub, events):
    result = S3Store(CFG).presign("backups/dump.sql", expires=60)

    assert result["url"] == (
        f"https://example.invalid/{TEST_BUCKET}/backups/dump.sql?X-Amz-Expires=60"
    )
    assert stub.presigns == [
        ("get_object", {"Bucket": TEST_BUCKET, "Key": "backups/dump.sql"}, 60)
    ]
    assert events[-1]["event"] == "s3.presign"


def test_unset_bucket_guard():
    store = S3Store(Config(s3_bucket="", aws_region=TEST_REGION))

    with pytest.raises(RuntimeError, match="OPSLAYER_S3_BUCKET"):
        store.ls()
    with pytest.raises(RuntimeError, match="OPSLAYER_S3_BUCKET"):
        store.put("ignored")


def test_module_facades_delegate_to_store(monkeypatch):
    instances = []

    class FakeStore:
        def __init__(self, cfg=None):
            self.cfg = cfg
            self.calls = []
            instances.append(self)

        def _call(self, name, *args, **kwargs):
            self.calls.append((name, args, kwargs))
            return {"wrapped": name}

        def put(self, local, key=None):
            return self._call("put", local, key)

        def get(self, key, local):
            return self._call("get", key, local)

        def ls(self, prefix=""):
            return self._call("ls", prefix)

        def rm(self, key):
            return self._call("rm", key)

        def sync(self, local_dir, prefix="", *, delete=False):
            return self._call("sync", local_dir, prefix, delete=delete)

        def presign(self, key, expires=3600):
            return self._call("presign", key, expires)

    monkeypatch.setattr(s3_mod, "S3Store", FakeStore)

    assert s3_mod.put("local.bin", "key", cfg=CFG) == {"wrapped": "put"}
    assert s3_mod.get("key", "local.bin", cfg=CFG) == {"wrapped": "get"}
    assert s3_mod.ls("pre/", cfg=CFG) == {"wrapped": "ls"}
    assert s3_mod.rm("key", cfg=CFG) == {"wrapped": "rm"}
    assert s3_mod.sync("dir", "pre", delete=True, cfg=CFG) == {"wrapped": "sync"}
    assert s3_mod.presign("key", 30, cfg=CFG) == {"wrapped": "presign"}

    assert all(instance.cfg is CFG for instance in instances)
    assert [instance.calls[0] for instance in instances] == [
        ("put", ("local.bin", "key"), {}),
        ("get", ("key", "local.bin"), {}),
        ("ls", ("pre/",), {}),
        ("rm", ("key",), {}),
        ("sync", ("dir", "pre"), {"delete": True}),
        ("presign", ("key", 30), {}),
    ]


@pytest.mark.parametrize(
    ("argv", "name", "expected_args", "expected_kwargs"),
    [
        (
            ["--json", "s3", "put", "local.bin", "backup/local.bin"],
            "put",
            ("local.bin", "backup/local.bin"),
            {},
        ),
        (
            ["--json", "s3", "get", "backup/local.bin", "local.bin"],
            "get",
            ("backup/local.bin", "local.bin"),
            {},
        ),
        (["--json", "s3", "ls", ""], "ls", ("",), {}),
        (["--json", "s3", "rm", "backup/local.bin"], "rm", ("backup/local.bin",), {}),
        (
            ["--json", "s3", "sync", "local", "backup", "--delete"],
            "sync",
            ("local", "backup"),
            {"delete": True},
        ),
        (
            ["--json", "s3", "presign", "backup/local.bin", "--expires", "120"],
            "presign",
            ("backup/local.bin", 120),
            {},
        ),
    ],
)
def test_cli_s3_command(monkeypatch, argv, name, expected_args, expected_kwargs):
    calls = []

    for op_name in ("put", "get", "ls", "rm", "sync", "presign"):
        def fake(*args, _name=op_name, **kwargs):
            calls.append((_name, args, kwargs))
            return {"result": "ok", "command": _name}

        monkeypatch.setattr(cli.operations.s3, op_name, fake)

    result = CliRunner().invoke(cli.app, argv)

    assert result.exit_code == 0, result.output
    assert calls == [(name, expected_args, expected_kwargs)]


def test_mcp_s3_tools(monkeypatch):
    pytest.importorskip("fastmcp")
    from opslayer import mcp_server

    calls = []

    for op_name in ("put", "get", "ls", "rm", "sync"):
        def fake(*args, _name=op_name, **kwargs):
            calls.append((_name, args, kwargs))
            return {"result": "ok"}

        monkeypatch.setattr(mcp_server.operations.s3, op_name, fake)

    assert mcp_server.s3_put("local.bin", "key") == {"result": "ok"}
    assert mcp_server.s3_get("key", "local.bin") == {"result": "ok"}
    assert mcp_server.s3_ls("pre/") == {"result": "ok"}
    assert mcp_server.s3_rm("key") == {"result": "ok"}
    assert mcp_server.s3_sync("dir", "pre", delete=True) == {"result": "ok"}

    assert calls == [
        ("put", ("local.bin", "key"), {}),
        ("get", ("key", "local.bin"), {}),
        ("ls", ("pre/",), {}),
        ("rm", ("key",), {}),
        ("sync", ("dir", "pre"), {"delete": True}),
    ]
