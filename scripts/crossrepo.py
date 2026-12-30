# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6"]
# ///
"""Runs the crossrepo command line from a copy of this project, without installing it.

    python scripts/crossrepo.py --help        when PyYAML is already installed
    uv run scripts/crossrepo.py --help        uv reads the header above and provides PyYAML

This is the file the commands of the Spec Kit extension call: an installed extension is a copy of this project
under .specify/extensions/crossrepo/, and nothing else needs to be installed for it to run.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
if sys.version_info < (3, 11):
    sys.exit("crossrepo needs Python 3.11 or newer; this is " + sys.version.split()[0])
try:
    import yaml  # noqa: F401
except ImportError:
    sys.exit("crossrepo needs PyYAML: run this file with 'uv run', or install it with 'python -m pip install pyyaml'")

from crossrepo.cli import main  # noqa: E402

sys.exit(main())
