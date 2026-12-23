"""Keeps every prompt on this machine, and refuses to run when that cannot be shown.

1. The model endpoint must be a loopback address.
2. Ollama must report that its cloud features are off. They are on by default, and a
   request to localhost can otherwise be forwarded to a cloud model.
3. The model must be stored on this machine.
4. This process cannot open a connection to any other machine.
"""
from __future__ import annotations

import ipaddress
import json
import os
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit

TURN_OFF_CLOUD = (
    "Ollama's cloud features are on. Turn off Cloud in the Ollama app settings, or add "
    '"disable_ollama_cloud": true to ~/.ollama/server.json. Then restart Ollama.'
)


class LocalOnlyError(RuntimeError):
    pass


def is_loopback(host: object) -> bool:
    if isinstance(host, bytes):
        host = host.decode(errors="replace")
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(str(host).split("%")[0]).is_loopback
    except ValueError:
        return False


class Guard:
    """An audit hook. Python offers no way to remove one, so later code cannot undo it."""

    def __init__(self) -> None:
        self.active = self.installed = False
        self.blocked: list[str] = []

    def start(self) -> None:
        # LangChain can send traces to a hosted service when these are set.
        for name in ("LANGSMITH_TRACING", "LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING", "LANGCHAIN_TRACING_V2"):
            os.environ[name] = "false"
        if not self.installed:
            sys.addaudithook(self._hook)
            self.installed = True
        self.active = True

    def _hook(self, event: str, args: tuple) -> None:
        if not self.active:
            return
        if event in ("socket.connect", "socket.sendto", "socket.sendmsg"):
            address = args[1]
            if not isinstance(address, tuple):  # a Unix socket, or an already connected one
                return
            host = address[0]
        elif event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"):
            host = args[0]
            if host is None:
                return
        else:
            return
        if not is_loopback(host):
            self.blocked.append(str(host))
            raise LocalOnlyError(f"Blocked a connection to {host}. Only this machine is allowed.")


guard = Guard()


def endpoint() -> str:
    raw = os.getenv("OLLAMA_HOST", "").strip() or "127.0.0.1:11434"
    parts = urlsplit(raw if "://" in raw else f"http://{raw}")
    if not is_loopback(parts.hostname):
        raise LocalOnlyError(f"OLLAMA_HOST is {raw}. It must be 127.0.0.1, so that only this machine is involved.")
    host = "127.0.0.1" if parts.hostname == "localhost" else parts.hostname
    host = f"[{host}]" if ":" in host else host
    return f"http://{host}:{parts.port or 11434}"


def _get(url: str) -> dict:
    # No proxy: a proxy setting could carry a localhost request off this machine.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=10) as reply:
        return json.load(reply)


def verify(models: set[str]) -> dict:
    """Return the evidence that this run is local, or raise LocalOnlyError."""
    base = endpoint()
    try:
        version = _get(f"{base}/api/version")["version"]
    except (OSError, ValueError, KeyError) as exc:
        raise LocalOnlyError(f"Ollama does not answer at {base}. Start the Ollama app. ({exc})") from exc
    try:
        cloud = _get(f"{base}/api/status")["cloud"]
    except (OSError, ValueError, KeyError) as exc:
        raise LocalOnlyError(f"Ollama {version} cannot report whether cloud is off. Update Ollama.") from exc
    if cloud.get("disabled") is not True:
        raise LocalOnlyError(TURN_OFF_CLOUD)
    stored = {m["name"]: m for m in _get(f"{base}/api/tags").get("models", [])}
    found = {}
    for name in sorted(models):
        entry = stored.get(name) or stored.get(f"{name}:latest")
        if entry is None:
            raise LocalOnlyError(f"{name} is not on this machine. Run: ollama pull {name}")
        if entry.get("remote_host") or entry.get("remote_model"):
            raise LocalOnlyError(f"{name} is a cloud model. Choose one that is stored on this machine.")
        found[name] = {"digest": entry["digest"], "size_gb": round(entry["size"] / 1e9, 1)}
    return {"endpoint": base, "ollama_version": version, "ollama_cloud_disabled": True, "models": found}
