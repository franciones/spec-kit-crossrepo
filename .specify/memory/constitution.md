# spec-kit-crossrepo Constitution

## Core Principles

### I. State Is Computed from Git

- A change MUST store only what a person decided: what is needed and from whom (`request.md`, `repos.yaml`).
- Pending, proposed, sent, released, adopted and integrated MUST be read from the branches, the tags and the files
  of each repository. They MUST NOT be recorded by hand or in a state file.

**Rationale**: the 0.1 design recorded every step as a file with its own branch and merge. It was correct and nobody
wanted to use it.

### II. Few Commands, Each Earning Its Place

- The commands are `request`, `status`, `sync`, `ship` and `open`. `detect` is the read-only helper that `request`
  starts with.
- A new command, flag or recorded file MUST remove more steps from the person than it adds, and its spec MUST show
  which steps those are.
- Making an existing command do the next ready step SHOULD be preferred over adding a command.

**Rationale**: the cost of coordination is what made the previous design fail.

### III. Work Happens in the Repository That Owns It

- Spec Kit commands MUST run inside the clone of the repository that owns that part of the work.
- A need for another repository MUST be born in a child repository.
- The meta-repository only coordinates. It MUST NOT hold the spec of a child.

**Rationale**: the people who own a repository keep its specs, plan and tasks next to its code.

### IV. Show First, Act on `--yes`

- A command that writes or pushes MUST print exactly what it will do and exit with code 3. It MUST act only with
  `--yes`.
- No command may push to the main branch or merge.
- An agent MUST add `--yes` only after the person approved that exact output.

**Rationale**: one command can touch several repositories, so the person approves the real list of effects and not a
description of it.

### V. Unknown Is Not Success

- A fact that cannot be read (no clone, failed fetch, missing file) MUST be reported as unknown or as a warning. It
  MUST NOT count as done.
- A failed check MUST block `ship`.
- A skipped test MUST be printed as not run.

**Rationale**: state is computed, so a silent gap in what was read would become a wrong state.

### VI. Git Only in the Core

- The core MUST NOT call a hosting API.
- Merge or pull requests MUST be opened only through what `git push` itself offers (push options).
- Every core behaviour MUST work the same against a bare repository on a disk.

**Rationale**: the tool stays independent of the hosting service and can be tested without one.

### VII. Generic by Configuration

- Code, tests, examples and docs MUST NOT contain the name of an organization, product or host that uses the tool.
  Naming a public tool or hosting service to document compatibility is allowed.
- What varies between platforms MUST be configured in `crossrepo.yaml`.
- A layout assumption that is not configurable MUST be stated in the README.

**Rationale**: the tool serves any group of repositories, not the one it was first tried on.

### VIII. Small and Dependency-Light

- Runtime dependencies MUST be limited to Python 3.11+, its standard library and PyYAML.
- The implementation MUST stay in one module until that clearly hurts. A plan that splits it MUST name the problem
  the split solves.
- The tool MUST run from an installed copy of the extension without installing this project as a package.
- The tool MUST work on Windows, Linux and macOS.

**Rationale**: the extension is copied into every repository that uses it, so each dependency is paid for in all of
them.

### IX. Tested Through the Whole Flow

- Every behaviour MUST be covered by a test that runs the real commands against throwaway repositories. Together the
  tests MUST cover the flow from request to integrated.
- A refusal is a behaviour and MUST have its test.

**Rationale**: the behaviour that matters lies between repositories, where a test of an isolated function does not
reach.

### X. Honest Documentation

- The README MUST state what was tried and what was not.
- A known limit MUST be written down. It MUST NOT be left for the user to discover.

**Rationale**: people let this tool push to their repositories and need to know how far it was proven.

### XI. English

- Code, messages, commands and docs MUST be in English.
- Agents MUST answer the person in the language of the specs of the repository they are in.

**Rationale**: one language for the project, and the language of the team for the conversation.

## Technical Constraints

- The minimum versions of Git, Python and Spec Kit are the ones declared in `extension.yml`. A change that needs a
  newer one MUST update that file.
- The version MUST be the same in `extension.yml`, `pyproject.toml`, `src/crossrepo/cli.py` and the status line of the README.
- Files that serve only the development of this project MUST be listed in `.extensionignore`, so that they are not
  copied into the repositories that install the extension.

## Development Workflow

- Each backlog item is specified on its own, with one `/speckit-specify`.
- A plan MUST check the change against each principle. A deviation MUST be justified in the plan; without a
  justification the plan changes.
- `python -m unittest discover -s tests` MUST pass before a change is merged. The platforms it ran on MUST be reported
  as they were, without claiming the others.
- A change of behaviour MUST update, in the same change, the README, `CHANGELOG.md` and the affected files in
  `commands/`.

## Governance

- This constitution prevails over any other practice of this repository. In a conflict, the other document or the
  code is what gets corrected, or the constitution is amended first.
- **Amendments**: an amendment is proposed as a change to this file with its reason and its effect on existing code
  and docs. It takes effect when a maintainer approves and merges it. Existing code that stops complying MUST be
  listed as follow-up work.
- **Versioning**: MAJOR for removing or redefining a principle in an incompatible way; MINOR for a new principle or
  section, or materially expanded guidance; PATCH for clarifications and wording.
- **Compliance**: every review MUST verify the change against these principles. A known violation MUST be fixed or
  recorded as a backlog item; it is not accepted in silence.

**Version**: 1.0.0 | **Ratified**: 2026-12-30 | **Last Amended**: 2026-12-30
