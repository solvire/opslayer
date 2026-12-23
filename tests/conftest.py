"""Shared pytest configuration and fixtures."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from tests.framework.fakes import StubKubectl, StubRunner

logger = logging.getLogger(__name__)


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch, tmp_path: Path) -> None:
    """Keep tests off the real filesystem.

    Points OPSLAYER_EVENT_LOG at a temp path so the test suite never
    reads or writes the operator's event log, and ensures no leftover
    .env file in the test tmp dir changes Config.load() behavior.
    """
    monkeypatch.setenv("OPSLAYER_EVENT_LOG", str(tmp_path / "events.jsonl"))


@pytest.fixture()
def env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Provide a temporary .env file for config tests.

    Monkeypatches config._ENV_FILE so Config.load() and set_value()
    operate on the temp file instead of the real repo-root .env.
    """
    from opslayer import config as cfgmod

    env = tmp_path / ".env"
    env.write_text("")
    monkeypatch.setattr(cfgmod, "_ENV_FILE", env)
    monkeypatch.setattr(cfgmod, "_REPO_ROOT", tmp_path)
    return env


@pytest.fixture()
def recorded_events(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Record events instead of writing to the event log."""
    recorded: list[dict[str, Any]] = []

    def fake_record(event: str, target: str, result: str, detail: dict | None = None) -> dict:
        entry = {
            "event": event,
            "target": target,
            "result": result,
            "detail": detail or {},
        }
        recorded.append(entry)
        return entry

    import opslayer.events as evmod

    monkeypatch.setattr(evmod, "record", fake_record)
    return recorded


@pytest.fixture()
def stub_runner(monkeypatch: pytest.MonkeyPatch) -> StubRunner:
    """Replace runners.run with a StubRunner."""
    import opslayer.runners as rmod

    stub = StubRunner(default_output="ok")
    monkeypatch.setattr(rmod, "run", stub)
    return stub


@pytest.fixture()
def stub_kubectl(monkeypatch: pytest.MonkeyPatch) -> StubKubectl:
    """Replace runners.kubectl with a StubKubectl."""
    import opslayer.runners as rmod

    stub = StubKubectl()
    monkeypatch.setattr(rmod, "kubectl", stub)
    return stub


@pytest.fixture()
def stub_ssh(monkeypatch: pytest.MonkeyPatch) -> StubRunner:
    """Replace runners.ssh with a StubRunner."""
    import opslayer.runners as rmod

    stub = StubRunner(default_output="ok")
    monkeypatch.setattr(rmod, "ssh", stub)
    return stub


@pytest.fixture()
def stub_argocd(monkeypatch: pytest.MonkeyPatch) -> StubRunner:
    """Replace runners.argocd with a StubRunner."""
    import opslayer.runners as rmod

    stub = StubRunner(default_output="ok")
    monkeypatch.setattr(rmod, "argocd", stub)
    return stub