# Contract: command line behaviour

Commands, flags and exit codes stay the same (0 done, 1 refused or failed, 3 preview). Only the following changes.

## `status`

| Situation | Before | After |
|---|---|---|
| Integrated as 1.1.0; main moves to 1.2.0 | `[merged, not tagged]` | not listed; `[integrated]` with an id or `--all` |
| Same, with `v1.2.0` tagged | `[released v1.2.0]` | not listed; `[integrated]` with an id or `--all` |
| Released as 1.1.0, one child behind; `v1.2.0` tagged | `[released v1.2.0]`, waiting for all behind 1.2.0 | `[released v1.1.0]`, waiting only for the child behind 1.1.0 |

## `ship <id>`

- Integrated change, whatever was released later: `<id> is integrated already.`, exit 0, nothing written.
- Released change with a child behind: the preview pins the release of the change and shows no `tag` line; exit 3.
- Child behind whose branch declares a later version, whether the change is tagged already or not; exit 0 when there is nothing else to push:

```text
  warning: <service>: its branch declares <later>, later than <release>; left untouched
```

## `sync <id> --version <text>`

A version that is not numeric is refused with exit 1, before the preview and without writing:

```text
version '<text>' is not numeric (expected e.g. 1.2.0)
```

The same applies when the version comes from the version file of the change.
