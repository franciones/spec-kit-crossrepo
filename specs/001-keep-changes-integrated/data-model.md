# Data model: Finished changes stay integrated after later releases

Nothing is stored. These are values computed on each run.

## Release of a change

| Value | Source |
|---|---|
| merged | `changes/<id>/repos.yaml` exists on main of the meta-repository |
| release | lowest numeric `v<version>` tag that contains that file; none when no tag does |
| version | the release; for a merged change without one, the version of main; before the merge, that of its branch |

## Child in a change

| Value | Rule |
|---|---|
| declared | `platform.version` in the working tree of the clone |
| on main | `platform.version` on `origin/main` of the clone, or on local main without a remote |
| adopted | the change has a release, both versions are numeric, and on main >= release |

A child without a clone is not adopted, as today.

## Stages of a merged change

| Stage | Condition |
|---|---|
| merged, not tagged | no release |
| released v`<release>` | has a release; a child is pending or has not adopted it |
| integrated | has a release; no child is pending; all have adopted it |

Later releases cause no transition. The only way back is from integrated to released, when a child's main returns to a
version older than the release or its version can no longer be read.
