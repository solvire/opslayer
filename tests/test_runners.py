"""Tests for opslayer.runners -- subprocess wrappers."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from opslayer import runners


def test_run_finds_binary_and_invokes(tmp_path: Path) -> None:
    script = tmp_path / "echo_stub"
    script.write_text("#!/bin/sh\necho 'hello world'")
    script.chmod(0o755)

    result = runners.run([str(script)])
    assert result == "hello world"


def test_run_raises_op_error_on_missing_binary() -> None:
    with pytest.raises(runners.OpError, match="required tool not found"):
        runners.run(["nonexistent_cmd_xyz"])


def test_run_raises_op_error_on_nonzero_exit(tmp_path: Path) -> None:
    script = tmp_path / "fail_stub"
    script.write_text("#!/bin/sh\necho 'error msg' >&2\nexit 1")
    script.chmod(0o755)

    with pytest.raises(runners.OpError, match="error msg"):
        runners.run([str(script)])


def test_run_passes_input_via_stdin(tmp_path: Path) -> None:
    script = tmp_path / "cat_stub"
    script.write_text("#!/bin/sh\ncat")
    script.chmod(0o755)

    result = runners.run([str(script)], input="test input")
    assert result == "test input"


def test_run_with_check_false_returns_output_on_failure(tmp_path: Path) -> None:
    script = tmp_path / "fail_stub"
    script.write_text("#!/bin/sh\necho 'stdout msg'\nexit 1")
    script.chmod(0o755)

    result = runners.run([str(script)], check=False)
    assert result == "stdout msg"


def test_run_respects_timeout(tmp_path: Path) -> None:
    script = tmp_path / "sleep_stub"
    script.write_text("#!/bin/sh\nsleep 10")
    script.chmod(0o755)

    with pytest.raises(subprocess.TimeoutExpired):
        runners.run([str(script)], timeout=1)


def test_kubectl_delegates_to_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_run(cmd, *, timeout=60, check=True, input=None):
        calls.append((cmd, timeout))
        return "ok"

    monkeypatch.setattr(runners, "run", fake_run)
    runners.kubectl(["get", "pods"])
    assert calls == [(["kubectl", "get", "pods"], 60)]


def test_argocd_delegates_with_longer_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_run(cmd, *, timeout=120, check=True, input=None):
        calls.append((cmd, timeout))
        return "ok"

    monkeypatch.setattr(runners, "run", fake_run)
    runners.argocd(["app", "sync", "myapp"])
    assert calls == [(["argocd", "app", "sync", "myapp"], 120)]


def test_restic_delegates_with_hour_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_run(cmd, *, timeout=3600, check=True, input=None):
        calls.append((cmd, timeout))
        return "ok"

    monkeypatch.setattr(runners, "run", fake_run)
    runners.restic(["backup", "/data"])
    assert calls == [(["restic", "backup", "/data"], 3600)]


def test_upsc_delegates(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_run(cmd, *, timeout=15, check=True, input=None):
        calls.append((cmd, timeout))
        return "ok"

    monkeypatch.setattr(runners, "run", fake_run)
    runners.upsc("ups")
    assert calls == [(["upsc", "ups"], 15)]


def test_upsc_with_var_delegates(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_run(cmd, *, timeout=15, check=True, input=None):
        calls.append((cmd, timeout))
        return "ok"

    monkeypatch.setattr(runners, "run", fake_run)
    runners.upsc("ups", "battery.charge")
    assert calls == [(["upsc", "ups", "battery.charge"], 15)]


def test_ssh_constructs_command(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_run(cmd, *, timeout=60, check=True, input=None):
        calls.append(cmd)
        return "ok"

    monkeypatch.setattr(runners, "run", fake_run)
    runners.ssh("user", "host.local", "uptime")
    assert calls == [["ssh", "-o", "BatchMode=yes", "user@host.local", "uptime"]]


def test_remote_status_returns_tuple(monkeypatch: pytest.MonkeyPatch) -> None:
    import subprocess

    original = subprocess.run

    def fake_subprocess_run(*args, **kwargs):
        return original(
            ["echo", "ok"],
            capture_output=True,
            text=True,
            timeout=kwargs.get("timeout", 60),
        )

    monkeypatch.setattr(subprocess, "run", fake_subprocess_run)
    rc, stdout = runners.remote_status("user", "host.local", "uptime")
    assert rc == 0
    assert stdout == "ok"


def test_remote_write_pipes_content(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_run(cmd, *, timeout=60, check=True, input=None):
        calls.append((cmd, input))
        return "ok"

    monkeypatch.setattr(runners, "run", fake_run)
    runners.remote_write("user", "host.local", "/etc/test.conf", "content")
    assert calls == [
        (
            [
                "ssh",
                "-o",
                "BatchMode=yes",
                "user@host.local",
                "sudo tee /etc/test.conf > /dev/null",
            ],
            "content",
        )
    ]


def test_remote_systemctl_constructs_command(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_ssh(user, host, cmd, *, timeout=60):
        calls.append((user, host, cmd, timeout))
        return "ok"

    monkeypatch.setattr(runners, "ssh", fake_ssh)
    runners.remote_systemctl("user", "host.local", "restart", "gatus")
    assert calls == [("user", "host.local", "sudo systemctl restart gatus", 60)]
