"""What a project has to read on the page: its documents, the reports of its audits, what an
agent is writing now and all that one wrote in a job."""

from __future__ import annotations

import pytest
from browser import Site, Tab
from invented import HARBOR, NOTES, answers, project, ticket


@pytest.fixture
def page(tab: Tab, site_of: Site) -> Tab:
    site_of.data = answers()
    return tab


def links(tab: Tab, place: str) -> object:
    return tab.eval(
        f"[...document.querySelectorAll({place!r})].map((one) =>"
        " [one.innerText, one.getAttribute('href')])"
    )


def test_the_documents_are_listed_by_their_folder(page: Tab, site_of: Site) -> None:
    files = ["docs/design.md", "docs/howto/a boat.md", "docs/howto/deep/wave.md"]
    site_of.data["p/1/docs"] = {"files": files}
    page.go("#/p/1").see("Documentation")

    page.click("Documentation")

    page.see("3 documents")
    folders = "[...document.querySelectorAll('.folders h2')].map((one) => one.innerText)"
    assert page.eval(folders) == ["docs", "howto", "howto/deep"]
    assert links(page, ".folders a") == [
        ["design", "#/p/1/doc/docs/design.md"],
        ["a boat", "#/p/1/doc/docs/howto/a%20boat.md"],
        ["wave", "#/p/1/doc/docs/howto/deep/wave.md"],
    ]


def test_documents_with_numbers_are_listed_as_one_counts(page: Tab, site_of: Site) -> None:
    files = ["docs/a/x.md", "docs/trial-1.md", "docs/trial-10.md", "docs/trial-2.md"]
    site_of.data["p/1/docs"] = {"files": files}

    page.go("#/p/1/docs").see("4 documents")

    names = "[...document.querySelectorAll('.folders a')].map((one) => one.innerText)"
    assert page.eval(names) == ["trial-1", "trial-2", "trial-10", "x"]


def test_a_document_is_drawn_and_its_links_stay_in_the_project(page: Tab, site_of: Site) -> None:
    text = "# A\n\n[B](b.md), [C](../c.md), [D](a%20d%C3%A9.md) and [the web](https://example.org/#/doc/x.md)"
    site_of.data["p/1/doc/docs/howto/a.md"] = {"path": "docs/howto/a.md", "text": text}
    site_of.data["p/1/doc/docs/howto/b.md"] = {"path": "docs/howto/b.md", "text": "The *second*."}

    page.go("#/p/1/doc/docs/howto/a.md").see("the web")
    assert links(page, ".doc a") == [
        ["B", "#/p/1/doc/docs/howto/b.md"],
        ["C", "#/p/1/doc/docs/c.md"],
        ["D", "#/p/1/doc/docs/howto/a%20d%C3%A9.md"],
        ["the web", "https://example.org/#/doc/x.md"],
    ]
    page.click("B")

    page.see("The second.")
    current = "document.querySelector('.pages [aria-current]').innerText"
    assert page.eval(current) == "Documentation"


def test_a_document_there_is_not_says_so(page: Tab) -> None:
    page.go("#/p/1/doc/docs/none.md").see("There is no p/1/doc/docs/none.md.")


def test_the_audits_say_what_is_being_made_and_what_was_found(page: Tab, site_of: Site) -> None:
    one = {"path": "docs/audits/2026-11-27-tests-audit.md", "name": "tests audit"}
    two = {"path": "docs/audits/2026-11-27-security-audit.md", "name": "security audit"}
    days = [{"day": "2026-11-27", "reports": [two, one]}, {"day": "2025-01-02", "reports": [one]}]
    site_of.data["p/1/audits"] = {"days": days}
    more = [
        ticket(261, "Audit: tests", "audit"),
        ticket(262, "Audit: code", "report"),
        ticket(263, "Audit: speed", "audit", kind="paused"),
        ticket(264, "Audit: names", "audit", kind="stopped"),
    ]
    harbor = HARBOR | {"loose": [*HARBOR["loose"], *more]}
    site_of.data["projects"] = {"projects": [harbor, NOTES]}

    page.go("#/p/1").see("Audits")
    page.click("Audits")

    page.see("Lock 3 audit reports", "27 November 2026", "2 January 2025")
    page.see("Audit: security by auditor-1 on juniper", "Audit: tests, not begun yet")
    page.see("Audit: code, its report waits to be merged", "Audit: speed, paused by you")
    page.see("Audit: names, stopped: it needs your answer")
    page.click("Security audit")
    page.see("There is no p/1/doc/docs/audits/2026-11-27-security-audit.md.")


def test_the_first_audit_of_a_project_is_said_while_it_is_made(page: Tab, site_of: Site) -> None:
    site_of.data["p/1/audits"] = {"days": []}

    page.go("#/p/1/audits").see("Being made now Audit: security by auditor-1 on juniper")

    page.see("No audit has left a report yet.")


def test_a_project_with_nothing_to_read_says_so(page: Tab, site_of: Site) -> None:
    site_of.data["projects"] = {"projects": [project("3", "quay")]}
    site_of.data["p/3/docs"], site_of.data["p/3/audits"] = {"files": []}, {"days": []}

    page.go("#/p/3/docs").see("This project has no documents under docs/.")
    page.click("Audits")

    page.see("No audit has left a report yet.")
    assert "Being made now" not in page.text


def test_what_an_agent_writes_is_followed_as_it_is_written(page: Tab, site_of: Site) -> None:
    work = {"computer": "juniper", "agent": "coder-1", "lines": "Reading <b>berths</b>"}
    site_of.data["p/1/work/juniper/coder-1"] = work

    page.go("#/p/1/work/juniper/coder-1").see("Reading <b>berths</b>")
    page.see("coder-1 on juniper, at work on #252 Leaving before the last night since 09:10")
    site_of.data["p/1/work/juniper/coder-1"] = work | {"lines": "Reading\nDone"}
    page.look()

    page.see("Reading Done")


def test_the_last_an_agent_wrote_is_in_sight(page: Tab, site_of: Site) -> None:
    lines = [f"Line {n} of it" for n in range(200)]
    work = {"computer": "juniper", "agent": "coder-1", "lines": "\n".join(lines)}
    site_of.data["p/1/work/juniper/coder-1"] = work
    page.go("#/p/1/work/juniper/coder-1").see("Line 199 of it")
    last = """(() => { const words = document.createRange(), all = document.querySelector('.tail');
      words.selectNodeContents(all);
      const { bottom } = words.getBoundingClientRect(), box = all.getBoundingClientRect();
      return bottom <= box.bottom && box.bottom <= innerHeight; })()"""
    assert page.eval(last)

    site_of.data["p/1/work/juniper/coder-1"] = work | {"lines": "\n".join([*lines[30:], "And on"])}
    page.look()
    page.see("And on")

    assert page.eval(last)


def test_an_agent_with_nothing_to_do_shows_the_last_it_wrote(page: Tab, site_of: Site) -> None:
    work = {"computer": "juniper", "agent": "verifier-1", "lines": ""}
    site_of.data["p/1/work/juniper/verifier-1"] = work

    page.go("#/p/1/work/juniper/verifier-1").see("free now", "It has written nothing yet.")
