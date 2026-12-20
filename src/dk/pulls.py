"""A branch's pull request on GitHub: opened, looked at and merged through `gh`, GitHub's
own program, which holds the user's access to it.
"""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

_FAILED = {"FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE"}
_PENDING = {"PENDING", "EXPECTED", "QUEUED", "IN_PROGRESS", "WAITING", "REQUESTED"}
_ASKED = "state,url,mergeable,mergeStateStatus,statusCheckRollup,updatedAt"
# For some seconds after it hears of a pull request or of new work on it, GitHub shows no
# checks and counts it as ready; on a trial repository they started within twenty.
_SETTLES = timedelta(seconds=60)


@dataclass(frozen=True)
class Pull:
    url: str
    state: str  # OPEN, MERGED or CLOSED, in GitHub's words
    failed: tuple[str, ...]  # the names of its checks that failed
    pending: bool  # whether GitHub is not ready to say it can be merged
    behind: bool  # whether its branch has to gain what the main branch has before that


def _gh(project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ | {"GH_PROMPT_DISABLED": "1"}
    try:
        return subprocess.run(["gh", *args], cwd=project, env=env, capture_output=True, text=True)
    except FileNotFoundError:
        raise RuntimeError(
            "`gh`, GitHub's program, is not installed: a project merged by pull requests "
            "needs it, signed in (`gh auth login`)"
        ) from None


def _must(project: Path, *args: str) -> str:
    done = _gh(project, *args)
    if done.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:2])} failed: {done.stderr.strip()}")
    return done.stdout.strip()


def _unready(said: dict[str, object], checks: list[Any], results: list[Any]) -> bool:
    """Whether GitHub is not ready to say that the pull request can be merged."""
    heard = datetime.fromisoformat(str(said.get("updatedAt") or "2000-01-01T00:00:00Z"))
    return (
        any(one.get("status") in _PENDING for one in checks)
        or datetime.now(UTC) - heard < _SETTLES
        or any(result in _PENDING for _, result in results)
        or said.get("mergeStateStatus") == "BLOCKED"
        or said.get("mergeable") == "UNKNOWN"
    )


def _read(said: dict[str, object]) -> Pull:
    checks = said.get("statusCheckRollup") or []
    assert isinstance(checks, list)
    # A check run says `status` and, once ended, `conclusion`; a commit status says `state`.
    results = [
        (str(one.get("name") or one.get("context")), one.get("conclusion") or one.get("state"))
        for one in checks
    ]
    state, mergeable = said.get("mergeStateStatus"), said.get("mergeable")
    return Pull(
        url=str(said["url"]),
        state=str(said["state"]),
        failed=tuple(name for name, result in results if result in _FAILED),
        pending=_unready(said, checks, results),
        behind=mergeable == "CONFLICTING" or state in ("BEHIND", "DIRTY"),
    )


def look(project: Path, branch: str) -> Pull | None:
    """The pull request of this branch as GitHub has it now; None when it has none."""
    done = _gh(project, "pr", "view", branch, "--json", _ASKED)
    if done.returncode != 0:
        if "no pull requests found" in done.stderr:
            return None
        raise RuntimeError(f"gh pr view failed: {done.stderr.strip()}")
    return _read(json.loads(done.stdout))


def open(project: Path, branch: str, into: str, title: str, body: str) -> str:
    """Open the pull request of a branch that was sent. Returns its address."""
    made = ("pr", "create", "--head", branch, "--base", into, "--title", title, "--body", body)
    return _must(project, *made).splitlines()[-1]


def merge(project: Path, branch: str) -> None:
    _must(project, "pr", "merge", branch, "--merge")
