"""A small stand-in for Ollama's status API. Its replies match Ollama 0.40.25."""
import json
import socket
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from pac_swarm.local_only import LocalOnlyError, endpoint, guard, verify

LOCAL = {"name": "coder:30b", "digest": "abc", "size": 19_000_000_000}


@pytest.fixture
def ollama(monkeypatch):
    replies = {"/api/version": {"version": "0.40.25"}, "/api/status": {"cloud": {"disabled": True, "source": "config"}},
               "/api/tags": {"models": [LOCAL]}}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): ...

        def do_GET(self):
            body = json.dumps(replies.get(self.path, {})).encode()
            self.send_response(200 if self.path in replies else 404)
            self.end_headers()
            self.wfile.write(body)

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("OLLAMA_HOST", f"127.0.0.1:{server.server_port}")
    yield replies
    server.shutdown()


def test_a_local_setup_is_accepted_and_recorded(ollama):
    facts = verify({"coder:30b"})
    assert facts["ollama_cloud_disabled"] and facts["models"]["coder:30b"]["digest"] == "abc"


def test_cloud_switched_on_is_refused(ollama):
    ollama["/api/status"] = {"cloud": {"disabled": False, "source": "none"}}
    with pytest.raises(LocalOnlyError, match="cloud features are on"):
        verify({"coder:30b"})


def test_a_version_that_cannot_report_is_refused(ollama):
    del ollama["/api/status"]
    with pytest.raises(LocalOnlyError, match="Update Ollama"):
        verify({"coder:30b"})


def test_cloud_and_missing_models_are_refused(ollama):
    ollama["/api/tags"] = {"models": [LOCAL | {"name": "big", "remote_host": "https://ollama.com:443"}]}
    with pytest.raises(LocalOnlyError, match="cloud model"):
        verify({"big"})
    with pytest.raises(LocalOnlyError, match="not on this machine"):
        verify({"coder:30b"})


@pytest.mark.parametrize("host", ["https://ollama.com", "192.168.1.20:11434", "0.0.0.0"])
def test_other_endpoints_are_refused(monkeypatch, host):
    monkeypatch.setenv("OLLAMA_HOST", host)
    with pytest.raises(LocalOnlyError, match="must be 127.0.0.1"):
        endpoint()


def test_this_process_cannot_reach_another_machine(ollama):
    guard.start()
    with pytest.raises(LocalOnlyError):
        socket.create_connection(("93.184.215.14", 443), timeout=2)
    with pytest.raises(LocalOnlyError):
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open("http://example.com", timeout=2)
    assert verify({"coder:30b"})  # this machine still works
