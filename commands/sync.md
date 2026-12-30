---
description: "In the meta-repository: bring the contract from the provider's clone and hand it to the other repositories of the change"
---

## User input

```text
$ARGUMENTS
```

You **MUST** consider the user input before proceeding (if not empty).

## Rules

- The command line decides, not you. Run it and report its output; never infer a state.
- Run it as `python .specify/extensions/crossrepo/scripts/crossrepo.py <command>` from the root of the repository you are in (`python3` where there is no `python`). One plain command, without `cd` or `&&` in front, so that a permission rule applies.
- A command that writes or pushes first prints exactly what it will do and exits with code 3. Show that to the person. Add `--yes` only after they approve that exact output.
- Never edit `changes/`, `contracts/` or a file of another repository by hand, and never run `git push` yourself: `ship` is the only path to the remote.
- Answer in the language the specs of this repository are written in.

## Where

The root of the meta-repository. Run it once the provider has the contract in its clone (after its plan is enough), and again whenever the contract changes.

## Steps

1. Run `... sync <id>` and show the output: the contract files copied into `contracts/`, the repositories that join the change, the candidate version, and the files of each clone that start pointing at the candidate.
2. After approval, repeat with `--yes`.
3. Report the result of the checks it runs. A failed check is a failure: show its output and do not continue to `ship`.
4. If it warns that a consumer does not list the contract in its manifest, tell the person: that repository must list the file to receive it.
