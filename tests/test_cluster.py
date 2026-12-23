"""Tests for opslayer.operations.cluster -- node lifecycle."""

from __future__ import annotations

import pytest

from opslayer.operations import cluster
from tests.framework.fakes import StubKubectl


def test_cordon_calls_kubectl(stub_kubectl: StubKubectl, recorded_events: list) -> None:
    stub_kubectl.set_node_output("node01", "node/node01 cordoned")
    result = cluster.cordon("node01")
    assert result["result"] == "ok"
    assert result["node"] == "node01"
    assert stub_kubectl.calls[-1][0] == ["cordon", "node01"]
    assert recorded_events[-1]["event"] == "cluster.cordon"


def test_uncordon_calls_kubectl(stub_kubectl: StubKubectl, recorded_events: list) -> None:
    stub_kubectl.set_node_output("node01", "node/node01 uncordoned")
    result = cluster.uncordon("node01")
    assert result["result"] == "ok"
    assert result["node"] == "node01"
    assert stub_kubectl.calls[-1][0] == ["uncordon", "node01"]
    assert recorded_events[-1]["event"] == "cluster.uncordon"


def test_drain_calls_kubectl_with_defaults(stub_kubectl: StubKubectl, recorded_events: list) -> None:
    stub_kubectl.set_node_output("node01", "node/node01 drained")
    result = cluster.drain("node01")
    assert result["result"] == "ok"
    assert result["node"] == "node01"
    args, kwargs = stub_kubectl.calls[-1]
    assert args == ["drain", "node01", "--delete-emptydir-data", "--ignore-daemonsets"]
    assert kwargs["timeout"] == 300
    assert recorded_events[-1]["event"] == "cluster.drain"


def test_drain_without_ignore_daemonsets(stub_kubectl: StubKubectl) -> None:
    cluster.drain("node01", ignore_daemonsets=False)
    args, _ = stub_kubectl.calls[-1]
    assert "--ignore-daemonsets" not in args