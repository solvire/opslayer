"""MCP transport. Exposes the same operations as agent tools.

Run: opslayer-mcp (or `python -m opslayer.mcp_server`).
The real deployment wires this behind the ops controller's API-key + SSH guard;
see docs/checkpoints/20260915-pi4-ops-controller-flash.md for the posture spec.
"""

from __future__ import annotations

from . import operations
from .config import get_config
from .events import tail

try:
    from fastmcp import FastMCP
except ModuleNotFoundError as exc:  # pragma: no cover
    raise SystemExit(
        "fastmcp is not installed. Install with: pip install 'opslayer[mcp]'"
    ) from exc

mcp = FastMCP("opslayer")


@mcp.tool()
def nut_status() -> dict:
    """UPS state for ups01 (charge, load, runtime, online/battery)."""
    return operations.nut.status()


@mcp.tool()
def deploy_sync(app: str, wait: bool = True) -> dict:
    """Trigger an ArgoCD app sync (optionally waiting for health)."""
    return operations.deploy.sync(app, wait=wait)


@mcp.tool()
def deploy_rollback(app: str, revision: str) -> dict:
    """Roll an ArgoCD app back to a revision."""
    return operations.deploy.rollback(app, revision)


@mcp.tool()
def deploy_history(app: str) -> dict:
    """Revision history for an ArgoCD app."""
    return operations.deploy.history(app)


@mcp.tool()
def monitor_nodes() -> dict:
    """Cluster node overview."""
    return operations.monitoring.nodes()


@mcp.tool()
def monitor_pods(namespace: str | None = None) -> dict:
    """Pods across all namespaces or one namespace."""
    return operations.monitoring.pods(namespace)


@mcp.tool()
def monitor_deploy(stack: str = "all") -> dict:
    """Deploy the monitoring stack (gatus / beszel / all) onto the ops controller."""
    return operations.monitoring.deploy(stack)


@mcp.tool()
def monitor_probe() -> dict:
    """Validate the target ops box (arch, OS, apt, sudo) before install/deploy."""
    return operations.monitoring.probe()


@mcp.tool()
def monitor_bootstrap(component: str = "all", force: bool = False) -> dict:
    """One-time install of monitoring binaries on the target box (gatus/beszel/nut_exporter)."""
    return operations.monitoring.bootstrap(component, force=force)


@mcp.tool()
def monitor_stack_status() -> dict:
    """Report systemctl active state for each deployed monitor service."""
    return operations.monitoring.stack_status()


@mcp.tool()
def monitor_beszel_sync() -> dict:
    """Wire the Beszel agent: create the hub user if absent, mint a permanent
    universal token, read the hub public key, write agent.env, restart the agent."""
    return operations.monitoring.beszel_sync()


@mcp.tool()
def cluster_cordon(node: str) -> dict:
    """Cordon a node (no new pods scheduled)."""
    return operations.cluster.cordon(node)


@mcp.tool()
def cluster_uncordon(node: str) -> dict:
    """Uncordon a node."""
    return operations.cluster.uncordon(node)


@mcp.tool()
def cluster_drain(node: str) -> dict:
    """Drain a node safely before maintenance or shutdown."""
    return operations.cluster.drain(node)


@mcp.tool()
def maintenance_backup(tags: list[str] | None = None) -> dict:
    """Run a restic backup."""
    return operations.maintenance.backup(tags)


@mcp.tool()
def maintenance_restore_check(snapshot: str, target: str) -> dict:
    """Restore a snapshot to a scratch target (monthly drill)."""
    return operations.maintenance.restore_check(snapshot, target)


@mcp.tool()
def s3_put(local: str, key: str | None = None) -> dict:
    """Upload a local file to the ops S3 bucket."""
    return operations.s3.put(local, key)


@mcp.tool()
def s3_get(key: str, local: str) -> dict:
    """Download an S3 object to a local path."""
    return operations.s3.get(key, local)


@mcp.tool()
def s3_ls(prefix: str = "") -> dict:
    """List objects in the ops S3 bucket under a prefix."""
    return operations.s3.ls(prefix)


@mcp.tool()
def s3_rm(key: str) -> dict:
    """Delete an object from the ops S3 bucket."""
    return operations.s3.rm(key)


@mcp.tool()
def s3_sync(local_dir: str, prefix: str = "", delete: bool = False) -> dict:
    """Sync a local directory to S3, optionally deleting missing remote keys."""
    return operations.s3.sync(local_dir, prefix, delete=delete)


@mcp.tool()
def network_dns_list(zone: str = "") -> dict:
    """List Route53 record sets for a zone."""
    return operations.networking.dns_records(zone)


@mcp.tool()
def network_ingress(namespace: str = "default") -> dict:
    """List k8s ingresses in a namespace."""
    return operations.networking.ingress_list(namespace)


@mcp.tool()
def tunnel_upsert_route(
    name: str, target: str, domains: list[str] | None = None
) -> dict:
    """Point a public host at a home backend through the tunnel (frp). name is
    the host e.g. a public site; target is the frpc backend (a k8s Service
    FQDN like traefik.kube-system.svc.cluster.local, or host:port)."""
    return operations.networking.tunnel_upsert(name, target, domains)


@mcp.tool()
def tunnel_list_routes() -> dict:
    """List the current tunnel (frpc) proxy config."""
    return operations.networking.tunnel_list()


@mcp.tool()
def tunnel_delete_route(name: str) -> dict:
    """Remove a tunnel route (host)."""
    return operations.networking.tunnel_delete(name)


@mcp.tool()
def tunnel_status() -> dict:
    """Tunnel (frpc) deployment status."""
    return operations.networking.tunnel_status()


@mcp.tool()
def tunnel_verify(public_url: str) -> dict:
    """Fetch a public URL through the tunnel and report the HTTP code."""
    return operations.networking.tunnel_verify(public_url)


@mcp.tool()
def opslayer_events(limit: int = 20) -> dict:
    """Recent opslayer actions (audit tail)."""
    return {"events": tail(limit)}


@mcp.tool()
def opslayer_config() -> dict:
    """Effective opslayer configuration (secrets excluded)."""
    return {k: str(v) for k, v in get_config().__dict__.items()}


if __name__ == "__main__":
    mcp.run()
