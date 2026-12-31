---

description: "Task list for finished changes that stay integrated after later releases"
---

# Tasks: Finished changes stay integrated after later releases

**Input**: Design documents from `/specs/001-keep-changes-integrated/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/cli.md, quickstart.md

**Tests**: required by SC-004 and by Principle IX of the constitution. Each story writes its tests first.

**Organization**: tasks are grouped by user story. Almost all of them touch the same two files, so few can run in
parallel.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: user story of spec.md the task belongs to

---

## Phase 1: Setup

**Purpose**: a known starting point

- [X] T001 Create and switch to the branch `001-keep-changes-integrated` from main, keeping the uncommitted files in place, and confirm that `python -m unittest discover -s tests` passes before any edit to `src/crossrepo/cli.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: shared test set-up and version comparison, used by every story

- [X] T002 In `tests/test_flow.py`, move `setUp`, `identity`, `run_in`, `merge_in_remote` and `start_billing` from `FlowTest` to a base class `PlatformTest` that has no tests; `FlowTest` inherits from it and keeps its two tests unchanged
- [X] T003 In `tests/test_flow.py`, add helpers to `PlatformTest`: one takes a change from request to released as 1.1.0 through the real commands; one sets the version on main of a repository (meta-repository or child), commits and pushes it, and returns the clone to its branch; one tags and pushes a release of the meta-repository. Put the new tests of the later tasks in a class `ReleaseTest(PlatformTest)`
- [X] T004 In `tests/test_flow.py`, add a test that `sync 001 --version 2.0.0-rc1` is refused as in `contracts/cli.md`: exit 1, the message, no file written and no commit made, with and without `--yes`; see it fail
- [X] T005 In `src/crossrepo/cli.py`, add `version_key(text)` next to `version_of`, following R2 of `research.md`: a tuple of integers without trailing zeros for two or more numeric parts separated by dots, `None` for anything else, `None` included
- [X] T006 In `cmd_sync` of `src/crossrepo/cli.py`, raise `Failure` with the message of `contracts/cli.md` when the candidate version has no key, before anything is printed or written; T004 passes

**Checkpoint**: the existing tests and T004 pass

---

## Phase 3: User Story 1 - A finished change stays finished (Priority: P1) 🎯 MVP

**Goal**: a later release neither reopens an integrated change nor asks for its work again

**Independent Test**: take a change to integrated, publish 1.2.0 and check `status` and `ship` for the first change

### Tests for User Story 1

> Write these first. T007 must fail on the current code; T008 and T009 may pass in part, since they also protect
> behaviour that is right today.

- [X] T007 [US1] In `tests/test_flow.py`, test an integrated 1.1.0 change when 1.2.0 reaches main and again when `v1.2.0` is tagged: `status` does not list it, `status 001` shows `[integrated]`, and `ship 001 --yes` prints `is integrated already`, exits 0 and leaves the tags and branches of all remotes as they were
- [X] T008 [US1] In `tests/test_flow.py`, test the choice of release: with `v1.0.0`, `v1.9.0`, `v1.10.0`, `vendor-x` and `v2-old` as tags, a change first contained in 1.9.0 is shown with 1.9.0; and two changes merged before the same tag both have that release
- [X] T009 [US1] In `tests/test_flow.py`, test that a merged change in no release stays `[merged, not tagged]` with older releases present, and that the preview of `ship` proposes the tag of the version of main with exit 3

### Implementation for User Story 1

- [X] T010 [US1] In `src/crossrepo/cli.py`, add `Meta.release_of(change)`, following R1 of `research.md`: numeric `refs/tags/v*` in ascending order of `version_key`, one `git cat-file --batch-check` for all of them, returning the version of the first tag that contains `changes/<id>/repos.yaml` (the configured `changes` directory), or `None`. This is `data-model.md` `Release of a change.release`
- [X] T011 [US1] In `load_state` of `src/crossrepo/cli.py`, compute `released` and `version` from `Meta.release_of` as defined in `data-model.md` `Release of a change.version`; T007, T008 and T009 pass

**Checkpoint**: the reported bug is corrected for children that stay on the release of the change

---

## Phase 4: User Story 2 - A newer version counts as adopted (Priority: P2)

**Goal**: a child on a later release counts as having adopted the earlier change

**Independent Test**: release a change, move the main of a child straight to a later version and check the change

### Tests for User Story 2

- [X] T012 [US2] In `tests/test_flow.py`, test that a change integrated as 1.1.0 stays integrated when one child moves to 1.2.0 and the other stays; that a child going straight from 1.0.0 to 1.2.0 has adopted it; and that a child on 1.10.0 has adopted a change released as 1.9.0; see it fail
- [X] T013 [US2] In `tests/test_flow.py`, test that the change is open again, waiting only for that child, when the main of a child returns to 1.0.0, has no `platform.version`, or declares a version that is not numeric

### Implementation for User Story 2

- [X] T014 [US2] In `load_state` of `src/crossrepo/cli.py`, compute `adopted` as defined in `data-model.md` `Child in a change.adopted`, comparing with `version_key`; T012 and T013 pass

**Checkpoint**: finished changes stay finished whatever later release each child adopts

---

## Phase 5: User Story 3 - An unfinished change keeps its own version (Priority: P3)

**Goal**: a released change with a child behind shows its own version, names only that child, and lowers no version

**Independent Test**: release a change, leave one child behind, release 1.2.0, and check `status` and the preview of `ship`

### Tests for User Story 3

- [X] T015 [US3] In `tests/test_flow.py`, test a 1.1.0 change that one of two children adopted, after `v1.2.0`: `status` shows `[released v1.1.0]` waiting only for the child behind; with that child not pinned yet, the preview of `ship` pins 1.1.0 in it, shows no `tag` line and exits 3
- [X] T016 [US3] In `tests/test_flow.py`, test a child behind whose branch declares 1.2.0: `ship 001 --yes` prints the warning of `contracts/cli.md`, exits 0, and leaves the working files of the child and its remote branch as they were, both with 1.2.0 committed and with it uncommitted; see it fail

### Implementation for User Story 3

- [X] T017 [US3] In `ship_release` of `src/crossrepo/cli.py`, following R4 of `research.md`, add the warning and skip a child whose `data-model.md` `Child in a change.declared` is later than the release, before its edits are computed; T015 and T016 pass

**Checkpoint**: every acceptance scenario of spec.md has a passing test

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T018 [P] In `README.md`, add to Limits that versions must be numeric, that `sync` refuses others, and that a change released before with a suffix counts as released only from the next numeric release
- [X] T019 [P] In `CHANGELOG.md`, add to 0.2.0.dev0 the correction of reopened changes, the adoption by a later version, the child left untouched by `ship`, and the refusal in `sync`
- [X] T020 [P] In `docs/constitution-input.md`, mark B24 as corrected, with a reference to `specs/001-keep-changes-integrated/`
- [X] T021 Run the whole suite and the manual steps of `specs/001-keep-changes-integrated/quickstart.md`, and report the platform used and anything not run

---

## Dependencies & Execution Order

- **Setup** → **Foundational** → stories → **Polish**
- **US1** depends only on Foundational
- **US2** depends on US1: adoption is compared with the release found by T010
- **US3** depends on US1 for the version it shows, and on US2 so that T015 waits only for the child behind
- Within a story, tests come before the implementation

### Parallel Opportunities

- T018, T019 and T020 touch different files and can be done together, once US3 is finished
- The other tasks edit `src/crossrepo/cli.py` or `tests/test_flow.py` and are sequential
- Tests use separate temporary directories, so they can be *run* in parallel, one process each:

```bash
python -m unittest tests.test_flow.FlowTest &
python -m unittest tests.test_flow.ReleaseTest &
wait
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phases 1 and 2
2. Phase 3, then stop and run the tests: the reported bug is gone while children stay on the release
3. Do not release the MVP alone: until US2, a child that adopts a later version still reopens the change

### Incremental Delivery

US1, US2 and US3 each end with the whole suite passing. Commit at each checkpoint if the person has approved commits.
