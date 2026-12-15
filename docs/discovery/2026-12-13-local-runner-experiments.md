# What two projects needed from DevKit's checks

Local experiment of 13 December 2026. DevKit stayed at `9207b2a`. Both
projects used its existing configuration. The tests used synthetic data.
The [design](../design.md) is unchanged.

## What changed the cost

| Project and scope | Before | After | Why |
|---|---:|---:|---|
| Client, cold ticket on one component | 21 min 35 s | 12 min 13 s | Four of the original twelve commands cover a change private to that component. |
| Client, full validation | 21 min 35 s | 19 min 45 s | One sample of the same twelve commands, now also requested at epic close. |
| NAS, all component suites | 10 min 51 s | 8 min 29 s | Long guest timers started early. Fixtures used less scratch space. |
| NAS, behaviour | 47 min 45 s | 36 min 54 s | One load of the step definitions, fresh child processes and smaller fixture copies. |
| NAS, complete close | 58 min 36 s | 45 min 23 s | All 134 components and 171 features, without stored verdicts. |

The two projects are a NAS system and a desktop client with two
implementations. The client's baseline was a ticket. A previous close ran no suite. The new
close costs an extra 19 min 45 s at the measured cold rate. In the final
run the eight commands outside that component took 453 seconds. Three such cold
tickets can offset one full close. That estimate depends on the workload.
Other work on the PC varied. The PC restarted between the initial and
final samples. Do not attribute the full-run difference to path selection.

The NAS result is the uninterrupted run. A previous behaviour attempt
was interrupted by the host restart. It supplied no result. Both complete
behaviour runs matched all 1,623 scenario locations and 19,786 passing steps.
The final run used 16,860 group-seconds. At those costs even a perfect
eight-way schedule needs about 35 minutes for behaviour alone. Selecting
tests only by paths would not justify the remaining savings. In the
[earlier replay](2026-12-13-devkit-or-a-separate-test-runner.md), 45 of 46
non-documentation merges touched shared setup or step inputs.

The client's 28 serial graphical tests alone took 640.95 seconds on the selected
run. The faster transport experiment completed in less time but failed four
cases. The final branch keeps the original transport and fixes an independent
race in the interrupted restore test. The selected ticket remains above the
ten-minute target. Both projects kept every approved Gherkin file intact.

## What belongs where

- **Project.** Define the consumers of shared files. The client's native Rust
  tests use a parser from the other implementation's source tree. A directory-only rule missed
  it until a specific regression exposed the gap. In a Java and TypeScript
  repository a schema can play the same role. Keep its generator and
  cross-service tests with the project's build.
- **Runner.** Discover the inventory and report actual completions. The NAS
  pays to load the same step definitions many times. One load per invocation
  now serves fresh scenario processes. Persistent reuse would hide variation
  across guests and browsers. A faster test transport for the client exposed four
  failures and was discarded. Keep readiness checks with the fixtures.
- **DevKit.** Keep invoking the project's checks. Its existing ticket paths
  made the largest difference to the client. Consider an optional way for an epic
  to run the unfiltered ticket commands in order, with the existing per-command
  timeouts and logs. The client currently needs a wrapper with a single shared
  timeout. Keep failed attempts separately so a project can diagnose and
  prioritize known failures without depending on logs that may be overwritten.

An empty path selection is not proof of a passing suite. DevKit filters
`docs/` and `devkit.toml` before matching. The NAS reads some documentation.
A manual full run remains important after routing changes. Avoid a second
dependency graph or a shared verdict cache until multiple projects can
identify equivalent inputs cheaply and reliably.

## Reproduction

Both local repositories have a `test-speed-2026-12-13` branch. From each
repository, read its own method, controls and limitations with Git.

```sh
# the client project
git show test-speed-2026-12-13:docs/discovery/2026-12-13-ticket-check-speed.md

# terastation-nas-os
git show test-speed-2026-12-13:docs/discovery/2026-12-13-faster-fresh-checks.md
```
