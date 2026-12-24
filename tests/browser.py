"""A real browser for the tests of the page: a Chromium with no window, that finds things by the
words a reader sees, presses them where they are and types. It is spoken to through a pipe, so
nothing has to be installed; the tests are skipped where there is no Chromium."""

from __future__ import annotations

import json
import os
import re
import select
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

SERVER = Path(__file__).parent.parent / "server" / "src"
CODE = "the-code"
PATIENCE = 10.0  # seconds that something may take to be seen
# The browser reads what it is told on 3 and answers on 4.
_START = """import fcntl, os, sys
told, answers = (fcntl.fcntl(int(n), fcntl.F_DUPFD, 10) for n in sys.argv[1:3])
os.dup2(told, 3), os.dup2(answers, 4)
os.execvp(sys.argv[3], sys.argv[3:])"""
_ALONE = ["--headless=new", "--disable-gpu", "--no-sandbox", "--no-first-run"]
_KEYS = {
    "Enter": 13,
    "Escape": 27,
    "Tab": 9,
    "ArrowLeft": 37,
    "ArrowRight": 39,
    "PageDown": 34,
    "Home": 36,
    "End": 35,
}
# What can be pressed and seen, in the paper while one is open, by the words it goes by.
_FIND = """((words, nth) => {
  const place = document.querySelector("dialog[open]") || document.body;
  const seen = (one) => one.checkVisibility() && one.getBoundingClientRect().width > 0
    && getComputedStyle(one).pointerEvents !== "none";
  const plain = (text) => (text || "").replace(/\\s+/g, " ").trim();
  const all = [...place.querySelectorAll("a, button, label, select, [role=slider]")]
    .filter(seen).map((one) => [one, [one.getAttribute("aria-label"), one.innerText].map(plain)]);
  const named = (fits) => all.filter(([, names]) => names.some(fits)).map(([one]) => one);
  const whole = named((name) => name === words);
  return (whole.length ? whole : named((name) => name.startsWith(words)))[nth];
})"""


class Chromium:
    """The browser itself; every test has a tab of its own in it."""

    def __init__(self, program: str, home: Path) -> None:
        reads, self._tell = os.pipe()
        self._hear, writes = os.pipe()
        command = [program, *_ALONE, "--remote-debugging-pipe", f"--user-data-dir={home}"]
        self._running = subprocess.Popen(
            [sys.executable, "-c", _START, str(reads), str(writes), *command, "about:blank"],
            pass_fds=(reads, writes),
            stderr=subprocess.DEVNULL,
        )
        os.close(reads)
        os.close(writes)
        self._last, self._left = 0, b""
        self.heard: Callable[[dict[str, Any]], None] = lambda event: None

    def ask(self, method: str, session: str = "", **params: Any) -> dict[str, Any]:
        self._last += 1
        said = {"id": self._last, "method": method, "params": params}
        os.write(
            self._tell,
            json.dumps(said | {"sessionId": session} if session else said).encode() + b"\0",
        )
        while (answer := self._next()).get("id") != self._last:
            self.heard(answer)
        assert "error" not in answer, f"{method}: {answer['error']}"
        result: dict[str, Any] = answer["result"]
        return result

    def _next(self) -> dict[str, Any]:
        while b"\0" not in self._left:
            ready, _, _ = select.select([self._hear], [], [], 60)
            assert ready, "the browser does not answer"
            self._left += os.read(self._hear, 1 << 20)
        first, _, self._left = self._left.partition(b"\0")
        message: dict[str, Any] = json.loads(first)
        return message

    def end(self) -> None:
        self.ask("Browser.close")
        self._running.wait(timeout=20)


class Tab:
    """A page that a reader has open."""

    def __init__(
        self, browser: Chromium, address: str, width: int = 1440, height: int = 1000
    ) -> None:
        self._browser, self.address, self.errors = browser, address, list[str]()
        self.code = CODE  # what the reader typed there some other day; "" when they never did
        self._awaited = dict[str, str]()  # what the page asked for that did not come, by request
        self._context = browser.ask("Target.createBrowserContext")["browserContextId"]
        about = {"url": "about:blank", "browserContextId": self._context}
        self._target = browser.ask("Target.createTarget", **about)["targetId"]
        attach = {"targetId": self._target, "flatten": True}
        self._session = browser.ask("Target.attachToTarget", **attach)["sessionId"]
        browser.heard = self._heard
        for what in ("Page", "Runtime", "Network"):
            self._ask(f"{what}.enable")
        self.resize(width, height)
        self.theme("light")
        self.scrollbars(False)

    def _heard(self, event: dict[str, Any]) -> None:
        """What the page complains of, and what it still waits for or could not get. An answer
        that says no is the server's, not a fault."""
        about = event.get("params", {})
        match event.get("method"):
            case "Runtime.exceptionThrown":
                what = about["exceptionDetails"]
                self.errors.append(what.get("exception", {}).get("description") or what["text"])
            case "Network.requestWillBeSent":
                self._awaited[about["requestId"]] = about["request"]["url"]
            case "Network.loadingFinished":
                self._awaited.pop(about["requestId"], None)
            case "Network.loadingFailed" if about["requestId"] in self._awaited:
                self._awaited[about["requestId"]] += f": {about['errorText']}"

    def _ask(self, method: str, **params: Any) -> dict[str, Any]:
        return self._browser.ask(method, self._session, **params)

    def eval(self, expression: str) -> Any:
        said = self._ask(
            "Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True
        )
        assert "exceptionDetails" not in said, said["exceptionDetails"]
        return said["result"].get("value")

    def resize(self, width: int, height: int = 1000) -> None:
        size = {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False}
        self._ask("Emulation.setDeviceMetricsOverride", **size)

    def scrollbars(self, shown: bool) -> None:
        """Whether they are shown and take room, as on a computer with a mouse."""
        self._ask("Emulation.setScrollbarsHidden", hidden=not shown)

    def slow(self, wait: int) -> None:
        """Have the server far away: this many milliseconds until each answer sets out."""
        self.first(f"""{{ const ask = fetch; window.fetch = async (...what) => {{
          await new Promise((go) => setTimeout(go, {wait})); return ask(...what); }}; }}""")

    def theme(self, name: str) -> None:
        """What the computer prefers, not what the reader chose on the page."""
        features = [{"name": "prefers-color-scheme", "value": name}]
        self._ask("Emulation.setEmulatedMedia", features=features)

    def without(self, *parts: str) -> None:
        """Have the browser not fetch some parts, as some readers tell theirs."""
        self._ask("Network.setBlockedURLs", urls=[*parts])

    def first(self, script: str) -> None:
        """Have something run in every page that is opened from now on, before its own."""
        self._ask("Page.addScriptToEvaluateOnNewDocument", source=script)

    def go(self, where: str = "") -> Tab:
        """Open the page at an address."""
        self._ask("Page.navigate", url=f"{self.address}/fonts/OFL.txt")
        self.wait("document.readyState === 'complete' && location.protocol === 'http:'", "the site")
        if self.code:
            self.eval(f"localStorage.setItem('code', {json.dumps(self.code)})")
        self._ask("Page.navigate", url=f"{self.address}/{where}")
        self._drawn("true")
        return self

    def _drawn(self, too: str) -> None:
        """Wait for the page and for its letters, which move what is pressed as they come."""
        page = "document.getElementById('page')?.childElementCount > 0"
        self.wait(f"{page} && document.fonts.status === 'loaded' && {too}", "the page")

    def again(self) -> None:
        self.eval("document.getElementById('page').dataset.old = 1")
        self._ask("Page.reload")
        self._drawn("!document.getElementById('page').dataset.old")

    def look(self) -> None:
        """Have the page ask the server now: as it does when the reader comes back to it."""
        self.eval("window.dispatchEvent(new Event('focus')) && undefined")

    @property
    def text(self) -> str:
        """What the reader sees: the paper, while one is open."""
        said = self.eval("(document.querySelector('dialog[open]') || document.body).innerText")
        return re.sub(r"\s+", " ", said)

    @property
    def hash(self) -> str:
        return str(self.eval("location.hash"))

    @property
    def title(self) -> str:
        return str(self.eval("document.title"))

    def wait(self, expression: str, what: str) -> None:
        """Wait until something is so on the page; `what` is how to call it if it never is."""
        limit = time.monotonic() + PATIENCE
        while not self.eval(f"Boolean({expression})"):
            assert time.monotonic() < limit, (
                f"{what} was not seen in: {self.text}\n{self.errors}\n{[*self._awaited.values()]}"
            )
            time.sleep(0.03)

    def see(self, *words: str) -> None:
        for some in words:
            wanted = json.dumps(some)
            place = "(document.querySelector('dialog[open]') || document.body)"
            self.wait(f"{place}.innerText.replace(/\\s+/g, ' ').includes({wanted})", some)

    def gone(self, *words: str) -> None:
        for some in words:
            wanted = json.dumps(some)
            place = "(document.querySelector('dialog[open]') || document.body)"
            self.wait(f"!{place}.innerText.replace(/\\s+/g, ' ').includes({wanted})", f"no {some}")

    def shut(self) -> None:
        """Wait until no paper is open."""
        self.wait("!document.querySelector('dialog[open]')", "the page with no paper")

    def pressable(self, words: str, nth: int = 0) -> str:
        """What can be pressed and goes by these words, as an expression."""
        return f"{_FIND}({json.dumps(words)}, {nth})"

    def has(self, words: str) -> bool:
        """Whether something can be pressed that goes by these words, once it is there to press:
        what has just appeared rests at first."""
        self.wait("!document.getAnimations().length", "an end to what moves")
        return bool(self.eval(f"Boolean({self.pressable(words)})"))

    def click(self, words: str, nth: int = 0) -> None:
        found = self.pressable(words, nth)
        self.wait(found, words)
        self.click_at(found)

    def click_at(self, found: str) -> None:
        """Press what an expression gives, in its middle and with the mouse."""
        self.press_at(*self.middle(found))

    def press_at(self, x: float, y: float) -> None:
        for kind in ("mouseMoved", "mousePressed", "mouseReleased"):
            self.mouse(kind, x, y)

    def middle(self, found: str) -> tuple[float, float]:
        x, y = self.eval(
            f"(() => {{ const one = {found}; one.scrollIntoView({{ block: 'nearest' }});"
            " const box = one.getClientRects()[0];"
            " return [box.x + box.width / 2, box.y + box.height / 2]; })()"
        )
        return x, y

    def mouse(self, kind: str, x: float, y: float) -> None:
        pressed = {} if kind == "mouseMoved" else {"button": "left", "clickCount": 1}
        self._ask("Input.dispatchMouseEvent", type=kind, x=x, y=y, **pressed)

    def touch(self, kind: str, *at: float) -> None:
        points = [dict(zip("xy", at, strict=True))] if at else []
        self._ask("Input.dispatchTouchEvent", type=kind, touchPoints=points)

    def box(self, label: str) -> str:
        """The box under a label, as an expression."""
        words = json.dumps(label)
        place = "(document.querySelector('dialog[open]') || document.body)"
        return (
            f"[...{place}.querySelectorAll('textarea, input, select')].find((one) =>"
            f" one.checkVisibility() && (one.labels[0]?.innerText.startsWith({words})"
            f" || one.getAttribute('aria-label') === {words}))"
        )

    def value(self, label: str) -> str:
        self.wait(self.box(label), label)
        return str(self.eval(f"{self.box(label)}.value"))

    def empty(self, label: str) -> None:
        """Wait until the box under a label says nothing."""
        self.wait(f"{self.box(label)}?.value === ''", f"{label} with nothing in it")

    def write(self, label: str, words: str) -> None:
        """Type in the box under a label, in place of all it says."""
        self.wait(self.box(label), label)
        self.eval(f"(() => {{ const box = {self.box(label)}; box.focus(); box.select(); }})()")
        if words:
            self._ask("Input.insertText", text=words)
        else:
            self.press("Backspace")

    def type(self, words: str) -> None:
        """Press the key of each letter, wherever the reader is by then: `write` finds its box
        again, and a browser given a text whole puts it in the last box there was."""
        for letter in words:
            for kind, text in (("keyDown", {"text": letter}), ("keyUp", {})):
                self._ask("Input.dispatchKeyEvent", type=kind, key=letter, **text)

    def compose(self, words: str, key: str) -> None:
        """Type as Japanese is typed, and press a key before the words are settled: it is for
        them, and the page only hears of it, with this number and on a Mac by its own name."""
        end = {"selectionStart": len(words), "selectionEnd": len(words)}
        self._ask("Input.imeSetComposition", text=words, **end)
        self._ask("Input.dispatchKeyEvent", type="keyDown", key=key, windowsVirtualKeyCode=229)

    def choose(self, label: str, words: str) -> None:
        """Pick a line of a list."""
        self.wait(self.box(label), label)
        found = json.dumps(words)
        self.eval(
            f"(() => {{ const box = {self.box(label)}; box.focus();"
            f" box.value = [...box.options].find((one) => one.text === {found}).value;"
            " box.dispatchEvent(new Event('change', { bubbles: true })); })()"
        )

    @property
    def focus(self) -> str:
        """What the next key goes to, by the words a reader who cannot see hears."""
        one = "document.activeElement"
        said = self.eval(f"{one}.getAttribute('aria-label') || {one}.innerText")
        return re.sub(r"\s+", " ", said)

    def press(self, key: str, held: str = "") -> None:
        about = {"key": key, "code": key, "windowsVirtualKeyCode": _KEYS.get(key, 8)}
        about["modifiers"] = {"": 0, "Control": 2, "Meta": 4}[held]
        text = {"text": "\r"} if key == "Enter" else {}
        self._ask("Input.dispatchKeyEvent", type="keyDown", **about, **text)
        self._ask("Input.dispatchKeyEvent", type="keyUp", **about)

    def shot(self, file: Path) -> None:
        import base64

        file.write_bytes(base64.b64decode(self._ask("Page.captureScreenshot")["data"]))

    def close(self) -> None:
        self._browser.ask("Target.closeTarget", targetId=self._target)
        self._browser.ask("Target.disposeBrowserContext", browserContextId=self._context)


class Site:
    """A server with invented answers, and what the page asked it to do."""

    def __init__(self) -> None:
        self.data: dict[str, Any] = {}
        self.orders: list[dict[str, Any]] = []
        self.refuses = ""  # why the next orders are not carried out
        self.does: Callable[[dict[str, Any]], None] = lambda order: None
        self._goes_on: threading.Event | None = None
        self.down = False
        self.knows = True  # whether the code of the reader is still one of the server's
        self.asked_for: list[str] = []
        self.drops: list[str] = []  # the parts of the page that get lost on the way, once each

    def hold(self) -> threading.Event:
        """Have the orders that come wait until this is set, as on a slow server."""
        self._goes_on = threading.Event()
        return self._goes_on

    def asked(self, number: int = 1) -> list[dict[str, Any]]:
        """The orders that came, once there are so many."""
        limit = time.monotonic() + PATIENCE
        while len(self.orders) < number:
            assert time.monotonic() < limit, f"only these came: {self.orders}"
            time.sleep(0.03)
        return self.orders

    def answer(self, store: object, what: str) -> Any:
        self.asked_for.append(what)
        if self.down:
            raise ConnectionError("the server is down")
        if what.startswith("numbers/"):
            what = "numbers"
        if what not in self.data:
            raise LookupError(f"there is no {what}")
        return self.data[what]

    def order(self, store: object, by: str, project: str, what: dict[str, Any]) -> str:
        if self.down:
            raise ConnectionError("the server is down")
        self.orders.append({"project": project, **what})
        if self._goes_on:
            self._goes_on.wait(PATIENCE)
        if self.refuses:
            raise LookupError(self.refuses)
        self.does(what)
        return "as you say"


class _People:
    """Stands where the store does, and knows one reader."""

    def __init__(self, site: Site) -> None:
        self._site = site

    def known(self, key: str, whose: str = "computer") -> str:
        return "reader" if key == CODE and self._site.knows else ""


@pytest.fixture(scope="session")
def chromium(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Chromium]:
    found = [shutil.which(name) for name in ("chromium", "chromium-browser", "google-chrome")]
    program = next(filter(None, found), None)
    if not program:
        pytest.skip("the page's tests need Chromium")
    browser = Chromium(program, tmp_path_factory.mktemp("browser"))
    yield browser
    browser.end()


@pytest.fixture
def invented(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Site, str]]:
    """A site with invented answers, and its address."""
    monkeypatch.syspath_prepend(str(SERVER))
    from dkserver import answers, page

    site = Site()
    monkeypatch.setattr(page, "data", site.answer)
    monkeypatch.setattr(page, "order", site.order)

    class Answers(answers._Answers):
        store = _People(site)  # type: ignore[assignment]

        def do_GET(self) -> None:
            if self.path not in site.drops:
                return super().do_GET()
            site.drops.remove(self.path)
            self.close_connection = True

    with answers.ThreadingHTTPServer(("127.0.0.1", 0), Answers) as server:
        server.handle_error = lambda *_: None  # type: ignore[method-assign]
        threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
        yield site, f"http://127.0.0.1:{server.server_port}"
        server.shutdown()


@pytest.fixture
def tab(chromium: Chromium, invented: tuple[Site, str]) -> Iterator[Tab]:
    """A tab at that site. Whatever the page itself complains of fails the test, and so does a
    word of the program among those a reader sees."""
    opened = Tab(chromium, invented[1])
    yield opened
    said = str(opened.eval("document.body?.innerText"))
    opened.close()
    assert not opened.errors
    assert not re.search(r"undefined|null|NaN|\btrue\b|\[object", said), said


@pytest.fixture
def site_of(invented: tuple[Site, str]) -> Site:
    return invented[0]
