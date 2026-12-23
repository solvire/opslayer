"""Tests for opslayer MCP server -- tool registration and delegation."""

from __future__ import annotations

import pytest

pytest.importorskip("fastmcp")

from opslayer import mcp_server


def test_nut_status_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    monkeypatch.setattr(mcp_server.operations.nut, "status", lambda: {"result": "ok", "ups": "ONLINE"})
    result = mcp_server.nut_status()
    assert result["ups"] == "ONLINE"


def test_deploy_sync_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_sync(app, wait=True):
        calls.append((app, wait))
        return {"result": "ok"}

    monkeypatch.setattr(mcp_server.operations.deploy, "sync", fake_sync)
    assert mcp_server.deploy_sync("myapp") == {"result": "ok"}
    assert mcp_server.deploy_sync("myapp", wait=False) == {"result": "ok"}
    assert calls == [("myapp", True), ("myapp", False)]


def test_deploy_rollback_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_rollback(app, revision):
        calls.append((app, revision))
        return {"result": "ok"}

    monkeypatch.setattr(mcp_server.operations.deploy, "rollback", fake_rollback)
    assert mcp_server.deploy_rollback("myapp", "abc") == {"result": "ok"}
    assert calls == [("myapp", "abc")]


def test_deploy_history_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_server.operations.deploy, "history", lambda app: {"app": app, "history": "revs"})
    assert mcp_server.deploy_history("myapp")["history"] == "revs"


def test_monitor_nodes_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_server.operations.monitoring, "nodes", lambda: {"nodes": 3})
    assert mcp_server.monitor_nodes()["nodes"] == 3


def test_monitor_pods_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []

    def fake_pods(namespace=None):
        calls.append(namespace)
        return {"pods": []}

    monkeypatch.setattr(mcp_server.operations.monitoring, "pods", fake_pods)
    mcp_server.monitor_pods()
    mcp_server.monitor_pods("default")
    assert calls == [None, "default"]


def test_monitor_deploy_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_server.operations.monitoring, "deploy", lambda stack: {"stack": stack})
    assert mcp_server.monitor_deploy("gatus")["stack"] == "gatus"


def test_cluster_tools_delegate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_server.operations.cluster, "cordon", lambda node: {"node": node})
    monkeypatch.setattr(mcp_server.operations.cluster, "uncordon", lambda node: {"node": node})
    monkeypatch.setattr(mcp_server.operations.cluster, "drain", lambda node: {"node": node})
    assert mcp_server.cluster_cordon("node01")["node"] == "node01"
    assert mcp_server.cluster_uncordon("node01")["node"] == "node01"
    assert mcp_server.cluster_drain("node01")["node"] == "node01"


def test_maintenance_tools_delegate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_server.operations.maintenance, "backup", lambda tags=None: {"result": "ok"})
    monkeypatch.setattr(mcp_server.operations.maintenance, "restore_check", lambda s, t: {"result": "ok"})
    assert mcp_server.maintenance_backup()["result"] == "ok"
    assert mcp_server.maintenance_restore_check("snap1", "/tmp/tgt")["result"] == "ok"


def test_s3_tools_delegate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_server.operations.s3, "put", lambda local, key=None: {"result": "ok"})
    monkeypatch.setattr(mcp_server.operations.s3, "get", lambda key, local: {"result": "ok"})
    monkeypatch.setattr(mcp_server.operations.s3, "ls", lambda prefix="": {"result": "ok"})
    monkeypatch.setattr(mcp_server.operations.s3, "rm", lambda key: {"result": "ok"})
    monkeypatch.setattr(mcp_server.operations.s3, "sync", lambda l, p="", delete=False: {"result": "ok"})
    monkeypatch.setattr(mcp_server.operations.s3, "presign", lambda key, expires=3600: {"result": "ok"})
    assert mcp_server.s3_put("local.bin", "key")["result"] == "ok"
    assert mcp_server.s3_get("key", "local.bin")["result"] == "ok"
    assert mcp_server.s3_ls("pre/")["result"] == "ok"
    assert mcp_server.s3_rm("key")["result"] == "ok"
    assert mcp_server.s3_sync("dir", "pre", delete=True)["result"] == "ok"


def test_network_tools_delegate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_server.operations.networking, "dns_records", lambda zone="": {"records": []}, raising=False)
    monkeypatch.setattr(mcp_server.operations.networking, "ingress_list", lambda ns="default": [])
    assert mcp_server.network_dns_list("example.com")["records"] == []
    assert mcp_server.network_ingress("default") == []


def test_tunnel_tools_delegate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_server.operations.networking, "tunnel_upsert", lambda n, t, d=None: {})
    monkeypatch.setattr(mcp_server.operations.networking, "tunnel_list", lambda: {})
    monkeypatch.setattr(mcp_server.operations.networking, "tunnel_delete", lambda n: {})
    monkeypatch.setattr(mcp_server.operations.networking, "tunnel_status", lambda: {})
    monkeypatch.setattr(mcp_server.operations.networking, "tunnel_verify", lambda u: {})
    assert mcp_server.tunnel_upsert_route("site", "backend") == {}
    assert mcp_server.tunnel_list_routes() == {}
    assert mcp_server.tunnel_delete_route("site") == {}
    assert mcp_server.tunnel_status() == {}
    assert mcp_server.tunnel_verify("https://example.com") == {}


def test_opslayer_events_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_server, "tail", lambda limit=20: [{"event": "test"}])
    result = mcp_server.opslayer_events(limit=5)
    assert result == {"events": [{"event": "test"}]}


def test_opslayer_config_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    from opslayer.config import Config

    monkeypatch.setattr(mcp_server, "get_config", lambda: Config(ops_host="box1"))
    result = mcp_server.opslayer_config()
    assert "ops_host" in result
