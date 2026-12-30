---
description: "In a child repository: check whether the current feature needs another repository and record the request in the meta-repository"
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

Inside `workspace/<service>` of the meta-repository, on the branch of the feature that has the need.

## Steps

1. Run `... detect`. It lists the other services the spec and the plan mention, whether their contracts are published, and the changes already open. These are signals.
2. Read the spec and the plan of the current feature and compare what they need with the published contract of each service mentioned (`contracts/<name>/` at the root of the meta-repository, two directories up). Decide whether something is missing that only the other repository can provide.
3. If nothing is missing, or an open change already covers it, say so and stop. Do not record a request "just in case".
4. Otherwise write a draft file inside the feature directory (`crossrepo-request.md`): what is needed, why, and how to tell it is met (acceptance criteria the other repository can test). Say what, not how: the implementation belongs to the other repository.
5. Run `... request --to <service> --title "<short title>" --draft <file>` and show the output to the person.
6. After approval, repeat with `--yes`. Report the change id and the next step the command printed.
