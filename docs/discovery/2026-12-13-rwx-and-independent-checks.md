# What RWX can teach us about closing an epic

Research only. The [whole-suite proposal](2026-12-12-reusing-the-whole-test-suite.md)
helps when several finished epics close together. Usually the next epic changes
the code. Can we still account for every check without running all of them?

## What RWX knows

RWX [compares each task's inputs](https://www.rwx.com/docs/caching), including
the command, environment, runner and files inherited from earlier tasks through
[`use`](https://www.rwx.com/docs/use). A build can run again and produce the
same files. A test that receives those files and otherwise unchanged inputs
can then reuse its result.

The project can [filter the workspace](https://www.rwx.com/docs/filtering-files).
The same filter determines which files count towards the key and which files
the task can see. A direct read of an omitted dependency can therefore fail.
Discovery by directory scan is different. A missing test can disappear from
the scan, so a passing command alone cannot prove the inventory was complete.

RWX does not detect determinism. [Captain](https://www.rwx.com/docs/captain/cloud/test-suites)
handles inconsistent test results separately. [Retrying individual tests](https://www.rwx.com/docs/captain/ci-platforms/rwx)
needs test identifiers and a command that accepts them.

## Implication for DevKit

DevKit's [path rules](../../src/dk/checks.py) select commands. Every command
still sees the whole copy. If a billing test reads a shared schema outside
its declared paths, changing only that schema can leave a path-based hash
unchanged. This can happen even when another check owns the schema.

Consider reuse only for independent epic checks whose projects can establish
all relevant inputs. A check that leaves a build for the next command must
still run. DevKit would reuse only the verdict. Keep failure rechecks live
and retain both outcomes when the same inputs give conflicting results.

## First experiment

Pick two existing independent checks. Keep running both. Before each run,
predict reuse and compare the prediction with the actual test inventory,
outcome and elapsed time. Include an unchanged checkout, an unrelated edit,
a shared dependency and a new test. Reject a rule that misses a relevant
change. Measure the time saved on ordinary code changes separately from
consecutive closes of the same code.

For the NAS, the current behaviour command covers 171 features in one check.
If it still runs on every code change, its measured 47 minutes alone exceed
the 15-minute target. First establish whether the project can split that
command while accounting for every feature exactly once.
