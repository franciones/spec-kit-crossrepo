# Feature Specification: Tests on every supported platform

**Feature Branch**: `002-test-all-platforms`

**Created**: 2026-12-31

**Status**: Draft

**Input**: User description: "Run the test suite automatically on Windows, Linux and macOS for every pull request and
for every update of main, so that a change that breaks one platform is seen before it is merged. The result must be
visible on the pull request per platform, a test that could not run must not count as passed, and the README must state
which platforms are proven. Problems the first runs reveal on Linux or macOS are corrected as part of this work when
they are in the tool or its tests." (backlog item B06)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - See on the pull request whether every platform works (Priority: P1)

A maintainer opens or updates a pull request. Without doing anything else, they see on it the result of the tests on
Windows, Linux and macOS, and know before merging whether the change breaks one of them.

**Why this priority**: the constitution promises three platforms and only one was ever tried, by hand. This is the
reason for the feature.

**Independent Test**: open a pull request and see one result for each platform; break something that affects a single
platform and see only that one fail.

**Acceptance Scenarios**:

1. **Given** a pull request to main, **When** it is opened or receives a new commit, **Then** the whole suite runs on
   the three platforms and the pull request shows one named result for each platform and Python version.
2. **Given** a change that fails on one platform only, **When** the tests run, **Then** that platform is shown as
   failed, the others still finish and show their own result, and the overall result is a failure.
3. **Given** a failed result, **When** the maintainer opens it, **Then** they can read which test failed and its
   message, without repeating the run.

---

### User Story 2 - The tool is proven on Linux and macOS (Priority: P2)

A person who uses Linux or macOS installs the tool and finds that it does there what its documentation says, because
the same suite passes there.

**Why this priority**: seeing failures is only useful if the ones that exist today are resolved. Until then every pull
request would be marked as failed.

**Independent Test**: run the suite on each platform from a clean copy of main, and compare the number of tests run
with the number in the suite.

**Acceptance Scenarios**:

1. **Given** main with this feature, **When** the suite runs on the three platforms, **Then** all the tests run and
   pass on each one, with none skipped.
2. **Given** a failure caused by the tool or by a test on Linux or macOS, **When** it is corrected, **Then** the
   correction does not remove, skip or weaken a check, and Windows still passes.
3. **Given** the README, **When** a person reads its status, **Then** it says on which platforms and Python versions
   the suite passes, and what was not tried.

---

### User Story 3 - Main is known to be healthy (Priority: P3)

After a merge, the maintainer can see whether main itself passes on the three platforms, even when each pull request
passed on its own.

**Why this priority**: two pull requests that pass separately can fail together. It is less frequent than the first
story.

**Independent Test**: merge a pull request and see the result of main for the merged commit.

**Acceptance Scenarios**:

1. **Given** a commit that reaches main, **When** it arrives, **Then** the suite runs on it on the three platforms and
   the result stays attached to that commit.
2. **Given** a result that may have come from a temporary failure of the service, **When** the maintainer asks for a
   new run, **Then** it can be repeated without a new commit.

### Edge Cases

- **A platform is unavailable or its preparation fails**: its result is a failure or stays unfinished. It is never
  shown as passed.
- **No test is found**: the run is a failure, not a success with zero tests.
- **A test hangs**: the run is stopped after a limit and is shown as failed.
- **A new commit arrives while the previous one is being tested**: the older run may be cancelled; the result shown is
  that of the newest commit.
- **A pull request from a copy of the repository made by someone else**: the tests run without access to secrets and
  without permission to change the repository.
- **The machine has no Git identity, or has settings different from those of the maintainer**: the tests do not depend
  on personal configuration.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The whole suite MUST run automatically when a pull request to main is opened or updated, and when a
  commit reaches main.
- **FR-002**: Each run MUST cover Windows, Linux and macOS, each with the oldest supported Python version and the
  newest stable one.
- **FR-003**: The pull request MUST show a separate result for each combination, named so that the platform and the
  Python version can be recognised.
- **FR-004**: A failure in one combination MUST NOT stop the others, and MUST make the overall result a failure.
- **FR-005**: A combination that did not run, was interrupted, or found no tests MUST NOT be shown as passed. A skipped
  test MUST be visible in the output as not run.
- **FR-006**: The output of a run MUST identify the failed test, its message, and the versions of the system, Python and
  Git that were used.
- **FR-007**: A run MUST have a time limit, after which it fails.
- **FR-008**: Runs MUST have only permission to read the repository and MUST NOT use secrets.
- **FR-009**: The maintainer MUST be able to repeat a run without a new commit.
- **FR-010**: Failures found on Linux or macOS in the tool or its tests MUST be corrected in this work, without
  removing, skipping or weakening a check. One that cannot be corrected here MUST be recorded in the backlog and stated
  in the README as a limit.
- **FR-011**: The README MUST state the platforms and Python versions on which the suite passes, and that hosting
  services are still not exercised. It MUST NOT claim a platform before its suite has passed.
- **FR-012**: The files that define the runs MUST NOT be copied into the repositories that install the extension.
- **FR-013**: The suite MUST still be run by hand with the same command as today, on any of the platforms, without the
  hosting service.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of the pull requests to main opened after this work show a result for each of the three platforms
  before they are merged.
- **SC-002**: The same number of tests runs on the three platforms, and it equals the number of tests in the suite.
- **SC-003**: The maintainer knows the result on all the platforms within 10 minutes of the update, when the service
  has machines available.
- **SC-004**: The maintainer performs no manual step to obtain the results.
- **SC-005**: A failure introduced on purpose, affecting one platform only, is shown as a failure of that platform
  alone.
- **SC-006**: The suite passes on the three platforms in five runs in a row on the same commit, so that a failure can be
  trusted.

## Assumptions

- The repository is public on GitHub and its automatic runs are available at no cost for it.
- The tests keep using local throwaway repositories. Real hosting (B01) and GitHub pull requests in `ship` (B02) are out
  of scope.
- The Spec Kit commands and hooks (B04, B05), and the tests of child repositories (B03), are out of scope.
- Preventing a merge while a result is a failure is a setting of the repository that only its owner changes. This work
  makes it possible and recommends it, but does not depend on it.
- The Git version is the one each platform offers. The declared minimum (2.34) is not proven by this work, and the
  README says so.
- The available Ubuntu machine is not needed. Results must not depend on a private machine.
- This does not change the rule that the core uses no hosting service (Principle VI): only the development of the
  project uses it.
