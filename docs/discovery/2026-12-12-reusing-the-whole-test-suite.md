# Can one full test run close several epics?

Draft for discussion. [The current design](../design.md) still applies.

**Keep every check mandatory.** At `dk close`, either run all of `[checks.epic]` in
order or cite one full run that passed with the same inputs. Start with the whole
suite as the unit. One command may build what the next one tests. Reusing just
the first result would leave the second command without its build.

On 12 December the NAS project ran the same 1,623 scenarios four times. Only
documents changed in Git. Three runs passed and the fourth had two failures.
Reusing the first pass could have saved nearly three hours and hidden both
failures. Some tests even read documents. An empty diff in the closing copy
says nothing about the inputs of the last run.

## What the project supplies

One optional top-level setting in `devkit.toml` names a read-only command.
Omit it to keep running everything. For a suite whose inputs are entirely in
Git and whose execution environment is fixed, the simplest example is

```toml
suite_inputs = ["git", "rev-parse", "HEAD^{tree}"]
```

This includes every tracked document. It would have saved **zero runs** in
the NAS example. A project can supply a command that excludes files it knows
are irrelevant. Its hash must cover the code, test inventory and contents,
fixtures, runner, dependencies, environment and the rule computing the hash.
If a live service, machine state or required side effect makes a past pass
insufficient, leave reuse off.

The command runs in the fresh closing copy. It must exit zero and print one
hexadecimal SHA-1 or SHA-256 digest. If it fails or gives no usable digest,
run everything and keep no reusable result. DevKit also compares the command
itself and the ordered names and arguments of all epic checks. Only DevKit
can record a pass, after every check exits zero.

## How a close works

1. Read the checks and inputs from the revision in the closing copy. If the
   settings cannot be read or a queued suite has disappeared, stop for review.
2. Consider only the most recent actual run in this project's ticket history.
   Reuse it only if it finished successfully, the inputs match, and there is
   no competing close or unresolved suite failure. A retry or a request for
   `dk close EPIC --full` always runs the suite. Keep that request on the ticket.
3. On reuse, record the source ticket, tested revision and current revision.
   Close normally, including documentation and lessons. A reuse never becomes
   the source of another pass or adds a timing sample.
4. Otherwise record the start before running the first command. This invalidates
   the old pass. Keep each run's logs separately and leave the previous logs
   available to the project's own recheck. A failure still creates a fix
   ticket. If the subsequent full run passes with the same inputs that failed,
   pause the close for user review. Keep both results and reuse neither.
   A passing recheck of failed tests alone can never close the epic.

`unaided.suite` uses the existing `config`, `workspace`, `checks` and `tickets`
interfaces. Record the run ID, ticket, revision, combined digest, time and
outcome in the project's existing history. Match start and finish by run, in
history order. Missing, overlapping or cancelled runs cannot supply a pass.
Computers sharing a list must also agree on the environment through the hash.
Raw output stays local. No new database, process step, service or agent role.

**Proposed limit for the pilot** — require a real run on the next close once
the original pass is 24 hours old. This bounds repeated reuse. It cannot prove
repeatability. A project that needs a fresh observation every time keeps the
current behaviour.

## How to decide whether this is enough

First compare proposed hashes against real full runs without skipping checks.
Any change to a relevant input that leaves the hash unchanged rules out reuse.

Use stand-in commands and both ticket stores. Close two epics with equal inputs
and verify one real run and two recorded closes. Change a test, a shared input,
the environment or a check command and verify another run. Force a failure
after a pass and verify the old pass cannot close the epic. Repeat with a
cancellation, a concurrent close and an expired result. Check that a failure
followed by a pass on identical inputs leaves the epic open for review.

Measure elapsed time from the request to closure, including queue time. Report
reused and fresh runs separately. The target is 5–15 minutes for routine closes.
This proposal saves repeated work only. A changed input still costs a full run.
If that dominates, measure independent groups of existing checks before adding
selection by path, a test database or a new scheduler.
