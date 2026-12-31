"""The whole flow on throwaway repositories: request in a child, sync and ship from the meta-repository."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from crossrepo.cli import main  # noqa: E402

CI = "include:\n  - project: acme/meta\n    ref: v1.0.0\n    file: ci/child.yml\n\nvariables:\n  OTHER: \"1\"\n"
DRAFT = "The monthly report needs GET /entries/{month} in the ledger contract.\n\n- A client generated from the contract can call it.\n"
OPENAPI = "openapi: 3.1.0\ninfo: {title: Ledger, version: 1.0.0}\npaths:\n  /entries/{month}:\n    get: {responses: {'200': {description: ok}}}\n"


def git(cwd, *args):
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if done.returncode:
        raise AssertionError(f"git {args}: {done.stderr}")
    return done.stdout.strip()


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


class PlatformTest(unittest.TestCase):
    """A meta-repository and two children, with their remotes. Has no tests of its own."""

    def setUp(self):
        personal = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull})  # the settings of the person do not matter
        personal.start()
        self.addCleanup(personal.stop)
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        base = Path(self.tmp.name)
        remotes = base / "remotes"
        check = json.dumps(f'"{Path(sys.executable).as_posix()}" check.py')  # not every system has a command named python
        seeds = {
            "meta": {
                "check.py": "import os\nimport sys\n\nsys.exit(os.path.exists('BROKEN'))\n",
                "crossrepo.yaml": f"remote: \"{remotes.as_posix()}/{{repo}}.git\"\n"
                f"checks:\n  platform:\n    - {check}\n"
                "candidate: {file: ci.yml, marker: 'project: acme/meta', variable: META_REF}\n",
                "registry/services.yaml": "services:\n  billing: {repo: billing, consumes: [contracts/ledger]}\n"
                "  ledger: {repo: ledger, provides: [contracts/ledger]}\n",
                "platform.yaml": "# version of the platform\nversion: 1.0.0\n",
            },
            "billing": {"platform.yaml": "platform:\n  version: 1.0.0\n  files: [contracts/ledger/openapi.yaml]\nservice: billing\n", "ci.yml": CI},
            "ledger": {"platform.yaml": "platform:\n  version: 1.0.0\nservice: ledger\nprovides:\n  contracts/ledger: [api/ledger.yaml]\n", "ci.yml": CI},
        }
        for name, files in seeds.items():
            seed = base / "seed" / name
            for path, text in files.items():
                put(seed / path, text)
            git(seed, "init", "--quiet", "-b", "main")
            self.identity(seed)
            git(seed, "add", ".")
            git(seed, "commit", "--quiet", "-m", "seed")
            git(base, "clone", "--quiet", "--bare", str(seed), str(remotes / f"{name}.git"))
        self.meta = base / "meta"
        git(base, "clone", "--quiet", str(remotes / "meta.git"), str(self.meta))
        self.identity(self.meta)
        git(self.meta, "tag", "v1.0.0")
        git(self.meta, "push", "--quiet", "origin", "v1.0.0")
        self.remotes = remotes
        code, out = self.run_in(self.meta, "open", "billing", "ledger")
        self.assertEqual(code, 0, out)
        self.billing, self.ledger = self.meta / "workspace" / "billing", self.meta / "workspace" / "ledger"
        for clone in (self.billing, self.ledger):
            self.identity(clone)
        put(self.meta / ".git" / "info" / "exclude", "workspace/\n")

    def identity(self, repo):
        git(repo, "config", "user.name", "Test")
        git(repo, "config", "user.email", "test@example.invalid")

    def run_in(self, cwd, *argv):
        os.chdir(cwd)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = main(list(argv))
        return code, out.getvalue()

    def merge_in_remote(self, clone, branch):
        """What merging the merge request does on the server."""
        git(clone, "switch", "--quiet", "main")
        git(clone, "merge", "--quiet", "--no-ff", "-m", f"Merge {branch}", branch)
        git(clone, "push", "--quiet", "origin", "main")
        git(clone, "switch", "--quiet", branch)

    def start_billing(self):
        git(self.billing, "switch", "--quiet", "-c", "004-monthly-report")
        put(self.billing / "specs/004-monthly-report/spec.md", "# Monthly report\n\nReads the entries from the ledger service.\n")
        put(self.billing / "specs/004-monthly-report/crossrepo-request.md", DRAFT)
        git(self.billing, "add", ".")
        git(self.billing, "commit", "--quiet", "-m", "spec")
        return ("request", "--to", "ledger", "--title", "Entries by month", "--draft", "specs/004-monthly-report/crossrepo-request.md")

    def release_first(self):
        """Takes a change from the request to released as 1.1.0. The merge of each child is still missing."""
        self.done(self.billing, *self.start_billing(), "--yes")
        git(self.ledger, "switch", "--quiet", "-c", "007-entries-endpoint")
        put(self.ledger / "api/ledger.yaml", OPENAPI)
        git(self.ledger, "add", ".")
        git(self.ledger, "commit", "--quiet", "-m", "endpoint")
        self.done(self.meta, "sync", "001", "--yes")
        self.done(self.meta, "ship", "001", "--yes")
        self.merge_in_remote(self.meta, "001-entries-by-month")
        self.done(self.meta, "ship", "001", "--yes")

    def done(self, cwd, *argv):
        code, out = self.run_in(cwd, *argv)
        self.assertEqual(code, 0, out)
        return out

    def commit_on_main(self, repo, files):
        """Commits the files on main and pushes it, leaving the clone on the branch it was on."""
        branch = git(repo, "branch", "--show-current")
        git(repo, "switch", "--quiet", "main")
        for path, text in files.items():
            put(repo / path, text)
        git(repo, "add", *files)
        git(repo, "commit", "--quiet", "-m", "on main")
        git(repo, "push", "--quiet", "origin", "main")
        git(repo, "switch", "--quiet", branch)

    def set_child_main(self, child, version):
        """The version the main of a child declares. None removes it."""
        platform = "platform: {files: []}" if version is None else f"platform:\n  version: {version}"
        self.commit_on_main(child, {"platform.yaml": f"{platform}\nservice: {child.name}\n"})

    def release(self, version):
        """What another change does to the meta-repository: a new version on main, tagged."""
        self.commit_on_main(self.meta, {"platform.yaml": f"version: {version}\n"})
        self.tag(f"v{version}")

    def tag(self, name):
        git(self.meta, "tag", name, "main")
        git(self.meta, "push", "--quiet", "origin", name)

    def merged_change(self, change):
        """A change of both children that is on main of the meta-repository already."""
        repos = "request: {from: billing, needs: {ledger: [contracts/ledger]}}\nrepos: {billing: {branch: main}, ledger: {branch: main}}\n"
        self.commit_on_main(self.meta, {f"changes/{change}/request.md": f"# {change}\n", f"changes/{change}/repos.yaml": repos})

    def remote_refs(self):
        return {path.name: git(path, "for-each-ref") for path in self.remotes.iterdir()}


class FlowTest(PlatformTest):
    def test_whole_flow(self):
        request = self.start_billing()
        code, out = self.run_in(self.billing, "detect")
        self.assertEqual(code, 0)
        self.assertIn("ledger: 1 mention", out)
        self.assertIn("NOT PUBLISHED YET", out)

        code, out = self.run_in(self.billing, *request)
        self.assertEqual(code, 3)
        self.assertEqual(git(self.meta, "branch", "--show-current"), "main")
        code, out = self.run_in(self.billing, *request, "--yes")
        self.assertEqual(code, 0, out)
        change = "001-entries-by-month"
        self.assertEqual(git(self.meta, "branch", "--show-current"), change)
        code, out = self.run_in(self.ledger, "status")
        self.assertIn("[pending on ledger]", out)
        self.assertNotIn("warning", out)
        self.assertIn("Pending on you: 001-entries-by-month", out)

        # The provider has not started: ship can only send the request.
        code, out = self.run_in(self.meta, "ship", "001")
        self.assertEqual(code, 3)
        self.assertIn("Only the request", out)
        self.assertEqual(self.run_in(self.meta, "ship", "001", "--yes")[0], 0)
        self.assertTrue(git(self.remotes / "meta.git", "rev-parse", change))

        git(self.ledger, "switch", "--quiet", "-c", "007-entries-endpoint")
        put(self.ledger / "api/ledger.yaml", OPENAPI)
        git(self.ledger, "add", ".")
        git(self.ledger, "commit", "--quiet", "-m", "endpoint")
        code, out = self.run_in(self.meta, "sync", "001")
        self.assertEqual(code, 3)
        self.assertFalse((self.meta / "contracts/ledger/openapi.yaml").exists())
        code, out = self.run_in(self.meta, "sync", "001", "--yes")
        self.assertEqual(code, 0, out)
        self.assertEqual((self.meta / "contracts/ledger/openapi.yaml").read_bytes(), (self.ledger / "api/ledger.yaml").read_bytes())
        self.assertIn("version: 1.1.0", (self.meta / "platform.yaml").read_text())
        ci = (self.billing / "ci.yml").read_text()
        self.assertIn(f"ref: {change}", ci)
        self.assertIn(f'META_REF: "{change}"', ci)
        self.assertIn('OTHER: "1"', ci)
        self.assertIn("[contract proposed]", self.run_in(self.meta, "status", "--offline")[1])

        # A failing check blocks the push.
        put(self.meta / "BROKEN", "x")
        code, out = self.run_in(self.meta, "ship", "001", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("FAIL", out)
        (self.meta / "BROKEN").unlink()

        code, out = self.run_in(self.meta, "ship", "001")
        self.assertEqual(code, 3, out)
        self.assertNotEqual(subprocess.run(["git", "rev-parse", "--verify", "007-entries-endpoint"], cwd=self.remotes / "ledger.git", capture_output=True).returncode, 0)
        code, out = self.run_in(self.meta, "ship", "001", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn(f'META_REF: "{change}"', git(self.remotes / "ledger.git", "show", "007-entries-endpoint:ci.yml"))
        self.assertIn("[sent]", self.run_in(self.meta, "status")[1])

        self.merge_in_remote(self.meta, change)
        code, out = self.run_in(self.meta, "ship", "001")
        self.assertEqual(code, 3, out)
        self.assertIn("tag v1.1.0", out)
        code, out = self.run_in(self.meta, "ship", "001", "--yes")
        self.assertEqual(code, 0, out)
        self.assertTrue(git(self.remotes / "meta.git", "rev-parse", "v1.1.0"))
        pinned = git(self.remotes / "billing.git", "show", "004-monthly-report:ci.yml")
        self.assertIn("ref: v1.1.0", pinned)
        self.assertNotIn("META_REF", pinned)
        self.assertIn("version: 1.1.0", git(self.remotes / "billing.git", "show", "004-monthly-report:platform.yaml"))
        code, out = self.run_in(self.meta, "status", "001")
        self.assertIn("[released v1.1.0]", out)
        code, out = self.run_in(self.meta, "ship", "001")
        self.assertEqual(code, 0, out)
        self.assertIn("still has to be merged", out)

        self.merge_in_remote(self.billing, "004-monthly-report")
        self.merge_in_remote(self.ledger, "007-entries-endpoint")
        code, out = self.run_in(self.meta, "status", "001")
        self.assertIn("[integrated]", out)
        out = self.run_in(self.meta, "status")[1]
        self.assertIn("No open cross-repo change", out)
        for place in ("meta-repository", "workspace/billing", "workspace/ledger"):
            self.assertIn(f"warning: {place}: is on branch", out)
        for clone in (self.meta, self.billing, self.ledger):
            git(clone, "switch", "--quiet", "main")
            git(clone, "pull", "--quiet")
        self.assertNotIn("warning", self.run_in(self.meta, "status")[1])
        git(self.billing, "switch", "--quiet", "-c", "005-next")  # a new branch at the tip of main is not stale
        self.assertNotIn("warning", self.run_in(self.meta, "status")[1])

    def test_refusals(self):
        request = self.start_billing()
        self.assertEqual(self.run_in(self.meta, *request)[0], 1)  # only from a child
        self.assertEqual(self.run_in(self.billing, "sync", "001")[0], 1)  # only from the root
        code, out = self.run_in(self.billing, *request[:2], "billing", *request[3:])
        self.assertEqual(code, 1)
        git(self.billing, "switch", "--quiet", "main")
        code, out = self.run_in(self.billing, *request)
        self.assertEqual(code, 1)
        self.assertIn("is born on the branch of the feature", out)
        git(self.billing, "switch", "--quiet", "004-monthly-report")
        put(self.meta / "platform.yaml", "version: 9.9.9\n")
        code, out = self.run_in(self.billing, *request, "--yes")
        self.assertEqual(code, 1)
        self.assertIn("uncommitted", out)
        self.assertEqual(git(self.meta, "branch", "--show-current"), "main")


class ReleaseTest(PlatformTest):
    """A merged change belongs to the first release that contains it, whatever is released later."""

    def test_sync_refuses_a_version_that_is_not_numeric(self):
        self.done(self.billing, *self.start_billing(), "--yes")
        before = git(self.meta, "rev-parse", "HEAD")
        for extra in ([], ["--yes"]):
            code, out = self.run_in(self.meta, "sync", "001", "--version", "2.0.0-rc1", *extra)
            self.assertEqual(code, 1, out)
            self.assertIn("version '2.0.0-rc1' is not numeric (expected e.g. 1.2.0)", out)
            self.assertNotIn("candidate", out)
        self.assertEqual(git(self.meta, "rev-parse", "HEAD"), before)
        for repo in (self.meta, self.billing, self.ledger):
            self.assertEqual(git(repo, "status", "--porcelain"), "")

    def test_finished_change_stays_finished(self):
        self.release_first()
        self.merge_in_remote(self.billing, "004-monthly-report")
        self.merge_in_remote(self.ledger, "007-entries-endpoint")
        self.commit_on_main(self.meta, {"platform.yaml": "version: 1.2.0\n"})
        for tagged in (False, True):
            if tagged:
                self.tag("v1.2.0")
            self.assertIn("No open cross-repo change", self.done(self.meta, "status"))
            self.assertIn("[integrated]", self.done(self.meta, "status", "001"))
            before = self.remote_refs()
            self.assertIn("is integrated already", self.done(self.meta, "ship", "001", "--yes"))
            self.assertEqual(self.remote_refs(), before)

    def test_release_is_the_first_that_contains_the_change(self):
        self.merged_change("001-one")
        self.merged_change("002-two")
        for name in ("vendor-x", "v2-old", "v1.0.0-rc1"):  # contain the changes, but are not releases
            self.tag(name)
        self.release("1.9.0")
        self.release("1.10.0")
        out = self.done(self.meta, "status")
        self.assertIn("001-one  [released v1.9.0]", out)
        self.assertIn("002-two  [released v1.9.0]", out)

    def test_merged_change_in_no_release(self):
        self.release("1.1.0")
        self.merged_change("001-one")
        self.commit_on_main(self.meta, {"platform.yaml": "version: 1.2.0\n"})
        self.set_child_main(self.ledger, "1.3.0")
        self.assertIn("[merged, not tagged]", self.done(self.meta, "status"))
        code, out = self.run_in(self.meta, "ship", "001")
        self.assertEqual(code, 3, out)
        self.assertIn("tag v1.2.0", out)
        self.assertIn("billing: pins version 1.2.0", out)
        self.assertIn("ledger: its branch declares 1.3.0, later than 1.2.0; left untouched", out)
        self.assertNotIn("ledger: pins", out)

    def test_later_version_counts_as_adopted(self):
        self.merged_change("001-one")
        self.release("1.9.0")
        self.set_child_main(self.billing, "1.9.0")
        out = self.done(self.meta, "status")
        self.assertIn("[released v1.9.0]", out)
        self.assertIn("waiting for ledger:", out)
        self.release("1.10.0")
        self.set_child_main(self.ledger, "1.10.0")  # straight from 1.0.0
        self.assertIn("[integrated]", self.done(self.meta, "status", "001"))
        self.set_child_main(self.billing, "1.10.0")
        self.assertIn("[integrated]", self.done(self.meta, "status", "001"))

    def test_child_without_the_release_reopens_the_change(self):
        self.merged_change("001-one")
        self.release("1.1.0")
        self.set_child_main(self.billing, "1.1.0")
        self.set_child_main(self.ledger, "1.1.0")
        self.assertIn("[integrated]", self.done(self.meta, "status", "001"))
        for version in ("1.0.0", None, "next"):
            with self.subTest(version=version):
                self.set_child_main(self.ledger, version)
                out = self.done(self.meta, "status")
                self.assertIn("[released v1.1.0]", out)
                self.assertIn("waiting for ledger:", out)

    def test_unfinished_change_keeps_its_version(self):
        self.release_first()
        self.merge_in_remote(self.billing, "004-monthly-report")
        manifest = self.ledger / "platform.yaml"
        put(manifest, manifest.read_text(encoding="utf-8").replace("version: 1.1.0", "version: 1.0.0"))
        git(self.ledger, "commit", "--quiet", "-am", "not pinned")
        self.release("1.2.0")
        out = self.done(self.meta, "status")
        self.assertIn("[released v1.1.0]", out)
        self.assertIn("waiting for ledger:", out)
        code, out = self.run_in(self.meta, "ship", "001")
        self.assertEqual(code, 3, out)
        self.assertIn("ledger: pins version 1.1.0", out)
        self.assertNotIn("billing", out)
        self.assertNotIn("tag v", out)

    def test_ship_does_not_lower_the_version_of_a_child(self):
        self.release_first()
        self.release("1.2.0")
        manifest = self.ledger / "platform.yaml"
        later = manifest.read_text(encoding="utf-8").replace("version: 1.1.0", "version: 1.2.0")
        put(manifest, later)
        before = self.remote_refs()
        for committed in (False, True):
            with self.subTest(committed=committed):
                if committed:
                    git(self.ledger, "commit", "--quiet", "-am", "newer")
                head = git(self.ledger, "rev-parse", "HEAD")
                out = self.done(self.meta, "ship", "001", "--yes")
                self.assertIn("warning: ledger: its branch declares 1.2.0, later than 1.1.0; left untouched", out)
                self.assertEqual(manifest.read_text(encoding="utf-8"), later)
                self.assertEqual(git(self.ledger, "rev-parse", "HEAD"), head)
                self.assertEqual(self.remote_refs(), before)


class TemporaryTest(unittest.TestCase):
    def test_fails_on_macos_on_purpose(self):
        self.assertNotEqual(sys.platform, "darwin", "temporary: proves that a failure of one system is seen")


if __name__ == "__main__":
    unittest.main()
