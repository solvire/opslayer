"""Tests for opslayer.operations.secrets -- sops encrypt/decrypt status."""

from __future__ import annotations

from pathlib import Path

import pytest

from opslayer.operations import secrets


def test_encrypt_file_calls_sops(tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                 recorded_events: list) -> None:
    secret_file = tmp_path / "secret.yaml"
    secret_file.write_text("password: hunter2", encoding="utf-8")
    calls = []

    def fake_run(cmd, *, timeout=60, check=True, input=None):
        calls.append((cmd, timeout))
        return "encrypted"

    import opslayer.runners as rmod
    monkeypatch.setattr(rmod, "run", fake_run)

    result = secrets.encrypt_file(secret_file, in_place=True)
    assert result["result"] == "ok"
    assert result["path"] == str(secret_file)
    assert calls[-1] == (["sops", "--encrypt", "--in-place", str(secret_file)], 60)
    assert recorded_events[-1]["event"] == "secrets.encrypt"


def test_encrypt_file_not_in_place_raises(tmp_path: Path) -> None:
    secret_file = tmp_path / "secret.yaml"
    secret_file.write_text("key: val")
    with pytest.raises(NotImplementedError, match="output-to-stdout"):
        secrets.encrypt_file(secret_file, in_place=False)


def test_decrypt_file_calls_sops(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret_file = tmp_path / "secret.yaml"
    secret_file.write_text("sops: encrypted")
    calls = []

    def fake_run(cmd, *, timeout=60, check=True, input=None):
        calls.append((cmd, timeout))
        return "password: hunter2"

    import opslayer.runners as rmod
    monkeypatch.setattr(rmod, "run", fake_run)

    result = secrets.decrypt_file(secret_file, to_stdout=True)
    assert result["secret"] == "password: hunter2"
    assert calls[-1] == (["sops", "--decrypt", str(secret_file)], 60)


def test_decrypt_file_to_file_raises(tmp_path: Path) -> None:
    secret_file = tmp_path / "secret.yaml"
    with pytest.raises(ValueError, match="decrypt-to-file"):
        secrets.decrypt_file(secret_file, to_stdout=False)


def test_status_detects_encrypted(tmp_path: Path) -> None:
    encrypted = tmp_path / "encrypted.yaml"
    encrypted.write_text("sops:\n  version: '3.0'\n  age:\n    recipient: age1...")
    plain = tmp_path / "plain.yaml"
    plain.write_text("key: value")

    result = secrets.status([encrypted, plain])
    entries = {e["path"]: e for e in result["paths"]}
    assert entries[str(encrypted)]["is_sops_encrypted"] is True
    assert entries[str(plain)]["is_sops_encrypted"] is False


def test_status_skips_missing_paths(tmp_path: Path) -> None:
    missing = tmp_path / "missing.yaml"
    result = secrets.status([missing])
    assert result["paths"] == []
