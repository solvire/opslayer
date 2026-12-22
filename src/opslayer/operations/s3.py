"""S3 object storage operations. Talks boto3 directly - no AWS CLI subprocess."""

from __future__ import annotations

import hashlib
from pathlib import Path

import boto3

from opslayer.config import Config
from opslayer.events import record


def _md5(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _etag(value: str | None) -> str:
    return (value or "").strip('"')


def _iso(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


class S3Store:
    _client = None

    def __init__(self, cfg: Config | None = None, client=None):
        self.cfg = cfg or Config.load()
        if client is not None:
            self._client = client

    @property
    def client(self):
        if self._client is None:
            self._client = boto3.client("s3", region_name=self.cfg.aws_region or None)
        return self._client

    def _bucket(self) -> str:
        bucket = self.cfg.s3_bucket
        if not bucket:
            raise RuntimeError(
                "S3 bucket is not configured; set OPSLAYER_S3_BUCKET "
                "(or run: opslayer config set s3_bucket <bucket>)"
            )
        return bucket

    def _list_objects(self, bucket: str, prefix: str) -> list[dict]:
        paginator = self.client.get_paginator("list_objects_v2")
        objects: list[dict] = []
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for obj in page.get("Contents", []) or []:
                objects.append(
                    {
                        "key": obj["Key"],
                        "size": obj.get("Size", 0),
                        "last_modified": _iso(obj.get("LastModified")),
                        "etag": obj.get("ETag"),
                    }
                )
        return objects

    def put(self, local: str, key: str | None = None) -> dict:
        bucket = self._bucket()
        path = Path(local)
        resolved_key = key or path.name
        target = f"s3://{bucket}/{resolved_key}"
        try:
            if not path.is_file():
                raise FileNotFoundError(local)
            self.client.upload_file(str(path), bucket, resolved_key)
        except Exception as exc:
            record("s3.put", target, "error", {"error": str(exc)})
            raise
        size = path.stat().st_size
        entry = record(
            "s3.put",
            target,
            "ok",
            {"local": str(path), "size": size},
        )
        return {
            "result": "ok",
            "bucket": bucket,
            "key": resolved_key,
            "local": str(path),
            "size": size,
            "event": entry,
        }

    def get(self, key: str, local: str) -> dict:
        bucket = self._bucket()
        path = Path(local)
        target = f"s3://{bucket}/{key}"
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            self.client.download_file(bucket, key, str(path))
        except Exception as exc:
            record("s3.get", target, "error", {"error": str(exc)})
            raise
        size = path.stat().st_size if path.exists() else 0
        entry = record(
            "s3.get",
            target,
            "ok",
            {"local": str(path), "size": size},
        )
        return {
            "result": "ok",
            "bucket": bucket,
            "key": key,
            "local": str(path),
            "size": size,
            "event": entry,
        }

    def ls(self, prefix: str = "") -> dict:
        bucket = self._bucket()
        target = f"s3://{bucket}/{prefix}"
        try:
            objects = self._list_objects(bucket, prefix)
        except Exception as exc:
            record("s3.ls", target, "error", {"error": str(exc)})
            raise
        entry = record(
            "s3.ls",
            target,
            "ok",
            {"prefix": prefix, "count": len(objects)},
        )
        return {
            "result": "ok",
            "bucket": bucket,
            "prefix": prefix,
            "count": len(objects),
            "objects": objects,
            "event": entry,
        }

    def rm(self, key: str) -> dict:
        bucket = self._bucket()
        target = f"s3://{bucket}/{key}"
        try:
            self.client.delete_object(Bucket=bucket, Key=key)
        except Exception as exc:
            record("s3.rm", target, "error", {"error": str(exc)})
            raise
        entry = record("s3.rm", target, "ok", {"key": key})
        return {
            "result": "ok",
            "bucket": bucket,
            "key": key,
            "event": entry,
        }

    def sync(self, local_dir: str, prefix: str = "", *, delete: bool = False) -> dict:
        bucket = self._bucket()
        root = Path(local_dir)
        normalized_prefix = prefix.strip("/")
        remote_prefix = f"{normalized_prefix}/" if normalized_prefix else ""
        target = f"s3://{bucket}/{remote_prefix}"
        try:
            if not root.is_dir():
                raise NotADirectoryError(local_dir)
            remote = {obj["key"]: obj for obj in self._list_objects(bucket, remote_prefix)}
            local_files = {
                f"{remote_prefix}{path.relative_to(root).as_posix()}": path
                for path in sorted(p for p in root.rglob("*") if p.is_file())
            }
            uploaded: list[str] = []
            unchanged: list[str] = []
            deleted: list[str] = []
            for key, path in local_files.items():
                size = path.stat().st_size
                entry = remote.get(key)
                if (
                    entry
                    and entry.get("size") == size
                    and _etag(entry.get("etag")) == _md5(path)
                ):
                    unchanged.append(key)
                    continue
                self.client.upload_file(str(path), bucket, key)
                uploaded.append(key)
            if delete:
                for key in sorted(set(remote) - set(local_files)):
                    self.client.delete_object(Bucket=bucket, Key=key)
                    deleted.append(key)
        except Exception as exc:
            record("s3.sync", target, "error", {"error": str(exc)})
            raise
        entry = record(
            "s3.sync",
            target,
            "ok",
            {
                "prefix": remote_prefix,
                "uploaded": len(uploaded),
                "unchanged": len(unchanged),
                "deleted": len(deleted),
            },
        )
        return {
            "result": "ok",
            "bucket": bucket,
            "prefix": remote_prefix,
            "uploaded": uploaded,
            "unchanged": unchanged,
            "deleted": deleted,
            "event": entry,
        }

    def presign(self, key: str, expires: int = 3600) -> dict:
        bucket = self._bucket()
        target = f"s3://{bucket}/{key}"
        try:
            url = self.client.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": key},
                ExpiresIn=expires,
            )
        except Exception as exc:
            record("s3.presign", target, "error", {"error": str(exc)})
            raise
        entry = record("s3.presign", target, "ok", {"key": key, "expires": expires})
        return {
            "result": "ok",
            "bucket": bucket,
            "key": key,
            "expires": expires,
            "url": url,
            "event": entry,
        }


def put(local: str, key: str | None = None, *, cfg: Config | None = None) -> dict:
    return S3Store(cfg).put(local, key)


def get(key: str, local: str, *, cfg: Config | None = None) -> dict:
    return S3Store(cfg).get(key, local)


def ls(prefix: str = "", *, cfg: Config | None = None) -> dict:
    return S3Store(cfg).ls(prefix)


def rm(key: str, *, cfg: Config | None = None) -> dict:
    return S3Store(cfg).rm(key)


def sync(
    local_dir: str,
    prefix: str = "",
    *,
    delete: bool = False,
    cfg: Config | None = None,
) -> dict:
    return S3Store(cfg).sync(local_dir, prefix, delete=delete)


def presign(key: str, expires: int = 3600, *, cfg: Config | None = None) -> dict:
    return S3Store(cfg).presign(key, expires)
