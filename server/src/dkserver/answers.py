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

import psycopg

from dkserver import page
from dkserver.store import Store

_NO_KEY = "this server does not know the key of this computer"
_NO_CODE = "this page is locked: it needs the code of somebody this server knows"
_PARTS = Path(__file__).with_name("pages")
_FONTS = Path(__file__).with_name("fonts")  # the page's letters and their licence
_TEXT = "; charset=utf-8"
_KINDS = {
    ".html": f"text/html{_TEXT}",
    ".css": f"text/css{_TEXT}",
    ".js": f"text/javascript{_TEXT}",
    ".txt": f"text/plain{_TEXT}",
    ".woff2": "font/woff2",
}
_DATA = f"application/json{_TEXT}"
_MONTH = "max-age=2592000"  # letters do not change; all the rest is asked for each time


def _trouble(error: Exception) -> tuple[int, dict[str, str]]:
    """What `dk` is told when its question ended badly here. It asks again while the server is
    away, as it is without its database, and not when it failed: it would fail each time."""
    if isinstance(error, psycopg.OperationalError):
        return 503, {"error": "its database does not answer"}
    return 500, {"error": f"the server failed: {type(error).__name__}"}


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
        except Exception as error:
            if path[0] != "api":  # the page says itself that no answer came
                self._say(*_trouble(error))
            raise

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
        parts = {f"/{part.name}": part for part in _PARTS.iterdir()}
        fonts = {f"/fonts/{part.name}": part for part in _FONTS.iterdir()}
        part = (parts | fonts).get("/index.html" if path == "/" else path)
        if part is None:
            return self._send(404, _KINDS[".txt"], b"there is no such page")
        kept = _MONTH if path in fonts else "no-store"
        self._send(200, _KINDS[part.suffix], part.read_bytes(), kept)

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

    def _send(self, status: int, kind: str, body: bytes, kept: str = "no-store") -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", kept)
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
