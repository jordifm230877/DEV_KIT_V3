# Where do mixed-language projects spend time on checks?

Follow-up to [DevKit or a separate runner](2026-12-13-devkit-or-a-separate-test-runner.md).
Research only. The NAS and client measurements come from existing local records.
The Java and TypeScript examples are public references. We have no measurements
or configuration from the other computers.

## Two different costs on this computer

| Project | Where the work happens | First experiment |
|---|---|---|
| TeraStation NAS at `b422931` | Closing an epic runs a failure recheck and two large batches. Behaviour alone took 47 min 45 s in the reference run. | Keep batch parallelism. Test whether a small change can leave an independent group of features untouched. |
| A desktop client with two implementations | All 12 commands are ticket checks. There are no component filters, separate behaviour commands or epic suite. | Test the ticket routing DevKit already provides. An epic cache would save no time here. |

### Client ticket replay

Of the last 42 first-parent merges, 11 changed only one component
(`crates/COMPONENT/` or `features/COMPONENT_*`) after setting aside `docs/`.
Use `git diff --no-renames --name-only MERGE^1 MERGE`. Keep other files,
including root Markdown, in the comparison. Seven of these tickets have
all 12 check logs in `attempt-1/` outside `together/`.

| Ticket | All checks, seconds | Last four checks, seconds |
|---|---:|---:|
| 97 | 1,145 | 542 |
| 98 | 1,134 | 709 |
| 102 | 614 | 493 |
| 103 | 1,104 | 601 |
| 107 | 711 | 579 |
| 112 | 660 | 503 |
| 118 | 1,139 | 781 |
| Median | 1,104 | 579 |

The [check loop](../../src/dk/checks.py#L130) opens each log in order.
Subtract the modification time of the empty `check-format.log` or
`check-COMPONENT-format.log` from that of `check-COMPONENT-scenarios.log`,
then round to seconds. The first timestamp approximates the start of the
respective block. The final merge describes the ticket, while logs describe
an earlier attempt. We cannot establish that both trees were identical.
The last column is part of the original run. Skipping earlier commands could
change build times. These are neither measured savings nor epic timings.

The first eight commands cover the original client, its script runtime and the
native protocol. Before narrowing them, test the following dependency boundaries.

- An edit private to the component must include its format, lint, test and serial
  scenario checks. Scenarios also read Gherkin files outside the crate.
- Both Rust clients consume one shared protocol crate. Changing it requires
  checking both clients as well as the native workspace. A change to the
  message format between the original client's two halves needs coverage of both sides.
- Keep the display scenarios fresh. The project's December 8 CI study
  records different Clippy results across versions and script test failures
  caused by a different executable search path. A source hash misses both.

## Two Java and TypeScript examples

In the [Spring Boot and Nx example](https://github.com/juristr/nx-polyglot-java-spring#how-the-type-sync-works),
Gradle generates OpenAPI. The [TypeScript generator](https://github.com/juristr/nx-polyglot-java-spring/blob/main/libs/shared/api-types/package.json)
consumes that file. The project demonstrates that a Java comment can leave
the types reusable, while renaming a field breaks the frontend type check.

There is a second boundary. The [Java repository](https://github.com/juristr/nx-polyglot-java-spring/blob/main/libs/backend/catalog-data/src/main/java/com/example/shop/catalog/ProductRepository.java)
sets the price of Espresso Beans to 24.90. A [Playwright test](https://github.com/juristr/nx-polyglot-java-spring/blob/main/apps/storefront-e2e/src/products.spec.ts)
expects that price. Changing the value alone can break the test with an
unchanged schema. Use this as a negative control for any selection rule.

[OpenMetadata](https://github.com/open-metadata/OpenMetadata/blob/main/ARCHITECTURE.md)
generates Java, Python and TypeScript models from shared JSON Schemas. Its
[CI workflow](https://github.com/open-metadata/OpenMetadata/blob/main/.github/workflows/typescript-type-generation.yml)
regenerates frontend types. A schema edit can affect both languages without
touching either source directory. Preserve the project's existing dependency
rules and generation checks.

## Decision to test

Use the existing [ticket component rules](../../src/dk/checks.py#L100) for
independent work. At closure, keep the project's full commands. Let tools
such as [Gradle](https://docs.gradle.org/current/userguide/caching_java_projects.html)
reuse work when their inputs are complete. Check whether the build actually
ran the required tests. The [Maven cache extension](https://maven.apache.org/extensions/maven-build-cache-extension/how-to.html)
documents how a build that skipped tests can otherwise satisfy a later one.

For one project on another computer, a useful comparison requires only the
check names and scopes, which checks ran or were reused, test counts including
skips, and elapsed times. Compare a private edit, a shared contract edit and
a behaviour change with an unchanged contract against fresh runs. The owner
can keep all source, command arguments and raw logs local. Decide whether a
DevKit cache would help after identifying repeated work left by those tools.
