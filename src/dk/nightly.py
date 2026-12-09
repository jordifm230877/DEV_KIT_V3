"""Starting commands at set times, written as a crontab writes them, through the system's
own timers: systemd where there is a `systemctl`, else macOS's launchd.

It writes a small file or two for the user's own account and asks the system to mind them.
It knows nothing of what a command does: each start of a project has a name, "" for the one
without.
"""

from __future__ import annotations

import hashlib
import itertools
import os
import plistlib
import re
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path

_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_DAYS = ("sun", "mon", "tue", "wed", "thu", "fri", "sat")
# The five fields of a crontab line: the least and most each takes, and its names.
_FIELDS: tuple[tuple[int, int, dict[str, int]], ...] = (
    (0, 59, {}),
    (0, 23, {}),
    (1, 31, {}),
    (1, 12, {name: number for number, name in enumerate(_MONTHS, 1)}),
    (0, 7, {name: number for number, name in enumerate(_DAYS)}),
)
_WRITTEN = "DK_NIGHT_AT"  # where a launchd job keeps the times as they were written
_AT = "# at "  # begins the line of a timer's file that keeps the times as they were written
_SERVICE = """\
[Unit]
Description=DevKit night shift for {project}{of}

[Service]
Type=oneshot
Environment={path}
ExecStart={command}
"""
_TIMER = """\
# at {at}
[Unit]
Description=DevKit night shift for {project}{of}

[Timer]
{calendar}

[Install]
WantedBy=timers.target
"""


def _number(word: str, names: dict[str, int]) -> int:
    return names[word] if word in names else int(word)


def _span(part: str, low: int, high: int, names: dict[str, int]) -> range:
    """What one piece of a field stands for: `*`, a number or a range, each with or without
    a step."""
    span, stepped, step = part.partition("/")
    first, ranged, last = span.partition("-")
    start = low if span == "*" else _number(first, names)
    open_ended = span == "*" or (stepped and not ranged)
    end = high if open_ended else _number(last, names) if ranged else start
    every = int(step) if stepped else 1
    if not (low <= start <= end <= high and every > 0):
        raise ValueError(part)
    return range(start, end + 1, every)


def _field(written: str, low: int, high: int, names: dict[str, int]) -> list[int]:
    """What one field of a crontab line stands for; nothing where it leaves none out."""
    found = {n for part in written.lower().split(",") for n in _span(part, low, high, names)}
    return [] if found == set(range(low, high + 1)) else sorted(found)


def _when(at: str) -> list[list[int]]:
    """The minutes, hours, days, months and weekdays (Sunday is 0) of a crontab line."""
    fields = at.split()
    try:
        if len(fields) != len(_FIELDS):
            raise ValueError(at)
        *most, weekdays = (
            _field(word, *limits) for word, limits in zip(fields, _FIELDS, strict=True)
        )
    except ValueError:
        raise RuntimeError(
            f"'{at}' is not a time as a crontab writes it: five fields, "
            'minute hour day month weekday, like "30 2 * * 6"'
        ) from None
    days = sorted({day % 7 for day in weekdays})
    return [*most, [] if len(days) == 7 else days]


def _calendar(when: list[list[int]]) -> list[str]:
    """The times as systemd writes them. Given both days of the month and weekdays, a
    crontab means either."""
    minutes, hours, days, months, weekdays = (",".join(f"{n:02}" for n in one) for one in when)
    clock = f"{hours or '*'}:{minutes or '*'}:00"
    named = ",".join(_DAYS[day].capitalize() for day in when[4])
    dated = f"*-{months or '*'}-{days or '*'} {clock}"
    weekly = f"{named} *-{months or '*'}-* {clock}"
    return [dated, weekly] if days and named else [weekly if named else dated]


def _intervals(when: list[list[int]]) -> list[dict[str, int]]:
    """The times as launchd takes them: it knows no ranges, so one for each."""
    minutes, hours, days, months, weekdays = when

    def each(days: list[int], weekdays: list[int]) -> list[dict[str, int]]:
        keyed = {"Minute": minutes, "Hour": hours, "Day": days, "Month": months}
        given = {key: some for key, some in (keyed | {"Weekday": weekdays}).items() if some}
        return [dict(zip(given, one, strict=True)) for one in itertools.product(*given.values())]

    return each(days, []) + each([], weekdays) if days and weekdays else each(days, weekdays)


def _name(project: Path, part: str = "") -> str:
    """What a start of this project is called; other projects have their own."""
    mark = hashlib.sha256(str(project).encode()).hexdigest()[:8]
    whole = f"dk-night-{re.sub(r'[^A-Za-z0-9]+', '-', project.name)}-{mark}"
    return f"{whole}-{part}" if part else whole


def _systemd_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "systemd" / "user"


def _units(project: Path, part: str) -> tuple[Path, Path]:
    name = _name(project, part)
    return _systemd_home() / f"{name}.service", _systemd_home() / f"{name}.timer"


def _job(project: Path, part: str) -> Path:
    """The file macOS reads for this start."""
    return Path.home() / "Library" / "LaunchAgents" / f"{_name(project, part)}.plist"


def _quoted(argv: Sequence[str]) -> str:
    """The command as the system's timer files want it written."""
    marked = (
        re.sub(r'(["\\])', r"\\\1", part).replace("%", "%%").replace("$", "$$") for part in argv
    )
    return " ".join(f'"{part}"' for part in marked)


def _systemctl(*args: str) -> None:
    done = subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"systemctl {args[0]} failed: {done.stderr.strip()}")


def _launchctl(*args: str) -> str:
    """What went wrong, or nothing."""
    done = subprocess.run(["launchctl", *args], capture_output=True, text=True)
    return "" if done.returncode == 0 else done.stderr.strip() or f"exit {done.returncode}"


def _forgotten(job: Path) -> None:
    """Have macOS drop the job; it is no trouble if it did not have it."""
    if job.exists():
        _launchctl("bootout", f"gui/{os.getuid()}/{job.stem}")
        job.unlink()


def _launchd(project: Path, part: str, at: str, argv: Sequence[str]) -> None:
    job, when = _job(project, part), _when(at)
    _forgotten(job)  # launchctl refuses to load a job it already minds
    job.parent.mkdir(parents=True, exist_ok=True)
    with job.open("wb") as file:
        plistlib.dump(
            {
                "Label": job.stem,
                "ProgramArguments": list(argv),
                "EnvironmentVariables": {"PATH": os.environ.get("PATH", ""), _WRITTEN: at},
                "StartCalendarInterval": _intervals(when),
            },
            file,
        )
    if wrong := _launchctl("bootstrap", f"gui/{os.getuid()}", str(job)):
        raise RuntimeError(f"launchctl bootstrap failed: {wrong}")


def _systemd(project: Path, part: str, at: str, argv: Sequence[str]) -> None:
    service, timer = _units(project, part)
    calendar = "\n".join(f"OnCalendar={one}" for one in _calendar(_when(at)))
    service.parent.mkdir(parents=True, exist_ok=True)
    path = _quoted([f"PATH={os.environ.get('PATH', '')}"])
    of = f": {part}" if part else ""
    service.write_text(_SERVICE.format(project=project, of=of, path=path, command=_quoted(argv)))
    timer.write_text(_TIMER.format(project=project, of=of, at=at, calendar=calendar))
    _systemctl("daemon-reload")
    _systemctl("enable", "--now", timer.name)


def start(project: Path, part: str, at: str, argv: Sequence[str]) -> None:
    """Have `argv` started at the times `at` gives as a crontab line does, with the programs
    found now; it takes the place of what the same `part` started before."""
    _when(at)
    at = " ".join(at.split())  # on one line, as it is kept in the files written
    if shutil.which("systemctl"):
        _systemd(project, part, at, argv)
    elif shutil.which("launchctl"):
        _launchd(project, part, at, argv)
    else:
        raise RuntimeError(
            "this system has no systemctl or launchctl to start it by itself; "
            "have your own scheduler run `dk night` instead"
        )


def starts(project: Path) -> dict[str, str]:
    """For each part of the project that starts by itself, the times as they were given."""
    whole, found = _name(project), {}
    for timer in sorted(_systemd_home().glob(f"{whole}*.timer")):
        found[timer.stem[len(whole) + 1 :]] = timer.read_text().splitlines()[0][len(_AT) :]
    for job in sorted(_job(project, "").parent.glob(f"{whole}*.plist")):
        kept = plistlib.loads(job.read_bytes())["EnvironmentVariables"]
        found[job.stem[len(whole) + 1 :]] = kept[_WRITTEN]
    return found


def stop(project: Path, part: str) -> None:
    """Take a start away; no trouble if there was none."""
    _forgotten(_job(project, part))
    service, timer = _units(project, part)
    if timer.exists():
        _systemctl("disable", "--now", timer.name)
    for unit in (service, timer):
        unit.unlink(missing_ok=True)
    if shutil.which("systemctl"):
        _systemctl("daemon-reload")
