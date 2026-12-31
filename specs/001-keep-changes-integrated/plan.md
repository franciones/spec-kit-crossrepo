# Implementation Plan: Finished changes stay integrated after later releases

**Branch**: `001-keep-changes-integrated` | **Date**: 2026-12-31 | **Spec**: [spec.md](./spec.md)

## Summary

The state of a merged change is computed with the current version of main. It will be computed with the release of the
change: the lowest numeric `v<version>` tag that contains `changes/<id>/repos.yaml`. A child has adopted the change
when its main declares that version or a later one. `ship` pins the release of the change and leaves alone a child that
already declares a later version. Decisions are in [research.md](./research.md).

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: PyYAML; Git >= 2.34 as an external command

**Storage**: none; state is read from Git

**Testing**: `unittest`, real commands against throwaway repositories (`tests/test_flow.py`)

**Target Platform**: Windows, Linux and macOS. Only Windows is exercised today (B06)

**Project Type**: command line tool and Spec Kit extension

**Performance Goals**: at most two extra Git processes per merged change, whatever the number of tags

**Constraints**: no new command, flag, dependency or recorded file; must work offline

**Scale/Scope**: one module (`src/crossrepo/cli.py`); hundreds of tags, tens of changes

## Constitution Check

*GATE: passed before Phase 0; checked again after Phase 1 with the same result.*

| Principle | Result |
|---|---|
| I. State computed from Git | Pass: the release comes from the tags; nothing is recorded |
| II. Few commands | Pass: no command, flag or file added |
| III. Work in the owning repository | Pass: not affected |
| IV. Show first | Pass: `ship` keeps preview, exit code 3 and `--yes`; a child left untouched is named in the preview |
| V. Unknown is not success | Pass: a version that is missing or not numeric never counts as adopted |
| VI. Git only | Pass: `for-each-ref` and `cat-file` on the local clone |
| VII. Generic by configuration | Pass: the numeric-version assumption goes in the README |
| VIII. Small | Pass: standard library, same module |
| IX. Tested through the flow | Pass: each scenario and edge case is run with the real commands, the new refusal too |
| X. Honest documentation | Pass: README limits and CHANGELOG updated |
| XI. English | Pass |

## Project Structure

### Documentation (this feature)

```text
specs/001-keep-changes-integrated/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/cli.md
├── checklists/requirements.md
└── tasks.md             # created by /speckit-tasks
```

### Source Code (repository root)

```text
src/crossrepo/cli.py     # Meta: release lookup; load_state; cmd_sync; ship_release; version comparison
tests/test_flow.py       # shared base class, existing tests, new tests
README.md                # Limits: numeric versions
CHANGELOG.md             # 0.2.0.dev0
```

**Structure Decision**: keep the single module. The set-up of `FlowTest` moves to a base class without tests, so that
the new tests reuse it without running the existing ones twice.

### Changes in `cli.py`

1. `version_key(text)`: numeric parts as a tuple without trailing zeros; `None` when the text is not a numeric version.
2. `Meta.release_of(change)`: lowest numeric release whose tag contains the change, or `None`.
3. `load_state`: for a merged change, `released` is whether a release exists and `version` is that release. Without
   one, `version` stays the version of main, which is the next tag. `adopted` compares keys with `>=`.
4. `ship_release`: a child whose working manifest declares a version later than the release is left untouched, with a
   warning.
5. `cmd_sync`: refuses a candidate version that is not numeric, before the preview.

No change is needed in `stage`, `print_state`, `stale_clones` or `cmd_ship`: they only read the computed state. The files in
`commands/` describe no behaviour that changes.

### Tests

| Test | Covers |
|---|---|
| Finished change, then 1.2.0 merged, tagged, adopted by one child | US1, US2.1, FR-003, FR-008, SC-001 to SC-003 |
| Child returns to an older version; version missing or not numeric | Edge cases, FR-006 |
| Two children, one behind, when 1.2.0 is released; later jumps to 1.2.0 | US3.1, US3.2, US2.2, FR-009 |
| Child behind whose branch declares 1.2.0 | US3.3, FR-009 |
| 1.9.0 and 1.10.0, with tags that are not releases | US2.3, FR-001, FR-005 |
| Two changes in one release; merged but not tagged with older releases present | FR-001, FR-007 |
| `sync --version` with a non-numeric version | New refusal |

The first test must be seen failing on the current code before the correction.

## Complexity Tracking

No violations to justify.
