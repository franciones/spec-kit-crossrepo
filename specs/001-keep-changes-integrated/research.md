# Research: Finished changes stay integrated after later releases

## R1. How to find the release of a change

**Decision**: list `refs/tags/v*`, keep the numeric versions, sort them ascending, and ask one
`git cat-file --batch-check` whether each tag contains `changes/<id>/repos.yaml`. The first that does is the release.

**Rationale**: it is the test the code already applies to a single tag. It does not depend on how the change was merged
(merge commit, squash or rebase). One process answers for all tags: on Windows, 300 lookups took 0.4 s, against about
0.03 s for each separate `git show`.

**Alternatives considered**:

- `git tag --contains <commit that added the file>`: needs the right commit, which is harder to find after a squash or
  in a shallow clone.
- Recording the version in `repos.yaml`: forbidden by Principle I and FR-002, and does not correct existing changes.
- One `git show` per tag: simple, but `status` would slow down with each release.

## R2. How to compare versions

**Decision**: a version is numbers separated by dots, at least two. Compare tuples of integers, ignoring trailing
zeros, so 1.10.0 > 1.9.0 and 1.2 = 1.2.0. Anything else has no key and is never adopted or taken as a release.

**Rationale**: covers what the tool produces (next minor) without a dependency.

**Alternatives considered**: the `packaging` library (new dependency, Principle VIII); suffixes such as `-rc1` (needs
ordering rules nobody asked for; belongs to B18).

## R3. Non-numeric candidate versions

**Decision**: `sync` refuses a candidate version that is not numeric.

**Rationale**: `sync --version` accepts any text today. With R2, a change released as `2.0.0-rc1` would never be found
as released, and `ship` would try to create a tag that exists. Refusing early is clearer than failing after the merge.

**Consequence**: a platform that already released with a suffix sees those changes as released only from its next
numeric release. This is written in the README limits.

**Alternatives considered**: falling back to equality of text for such versions. It keeps the bug of this feature alive
for them and adds a second path to test.

## R4. A child that already declares a later version

**Decision**: when `ship` handles a merged change, tagged or not, and the working manifest of a child behind declares a later
version, the child is left untouched and a warning says so.

**Rationale**: pinning would lower the version (FR-009). Committing or pushing is not safe either: the later version may
be the uncommitted candidate of another change on the same branch.

**Alternatives considered**: pushing the branch without editing it. It could publish work that belongs to the other
change.

## R5. A tag that exists without the change

A change merged without its own version bump, or two changes with the same version, leads `ship` to propose a tag that
already exists, and Git refuses it. That is today's behaviour and belongs to B12. It is not changed here.
