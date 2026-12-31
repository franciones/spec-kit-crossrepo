# Research: Tests on every supported platform

Facts checked on 2026-12-31.

## R1. Where to run

**Decision**: GitHub Actions, on machines hosted by GitHub, with the `-latest` labels.

**Rationale**: it is where the repository is, offers the three systems, and costs nothing for public repositories.

**Alternatives considered**: a private Ubuntu machine (no Windows or macOS, and code from strangers would run on it);
fixed system versions (would need maintenance, and "works on Linux" means the current one).

## R2. Python versions

**Decision**: 3.11 and 3.15, written explicitly.

**Rationale**: 3.11 is the declared minimum and 3.15 the newest stable. PyYAML 6.0.5 has ready packages for both on the
three systems. The versions between them are covered by the two ends.

**Consequence**: when a new Python is released, the number is changed by hand, in the workflow and in the README.

**Alternatives considered**: `3.x`, which would change version without a commit, making a pull request fail for a reason
that is not its own and the README inexact; every version from 3.11 to 3.15 (15 jobs for little gain).

**Note**: the latest 3.11 security releases have no installer for Windows or macOS, so an older 3.11 may be used there.
The run prints the exact version.

## R3. A run without tests passes on Python 3.11

**Decision**: a guard after the suite requires `Ran N tests` with N > 0, and a last line that is exactly `OK`.

**Rationale**: with no tests, `unittest` exits with 0 on 3.11, and with 5 on newer versions (observed). With
skipped tests it ends in `OK (skipped=N)` and exits with 0. The guard was tried on 3.11 and 3.13 with a suite that
passes, fails, skips and is empty: only the first is accepted.

**Details**: the output passes through a pipe, so `pipefail` is needed to keep the exit code; Windows line endings are
removed before comparing; colours are turned off.

**Alternatives considered**: a fixed number of tests (would need changing with each new test); another test runner (new
dependency).

## R4. What GitHub shows as success

**Decision**: no conditional job and no path filter.

**Rationale**: GitHub documents that a skipped job reports success, and that a workflow left out by a path filter stays
pending, which blocks a pull request if the check is required.

**Consequence**: changes of documentation also run the suite. Accepted for simplicity.

## R5. Code from strangers

**Decision**: `pull_request` with `contents: read`, no secrets, no kept credentials, actions fixed by commit.

**Rationale**: a public repository runs code sent by anyone. `pull_request_target` would run with the permissions of
the repository.

| Action | Version | Commit |
|---|---|---|
| `actions/checkout` | v7.0.1 | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `actions/setup-python` | v7.1.0 | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` |

## R6. What in the tests depends on the machine

**Decision**: correct two dependencies before the first run.

- The throwaway platform configures a check that calls `python`. Many Linux systems only have `python3`, so the suite
  would fail there by hand, although it would pass on GitHub.
- Personal Git settings, such as signing commits, can change the result. `GIT_CONFIG_GLOBAL` with the null device
  isolates them. The suite passes this way on Windows (observed). The settings of the system are kept, since the
  conversion of line endings on Windows is part of what has to work.

## R7. Duration

**Decision**: run the suite as it is and measure. If a job passes 8 minutes, run the two test classes at the same time
inside it, with the guard applied to each.

**Rationale**: on the development machine the tests take from 8 to 80 seconds each, about 5 minutes added up. The speed
of the GitHub machines is not known. Splitting before measuring could be work for nothing.
