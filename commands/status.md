---
description: "Show the open cross-repo changes, what each one waits for and the next step"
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

Anywhere: the root of the meta-repository or a clone under `workspace/`.

## Steps

1. Run `... status` (or `... status <id>` when the user input names a change; `--all` includes the integrated ones).
2. Report each change: stage, who is pending, the branch of each repository and the next step, as printed.
3. If the current repository is pending in a change, say that its part must be specified and implemented here, with the usual Spec Kit commands, citing the change id in the spec.
4. Do not record anything.
