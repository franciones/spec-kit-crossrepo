# Quickstart: validating the tests on every platform

## By hand, on any system

**Prerequisites**: Python 3.11+, PyYAML, Git. The command `python` may be missing if `python3` is used.

```sh
python3 -m unittest discover -s tests
```

Expected: `Ran 10 tests` or more, and `OK`.

## On GitHub

1. Open a pull request to main. Expected: the six checks of [contracts/checks.md](./contracts/checks.md) appear without
   any other action, and pass.
2. Open the output of each one. Expected: versions of the system, Python and Git, and the same number of tests in all.
3. Push a temporary commit with a test that fails only on macOS. Expected: the two macOS checks fail and name the test;
   the other four pass. Undo the commit.
4. Repeat the runs until there are five passing in a row on the same commit:

   ```sh
   gh run rerun <run id>
   ```

5. Merge. Expected: a run on main for the merge commit.

## Installed copy

Install the extension in a throwaway repository. Expected: no `.github/` inside `.specify/extensions/crossrepo/`.
