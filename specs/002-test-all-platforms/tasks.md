---

description: "Task list for tests on every supported platform"
---

# Tasks: Tests on every supported platform

**Input**: Design documents from `/specs/002-test-all-platforms/`

**Prerequisites**: plan.md, spec.md, research.md, contracts/checks.md, quickstart.md

**Tests**: the feature runs the existing suite. A defect of the tool found on the way gets its own test (Principle IX).

**Organization**: tasks are grouped by user story. Tasks marked **(push)** publish to GitHub and need the approval of
the person before they run.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: user story of spec.md the task belongs to

---

## Phase 1: Setup

- [X] T001 Create and switch to the branch `002-test-all-platforms` from an up-to-date main, bringing the files of `specs/002-test-all-platforms/`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: a suite that does not depend on the machine it runs on (R6 of research.md)

- [X] T002 In `setUp` of `PlatformTest` in `tests/test_flow.py`, replace the `python -c` command of the configured check by a small script file in the seed of the meta-repository, called with the quoted path of `sys.executable`; it still fails when the file `BROKEN` exists
- [X] T003 In `setUp` of `PlatformTest` in `tests/test_flow.py`, before the first Git command, set the environment variable `GIT_CONFIG_GLOBAL` to `os.devnull`, and restore the previous value or its absence with `addCleanup`
- [X] T004 Run the suite of `tests/test_flow.py` on Windows with Python 3.11 and 3.13, once with a `PATH` where `python` is not found by the check and once with a personal Git configuration that would break commits (signing with a program that does not exist); all tests pass

**Checkpoint**: the suite passes on Windows without `python` and with hostile personal settings

---

## Phase 3: User Story 1 - See on the pull request whether every platform works (Priority: P1) 🎯 MVP

**Goal**: each pull request to main shows six results, without any manual step

**Independent Test**: open a pull request and see the six checks; make one platform fail and see only that one fail

- [X] T005 [P] [US1] Add `.github/` to `.extensionignore`
- [X] T006 [US1] Create `.github/workflows/tests.yml` for `pull_request` to main, with the permissions, concurrency, matrix, time limit, steps and pinned actions of `plan.md` ("The workflow") and R5 of `research.md`; the job name produces exactly the names of `contracts/checks.md`
- [X] T007 [US1] In the suite step of `.github/workflows/tests.yml`, using `bash` on the three systems, add the guard of R3 of `research.md`: verbose output, colours off, exit code kept through the pipe, and the messages `no test ran` and `a test was skipped` of `contracts/checks.md`
- [X] T008 [US1] Take the guard from `.github/workflows/tests.yml` as written and run it locally on Python 3.11 and 3.13 against throwaway suites that pass, fail, skip and are empty; only the first is accepted
- [ ] T009 [US1] **(push)** Commit, push the branch and open a pull request to main; confirm that the six checks of `specs/002-test-all-platforms/contracts/checks.md` appear, that each one prints the versions, and record the duration of each

**Checkpoint**: results of the three platforms are visible, whether they pass or not

---

## Phase 4: User Story 2 - The tool is proven on Linux and macOS (Priority: P2)

**Goal**: all tests run and pass on the three platforms, and the README says so

**Independent Test**: the six checks pass with the same number of tests, equal to the number in the suite

- [ ] T010 [US2] Read the output of each failed check and separate defects of the tool (`src/crossrepo/cli.py`), of the tests (`tests/test_flow.py`) and of the workflow (`.github/workflows/tests.yml`); if none failed, note it and skip T011
- [ ] T011 [US2] Correct each defect at its cause, without removing, skipping or weakening a check; a defect of `src/crossrepo/cli.py` first gets a test in `tests/test_flow.py` that fails on the affected platform. One that cannot be corrected here goes into `docs/constitution-input.md` and into the limits of `README.md`
- [ ] T012 [US2] If a check took more than 8 minutes, run `FlowTest` and `ReleaseTest` at the same time inside the job in `.github/workflows/tests.yml`, with the guard applied to each, as in R7 of `research.md`
- [ ] T013 [US2] **(push)** Push the corrections and repeat T010 to T012 until the six checks of `.github/workflows/tests.yml` pass with the same number of tests
- [ ] T014 [US2] **(push)** Add to `tests/test_flow.py` a temporary test that fails only on macOS, push it, confirm that only the two macOS checks fail and name it, then undo it with a new commit
- [ ] T015 [US2] Repeat the run of `.github/workflows/tests.yml` on the resulting commit until there are five passing in a row; a failure that comes and goes is a defect and returns to T010
- [ ] T016 [US2] In `README.md`, update the status, the limits and the development section with what was proven: systems, Python versions, and what is still not (real hosting, the minimum Git version); recommend the required checks of `contracts/checks.md`

**Checkpoint**: the README claims only what five runs in a row have shown

---

## Phase 5: User Story 3 - Main is known to be healthy (Priority: P3)

**Goal**: each commit that reaches main has its own result, and any run can be repeated

**Independent Test**: merge the pull request and see the result of the merge commit

- [X] T017 [US3] In `.github/workflows/tests.yml`, add the triggers `push` to main and `workflow_dispatch`, and check that the concurrency group never cancels a run of main

---

## Phase 6: Polish & Cross-Cutting Concerns

- [ ] T018 [P] In `CHANGELOG.md`, add to 0.2.0.dev0 the tests on the three platforms and any correction of T011
- [ ] T019 [P] In `docs/constitution-input.md`, mark B06 as done with a reference to `specs/002-test-all-platforms/`, and state what stays open
- [X] T020 Install the extension in a throwaway repository and confirm that nothing listed in `.extensionignore`, `.github/` included, is copied; if Spec Kit is not available, say that it was not checked
- [ ] T021 **(push)** Commit and push T016 to T019, confirm that the six checks of `.github/workflows/tests.yml` pass on the last commit, and update the description of the pull request
- [ ] T022 After the person merges, confirm that `.github/workflows/tests.yml` ran on the merge commit of main and passed, and that it can be repeated

---

## Dependencies & Execution Order

- **Setup** → **Foundational** → **US1** → **US2** → **US3** → **Polish**
- US2 needs the results that US1 produces
- T017 only edits the workflow, so it can be brought forward to T006; its proof, T022, needs the merge
- T022 depends on a person: agents do not merge

### Parallel Opportunities

- T005 with T006; T018 with T019
- T002 and T003 edit the same method, and T006 and T007 the same file: sequential
- GitHub runs the six combinations at the same time

---

## Implementation Strategy

### MVP First

Phases 1 to 3 already show the state of each platform on a pull request, even if some fail. Do not merge before US2:
main would start with failing checks.

### Number of pushes

At least four: T009, T014 twice (the failure and its undoing) and T021, plus one for each round of T013. The history of
the branch can be squashed when merging, so that the temporary commit does not reach main.
