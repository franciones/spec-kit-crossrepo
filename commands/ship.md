---
description: "In the meta-repository: check everything and push the branches; after the merge, tag the release and pin it in the children"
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

The root of the meta-repository. The same command is run more than once; each time it does the next step that is ready.

## Steps

1. Run `... ship <id>` and show the output in full: the result of each check and test, and every branch, tag and destination it would push.
2. If it refuses (a check failed, a clone is on another branch, uncommitted changes), report why and stop. Never work around it, and never use `--no-tests` unless the person asks.
3. After the person approves that exact list of destinations, repeat with `--yes`.
4. Report what was pushed and the next step: the first time, the merge of the merge request of the meta-repository; the second time, the merge of the merge request of each child.
