# Input for the project constitution and backlog

Written at 0.2.0.dev0 to bootstrap Spec Kit in this repository. Part 1 is the material for `/speckit-constitution`:
the principles the code already follows and why. Part 2 is the backlog: what is known to be missing or unproven,
each item sized to become one `/speckit-specify`.

## Part 1: principles

### 1. State is computed from Git, never recorded by hand

A change stores only what a person decided: what is needed and from whom (`request.md`, `repos.yaml`). Pending,
proposed, sent, released, adopted and integrated are read from branches, tags and the files of each repository.
**Why:** the previous design (0.1) recorded every step as a file with its own branch and merge. It was correct and
nobody wanted to use it.

### 2. Few commands, and each one earns its place

Five commands today: `request`, `status`, `sync`, `ship`, `open`. A new command, flag or recorded file must remove
more steps from the person than it adds. Prefer making an existing command do the next ready step.

### 3. Work happens in the repository that owns it

Spec Kit commands run inside the clone of the repository that owns that part of the work. A need for another
repository is born in a child. The meta-repository only coordinates: it never holds the spec of a child.

### 4. Show first, act on `--yes`

A command that writes or pushes prints exactly what it will do and exits with code 3. It acts only with `--yes`.
It never pushes to the main branch and never merges. An agent adds `--yes` only after the person approved that
exact output.

### 5. Unknown is not success

A fact that cannot be read (no clone, failed fetch, missing file) is reported as unknown or as a warning. It never
counts as done. A failed check blocks `ship`; a skipped test is printed as not run.

### 6. Git only in the core

No hosting API. Merge or pull requests are opened only through what `git push` itself offers (push options). The
tool works the same against a bare repository on a disk.

### 7. Generic by configuration

No organization, product or host name in code, tests, examples or docs. What varies between platforms belongs in
`crossrepo.yaml`. A layout assumption that is not configurable must be stated in the README.

### 8. Small and dependency-light

Python 3.11+, standard library plus PyYAML. One module until it clearly hurts. Runs from an installed copy of the
extension without installing a package. Works on Windows, Linux and macOS.

### 9. Tested through the whole flow

Every behaviour is covered by a test that runs the real commands against throwaway repositories, from request to
integrated. A refusal is a behaviour and has its test.

### 10. Honest documentation

The README states what was tried and what was not. A limit is written down, not discovered by the user.

### 11. English

Code, messages, commands and docs are in English. Agents answer the person in the language of the specs of the
repository they are in.

## Part 2: backlog

### Not proven yet

- **B01. Real hosting.** Everything ran against local bare repositories. Not exercised: opening a merge request on
  GitLab through `merge_request.create`, pushing a tag where tags are protected, and any run against GitHub.
- **B02. GitHub pull requests.** GitHub has no push option that opens a pull request. Decide what `ship` does there
  (print the compare URL, or an optional step outside the core) without breaking principle 6.
- **B03. Tests of the child repositories.** `tests.<service>` exists in the configuration but was never run with a
  real test suite: long runs, timeouts, output size and exit codes are untested.
- **B04. Agent sessions.** The slash commands were tried by hand in one flow. There is no repeatable check that an
  agent follows the command files (preview before `--yes`, no manual push).
- **B05. Hooks across Spec Kit versions.** The optional hooks were seen working in one Spec Kit version. The
  minimum version that honours them is not established.
- **B06. Platforms.** The test suite ran on Windows only. No CI workflow exists in this repository.
  **Done** in `specs/002-test-all-platforms/`: Windows, Linux and macOS, with Python 3.11 and 3.15. Still open: the
  declared minimum Git version (2.34) was not tested.

### Gaps in behaviour

- **B07. Contract produced by a build.** `sync` copies only files. A provider that declares a directory or a build
  output under `provides` gets a note and nothing is copied.
- **B08. Consumers left out.** A change that alters a contract should warn when a service that consumes it in the
  registry is not part of the change. Designed, not implemented.
- **B09. Giving up a change.** There is no way to cancel or reject a change: the branch is deleted by hand, and a
  change already merged cannot be marked as abandoned.
- **B10. More than one provider.** `repos.yaml` supports several services under `needs`, but `request` accepts one
  `--to`, and there is no command to add a provider to an open change.
- **B11. After integration.** The clones and the meta-repository stay on the merged branches. `status` warns;
  nothing returns them to main.
- **B12. Two changes at once.** One clone per repository means one change at a time per repository. Two open changes
  also take the same next minor version. Neither case is detected.
- **B13. The tag.** `ship` tags the tip of main. If other merges landed after the change, the tag includes them
  without saying so.
- **B14. Provider counted too early.** A provider joins a change as soon as its clone is on any branch other than
  main, even with no commit on it.
- **B15. Title language.** The title and the id of a change come out in whatever language the agent picked. The
  command file should make them follow the language of the specs.
- **B16. Detection.** `detect` only counts mentions of other services in the feature files. It does not compare
  what the feature needs with the published contract; that judgement is left entirely to the agent.
- **B24. A finished change reopens.** After a later release reaches main, an integrated change goes back to "merged,
  not tagged" and then to "released" with the later version, waiting for its children again. The state of a merged
  change uses the current version of main, not the version the change was released as. Reproduced on 2026-12-31.
  **Corrected** in `specs/001-keep-changes-integrated/`.
- **B25. `open` acts without a preview.** `crossrepo open` clones at once: it prints no preview, does not exit with
  code 3 and has no `--yes`. This breaks Principle IV of the constitution. Either `open` follows the principle, or the
  constitution is amended to exempt it.

### Assumptions that are not configurable

- **B17. Registry and manifest shape.** Paths are configurable; the structure is not: `services.<key>.{repo,
  provides, consumes}`, and in each child `service`, `platform.version`, `platform.files`, `provides.<asset>`.
- **B18. Versioning.** Always the next minor; a release is always the tag `v<version>`; the version is a top-level
  `version:` line.
- **B19. Candidate reference.** The edit of the child's CI file looks for a `ref:` line and a `variables:` block,
  which is the shape of GitLab CI.
- **B20. Checks run through the shell.** Commands of `checks` and `tests` run with the platform shell, so quoting
  differs between Windows and POSIX.

### Distribution

- **B21. Updating installed copies.** The extension is copied into each repository, so every update means
  reinstalling it in all of them. No release tag, no catalog entry, no documented upgrade path.
- **B22. Messages in one language.** Command line output is English only.
- **B23. Bytecode cache in the installed copy.** Running the launcher writes `__pycache__/` inside
  `.specify/extensions/crossrepo/src/crossrepo/` of the repository that uses it. Where the repository's `.gitignore`
  does not cover it, the directory shows up as untracked after every run. The launcher (`scripts/crossrepo.py`)
  should not write bytecode (`sys.dont_write_bytecode = True` before the import), with a test that a run leaves the
  installed copy unchanged.
