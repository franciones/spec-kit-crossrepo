# Changelog

## 0.2.0.dev0 (unreleased)

Redesign. The protocol of 0.1 (request, response and closure files, one branch and one merge per record, evidence per
acceptance criterion, signing policies, adapters) was removed: it cost more steps than the problem deserved.

- A change is `changes/<id>/request.md` and `repos.yaml` in the meta-repository; every state is computed from Git.
- Child repositories live at `workspace/<service>` of the meta-repository, one clone each.
- Commands: `request` (in a child), `status`, `sync`, `ship`, `open` (in the meta-repository).
- `ship` pushes the work branches after showing the destinations and receiving `--yes`; it never pushes to main.
- Configuration in one file, `crossrepo.yaml`, at the root of the meta-repository.
- Fixed: a finished change was reopened by the next release. A change now belongs to the first release that contains it,
  and a child on that version or a later one has adopted it.
- `ship` leaves alone, with a warning, a child whose branch declares a version later than the one it would pin.
- `sync` refuses a version that is not numeric.
- The test suite runs on Windows, Linux and macOS, with Python 3.11 and 3.15, for every pull request and commit on main.
