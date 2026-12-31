# spec-kit-crossrepo

Changes that span Git repositories, coordinated from a **meta-repository** and its workspace of clones. A small
command line (`crossrepo`) and an extension for [Spec Kit](https://github.com/github/spec-kit).

> **Status: 0.2.0.dev0.** Early version: tried on one platform of three repositories, against local remotes only.
> The test suite passes on Windows, Linux and macOS with Python 3.11 and 3.15. Expect rough edges. MIT licensed.

## The idea

- The meta-repository holds what is shared: the registry of services, the contracts, a version.
- Each child repository is cloned once, at `workspace/<service>`, and keeps its own specs, plan and tasks. The Spec
  Kit commands always run inside the clone that owns that part of the work.
- A need for another repository is born in a child, during its own feature. It is recorded in the meta-repository as
  two small files, `changes/<id>/request.md` and `repos.yaml`.
- Nothing else is recorded. Pending, proposed, released, adopted and integrated are **computed** from Git: the
  branches of the clones, the contract in the meta-repository, its tags, the version each child declares.
- A command that writes or pushes first prints what it will do (exit code 3) and acts only with `--yes`.

## Commands

| Command | Where | What it does |
|---|---|---|
| `request` | a child clone | checks whether the feature needs another repository and records the request |
| `status` | anywhere | open changes, who is pending, the next step |
| `sync` | meta-repository | copies the contract from the provider's clone into `contracts/`, sets the candidate version, hands the contract to the other clones, runs the configured checks |
| `ship` | meta-repository | first run: checks, tests, push of every branch. After the merge: tag, pin the version in the children, push |
| `open` | meta-repository | clones child repositories into the workspace (once per repository) |

`detect` is the read-only helper `request` starts with. As a Spec Kit extension the commands are
`/speckit-crossrepo-request` and so on, and optional hooks offer `request` after `/speckit-specify` and
`/speckit-plan`, and `status` before `/speckit-implement`.

## Setup

1. Put a `crossrepo.yaml` at the root of the meta-repository ([template](templates/crossrepo.yaml)). It marks the
   root and names the checks, the tests and where a child points at a candidate version.
2. Install the extension in the meta-repository and in each child: `specify extension add --dev <this directory>`.
3. From the meta-repository: `crossrepo open <service> ...`.

## Layout it expects (all paths configurable)

- Meta-repository: `registry/services.yaml` (`services.<key>.{repo, provides, consumes}`), `platform.yaml` with a
  top-level `version:`, `contracts/<name>/`, and the release of a version is the tag `v<version>`.
- Child: `platform.yaml` with `service`, `platform.version`, `platform.files` and `provides.<asset>: [paths]`.

## Limits

- One clone per repository: a repository takes part in one change at a time, unless you switch its branch.
- Versions are numbers separated by dots (`1.2.0`); `sync` refuses any other. A change released earlier with a suffix
  (`2.0.0-rc1`) counts as released only from the next numeric release.
- Only contract files are copied by `sync`. An asset declared as a directory (a build output, migrations) is reported
  and left to the repository's own process.
- Not proven: a real GitLab or GitHub server as the remote (the tests use local repositories), Git older than the one
  on the test machines (2.56; the declared minimum is 2.34), and the hooks in other versions of Spec Kit.
- No hosting API is used. A merge request is opened only through `push_options`, where the server supports it.

## Development

```sh
python -m unittest discover -s tests
```

It needs PyYAML and Git, and works offline. Every pull request to main and every commit on main runs it on GitHub, on
Windows, Linux and macOS, with the oldest supported Python and the newest stable one
([tests.yml](.github/workflows/tests.yml)). A run without tests, or with a skipped test, is a failure. When a new Python
is released, change the version there and in the status above.

The owner of the repository can require the six checks, named `tests (<system>, <python>)`, before a merge: Settings,
Rules, a rule for main, "Require status checks to pass".
