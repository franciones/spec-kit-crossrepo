# Implementation Plan: Tests on every supported platform

**Branch**: `002-test-all-platforms` | **Date**: 2026-12-31 | **Spec**: [spec.md](./spec.md)

## Summary

One GitHub Actions workflow runs the existing suite on Windows, Linux and macOS with Python 3.11 and 3.15, for each pull
request to main and each commit on main. A guard refuses runs with no test or with skipped tests. The tests stop
depending on a `python` command and on personal Git settings. What the first runs reveal is corrected before the README
claims a platform. Decisions are in [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.11 (oldest supported) and 3.15 (newest stable on 2026-12-31)

**Primary Dependencies**: PyYAML >= 6; Git. In the workflow only: `actions/checkout`, `actions/setup-python`

**Storage**: N/A

**Testing**: `python -m unittest discover -s tests` (10 tests, real commands on throwaway repositories)

**Target Platform**: the `windows-latest`, `ubuntu-latest` and `macos-latest` machines of GitHub

**Project Type**: command line tool and Spec Kit extension

**Performance Goals**: all six results within 10 minutes

**Constraints**: read permission only, no secrets, no private machine; same command by hand as in the workflow

**Scale/Scope**: one workflow with six jobs; small changes in one test file

**Not known until the first run**: whether the suite passes on Linux and macOS, and how long it takes on those machines.
It passes on Windows with 3.11 and 3.13. This is what the feature is for, and does not block the design.

## Constitution Check

*GATE: passed before Phase 0; checked again after Phase 1 with the same result.*

| Principle | Result |
|---|---|
| I to IV | Pass: no change in the state, the commands, the ownership of work or the preview |
| V. Unknown is not success | Pass: no test or a skipped test fails the run; no job is conditional, since GitHub shows a skipped job as success |
| VI. Git only in the core | Pass: only the development of the project uses GitHub; the core and the suite do not |
| VII. Generic by configuration | Pass: only public tools are named |
| VIII. Small | Pass: no new runtime dependency; this is the principle being proven |
| IX. Tested through the flow | Pass: the same whole-flow suite; no check is removed or weakened |
| X. Honest documentation | Pass: the README changes only after the runs pass, and says what is not proven |
| XI. English | Pass |
| Technical Constraints | Pass: `.github/` goes into `.extensionignore` |

## Project Structure

### Documentation (this feature)

```text
specs/002-test-all-platforms/
├── plan.md
├── research.md
├── contracts/checks.md
├── quickstart.md
├── checklists/requirements.md
└── tasks.md             # created by /speckit-tasks
```

There is no `data-model.md`: the feature has no data.

### Source Code (repository root)

```text
.github/workflows/tests.yml   # new
.extensionignore              # .github/
tests/test_flow.py            # independent of `python` and of personal Git settings
src/crossrepo/cli.py          # only if the first runs reveal a defect
README.md                     # status, limits, development
CHANGELOG.md
docs/constitution-input.md    # B06
```

**Structure Decision**: one workflow file, with the guard inside it. No script or test runner is added.

### The workflow

- Triggers: `pull_request` to main, `push` to main, `workflow_dispatch`. No path filter.
- `permissions: contents: read`; checkout does not keep credentials; no secret is used. Never `pull_request_target`.
- Concurrency group by pull request number, cancelling the older run. Runs of main are never cancelled.
- Matrix of three systems by two Python versions, `fail-fast: false`, `timeout-minutes: 20`.
- Steps: checkout, Python, PyYAML, print versions (system, Python, Git, PyYAML), suite with the guard.
- Actions are fixed by commit, with the version in a comment.

### Changes in the tests

1. The configured check of the throwaway platform is a small file run with `sys.executable`, instead of `python -c`.
2. `GIT_CONFIG_GLOBAL` points to the null device while a test runs, and is restored afterwards.

### Order of work

1. Tests and workflow, on a branch with a pull request, so that the runs happen there.
2. Read the first results; correct what they reveal. A defect of the tool gets a test, by Principle IX.
3. Show that a failure of one platform is seen, with a temporary commit that is then undone.
4. Five passing runs in a row on the same commit.
5. README, changelog and backlog, with what was really proven.

Steps 1 to 4 need pushes to GitHub, each with the approval of the person.

## Complexity Tracking

No violations to justify.
