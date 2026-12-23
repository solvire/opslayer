"""Tests for opslayer CLI transport -- command routing and output."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from opslayer import cli


@pytest.fixture()
def runner() -> CliRunner:
    return CliRunner()


def test_cli_help(runner: CliRunner) -> None:
    result = runner.invoke(cli.app, ["--help"])
    assert result.exit_code == 0
    assert "Control layer" in result.output


def test_cli_json_flag(runner: CliRunner) -> None:
    result = runner.invoke(cli.app, ["--json", "nut", "status", "--help"])
    assert result.exit_code == 0


def test_cli_deploy_sync(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    calls = []

    def fake_sync(app, wait=True):
        calls.append((app, wait))
        return {"result": "ok", "app": app}

    monkeypatch.setattr(cli.operations.deploy, "sync", fake_sync)
    result = runner.invoke(cli.app, ["deploy", "sync", "myapp"])
    assert result.exit_code == 0
    assert calls == [("myapp", True)]


def test_cli_deploy_sync_no_wait(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    calls = []

    def fake_sync(app, wait=True):
        calls.append((app, wait))
        return {"result": "ok"}

    monkeypatch.setattr(cli.operations.deploy, "sync", fake_sync)
    runner.invoke(cli.app, ["deploy", "sync", "myapp", "--no-wait"])
    assert calls == [("myapp", False)]


def test_cli_deploy_rollback(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.deploy, "rollback", lambda app, rev: {"result": "ok"})
    result = runner.invoke(cli.app, ["deploy", "rollback", "myapp", "abc123"])
    assert result.exit_code == 0


def test_cli_deploy_history(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.deploy, "history", lambda app: {"app": app, "history": "revs"})
    result = runner.invoke(cli.app, ["deploy", "history", "myapp"])
    assert result.exit_code == 0


def test_cli_cluster_cordon(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.cluster, "cordon", lambda node: {"node": node})
    result = runner.invoke(cli.app, ["cluster", "cordon", "node01"])
    assert result.exit_code == 0


def test_cli_cluster_uncordon(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.cluster, "uncordon", lambda node: {"node": node})
    result = runner.invoke(cli.app, ["cluster", "uncordon", "node01"])
    assert result.exit_code == 0


def test_cli_cluster_drain(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.cluster, "drain", lambda node: {"node": node})
    result = runner.invoke(cli.app, ["cluster", "drain", "node01"])
    assert result.exit_code == 0


def test_cli_maintenance_backup(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.maintenance, "backup", lambda tags=None: {"result": "ok"})
    result = runner.invoke(cli.app, ["maintenance", "backup"])
    assert result.exit_code == 0


def test_cli_maintenance_snapshots(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.maintenance, "snapshots", lambda limit=10: {"snapshots": []})
    result = runner.invoke(cli.app, ["maintenance", "snapshots", "--limit", "3"])
    assert result.exit_code == 0


def test_cli_maintenance_restore_check(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.maintenance, "restore_check", lambda s, t: {"result": "ok"})
    result = runner.invoke(cli.app, ["maintenance", "restore-check", "snap1", "/tmp/tgt"])
    assert result.exit_code == 0


def test_cli_events_tail(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli, "tail", lambda limit=20: [{"event": "test"}])
    result = runner.invoke(cli.app, ["events", "tail"])
    assert result.exit_code == 0


def test_cli_events_tail_limit(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli, "tail", lambda limit=20: [])
    result = runner.invoke(cli.app, ["events", "tail", "--limit", "5"])
    assert result.exit_code == 0


def test_cli_nut_status(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.nut, "compact", lambda: {"ups": "ONLINE"})
    result = runner.invoke(cli.app, ["nut", "status"])
    assert result.exit_code == 0


def test_cli_nut_details(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.nut, "status", lambda: {"ups": "ONLINE", "charge": 100})
    result = runner.invoke(cli.app, ["nut", "details"])
    assert result.exit_code == 0


def test_cli_nut_get(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.nut, "get", lambda var: {var: "100"})
    result = runner.invoke(cli.app, ["nut", "get", "battery.charge"])
    assert result.exit_code == 0


def test_cli_json_output_deploy(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.deploy, "sync", lambda app, wait=True: {"result": "ok", "app": app})
    result = runner.invoke(cli.app, ["--json", "deploy", "sync", "myapp"])
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["result"] == "ok"
    assert parsed["app"] == "myapp"


def test_cli_json_output_cluster(monkeypatch: pytest.MonkeyPatch, runner: CliRunner) -> None:
    monkeypatch.setattr(cli.operations.cluster, "cordon", lambda node: {"result": "ok", "node": node})
    result = runner.invoke(cli.app, ["--json", "cluster", "cordon", "node01"])
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["node"] == "node01"
