# Shellcheck at error severity over the tracked `.sh` files (#1001), a lint
# suite of tests/all.sh.
#
#   python3 examples/_shared/lint_shell.py
#
# It is not `uv run`: tests/all.sh asks Pants about every `uv run` step it
# selects, and lint must run where no Pants is installed. The module is
# standard library only.
#
# shellcheck is installed, never downloaded while the check runs (Chris,
# 2026-11-24): apt locally, preinstalled on ubuntu-latest. A missing one fails
# the run. Scripts in a dated research folder (docs/research/YYYY-MM-DD-*/)
# are excluded: they are records of a run, not code the repo keeps. A script
# in an undated research folder is linted. Only `.sh` files are found; a
# tracked script under another name is not checked.

import pathlib
import re
import shutil
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DATED_RESEARCH = re.compile(r"docs/research/\d{4}-\d{2}-\d{2}-")


def lint(root=REPO_ROOT, which=shutil.which, err=lambda s: print(s, file=sys.stderr)):
    """0 when every tracked `.sh` file is clean at error severity, else 1."""
    if which("shellcheck") is None:
        err("shellcheck is not installed: sudo apt-get install shellcheck")
        return 1
    tracked = subprocess.run(
        ["git", "ls-files", "-z", "*.sh"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\0")
    files = [f for f in tracked if f and not DATED_RESEARCH.match(f)]
    if not files:
        return 0
    run = subprocess.run(
        ["shellcheck", "-S", "error", *files], cwd=root, capture_output=True, text=True
    )
    if run.returncode:
        err(run.stdout + run.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(lint())
