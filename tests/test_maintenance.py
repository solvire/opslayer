"""Tests for opslayer.operations.maintenance -- backup, restore, drills."""

from __future__ import annotations

from pathlib import Path

import pytest

from opslayer.config import Config
from opslayer.operations import maintenance
from tests.framework.fakes import StubRunner


def test_backup_calls_restic(stub_runner: StubRunner, recorded_events: list) -> None:
    result = maintenance.backup(cfg=Config(backup_root=Path("/srv/backups")))
    assert result["result"] == "ok"
    args, _ = stub_runner.calls[-1]
    assert args == ["backup", "/srv/backups"]
    assert recorded_events[-1]["event"] == "maintenance.backup"


def test_backup_with_tags(stub_runner: StubRunner) -> None:
    maintenance.backup(tags=["daily", "critical"], cfg=Config(backup_root=Path("/data")))
    args, _ = stub_runner.calls[-1]
    assert args == ["backup", "/data", "--tag", "daily", "--tag", "critical"]


def test_snapshots_calls_restic(stub_runner: StubRunner) -> None:
    result = maintenance.snapshots(limit=5, cfg=Config())
    assert "snapshots" in result
    args, _ = stub_runner.calls[-1]
    assert args == ["snapshots", "--latest", "5"]


def test_snapshots_default_limit(stub_runner: StubRunner) -> None:
    maintenance.snapshots(cfg=Config())
    args, _ = stub_runner.calls[-1]
    assert args == ["snapshots", "--latest", "10"]


def test_restore_check_calls_restic(stub_runner: StubRunner, recorded_events: list) -> None:
    result = maintenance.restore_check("snap123", "/tmp/restore-target", cfg=Config())
    assert result["snapshot"] == "snap123"
    assert result["target"] == "/tmp/restore-target"
    args, _ = stub_runner.calls[-1]
    assert args == ["restore", "snap123", "--target", "/tmp/restore-target"]
    assert recorded_events[-1]["event"] == "maintenance.restore_drill"