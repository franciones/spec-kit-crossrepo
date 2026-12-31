# Feature Specification: Finished changes stay integrated after later releases

**Feature Branch**: `001-keep-changes-integrated`

**Created**: 2026-12-31

**Status**: Draft

**Input**: User description: "A finished change must stay integrated after later releases. Today, when a later version
reaches main of the meta-repository, a change that was already integrated goes back to 'merged, not tagged' and, once
the later version is tagged, to 'released' with the later version, waiting for its child repositories again, and
`status` suggests `ship`. The state of a merged change must be tied to the version that change was released as,
computed from Git (no new recorded state), and a child that later adopts a newer version still counts as having adopted
the change." (backlog item B24)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A finished change stays finished (Priority: P1)

A person who coordinates changes finishes one, and later another change is released. When they look at the open
changes, the finished one is not there, and nobody is asked to do its work again.

**Why this priority**: today every release after the first one reopens finished changes, so the list of open changes
stops being trustworthy.

**Independent Test**: take a change to integrated, publish a later version and check the state of the first change.

**Acceptance Scenarios**:

1. **Given** a change integrated with version 1.1.0, **When** version 1.2.0 reaches main and is not tagged yet,
   **Then** `status` does not list the change as open, and `status <change>` shows it as integrated.
2. **Given** the same change, **When** 1.2.0 is also tagged and no child has adopted it, **Then** the change is still
   integrated.
3. **Given** the same change, **When** the person runs `ship` for it, **Then** the command says it is integrated
   already and neither offers nor makes any tag, commit or push.

---

### User Story 2 - A newer version counts as adopted (Priority: P2)

A child repository moves to a later release, which contains everything the earlier change delivered. The earlier
change counts that repository as done.

**Why this priority**: without it, a child that keeps itself up to date would reopen the changes it took part in, or
keep them open forever.

**Independent Test**: release a change, move a child's main straight to a later version, and check the change.

**Acceptance Scenarios**:

1. **Given** a change integrated with 1.1.0, **When** one child's main moves to 1.2.0 and the other stays on 1.1.0,
   **Then** the change is still integrated.
2. **Given** a change released as 1.1.0 that one child has not adopted, **When** that child's main goes straight from
   1.0.0 to 1.2.0, **Then** the child counts as having adopted the change.
3. **Given** a change released as 1.9.0, **When** a child's main declares 1.10.0, **Then** the child counts as having
   adopted the change.

---

### User Story 3 - An unfinished change keeps its own version (Priority: P3)

A change was released but a child has not adopted it yet, and a later version is released meanwhile. The person still
sees the version the change was released as, and exactly who is missing.

**Why this priority**: the change is really open, but showing the wrong version leads to the wrong next step.

**Independent Test**: release a change, leave one child behind, release a later version, then check `status` and the
preview of `ship`.

**Acceptance Scenarios**:

1. **Given** a change released as 1.1.0 that only one of two children adopted, **When** 1.2.0 is released, **Then**
   `status` shows it as released with 1.1.0, waiting only for the child that is behind.
2. **Given** the same situation, **When** the person runs `ship` for the change, **Then** the preview pins 1.1.0 in the
   child that is behind and proposes no tag.
3. **Given** a child whose working branch already declares 1.2.0 while its main is behind, **When** the person runs
   `ship` for the 1.1.0 change, **Then** the version of that child is not lowered.

### Edge Cases

- **Merged but in no release**: the change stays "merged, not tagged", and `ship` remains the next step, even when
  older releases exist.
- **Several changes in one release**: each has that release as its own, and each is integrated when its own children
  have adopted it.
- **Merged before a release that was made for another change**: the first release that contains the change is its
  release.
- **A child returns to a version older than the release**: it no longer has the change, so the change is open again and
  names that child.
- **A child's version is missing or cannot be read or compared**: the child does not count as having adopted the
  change.
- **Tags that are not releases** are ignored when looking for the release of a change.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The release of a change MUST be the lowest released version that contains the change.
- **FR-002**: The release of a change MUST be computed from the existing history and tags. No new file, field or other
  record may be added.
- **FR-003**: A version that reaches main or is tagged after the release of a change MUST NOT alter the stage of that
  change or the version shown for it.
- **FR-004**: A child MUST count as having adopted a change when its main declares the release of the change or a later
  version.
- **FR-005**: Versions MUST be compared by the numeric value of their parts, so that 1.10.0 is later than 1.9.0.
- **FR-006**: A child whose declared version is missing or cannot be read or compared MUST NOT count as having adopted
  the change.
- **FR-007**: A merged change that no release contains MUST remain "merged, not tagged", with `ship` as its next step.
- **FR-008**: `ship` on an integrated change MUST report that it is integrated and propose no action.
- **FR-009**: `ship` on a released change with children behind MUST pin the release of that change, MUST NOT propose a
  new tag, and MUST NOT lower the version a child already declares.
- **FR-010**: Changes finished before this correction MUST be shown correctly without any action by the person.

### Key Entities

- **Change**: a need recorded between repositories. Once merged it has at most one release.
- **Release**: a published version of the meta-repository. It contains every change merged up to that point.
- **Child repository**: takes part in a change and declares, on its main, the version it has adopted.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: After two further releases, 100% of the changes that were integrated, and whose children did not go back
  to an older version, are still shown as integrated.
- **SC-002**: The list of open changes contains no finished change after a later release.
- **SC-003**: The person needs zero extra steps to keep a finished change finished, or to correct those that had
  reopened.
- **SC-004**: Every acceptance scenario and edge case has an automated check through the real commands, and the
  existing checks still pass.

## Assumptions

- Releases only move forward: a later version contains everything the earlier ones contained. Undoing a delivered
  change is part of giving up a change (B09).
- The release format does not change: the tag `v<version>` with a numeric version (B18).
- Out of scope: detecting two open changes that take the same version (B12), and warning about what else a tag includes
  (B13).
- When tags cannot be fetched, the existing warning is shown and the local state is used, as today.
