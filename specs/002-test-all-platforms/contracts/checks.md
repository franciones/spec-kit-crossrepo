# Contract: checks shown on a pull request

## Names

Six checks, whose names do not change without updating this file, because the owner may make them required:

- `tests (windows-latest, 3.11)` and `tests (windows-latest, 3.15)`
- `tests (ubuntu-latest, 3.11)` and `tests (ubuntu-latest, 3.15)`
- `tests (macos-latest, 3.11)` and `tests (macos-latest, 3.15)`

## Result of each check

| Situation | Result |
|---|---|
| At least one test ran, all passed, none skipped | success |
| A test failed | failure; the output names the test and its message |
| No test was found | failure; the output says that no test ran, in the words of the guard (3.11) or of `unittest` (newer) |
| A test was skipped | failure, `a test was skipped`; the output names it |
| Preparation failed | failure |
| More than 20 minutes | cancelled by the limit; not a success |
| A newer commit arrived on the pull request | cancelled; the newest commit has its own result |

One check never stops the others.

## When

A pull request to main opened, updated or reopened; a commit on main; by hand, from the Actions page. Any run can be
repeated without a new commit.

## Recommended setting

The owner of the repository can require the six checks before merging, in the rules for main. It is not part of this
work.
