"""Shared pytest configuration and fixtures."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest

from opslayer import events
from opslayer.operations import cluster, deploy, maintenance, monitoring, nut, s3, secrets
from opslayer.operations.dns import route53
from opslayer.operations.tunnel import frp
from tests.framework.fakes import StubKubectl, StubRunner

logger = logging.getLogger(__name__)


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch, tmp_path: Path) -> None:
    """Keep tests off the real filesystem.

    Points _EVENT_ROOT at a temp path so the test suite never reads or
    writes the operator's event log. The env var path is evaluated at
    module load, so we monkeypatch the module-level constant directly.
    """
    monkeypatch.setattr(events, "_EVENT_ROOT", tmp_path / "events.jsonl")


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
    """Record events instead of writing to the event log.

    Patches events.record AND the module-level 'record' references in
    every operation module that imports from ..events import record.
    """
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

    # Patch events.record for any callers that use the module reference
    monkeypatch.setattr(events, "record", fake_record)
    # Patch module-level imported references in every operation module
    for mod in (cluster, deploy, maintenance, monitoring, nut, s3, secrets, route53, frp):
        monkeypatch.setattr(mod, "record", fake_record, raising=False)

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


@pytest.fixture()
def stub_restic(monkeypatch: pytest.MonkeyPatch) -> StubRunner:
    """Replace runners.restic with a StubRunner."""
    import opslayer.runners as rmod

    stub = StubRunner(default_output="ok")
    monkeypatch.setattr(rmod, "restic", stub)
    return stub
