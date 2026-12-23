"""Tests for opslayer.operations.deploy -- ArgoCD app lifecycle."""

from __future__ import annotations

import pytest

from opslayer.operations import deploy
from tests.framework.fakes import StubRunner


def test_sync_calls_argocd_with_wait(stub_argocd: StubRunner, recorded_events: list) -> None:
    result = deploy.sync("myapp")
    assert result["result"] == "ok"
    assert result["app"] == "myapp"
    args, kwargs = stub_argocd.calls[-1]
    assert args == ["app", "sync", "myapp", "--wait"]
    assert recorded_events[-1]["event"] == "deploy.sync"


def test_sync_without_wait(stub_argocd: StubRunner) -> None:
    deploy.sync("myapp", wait=False)
    args, _ = stub_argocd.calls[-1]
    assert args == ["app", "sync", "myapp"]
    assert "--wait" not in args


def test_rollback_calls_argocd(stub_argocd: StubRunner, recorded_events: list) -> None:
    result = deploy.rollback("myapp", "abc123")
    assert result["revision"] == "abc123"
    args, _ = stub_argocd.calls[-1]
    assert args == ["app", "rollback", "myapp", "abc123"]
    assert recorded_events[-1]["event"] == "deploy.rollback"
    assert recorded_events[-1]["detail"] == {"revision": "abc123"}


def test_history_calls_argocd(stub_argocd: StubRunner) -> None:
    result = deploy.history("myapp")
    assert result["app"] == "myapp"
    args, _ = stub_argocd.calls[-1]
    assert args == ["app", "history", "myapp"]


def test_status_calls_argocd(stub_argocd: StubRunner) -> None:
    result = deploy.status("myapp")
    assert result["app"] == "myapp"
    args, _ = stub_argocd.calls[-1]
    assert args == ["app", "get", "myapp", "-o", "json"]