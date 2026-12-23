"""Shared test stub classes for opslayer tests."""

from __future__ import annotations


class StubRunner:
    """Records subprocess calls; returns canned output."""

    def __init__(self, default_output: str = ""):
        self.calls: list[tuple[list[str], dict]] = []
        self.default_output = default_output
        self._fail_on: dict[str, Exception] = {}

    def fail_on(self, command_prefix: str, exc: Exception) -> None:
        self._fail_on[command_prefix] = exc

    def __call__(self, args: list[str], *, timeout: int = 60, input: str | None = None) -> str:
        key = args[0] if args else ""
        if key in self._fail_on:
            raise self._fail_on[key]
        self.calls.append((args, {"timeout": timeout, "input": input}))
        return self.default_output


class StubKubectl:
    """Records kubectl calls; returns canned outputs for get."""

    def __init__(self):
        self.calls: list[tuple[list[str], dict]] = []
        self._node_outputs: dict[str, str] = {}
        self._default_output = ""

    def set_node_output(self, node: str, output: str) -> None:
        self._node_outputs[node] = output

    def __call__(self, args: list[str], *, timeout: int = 60, input: str | None = None) -> str:
        self.calls.append((args, {"timeout": timeout, "input": input}))
        if args and args[0] == "cordon":
            return self._node_outputs.get(args[1], f"node/{args[1]} cordoned")
        if args and args[0] == "uncordon":
            return self._node_outputs.get(args[1], f"node/{args[1]} uncordoned")
        if args and args[0] == "drain":
            return self._node_outputs.get(args[1], f"node/{args[1]} drained")
        return self._default_output


class StubArgocd:
    """Records argocd calls; returns canned output."""

    def __init__(self):
        self.calls: list[tuple[list[str], dict]] = []
        self._outputs: dict[str, str] = {}

    def set_output(self, key: str, output: str) -> None:
        self._outputs[key] = output

    def __call__(self, args: list[str], *, timeout: int = 120, input: str | None = None) -> str:
        self.calls.append((args, {"timeout": timeout, "input": input}))
        key = " ".join(args[:4])
        return self._outputs.get(key, "")


class StubRestic:
    """Records restic calls; returns canned output."""

    def __init__(self):
        self.calls: list[tuple[list[str], dict]] = []
        self._outputs: dict[str, str] = {}

    def set_output(self, key: str, output: str) -> None:
        self._outputs[key] = output

    def __call__(self, args: list[str], *, timeout: int = 3600, input: str | None = None) -> str:
        self.calls.append((args, {"timeout": timeout, "input": input}))
        key = " ".join(args[:3])
        return self._outputs.get(key, "")
