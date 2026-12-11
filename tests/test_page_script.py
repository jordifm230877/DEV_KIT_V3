"""What the page of the server draws from the data it is given, and what it sends when the
reader presses something. Tried without a browser: Node runs the page's own script against
a stand-in for the browser that only keeps what it is asked to draw."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from test_markdown import _drawn

PAGES = Path(__file__).parent.parent / "server" / "src" / "dkserver" / "pages"
BROWSER = r"""
const fs = require("fs"), vm = require("vm");
const asked = JSON.parse(fs.readFileSync(0, "utf8"));
const out = { orders: [], posted: [], codes: [], confirms: [], alerts: [] };
const text = (t) => ({ text: String(t), nodeType: 3 });
const node = (tag) => ({ tag, attrs: {}, children: [], heard: {}, nodeType: 1, value: "",
  setAttribute(name, value) { this.attrs[name] = value; },
  append(...more) { this.children.push(...more); },
  replaceChildren(...all) { this.children = all; },
  addEventListener(name, f) { (this.heard[name] ||= []).push(f); },
  set textContent(t) { this.children = [text(t)]; },
  set className(name) { this.attrs.class = name; } });
const ids = {}, kept = new Map(asked.code ? [["code", asked.code]] : []), windows = {};
const storage = (f) => (...all) => {
  if (asked.private) throw new Error("private");
  return f(...all);
};
const location = { hash: asked.hash || "" };
const answer = (status, data) => ({ ok: status < 300, status, json: async () => data,
  text: async () => JSON.stringify(data) });
const browser = { location, console, markdown: undefined,
  document: { getElementById: (id) => (ids[id] ||= node(id)), createElement: node,
    createTextNode: text },
  localStorage: { getItem: storage((k) => kept.get(k) ?? null),
    setItem: storage((k, v) => kept.set(k, v)), removeItem: storage((k) => kept.delete(k)) },
  setInterval() {}, scrollTo() {},
  addEventListener(name, f) { (windows[name] ||= []).push(f); },
  confirm: (words) => (out.confirms.push(words), asked.sure !== false),
  alert: (words) => out.alerts.push(words),
  fetch: async (url, sent) => {
    if (asked.down) throw new Error("down");
    out.codes.push(sent.headers["X-Code"]);
    if (sent.headers["X-Code"] !== "k") return answer(401, { error: "no code" });
    if (sent.method === "POST") {
      out.orders.push(JSON.parse(sent.body));
      out.posted.push(url);
      return asked.refused ? answer(asked.status || 400, { error: asked.refused })
        : answer(200, { said: "as you say" });
    }
    const data = asked.answers[url];
    return data ? answer(200, data) : answer(404, { error: "no such" });
  } };
const settle = async () => { for (let n = 0; n < 20; n++) await new Promise(setImmediate); };
const all = (one, found = []) => {
  if (one.nodeType === 1) { found.push(one); one.children.forEach((c) => all(c, found)); }
  return found;
};
const words = (one) => (one.nodeType === 3 ? one.text : one.children.map(words).join(""));
const kept_as = (one) => (one.nodeType === 3 ? one.text
  : { tag: one.tag, attrs: { ...one.attrs, ...(one.value && { value: one.value }) },
    children: one.children.map(kept_as) });
(async () => {
  vm.createContext(browser);
  const index = fs.readFileSync(`${process.argv[1]}/index.html`, "utf8");
  for (const [, file] of index.matchAll(/<script src="([^"]+)"/g)) {
    vm.runInContext(fs.readFileSync(`${process.argv[1]}/${file}`, "utf8"), browser);
  }
  await settle();
  for (const [what, value] of asked.does || []) {
    const within = [...all(ids.app), ...all(ids.lock)];
    const box = within.find((one) => one.tag === (what === "write" ? "textarea" : "input"));
    if (what === "write" || what === "type") {
      box.value = value;
      (box.heard.input || []).forEach((f) => f());
    } else if (what === "key") {
      box.heard.keydown.forEach((f) => f({ key: value }));
    } else if (what === "go") {
      location.hash = value;
      windows.hashchange.forEach((f) => f());
    } else {
      const pressed = within.find((one) => one.tag === "button" && words(one) === value);
      if (!pressed) throw new Error(`no button says: ${value}`);
      for (const f of pressed.heard.click) await f({ preventDefault() {} });
    }
    await settle();
  }
  console.log(JSON.stringify({ ...out, app: ids.app.children.map(kept_as),
    links: ids.links.children.map(kept_as), kept: Object.fromEntries(kept),
    where: words(ids.where), fresh: `${ids.fresh.attrs.class}: ${words(ids.fresh)}` }));
})();
"""
pytestmark = pytest.mark.skipif(
    not shutil.which("node"), reason="needs Node to run the page's code"
)
TICKET = {
    "id": 7,
    "title": "Greet",
    "kind": "ticket",
    "step": "code",
    "attempts": 0,
    "behaviour": True,
    "worker": "",
    "since": "",
    "follows": [],
    "waits": [],
    "note": "",
    "epic": "Manners",
    "spec": "Wanted:\nSay hello.",
    "editable": False,
    "approval": False,
    "tests": [],
    "history": ["2026-11-27 10:00:00  written"],
    "jobs": [],
}
EPIC = {
    "name": "Manners",
    "closed": False,
    "trusted": False,
    "follows": [],
    "done": 1,
    "description": "",
    "tickets": [
        {**TICKET, "id": 1, "kind": "done", "step": "done"},
        {**TICKET, "id": 2, "kind": "cancelled", "step": "cancelled"},
        TICKET,
    ],
}


def page(hash_: str, answers: dict[str, object], code: str = "k", **more: object) -> dict[str, Any]:
    """What the page ends up showing at this address, as HTML under `app`, with what it
    sent meanwhile. The server knows the code `k`, which the browser has unless told."""
    asked = json.dumps({"hash": hash_, "answers": answers, "code": code, **more})
    done = subprocess.run(
        ["node", "-e", BROWSER, str(PAGES)], input=asked, capture_output=True, text=True, check=True
    )
    seen: dict[str, Any] = json.loads(done.stdout)
    drawn = {part: "".join(map(_drawn, seen[part])) for part in ("app", "links")}
    return {**seen, **drawn}


def ticket(**facts: object) -> dict[str, Any]:
    return page("#/p/p1/ticket/7", {"api/p/p1/ticket/7": {**TICKET, **facts}})


def board(*epics: object, agents: object = ()) -> dict[str, object]:
    return {"api/p/p1/board": {"project": "Greeter", "epics": epics, "agents": agents}}


def buttons(shown: str) -> list[str]:
    return [part.split("<")[0] for part in shown.split('type="button">')[1:]]


def test_a_ticket_shows_what_it_is_and_what_happened() -> None:
    shown = ticket(attempts=2, worker="coder-1", since="2026-11-27 10:05:00", waits=[3, 4])

    assert shown["where"] == "Manners"
    assert '<h1>#7 Greet</h1><span class="state ticket">in progress</span>' in shown["app"]
    assert (
        '<div class="meta"><span>at code</span><span>2 attempts</span>'
        "<span>coder-1 since 10:05:00</span>"
        '<span>waits for <a href="#/p/p1/ticket/3">#3</a>, '
        '<a href="#/p/p1/ticket/4">#4</a></span></div>'
    ) in shown["app"]
    assert '<div class="label">Wanted:</div><div>Say hello.</div>' in shown["app"]
    assert "This ticket has no behaviour tests." in shown["app"]
    assert "<li><time>2026-11-27 10:00:00</time><span>written</span></li>" in shown["app"]
    assert "Why it stopped" not in shown["app"]


def test_a_ticket_says_little_when_there_is_little_to_say() -> None:
    shown = ticket(kind="done", step="done", attempts=1, behaviour=False, follows=[2])["app"]
    waiting = ticket(kind="held", waits=[3])["app"]

    assert (
        '<div class="meta"><span>1 attempt</span><span>no behaviour tests</span>'
        '<span>after <a href="#/p/p1/ticket/2">#2</a></span></div>'
    ) in shown
    assert '<span class="state done">done</span>' in shown
    assert (
        '<div class="meta"><span>at code</span>'
        '<span>waits for <a href="#/p/p1/ticket/3">#3</a></span></div>'
    ) in waiting


def test_a_stopped_ticket_shows_why_and_its_behaviour_tests() -> None:
    feature = "Feature: Greeting\n  Scenario: Hello\n    Given a guest\n"
    shown = ticket(
        kind="stopped", note="question: which language?", approval=True,
        tests=[{"name": "features/greet.feature", "text": feature}],
    )["app"]  # fmt: skip

    assert '<h2>Why it stopped</h2><div class="say card">question: which language?</div>' in shown
    assert "<h2>Behaviour tests waiting for your approval</h2>" in shown
    assert '<div class="path">features/greet.feature</div><pre class="gherkin">' in shown
    assert '<div class="head scenario">  Scenario: Hello</div>' in shown
    assert '<div class="head">Feature: Greeting</div>' in shown
    assert '<div>    <span class="step">Given</span> a guest</div>' in shown


@pytest.mark.parametrize(
    ("facts", "offered"),
    [
        ({"kind": "ticket"}, ["Pause this ticket", "Give up this ticket"]),
        ({"kind": "held"}, ["Pause this ticket", "Give up this ticket"]),
        ({"kind": "stopped"}, ["Send it on with this answer", "Give up this ticket"]),
        (
            {"kind": "stopped", "approval": True},
            ["Approve the behaviour tests", "Send them back", "Give up this ticket"],
        ),
        (
            {"kind": "proposed"},
            ["Accept", "Accept, no behaviour tests", "Turn down", "Give up this ticket"],
        ),
        ({"kind": "done"}, []),
        ({"kind": "cancelled"}, []),
    ],
)
def test_the_reader_is_offered_what_can_be_decided_now(
    facts: dict[str, object], offered: list[str]
) -> None:
    shown = ticket(**facts)["app"]

    assert buttons(shown) == offered
    assert ("<h2>Your word</h2>" in shown) == bool(offered)
    assert ("<textarea" in shown) == (len(offered) > 2 or facts["kind"] == "stopped")


def test_without_a_code_the_page_is_locked_and_asks_nothing() -> None:
    shown = page("#/p/p1/ticket/7", {"api/p/p1/ticket/7": TICKET}, code="")

    assert shown["codes"] == [] and buttons(shown["app"]) == ["Unlock"]
    assert "This page is locked." in shown["app"] and "not known" not in shown["app"]
    assert "<code>python -m dkserver code NAME</code>" in shown["app"]
    assert 'type="password"></input>' in shown["app"] and "Greet" not in shown["app"]
    assert shown["links"] == "" and shown["where"] == "locked"


@pytest.mark.parametrize("last", [["press", "Unlock"], ["key", "Enter"]])
def test_the_code_the_reader_types_unlocks_the_page_and_is_kept(last: list[str]) -> None:
    shown = page("#/p/p1", board(EPIC), code="", does=[["type", " k "], last])

    assert shown["codes"] == ["k"] and shown["kept"] == {"code": "k"}
    assert '<button class="small" type="button">Trust</button>' in shown["app"]


def test_a_code_the_server_does_not_know_is_said_and_forgotten() -> None:
    typed = page("#/p/p1", board(EPIC), code="", does=[["type", "other"], ["press", "Unlock"]])
    old = page("#/p/p1", board(EPIC), code="old")

    assert typed["codes"] == ["other"] and old["codes"] == ["old"]
    for shown in (typed, old):
        assert '<div class="told bad">That code is not known.</div>' in shown["app"]
        assert buttons(shown["app"]) == ["Unlock"] and shown["kept"] == {}


def test_locking_the_page_forgets_the_code() -> None:
    shown = page("#/p/p1", board(EPIC), does=[["press", "Lock"]])

    assert shown["kept"] == {} and buttons(shown["app"]) == ["Unlock"]
    assert "not known" not in shown["app"]


def test_what_the_reader_decides_is_sent_with_their_note() -> None:
    does = [["write", "In Catalan."], ["press", "Send it on with this answer"]]
    shown = page("#/p/p1/ticket/7", {"api/p/p1/ticket/7": {**TICKET, "kind": "stopped"}}, does=does)

    assert shown["orders"] == [{"do": "retry", "ticket": 7, "note": "In Catalan."}]
    assert shown["posted"] == ["api/p/p1/order"] and shown["codes"] == ["k", "k", "k"]
    assert '<div class="told">as you say</div>' in shown["app"]
    assert shown["confirms"] == []


def test_a_note_that_was_not_taken_is_still_there() -> None:
    does = [["write", "In Catalan."], ["press", "Send it on with this answer"]]
    answers = {"api/p/p1/ticket/7": {**TICKET, "kind": "stopped"}}

    shown = page("#/p/p1/ticket/7", answers, does=does, refused="not now")["app"]

    assert 'value="In Catalan."></textarea>' in shown and '<div class="told bad">not now' in shown


def test_a_proposal_can_be_accepted_without_behaviour_tests() -> None:
    answers = {"api/p/p1/ticket/7": {**TICKET, "kind": "proposed"}}

    shown = page("#/p/p1/ticket/7", answers, does=[["press", "Accept, no behaviour tests"]])

    assert shown["orders"] == [{"do": "approve", "ticket": 7, "tests": False, "note": ""}]


def test_giving_a_ticket_up_is_asked_twice() -> None:
    does = [["press", "Give up this ticket"]]
    answers = {"api/p/p1/ticket/7": TICKET}

    kept = page("#/p/p1/ticket/7", answers, does=does, sure=False)
    gone = page("#/p/p1/ticket/7", answers, does=does)

    assert kept["orders"] == [] and kept["confirms"] == gone["confirms"]
    assert gone["confirms"] == ["Give up #7? Its unmerged work is thrown away."]
    assert gone["orders"] == [{"do": "cancel", "ticket": 7, "note": ""}]


def test_what_was_refused_is_said_even_on_a_finished_ticket() -> None:
    does = [["press", "Pause this ticket"]]
    shown = page("#/p/p1/ticket/7", {"api/p/p1/ticket/7": TICKET}, does=does, refused="not now")

    assert '<div class="told bad">not now</div>' in shown["app"]
    assert shown["orders"] == [{"do": "pause", "ticket": 7, "note": ""}]


def test_the_board_lists_what_needs_the_reader_the_agents_and_the_epics() -> None:
    stopped = {**TICKET, "id": 3, "kind": "stopped", "note": "question: which?", "attempts": 1}
    proposed = {**TICKET, "id": 4, "kind": "proposed", "title": "Wave"}
    held = {**TICKET, "id": 5, "kind": "held", "waits": [3]}
    busy = {**TICKET, "id": 6, "worker": "coder-1", "since": "2026-11-27 10:05:00"}
    epic = {**EPIC, "tickets": [*EPIC["tickets"], stopped, proposed, held, busy]}  # type: ignore[misc]
    agents = [
        {"computer": "shihai", "name": "coder-1", "role": "coder", "ticket": 6,
         "since": "2026-11-27 10:05:00", "spent": "12k tokens"},
        {"computer": "my laptop", "name": "verifier-1", "role": "verifier", "ticket": None,
         "since": "", "spent": ""},
    ]  # fmt: skip
    shown = page("#/p/p1", board(epic, agents=agents))

    assert shown["where"] == "7 tickets, 2 waiting for you"
    app = shown["app"]
    assert '<div class="why">question: which?</div>' in app
    assert '<div class="why">A proposed ticket: accept it or turn it down.</div>' in app
    assert (
        '<div class="agent card busy">'
        '<a class="name" href="#/p/p1/work/shihai/coder-1">coder-1 · on shihai</a>'
        '<div class="doing"><a href="#/p/p1/ticket/6">#6</a> Greet, since 10:05:00</div>'
        '<div class="spent">12k tokens</div></div>'
    ) in app
    assert '<div class="agent card "><div class="name">verifier-1 · on my laptop</div>' in app
    assert '<div class="doing">free</div></div>' in app
    assert '<span class="state ticket">queued</span>' in app
    assert '<span class="extra"> at code</span></span><span class="extra">1 attempt</span>' in app
    assert '<span class="extra">waits for #3</span>' in app
    assert '<span class="extra">coder-1 since 10:05:00</span>' in app
    assert '<span class="state done">done</span><span>Greet<span class="extra"></span>' in app
    assert "No computer is working" not in app


def test_a_project_nobody_works_on_says_so() -> None:
    shown = page("#/p/p1", board(EPIC))["app"]

    assert (
        '<h2>Agents</h2><div class="empty card">No computer is working on this project now.</div>'
    ) in shown


def test_inside_a_project_the_header_leads_to_its_pages() -> None:
    inside = page("#/p/p1", board(EPIC))
    front = page("#/", {"api/home": {"projects": []}})

    assert inside["links"] == (
        '<span class="project">Greeter</span><a href="#/p/p1">Board</a>'
        '<a href="#/p/p1/docs">Documentation</a><a href="#/p/p1/audits">Audits</a>'
    )
    assert front["links"] == ""


def test_an_epic_shows_how_far_it_is_and_what_is_said_of_it() -> None:
    epic = {**EPIC, "trusted": True, "follows": ["Basics"], "description": "Goal:\nBe polite."}
    shown = page("#/p/p1", board(epic))["app"]

    assert '<details class="epic card" open=""><summary><span class="name">Manners</span>' in shown
    assert '<span class="chip">trusted</span>' in shown
    assert '<button class="small" type="button">Withdraw trust</button>' in shown
    assert '<span class="chip">after Basics</span><span class="count">1 of 2 done</span>' in shown
    assert '<span class="bar"><i style="width:50%"></i></span>' in shown
    assert '<div class="about"><div class="label">Goal:</div><div>Be polite.</div></div>' in shown


def test_a_closed_epic_and_tickets_of_none_are_shown_folded_or_named() -> None:
    closed = {**EPIC, "closed": True}
    whole = {**EPIC, "name": "Basics", "done": 3, "tickets": [*EPIC["tickets"], TICKET, TICKET]}  # type: ignore[misc]
    complete = {**EPIC, "name": "Ended", "tickets": EPIC["tickets"][:2]}  # type: ignore[index]
    loose = {**EPIC, "name": "", "done": 0, "tickets": []}
    shown = page("#/p/p1", board(closed, loose, whole, complete))["app"]

    assert '<details class="epic card"><summary><span class="name">Manners</span>' in shown
    assert '<span class="chip">closed</span><span class="count">1 of 2 done</span>' in shown
    assert '<details class="epic card"><summary><span class="name">Ended</span>' in shown
    assert '<span class="count">3 of 4 done</span><span class="bar"><i style="width:75%">' in shown
    assert (
        '<span class="name">Without an epic</span><span class="count">0 of 0 done</span>' in shown
    )
    assert '<i style="width:0%"></i>' in shown


def test_trusting_an_epic_is_asked_first_and_sent() -> None:
    answers = board(EPIC)

    shown = page("#/p/p1", answers, does=[["press", "Trust"]])

    assert shown["orders"] == [{"do": "trust", "epic": "Manners", "given": True}]
    assert shown["confirms"][0].startswith("Trust Manners?") and shown["alerts"] == []
    assert page("#/p/p1", answers, does=[["press", "Trust"]], sure=False)["orders"] == []


def test_behaviour_tests_are_drawn_by_what_each_line_is() -> None:
    feature = "@slow\n# why\nFeature: A\n  Scenario Outline: B\n    When <x>\n    | x |\n  free\n"
    shown = ticket(tests=[{"name": "a.feature", "text": feature}])["app"]

    assert '<div class="note">@slow</div><div class="note"># why</div>' in shown
    assert '<div class="head scenario">  Scenario Outline: B</div>' in shown
    assert (
        '<span class="step">When</span> &lt;x&gt;</div><div class="cells">    | x |</div>' in shown
    )
    assert "<div>  free</div></pre>" in shown


def test_only_a_ticket_nobody_worked_on_offers_to_be_rewritten() -> None:
    assert "Edit" in buttons(ticket(editable=True)["app"])
    assert "<div>Say hello.</div></div><h2>Behaviour tests</h2>" in ticket()["app"]


def test_a_ticket_is_rewritten_in_place_and_sent() -> None:
    fresh = {"api/p/p1/ticket/7": {**TICKET, "editable": True}}
    does = [["press", "Edit"]]
    writes = [["type", " Greet all "], ["write", "Say hello to all.\n"], ["press", "Save"]]

    form = page("#/p/p1/ticket/7", fresh, does=does)["app"]
    saved = page("#/p/p1/ticket/7", fresh, does=does + writes)

    assert '<input type="text" value="Greet"></input>' in form
    assert 'value="Wanted:\nSay hello."></textarea>' in form
    assert buttons(form)[:2] == ["Save", "Cancel"] and "Edit" not in buttons(form)
    assert saved["orders"] == [
        {"do": "edit", "ticket": 7, "title": "Greet all", "spec": "Say hello to all."}
    ]
    assert "Edit" in buttons(saved["app"]) and '<div class="told">as you say</div>' in saved["app"]


def test_a_rewriting_that_was_refused_or_left_is_not_lost_or_sent() -> None:
    fresh = {"api/p/p1/ticket/7": {**TICKET, "editable": True}}
    writes = [["press", "Edit"], ["write", "Other."]]

    refused = page("#/p/p1/ticket/7", fresh, does=[*writes, ["press", "Save"]], refused="taken")[
        "app"
    ]
    left = page("#/p/p1/ticket/7", fresh, does=[*writes, ["press", "Cancel"]])

    assert 'value="Other."></textarea>' in refused and '<div class="told bad">taken' in refused
    assert left["orders"] == [] and "Other." not in left["app"]
    assert '<div class="label">Wanted:</div>' in left["app"]


def test_the_documents_are_listed_by_their_folder() -> None:
    files = ["docs/design.md", "docs/howto/greet.md", "docs/howto/deep/wave.md"]
    shown = page("#/p/p1/docs", {"api/p/p1/docs": {"project": "Greeter", "files": files}})
    none = page("#/p/p1/docs", {"api/p/p1/docs": {"project": "Greeter", "files": []}})

    assert shown["where"] == "3 documents" and none["where"] == "0 documents"
    assert (
        '<h2>docs</h2><div class="card">'
        '<a class="row plain" href="#/p/p1/doc/docs/design.md">design</a></div>'
        '<h2>howto</h2><div class="card">'
        '<a class="row plain" href="#/p/p1/doc/docs/howto/greet.md">greet</a></div>'
        "<h2>howto/deep</h2>"
    ) in shown["app"]
    assert none["app"] == '<div class="empty card">This project has no documents under docs/.</div>'


def test_the_audit_reports_are_listed_by_their_day() -> None:
    one = {"path": "docs/audits/2026-11-27-tests-audit.md", "name": "tests audit"}
    days = [{"day": "2026-11-27", "reports": [one, one]}, {"day": "2025-01-02", "reports": [one]}]
    shown = page("#/p/p1/audits", {"api/p/p1/audits": {"project": "Greeter", "days": days}})
    none = page("#/p/p1/audits", {"api/p/p1/audits": {"project": "Greeter", "days": []}})

    assert shown["where"] == "3 audit reports"
    first, second = shown["app"].split("<h2>")[1:]
    assert "2026" in first.split("</h2>")[0] and "27" in first.split("</h2>")[0]
    assert "2025" in second.split("</h2>")[0]
    assert (
        first.count('href="#/p/p1/doc/docs/audits/2026-11-27-tests-audit.md">tests audit</a>') == 2
    )
    assert none["app"] == '<div class="empty card">No audit has left a report yet.</div>'


def test_a_document_is_drawn_from_its_markdown_and_its_links_stay_in_the_project() -> None:
    text = "# A\n\n[B](b.md), [C](../c.md) and [the web](https://example.org/#/doc/x.md)"
    answers = {
        "api/p/p1/doc/docs/howto/a.md": {
            "project": "Greeter",
            "path": "docs/howto/a.md",
            "text": text,
        }
    }
    shown = page("#/p/p1/doc/docs/howto/a.md", answers)

    assert shown["where"] == "docs/howto/a.md" and shown["fresh"].startswith(": up to date at ")
    assert shown["app"] == (
        '<article class="doc card"><h1>A</h1><p><a href="#/p/p1/doc/docs/howto/b.md">B</a>, '
        '<a href="#/p/p1/doc/docs/c.md">C</a> and '
        '<a href="https://example.org/#/doc/x.md" rel="noopener" target="_blank">the web</a>'
        "</p></article>"
    )
    assert '<span class="project">Greeter</span>' in shown["links"]


def test_what_the_server_cannot_give_is_said() -> None:
    assert page("#/p/p1/ticket/9", {})["app"] == '<div class="empty card">no such</div>'
    assert page("#/p/p1/ticket/7", {}, down=True)["fresh"] == "lost: the server is not answering"


def test_a_code_that_is_refused_on_the_way_is_forgotten() -> None:
    does = [["press", "Pause this ticket"]]
    shown = page(
        "#/p/p1/ticket/7", {"api/p/p1/ticket/7": TICKET}, does=does, refused="no", status=401
    )

    assert buttons(shown["app"]) == ["Unlock"] and shown["kept"] == {}
    assert "That code is not known." in shown["app"]


def test_a_browser_that_keeps_nothing_holds_the_code_while_the_page_is_open() -> None:
    does = [["type", "k"], ["press", "Unlock"], ["go", "#/p/p1"], ["press", "Trust"]]
    answers = {**board(EPIC), "api/p/p1/docs": {"files": []}}

    shown = page("#/p/p1/docs", answers, code="", private=True, does=does)

    assert shown["orders"] == [{"do": "trust", "epic": "Manners", "given": True}]
    assert set(shown["codes"]) == {"k"} and shown["kept"] == {}


def test_a_ticket_says_which_computer_it_is_with() -> None:
    assert (
        "<span>coder-1 since 10:05:00</span><span>on shihai</span>"
        in ticket(worker="coder-1", since="2026-11-27 10:05:00", computer="shihai")["app"]
    )
    assert "<span>on " not in ticket(computer="")["app"]


WORKING = {
    "computer": "shihai", "name": "coder-1", "role": "coder", "ticket": 44,
    "title": "Show stickers", "step": "code", "since": "2026-12-06 13:48",
    "spent": "212k in, 9.1k out",
}  # fmt: skip


def home(*projects: dict[str, object]) -> dict[str, Any]:
    quiet = {"done": 0, "total": 0, "needs": [], "working": [], "computers": []}
    return page("#/", {"api/home": {"projects": [{**quiet, **one} for one in projects]}})


def test_the_front_page_puts_first_what_waits_for_the_reader_in_every_project() -> None:
    stopped = {**TICKET, "id": 41, "kind": "stopped", "note": "question: which?"}
    proposed = {**TICKET, "id": 57, "kind": "proposed", "title": "Wave"}
    shown = home(
        {"id": "p1", "name": "Line-GTK", "needs": [stopped]},
        {"id": "p2", "name": "firmware", "needs": [proposed]},
    )

    assert shown["where"] == "2 projects, 2 tickets waiting for you" and shown["links"] == ""
    assert shown["app"].startswith(
        '<h2>Needs you</h2><div class="needs card of-stopped"><div>'
        '<span class="chip">Line-GTK</span> <a href="#/p/p1/ticket/41">#41</a> Greet '
        '<span class="state stopped">needs you</span></div>'
        '<div class="why">question: which?</div></div>'
        '<div class="needs card of-proposed"><div><span class="chip">firmware</span>'
        ' <a href="#/p/p2/ticket/57">#57</a> Wave '
        '<span class="state proposed">proposed</span></div>'
        '<div class="why">A proposed ticket: accept it or turn it down.</div></div>'
        "<h2>Working now</h2>"
    )


def test_the_front_page_shows_who_is_working_and_leads_to_their_work() -> None:
    shown = home({"id": "p1", "name": "Line-GTK", "working": [WORKING], "computers": ["shihai"]})

    assert shown["where"] == "1 project, 0 tickets waiting for you"
    assert (
        '<h2>Needs you</h2><div class="empty card">Nothing is waiting for you.</div>'
        '<h2>Working now</h2><div class="agents"><div class="agent card busy">'
        '<a class="name" href="#/p/p1/work/shihai/coder-1">coder-1</a>'
        ' <span class="chip">Line-GTK</span>'
        '<div class="doing"><a href="#/p/p1/ticket/44">#44</a> Show stickers (code)'
        " · on shihai since 13:48</div>"
        '<div class="spent">212k in, 9.1k out</div></div></div><h2>Projects</h2>'
    ) in shown["app"]


def test_the_front_page_lists_the_projects_and_how_far_each_is() -> None:
    waiting = {**TICKET, "kind": "stopped"}
    shown = home(
        {"id": "p1", "name": "Line-GTK", "done": 11, "total": 22, "needs": [waiting, waiting],
         "computers": ["shihai", "laptop"]},
        {"id": "p2", "name": "firmware", "needs": [waiting]},
    )["app"]  # fmt: skip

    assert '<h2>Working now</h2><div class="empty card">Nobody is working now.</div>' in shown
    assert shown.endswith(
        '<h2>Projects</h2><div class="card"><a class="row project" href="#/p/p1">'
        '<span class="name">Line-GTK</span><span class="chip hot">2 need you</span>'
        '<span class="chip on">working on shihai, laptop</span>'
        '<span class="count">11 of 22 done</span>'
        '<span class="bar"><i style="width:50%"></i></span></a>'
        '<a class="row project" href="#/p/p2">'
        '<span class="name">firmware</span><span class="chip hot">1 needs you</span>'
        '<span class="chip">nobody working</span><span class="count">0 of 0 done</span>'
        '<span class="bar"><i style="width:0%"></i></span></a></div>'
    )


def test_a_server_without_projects_says_so() -> None:
    shown = home()

    assert shown["app"] == '<div class="empty card">No projects yet.</div>'
    assert shown["where"] == "0 projects, 0 tickets waiting for you"


def test_an_agents_work_is_shown_as_it_was_written() -> None:
    lines = "$ cargo test\n<b>2 passed</b>\n"
    answers = {
        "api/p/p1/work/my%20laptop/coder-1": {
            "project": "Greeter", "computer": "my laptop", "agent": "coder-1", "lines": lines
        }
    }  # fmt: skip
    shown = page("#/p/p1/work/my%20laptop/coder-1", answers)
    none = page("#/p/p1/work/shihai/coder-2", {})

    assert shown["where"] == "coder-1 on my laptop" and "Greeter" in shown["links"]
    assert (
        shown["app"] == '<pre class="tail card">$ cargo test\n&lt;b&gt;2 passed&lt;/b&gt;\n</pre>'
    )
    assert none["app"] == '<div class="empty card">no such</div>'


def test_an_agent_on_a_computer_with_an_odd_name_can_still_be_followed() -> None:
    agents = [{**WORKING, "computer": "my laptop", "ticket": 7}]

    shown = page("#/p/p1", board(EPIC, agents=agents))["app"]

    assert 'href="#/p/p1/work/my%20laptop/coder-1"' in shown


JOB = {
    "id": 12,
    "step": "code",
    "attempt": 0,
    "agent": "coder-1",
    "computer": "my laptop",
    "ended": "2026-11-27 10:06:00",
    "took": 125,
    "answer": "done",
    "said": "",
    "spent": [0, 0],
}


def test_a_ticket_lists_what_each_agent_did_and_leads_to_all_of_it() -> None:
    review = {**JOB, "id": 13, "step": "review", "agent": "verifier-1", "answer": "rejected"}
    review |= {"said": "no <b>tests</b>", "spent": [1500, 30], "took": 0}

    shown = ticket(jobs=[JOB, review])["app"]

    assert (
        '<h2>What the agents did</h2><ul class="history card">'
        "<li><time>2026-11-27 10:06:00</time>"
        '<span><a href="#/p/p1/job/12">coder-1 at code</a> on my laptop: done, 125 s</span></li>'
        "<li><time>2026-11-27 10:06:00</time>"
        '<span><a href="#/p/p1/job/13">verifier-1 at review</a> on my laptop: '
        "rejected: no &lt;b&gt;tests&lt;/b&gt;, 0 s, 1500 tokens in, 30 out</span></li></ul>"
    ) in shown


def test_a_ticket_no_agent_worked_on_says_nothing_of_jobs() -> None:
    assert "What the agents did" not in ticket()["app"]


def test_all_an_agent_wrote_in_a_job_is_shown_as_it_was_written() -> None:
    work = "$ cargo test\n<b>2 passed</b>\nRESULT: done\n"
    kept = {"project": "Greeter", "ticket": 7, "step": "code", "agent": "coder-1", "work": work}
    answers = {"api/p/p1/job/12": {**kept, "computer": "my laptop"}}

    shown = page("#/p/p1/job/12", answers)

    assert shown["where"] == "coder-1 at code on my laptop" and "Greeter" in shown["links"]
    assert shown["app"] == (
        '<div class="meta"><span>a job of <a href="#/p/p1/ticket/7">#7</a></span></div>'
        '<pre class="tail card">$ cargo test\n&lt;b&gt;2 passed&lt;/b&gt;\nRESULT: done\n</pre>'
    )
    assert page("#/p/p1/job/13", {})["app"] == '<div class="empty card">no such</div>'
