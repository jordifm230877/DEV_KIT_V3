# Should DevKit or a separate runner reuse test results?

Follow-up to [test selection and result reuse](2026-12-13-test-selection-and-result-reuse.md).
Research only. The two alternatives below share the requirement that every
mandatory check has a fresh pass or equivalent evidence for the closing revision.

**Decide the unit of work first.** Moving an opaque command to another program
leaves it just as opaque. A cache can save the entire command when nothing relevant
changed. To save work when code changes, someone must know which smaller units
can be verified independently. Keep those decisions with the existing runner
where it has that knowledge. Defer building a new runner or cache.

## A. DevKit remembers the last pass for each independent epic check

The project keeps its existing commands. An opt-in check would identify its
inputs in the fresh closing copy. DevKit would compare the effective command,
input rule and fingerprint, including the current test inventory, tools and
environment. A check with no reliable identity runs every time. Existing
ticket paths alone cannot establish that identity.

This suits a repository with two independent services and one command per
service. A private edit to one service can preserve the other pass. Changing
a shared schema invalidates both. If a command builds files needed later,
rerun it or keep the producer and consumer together.

The hidden costs are real even for a cache of verdicts alone.

- [The closing step](../../src/dk/unaided.py#L64) uses settings read at startup.
  The commands and their identity must come from the same revision.
- Fresh copies are discarded. [The director](../../src/dk/director.py#L94)
  can run two closes concurrently. A reusable pass must outlive a copy, and
  a later failure, cancellation or unfinished attempt must prevent an old pass
  from being accepted. A second computer cannot infer this from its local files.
  [Go Task](https://github.com/go-task/task/pull/2898) documents a real bug in
  which callers waiting for a shared execution saw success even after it failed.
- Technically identical commands can cover different work. In DevKit's own
  [test setup](../../tests/conftest.py#L126), a machine without Docker skips
  the server cases. That pass cannot stand for a run requiring PostgreSQL.
  Of the 46 first-parent commits in `b089467..9207b2a`, 36 touched `src/dk/`,
  `server/src/` or `tests/`. One hash covering all three trees would invalidate
  the whole pytest command on each of those 36 changes.

An existing way to try this policy outside DevKit is the **experimental**
[mise task cache](https://mise.jdx.dev/tasks/caching.html). It can store just
the result and log, include declared environment and tool inputs, explain its
key, and reject a result if sources changed during execution. Its Linux audit
warns about some undeclared reads. It misses directory reads and files outside
the workspace. Replaying a log also requires distinguishing it from a fresh run.

## B. A runner owns the inventory and decides what to execute

DevKit still invokes every required command. The runner discovers all current
units, validates prior results, batches fresh work and checks that every unit
is accounted for exactly once. A retry of failed tests alone is diagnostic.
The runner must expose a way to force a fresh control run and report failures
honestly. An exit code alone cannot tell DevKit which tests ran or were skipped.

| Implementation | What it buys | What the project must provide |
|---|---|---|
| Existing build system | [Pants](https://www.pantsbuild.org/stable/docs/using-pants/using-pants-in-ci#approach-2-run-over-everything) can request everything and reuse work internally. [Buildkite's Bazel example](https://github.com/buildkite/bazel-monorepo-example#run-all-tests) reports two cached passes with zero fresh executions. | Registered targets, complete inputs and a cache available in fresh copies. |
| Generic command wrapper | [Docker Bake](https://docs.docker.com/build/bake/targets/) can validate isolated build stages. A wrapper around a single test command still has one decision. | Separate independent tasks or stages. A build cache does not cover later tests launched with `docker run`. |
| Automatic tracing | [Incr](https://www.usenix.org/conference/osdi26/presentation/xie-yizheng) observes shell commands. [Tup](https://gittup.org/tup/ex_dependencies.html) learns file dependencies. | Control of the actual execution environment. Incr's [scope](https://atlas.cs.brown.edu/pdf/incr%3Aosdi%3A2026.pdf#page=4) excludes timing-sensitive behaviour and daemons. |

A new generic runner would need each project to expose discovery, identities,
batch execution and completion results, or implement adapters itself. If two
projects cannot share these operations without duplicating their test lists,
there is little common work to extract.

One naming trap from the earlier study matters for reproducibility.
[rubenmaas/testpick](https://github.com/rubenmaas/testpick) uses coverage.
The [PyPI package with the same name](https://pypi.org/project/testpick/)
points to a different project that analyzes imports.

## NAS replay using existing history

I examined the 60 first-parent merges ending at `b422931` in
`terastation-nas-os` (PRs 41–100). For each merge I compared its first parent
with the merge using `git diff --no-renames --name-only`. Fourteen touched
only `docs/`. The following counts overlap and refer to the other 46 merges.
They are changes to paths, not observed cache misses or a sample of 46 epics.

| Paths touched | Merges |
|---|---:|
| At least one `features/*.feature` | 31 |
| A feature and a component suite under `tests/` matching `test_*.py` or `test_*.mjs`, excluding `shim/` | 30 |
| A Python module under `features/steps/` | 36 |
| A step module or a path copied by `before_scenario` | 45 |

**A with the current commands.** One changed feature invalidates the whole
behaviour command under a content hash. Even reusing all components leaves
47 min 45 s at the December 12 reference cost. The local failure recheck
depends on changing logs and must run live.

**B with file tracing.** [Behave loads every step module](https://behave.readthedocs.io/en/stable/api/).
The NAS hook in `features/environment.py` copies `Makefile`, `br2-external/`,
`tools/`, `docs/`, `web/` apart from `node_modules` and `dist`, and
`tests/ts5400dn/ssd-buildroot/` for each scenario. Counting the 14 documentation
merges too, 59 of 60 touch these shared inputs or step modules. Excluding all
documentation still leaves 44 of 46. A tracer treating each copied file as
relevant to every scenario has little room to help. The one exception, PR 85,
changed `lan1_proxy.py`, used by network and dual-system fixtures. Even that
change requires checking consumers.

**Splitting into one command per feature also costs time.** DevKit currently
[runs checks sequentially](../../src/dk/checks.py#L130). NAS runs up to four
groups per feature and eight across features. For each retained behaviour log
below, group the `-- features/...` lines by feature, take the longest reported
group in each file and sum those 171 durations.

| Closing ticket | Observed behaviour phase | Model with one feature at a time |
|---|---:|---:|
| #481 | 47 min 10 s | 116 min 20 s |
| #485 | 47 min 37 s | 117 min 28 s |
| #490 | 46 min 05 s | 112 min 48 s |

The model keeps the rounded group costs fixed, overlaps groups within each
file perfectly and adds no container startup. Actual durations could change
under lower load. This is a sensitivity check, not a new benchmark. Keep the
unit for deciding reuse separate from the unit for launching work.

## Decision experiment

Before allowing omissions, predict reuse and still run everything. Compare
both designs on the same prior results and inputs. Hold grouping constant
first, then measure what finer selection inside a batch adds.

1. Try consecutive closes, a local edit, a shared edit, a new failing test,
   and a previous failure followed by a pass. A missing test, a stale pass
   or a hidden failure disqualifies the rule. Keep unstable checks fresh.
   Bypass reuse in every layer for the control run. For example, mise's
   `--task-cache off --force` disables both artifact reuse and freshness skips.
2. In the NAS, compare one small area with one shared fixture change. Keep
   normal container admission and parallelism. In a second project, use the
   application's own runner to check a private edit and a shared dependency.
3. Measure queue time, first failure and successful wall time separately.
   Do not infer time saved from counts. If the mandatory fresh work exceeds
   15 minutes, that grouping cannot meet the target. If existing runners
   meet it, stop there. Consider a DevKit cache only for recurring, expensive,
   independent commands left uncovered across projects.
