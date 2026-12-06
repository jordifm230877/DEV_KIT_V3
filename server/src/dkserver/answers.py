"""Answers `dk` over HTTP: who asks is known by their key, and what they ask goes to the store."""

from __future__ import annotations

import json
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlsplit

from dkserver.store import Store

_NO_KEY = "this server does not know the key of this computer"


class _Answers(BaseHTTPRequestHandler):
    store: Store  # given by `serve`

    def do_POST(self) -> None:
        by = self.store.computer(self.headers.get("Authorization", "").removeprefix("Bearer "))
        if not by:
            return self._say(401, {"error": _NO_KEY})
        try:
            sent = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
            self._say(200, self._asked(by, urlsplit(self.path).path.strip("/").split("/"), sent))
        except LookupError as error:
            self._say(404, {"error": str(error)})
        except (ValueError, TypeError) as error:
            self._say(400, {"error": str(error)})

    def _asked(self, by: str, path: list[str], sent: Any) -> dict[str, object]:
        match path:
            case ["projects"]:
                return {"project": self.store.register(str(sent["name"]))}
            case ["projects", project, what]:
                return {"rows": self.store.ask(project, by, what, list(sent))}
        raise LookupError("there is no such thing to ask this server")

    def _say(self, status: int, what: object) -> None:
        body = json.dumps(what).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


def serve(store: Store, host: str, port: int, started: Callable[[str], object]) -> None:
    """Answer until interrupted. `started` is told the address; port 0 takes any free one."""
    answers = type("Answers", (_Answers,), {"store": store})
    with ThreadingHTTPServer((host, port), answers) as server:
        started(f"http://{host}:{server.server_port}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return
