"""The server keeps what an agent did in each job: who did it, on which ticket and step,
how it ended, and all it wrote, for whoever studies later what went well or wrong."""

from __future__ import annotations

from conftest import Project, Site, on_a_server
from test_page import refused

from dk.tickets import MOST

pytestmark = on_a_server
DONE = (
    "pathlib.Path('hello.txt').write_text('hello')\nprint('thinking hard')\nprint('RESULT: done')"
)
# Gives up the first time and does the work the second; its copy is kept between the two.
SECOND = """
if pathlib.Path('tried').exists():
    pathlib.Path('hello.txt').write_text('hello')
    print('RESULT: done')
else:
    pathlib.Path('tried').write_text('once')
    print('no idea yet')
"""
# What PostgreSQL does not take as text, written by an agent that is slow to end.
SLOW = """
import time
time.sleep(1.2)
pathlib.Path('hello.txt').write_text('hello')
print('zero\\0byte')
print('RESULT: done')
"""
LONG = """
print('BEGIN')
for _ in range(9000):
    print('x' * 99)
pathlib.Path('hello.txt').write_text('hello')
print('RESULT: done')
"""


def test_what_an_agent_did_in_a_job_is_kept_with_how_it_ended(project: Project, site: Site) -> None:
    project.configure(coder=DONE)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    project.dk("run")

    (job,) = site("/api/ticket/1")["jobs"]
    assert (job["step"], job["attempt"], job["agent"], job["computer"]) == (
        *("code", 0, "coder-1"),
        "tests",
    )
    assert (job["answer"], job["said"], job["spent"]) == ("done", "", [0, 0])
    assert job["ended"][:2] == "20" and 0 <= job["took"] < 60
    whole = site(f"/api/job/{job['id']}")
    assert whole["work"] == "thinking hard\nRESULT: done\n"
    assert (whole["ticket"], whole["step"], whole["agent"]) == (1, "code", "coder-1")
    assert (whole["project"], whole["computer"]) == ("project", "tests")


def test_each_job_of_a_ticket_is_kept_in_the_order_it_was_done(
    project: Project, site: Site
) -> None:
    project.configure(coder=SECOND, verifier="print('RESULT: approved: fine')")
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    project.dk("run")

    jobs = site("/api/ticket/1")["jobs"]
    assert [(job["step"], job["attempt"], job["answer"]) for job in jobs][:2] == [
        ("code", 0, "unclear"),
        ("code", 1, "done"),
    ]
    assert jobs[0]["said"] == "no idea yet", "what an agent that gave no answer last said"
    assert jobs[-1]["agent"] == "verifier-1" and jobs[-1]["said"] == "fine"
    assert [job["id"] for job in jobs] == sorted(job["id"] for job in jobs)
    assert site(f"/api/job/{jobs[0]['id']}")["work"] == "no idea yet\n"


def test_the_jobs_of_one_ticket_are_not_shown_with_another(project: Project, site: Site) -> None:
    project.configure(coder=DONE)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")
    project.dk("add", "Part", "--spec", "Say goodbye.", "--no-behaviour-tests")

    project.dk("run")

    one, two = site("/api/ticket/1")["jobs"], site("/api/ticket/2")["jobs"]
    assert len(one) == 1 and two, "the second, which changes nothing, is tried again"
    assert {site(f"/api/job/{job['id']}")["ticket"] for job in one} == {1}
    assert {site(f"/api/job/{job['id']}")["ticket"] for job in two} == {2}


def test_of_work_too_long_to_send_the_end_is_kept_and_it_says_so(
    project: Project, site: Site
) -> None:
    project.configure(coder=LONG)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    project.dk("run")

    (job,) = site("/api/ticket/1")["jobs"]
    said, _, kept = site(f"/api/job/{job['id']}")["work"].partition("\n")
    whole = len("BEGIN\n") + 9000 * 100 + len("RESULT: done\n")
    assert said == f"[the first {whole - MOST} characters of this work were left out]"
    assert len(kept) == MOST and kept.endswith("x\nRESULT: done\n")


def test_a_job_is_kept_with_how_long_it_took_and_without_what_cannot_be_kept(
    project: Project, site: Site
) -> None:
    project.configure(coder=SLOW)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    project.dk("run")

    (job,) = site("/api/ticket/1")["jobs"]
    assert 1 <= job["took"] < 30
    assert site(f"/api/job/{job['id']}")["work"] == "zerobyte\nRESULT: done\n"


def test_a_job_nobody_did_is_not_there(project: Project, site: Site) -> None:
    project.configure(coder=DONE)
    project.dk("add", "Greet", "--spec", "Say hello.", "--no-behaviour-tests")

    assert site("/api/ticket/1")["jobs"] == []
    code, said = refused(site, "/api/job/999999999")
    assert code == 404 and "there is no job 999999999" in said
    assert refused(site, "/api/job/first")[0] == 404
