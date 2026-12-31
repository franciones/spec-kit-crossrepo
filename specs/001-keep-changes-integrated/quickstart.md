# Quickstart: validating the correction

**Prerequisites**: Python 3.11+, PyYAML, Git >= 2.34. From the root of this repository.

## Automated

```sh
python -m unittest discover -s tests
```

Expected: all tests pass. The new ones are listed in [plan.md](./plan.md#tests). Report the platform it ran on.

## By hand

On a platform of throwaway repositories with a change integrated as 1.1.0:

1. On main of the meta-repository, set the version to 1.2.0, commit and push. Run `crossrepo status`.
   Expected: the change is not listed.
2. Tag `v1.2.0`, push the tag, and run `crossrepo status <id>`.
   Expected: `[integrated]`, with both children adopted.
3. Run `crossrepo ship <id>`.
   Expected: `is integrated already`, exit code 0, no new tag or commit.
4. Return a child's main to 1.0.0 and run `crossrepo status`.
   Expected: `[released v1.1.0]`, waiting for that child only.

The exact outputs are in [contracts/cli.md](./contracts/cli.md).
