"""Answers over HTTP. `dk` is known by its computer's key, and what it asks goes to the store;
the page is handed out to anyone, and shown or obeyed only with a person's code.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from dkserver import page
from dkserver.store import Store

_NO_KEY = "this server does not know the key of this computer"
_NO_CODE = "this page is locked: it needs the code of somebody this server knows"
_PARTS = Path(__file__).with_name("pages")
_KINDS = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}
_DATA = "application/json"


class _Answers(BaseHTTPRequestHandler):
    store: Store  # given by `serve`

    def do_POST(self) -> None:
        path = urlsplit(self.path).path.strip("/").split("/")
        try:
            sent = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
            self._say(200, self._asked(path, sent))
        except PermissionError as error:
            self._say(401, {"error": str(error)})
        except LookupError as error:
            self._say(404, {"error": str(error)})
        except (ValueError, TypeError) as error:
            self._say(400, {"error": str(error)})

    def _reader(self) -> str:
        """The person whose code the page sent; whoever has none is shown nothing."""
        who = self.store.known(self.headers.get("X-Code", ""), "person")
        if not who:
            raise PermissionError(_NO_CODE)
        return who

    def _asked(self, path: list[str], sent: Any) -> dict[str, object]:
        if path[:1] == ["api"]:
            match path:
                case ["api", "p", project, "order"]:
                    return {"said": page.order(self.store, self._reader(), project, sent)}
            raise LookupError("there is no such thing to ask of the page")
        by = self.store.known(self.headers.get("Authorization", "").removeprefix("Bearer "))
        if not by:
            raise PermissionError(_NO_KEY)
        match path:
            case ["projects"]:
                return {"project": self.store.register(str(sent["name"]))}
            case ["projects", project, what]:
                return {"rows": self.store.ask(project, by, what, list(sent))}
        raise LookupError("there is no such thing to ask this server")

    def do_GET(self) -> None:
        path = unquote(urlsplit(self.path).path)
        if path.startswith("/api/"):
            return self._shown(path.removeprefix("/api/"))
        parts = {part.name: part for part in _PARTS.iterdir()}
        part = parts.get(path.removeprefix("/") or "index.html")
        if part is None:
            return self._send(404, "text/plain", b"there is no such page")
        self._send(200, _KINDS[part.suffix], part.read_bytes())

    def _shown(self, what: str) -> None:
        try:
            self._reader()
            self._say(200, page.data(self.store, what))
        except PermissionError as error:
            self._say(401, {"error": str(error)})
        except LookupError as error:
            self._say(404, {"error": str(error)})
        except ValueError as error:
            self._say(400, {"error": str(error)})

    def _say(self, status: int, what: object) -> None:
        self._send(status, _DATA, json.dumps(what).encode())

    def _send(self, status: int, kind: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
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
