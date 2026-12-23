"""Tests for opslayer.events -- append-only event log."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opslayer import events


def test_record_returns_entry() -> None:
    entry = events.record("deploy.sync", "myapp", "ok", {"revision": "abc"})
    assert entry["event"] == "deploy.sync"
    assert entry["target"] == "myapp"
    assert entry["result"] == "ok"
    assert entry["detail"] == {"revision": "abc"}
    assert "ts" in entry
    assert "host" in entry


def test_record_writes_to_log_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = tmp_path / "events.jsonl"
    monkeypatch.setattr(events, "_EVENT_ROOT", log)
    events.record("test.event", "target", "ok")
    assert log.exists()
    line = json.loads(log.read_text(encoding="utf-8").strip())
    assert line["event"] == "test.event"
    assert line["target"] == "target"


def test_record_appends_multiple_entries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = tmp_path / "events.jsonl"
    monkeypatch.setattr(events, "_EVENT_ROOT", log)
    events.record("event.one", "a", "ok")
    events.record("event.two", "b", "fail")
    lines = log.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0])["event"] == "event.one"
    assert json.loads(lines[1])["event"] == "event.two"


def test_record_default_detail_is_empty_dict() -> None:
    entry = events.record("test.event", "target", "ok")
    assert entry["detail"] == {}


def test_tail_returns_empty_when_no_log() -> None:
    assert events.tail(10) == []


def test_tail_returns_entries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = tmp_path / "events.jsonl"
    monkeypatch.setattr(events, "_EVENT_ROOT", log)
    events.record("event.one", "a", "ok")
    events.record("event.two", "b", "ok")
    tail = events.tail(10)
    assert len(tail) == 2
    assert tail[0]["event"] == "event.one"
    assert tail[1]["event"] == "event.two"


def test_tail_respects_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = tmp_path / "events.jsonl"
    monkeypatch.setattr(events, "_EVENT_ROOT", log)
    for i in range(10):
        events.record(f"event.{i}", f"t{i}", "ok")
    tail = events.tail(3)
    assert len(tail) == 3
    assert tail[0]["event"] == "event.7"
    assert tail[-1]["event"] == "event.9"


def test_tail_creates_parent_dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    log = tmp_path / "nested" / "deep" / "events.jsonl"
    monkeypatch.setattr(events, "_EVENT_ROOT", log)
    events.record("test.event", "t", "ok")
    assert log.exists()
