"""The whole flow on throwaway repositories: request in a child, sync and ship from the meta-repository."""

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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


class FlowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        base = Path(self.tmp.name)
        remotes = base / "remotes"
        seeds = {
            "meta": {
                "crossrepo.yaml": f"remote: \"{remotes.as_posix()}/{{repo}}.git\"\n"
                "checks:\n  platform:\n    - python -c \"import os,sys; sys.exit(os.path.exists('BROKEN'))\"\n"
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


if __name__ == "__main__":
    unittest.main()
