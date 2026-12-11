"""The night shift, or one part of it, can start by itself at the times a crontab line gives,
through the system's own timers."""

from __future__ import annotations

import json
import os
import plistlib
import shutil
import sys
from pathlib import Path

import pytest
from conftest import Project

HELLO = "pathlib.Path('greeting.txt').write_text('hello\\n')\nprint('RESULT: done')"
FAKE = """\
import json, pathlib, sys
with pathlib.Path(__file__).with_name("calls.jsonl").open("a") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
"""


class Timers:
    """A stand-in for the system's timers: a `systemctl` that only notes what it is asked."""

    def __init__(
        self, folder: Path, monkeypatch: pytest.MonkeyPatch, program: str = "systemctl"
    ) -> None:
        self._bin, self.units = folder / "bin", folder / "config" / "systemd" / "user"
        self._bin.mkdir()
        (self._bin / "fake.py").write_text(FAKE)
        launcher = self._bin / program
        launcher.write_text(f'#!/bin/sh\nexec {sys.executable} {self._bin / "fake.py"} "$@"\n')
        launcher.chmod(0o755)
        monkeypatch.setenv("PATH", f"{self._bin}{os.pathsep}{os.environ['PATH']}")
        monkeypatch.setenv("XDG_CONFIG_HOME", str(folder / "config"))

    def asked(self) -> list[list[str]]:
        log = self._bin / "calls.jsonl"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def unit(self, kind: str, part: str = "") -> str:
        (found,) = self.units.glob(f"dk-night-project-????????{part and '-' + part}.{kind}")
        return found.read_text()


@pytest.fixture
def timers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Timers:
    return Timers(tmp_path, monkeypatch)


def test_a_night_shift_can_be_set_to_start_every_day(project: Project, timers: Timers) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')")

    said = project.dk("night", "--at", "30 2 * * *")

    assert 'at "30 2 * * *"' in said and "`dk night --off`" in said
    assert "OnCalendar=*-*-* 02:30:00" in timers.unit("timer")
    service = timers.unit("service")
    assert f'"-m" "dk" "--project" "{project.root}" "night"' in service
    assert f'Environment="PATH={os.environ["PATH"]}"' in service, "agents are found at night too"
    name = next(timers.units.glob("*.timer")).name
    assert timers.asked() == [
        ["--user", "daemon-reload"],
        ["--user", "enable", "--now", name],
    ]
    assert project.dk("status") == "", "setting the time starts nothing now"


def test_the_daily_night_shift_can_be_taken_away(project: Project, timers: Timers) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')")
    project.dk("night", "--at", "30 2 * * *")
    name = next(timers.units.glob("*.timer")).name

    said = project.dk("night", "--off")

    assert "no longer" in said
    assert timers.asked()[2:] == [["--user", "disable", "--now", name], ["--user", "daemon-reload"]]
    assert list(timers.units.iterdir()) == []


def test_taking_away_a_night_shift_that_was_never_set_is_no_trouble(
    project: Project, timers: Timers
) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')")

    assert "no longer" in project.dk("night", "--off")


@pytest.mark.parametrize(
    ("at", "calendar"),
    [
        ("30 2 * * 6", ["Sat *-*-* 02:30:00"]),
        ("0 3 * * mon,thu", ["Mon,Thu *-*-* 03:00:00"]),
        ("*/20 9-11 * * 1-5", ["Mon,Tue,Wed,Thu,Fri *-*-* 09,10,11:00,20,40:00"]),
        ("0 4 1 jan,jul *", ["*-01,07-01 04:00:00"]),
        ("0 4 * * 7", ["Sun *-*-* 04:00:00"]),
        ("0 4 1,15 * 1", ["*-*-01,15 04:00:00", "Mon *-*-* 04:00:00"]),  # a crontab means either
    ],
)
def test_the_times_are_given_as_a_crontab_writes_them(
    project: Project, timers: Timers, at: str, calendar: list[str]
) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')")

    project.dk("night", "--at", at)

    lines = timers.unit("timer").splitlines()
    assert [line[11:] for line in lines if line.startswith("OnCalendar=")] == calendar


@pytest.mark.parametrize(
    "at", ["02:30", "60 2 * * *", "30 2 * *", "30 2 * * 8", "0 4 0 * *", "0 */0 * * *", "tonight"]
)
def test_the_times_must_be_a_crontab_line(project: Project, timers: Timers, at: str) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')")

    assert "minute hour day month weekday" in project.refused("night", "--at", at)
    assert timers.asked() == []


def test_each_part_of_the_night_shift_has_times_of_its_own(
    project: Project, timers: Timers
) -> None:
    project.configure(
        coder=HELLO, auditor="print('RESULT: done')", documenter="print('RESULT: done')"
    )

    said = project.dk("night", "audit", "--at", "30 2 * * 6")
    project.dk("night", "document", "--at", "0 3 * * 1,4")
    project.dk("night", "tickets", "--at", "30 2 * * *")

    assert "`dk night audit --off`" in said
    assert "OnCalendar=Sat *-*-* 02:30:00" in timers.unit("timer", "audit")
    assert f'"--project" "{project.root}" "night" "audit"' in timers.unit("service", "audit")
    assert "OnCalendar=Mon,Thu *-*-* 03:00:00" in timers.unit("timer", "document")
    assert '"night" "tickets"' in timers.unit("service", "tickets")
    assert project.dk("night", "--list").splitlines() == [
        "audit     30 2 * * 6",
        "document  0 3 * * 1,4",
        "tickets   30 2 * * *",
    ]


def test_kinds_of_audit_have_times_of_their_own(project: Project, timers: Timers) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')")

    project.dk("night", "audit", "security", "--at", "30 2 * * *")
    said = project.dk("night", "audit", "code", "suite", "--at", "0 3 * * 6")

    assert "(audit code suite)" in said and "`dk night audit code suite --off`" in said
    assert '"night" "audit" "code" "suite"' in timers.unit("service", "audit-code-suite")
    assert project.dk("night", "--list").splitlines() == [
        "audit code suite 0 3 * * 6",
        "audit security 30 2 * * *",
    ]
    project.dk("night", "audit", "code", "suite", "--off")
    assert project.dk("night", "--list").splitlines() == ["audit security 30 2 * * *"]


def test_one_part_can_be_taken_away_and_the_others_stay(project: Project, timers: Timers) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')")
    project.dk("night", "audit", "--at", "30 2 * * 6")
    project.dk("night", "--at", "0 1 * * *")

    said = project.dk("night", "audit", "--off")

    assert "no longer" in said
    assert project.dk("night", "--list").splitlines() == ["all       0 1 * * *"]


def test_without_a_part_every_start_is_taken_away(project: Project, timers: Timers) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')")
    project.dk("night", "audit", "--at", "30 2 * * 6")
    project.dk("night", "tickets", "--at", "0 1 * * *")

    project.dk("night", "--off")

    assert list(timers.units.iterdir()) == []
    assert "nothing starts by itself" in project.dk("night", "--list")


def test_a_part_starts_by_itself_only_where_somebody_does_its_work(
    project: Project, timers: Timers
) -> None:
    project.configure(coder=HELLO)

    refused = project.refused("night", "document", "--at", "0 3 * * *")
    project.dk("night", "tickets", "--at", "0 3 * * *")

    assert "no agent has the role 'documenter'" in refused
    assert "no agent has the role 'auditor'" in project.refused(
        "night", "audit", "--at", "0 3 * * *"
    )
    assert [part.split()[0] for part in project.dk("night", "--list").splitlines()] == ["tickets"]


def test_a_daily_night_shift_needs_an_auditor(project: Project, timers: Timers) -> None:
    project.configure(coder=HELLO)

    assert "no agent has the role 'auditor'" in project.refused("night", "--at", "30 2 * * *")
    assert timers.asked() == []


def test_a_system_without_such_timers_says_what_to_do(
    project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')")
    monkeypatch.setenv("PATH", str(tmp_path / "nothing-here"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))

    refused = project.refused("night", "--at", "30 2 * * *")

    assert "systemctl" in refused and "your own scheduler" in refused
    assert not (tmp_path / "config").exists()


@pytest.fixture
def mac(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Timers:
    """A computer whose timers are macOS's: a `launchctl` and no `systemctl`."""
    timers = Timers(tmp_path, monkeypatch, "launchctl")
    (tmp_path / "bin" / "git").symlink_to(str(shutil.which("git")))
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    return timers


def test_on_macos_the_night_shift_starts_every_day_too(
    project: Project, mac: Timers, tmp_path: Path
) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')")

    said = project.dk("night", "--at", "5 2 * * *")

    (file,) = (tmp_path / "home" / "Library" / "LaunchAgents").glob("dk-night-project-*.plist")
    job = plistlib.loads(file.read_bytes())
    assert 'at "5 2 * * *"' in said
    assert job["Label"] == file.stem
    assert job["StartCalendarInterval"] == [{"Hour": 2, "Minute": 5}]
    assert job["ProgramArguments"][1:] == ["-m", "dk", "--project", str(project.root), "night"]
    assert job["EnvironmentVariables"]["PATH"] == str(tmp_path / "bin")
    assert mac.asked() == [["bootstrap", f"gui/{os.getuid()}", str(file)]]
    assert not (tmp_path / "config").exists()


def test_on_macos_what_launchctl_refuses_is_said(project: Project, mac: Timers) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')")
    launchctl = Path(str(shutil.which("launchctl")))
    launchctl.write_text('#!/bin/sh\necho "Bootstrap failed: 5" >&2\nexit 5\n')

    refused = project.refused("night", "--at", "5 2 * * *")

    assert "launchctl bootstrap failed: Bootstrap failed: 5" in refused


def test_on_macos_a_new_time_takes_the_place_of_the_old(
    project: Project, mac: Timers, tmp_path: Path
) -> None:
    """launchctl refuses to load a job it already minds."""
    project.configure(coder=HELLO, auditor="print('RESULT: done')")
    project.dk("night", "--at", "5 2 * * *")

    project.dk("night", "--at", "0 4 * * *")

    (file,) = (tmp_path / "home" / "Library" / "LaunchAgents").iterdir()
    assert plistlib.loads(file.read_bytes())["StartCalendarInterval"] == [{"Hour": 4, "Minute": 0}]
    domain = f"gui/{os.getuid()}"
    assert mac.asked()[1:] == [
        ["bootout", f"{domain}/{file.stem}"],
        ["bootstrap", domain, str(file)],
    ]


def test_on_macos_the_daily_night_shift_can_be_taken_away(
    project: Project, mac: Timers, tmp_path: Path
) -> None:
    project.configure(coder=HELLO, auditor="print('RESULT: done')")
    project.dk("night", "--at", "5 2 * * *")
    (file,) = (tmp_path / "home" / "Library" / "LaunchAgents").iterdir()

    said = project.dk("night", "--off")

    assert "no longer" in said and not file.exists()
    assert mac.asked()[1:] == [["bootout", f"gui/{os.getuid()}/{file.stem}"]]
    assert "no longer" in project.dk("night", "--off"), "twice is no trouble"


def test_on_macos_each_time_a_crontab_line_gives_is_written_out(
    project: Project, mac: Timers, tmp_path: Path
) -> None:
    """launchd knows no ranges or lists."""
    project.configure(coder=HELLO, auditor="print('RESULT: done')")

    project.dk("night", "audit", "--at", "30 2 * * 6,0")
    project.dk("night", "tickets", "--at", "0 4 1 * 1")

    jobs = tmp_path / "home" / "Library" / "LaunchAgents"
    (audit,) = jobs.glob("*-audit.plist")
    (tickets,) = jobs.glob("*-tickets.plist")
    assert plistlib.loads(audit.read_bytes())["StartCalendarInterval"] == [
        {"Minute": 30, "Hour": 2, "Weekday": 0},
        {"Minute": 30, "Hour": 2, "Weekday": 6},
    ]
    assert plistlib.loads(tickets.read_bytes())["StartCalendarInterval"] == [
        {"Minute": 0, "Hour": 4, "Day": 1},
        {"Minute": 0, "Hour": 4, "Weekday": 1},
    ]
    assert project.dk("night", "--list").splitlines() == [
        "audit     30 2 * * 6,0",
        "tickets   0 4 1 * 1",
    ]


def test_the_times_are_kept_on_one_line_however_they_were_typed(
    project: Project, timers: Timers
) -> None:
    """Typed with a line break, they would otherwise write lines of their own in the file."""
    project.configure(coder=HELLO, auditor="print('RESULT: done')")

    project.dk("night", "audit", "--at", "30  2 * *\n6")

    assert timers.unit("timer", "audit").splitlines()[:2] == ["# at 30 2 * * 6", "[Unit]"]
    assert project.dk("night", "--list") == "audit     30 2 * * 6\n"
