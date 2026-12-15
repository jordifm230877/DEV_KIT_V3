# Which test work can an epic safely reuse?

Research after the [RWX study](2026-12-13-rwx-and-independent-checks.md).
No change to the [agreed design](../design.md). The figures below come from
published studies and earlier NAS measurements. We ran no new benchmarks.

**Recommendation for discussion.** Keep asking for all required checks on the
integrated revision. First use the project's own test runner where it already
knows how to validate earlier results. A project with one command can still
reuse results for hundreds of packages internally. A command with unknown
inputs runs in full. This needs no framework adapters in DevKit.

For example, a project can ask Go to test all packages on every close. If
only billing changed, Go can rerun billing and its affected consumers and
report the other packages as cached. Skipping that entire command in DevKit
would bypass Go's discovery of a newly added package.

## Three different decisions

| Decision | What it can establish | Examples |
|---|---|---|
| Which test goes first? | Earlier feedback with the same final inventory. | [pytest](https://docs.pytest.org/en/stable/how-to/cache.html) runs previous failures first with `--ff`. Its `--lf` runs just the previous failures. |
| Which test might a change affect? | A candidate selection based on known dependencies or history. | [CircleCI](https://circleci.com/docs/guides/test/set-up-test-impact-analysis/) learns coverage on the default branch and has explicit rules for migrations and other uncovered files. [Azure Pipelines](https://learn.microsoft.com/en-us/azure/devops/pipelines/test/test-impact-analysis?view=azure-devops) includes new and failed tests and runs everything on changes it cannot interpret. |
| Which previous pass is still valid? | Evidence for a required test, conditional on a complete input model. | [Bazel](https://bazel.build/docs/user-manual#cache-test-results) normally reruns changed, external and failed tests. Its separate `--check_tests_up_to_date` reports missing or stale evidence. [Go](https://pkg.go.dev/cmd/go#hdr-Test_packages) can reuse successful package results in package list mode and marks them as cached. |

The distinction matters for option A. [Meta](https://engineering.fb.com/2018/11/21/developer-tools/predictive-test-selection/)
targeted finding at least one failing test for over 99.9% of problematic changes.
An epic can meet that target while missing a second failure. [Develocity](https://docs.develocity.ai/2026.4/guides/predictive-test-selection/)
measures missed individual failures separately and keeps successful subset runs
out of its full task cache.

## How much can a project automate?

**Declare inputs.** [Task](https://taskfile.dev/docs/guide/up-to-date) can
compare source checksums for a test command with no output files.
[Nx](https://nx.dev/docs/features/cache-task-results) excludes live backend tests
from its examples of safe reuse. [Gradle](https://docs.gradle.org/current/userguide/caching_java_projects.html)
explains why tool versions, operating systems and environment variables can
matter. DevKit's [path rules](../../src/dk/checks.py) decide when to run a ticket
check. They leave the entire checkout visible. A shared file missing from one
check's paths can invalidate it even if another check owns the file.

**Learn from coverage.** [Testmon](https://www.testmon.org/local/) starts with
a full Python run. [Datadog](https://docs.datadoghq.com/cicd/features/test_impact_analysis/how_it_works/)
looks back for passes with matching covered and explicitly tracked files.
Its [documented blind spots](https://docs.datadoghq.com/tests/test_impact_analysis/troubleshooting/#test-impact-analysis-incorrectly-skipped-a-test)
include data, dependencies, compiler options and services. [Testpick](https://github.com/rubenmaas/testpick)
illustrates a small cross-language approach using per-test coverage and a full
run for unmapped changes. Its authors recommend full validation on main.

**Observe file access.** [Kotinos](https://rebels.cs.uwaterloo.ca/papers/tse2020_gallaba.pdf)
learns build steps from system calls and rebuilds its model when files appear.
[BuildXL](https://github.com/microsoft/BuildXL/blob/main/Documentation/Wiki/Advanced-Features/Filesystem-modes-and-Enumerations.md)
tracks directory listings and even checks for absent files. Remembering only
the tests read yesterday misses a newly added feature today. Observing a
local command also gives no assurance about files read inside a remote service.
Implementing a general tracer would exceed the scope of DevKit.

## Two useful experiments from other projects

- [Ekstazi](https://users.ece.utexas.edu/~gligoric/papers/GligoricETAL15Ekstazi.pdf)
  reduced end-to-end testing time by 32% on average across 615 revisions of
  32 Java projects, and by 54% for longer suites. These are measurements for
  Java and JUnit.
- [remote-store's Testmon pilot](https://docs.remotestore.dev/latest/explanation/design/research/research-bk-403-testmon-poc/#appendix-b-controls-map-build-and-seeds-313)
  confirmed that 13 deliberate edits each broke a named test. Counting the
  published rows, selection missed that test in seven cases, including a TOML
  fixture, generated Markdown and Python read as text. These were chosen edge
  cases in one repository. The useful result is the method for testing a selector.

## A small pilot before changing DevKit

1. Compare two workflows separately. Close several epics on equivalent inputs,
   then close successive epics with ordinary code changes. Include a second
   project with a different toolchain. Record the actual revision, commands,
   environment, discovered inventory and prior pass behind each proposed reuse.
2. Predict what would run, then execute everything fresh on that same revision.
   Bypass the underlying test result cache too, for example with Go's
   `-count=1`. Check an unrelated change, a shared dependency, a new failing
   test, a removed file, changed data, and an environment change. Reject a
   rule that misses a known failure or loses track of a required test.
3. Keep failure evidence across attempts. A fresh working copy may have no
   previous runner history. Prioritize earlier failures where order is safe.
   [Gradle Test Retry](https://github.com/gradle/test-retry-gradle-plugin)
   can keep a task red after a successful retry. Investigate conflicting
   results before reusing them.
4. Measure queue time, time to first failure and elapsed time to a successful
   close. Run the candidate selection separately to measure speed. Parallel
   durations overlap. If contention dominates, [Buildkite](https://buildkite.com/docs/pipelines/configure/workflows/controlling-concurrency)
   shares a named concurrency limit across pipelines. [CTest](https://cmake.org/cmake/help/latest/prop_test/RESOURCE_LOCK.html)
   controls conflicts between tests within a run. These solve different problems.

The NAS study `2026-12-12-closure-retries-and-test-storage.md` measured
inputs matching `0b24ecf`. Components took 651 seconds and behaviour took
2,865 seconds, with no queue. Reaching 15 minutes
requires saving 2,616 seconds. Keeping all components leaves 249 seconds for
behaviour. The first question is how much of the behaviour phase can be reused
on a typical change while accounting for all 171 features. If a runner cannot
do this, examine independent groups before building a second cache in DevKit.
