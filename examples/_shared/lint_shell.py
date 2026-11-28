# Shellcheck at error severity over the tracked shell files (#1001), a lint
# suite of tests/all.sh.
#
#   uv run examples/_shared/lint_shell.py [root]
#
# shellcheck is installed, never downloaded while the check runs (Chris,
# 2026-11-24): apt locally, preinstalled on ubuntu-latest. A missing one fails
# the run. Dated research scripts under docs/research/ are excluded: they are
# records of a run, not code the repo keeps.

import pathlib
import shutil
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
EXCLUDED_PREFIX = "docs/research/"


def lint(root=REPO_ROOT, which=shutil.which, err=lambda s: print(s, file=sys.stderr)):
    """0 when every tracked shell file is clean at error severity, else 1."""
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
    files = [f for f in tracked if f and not f.startswith(EXCLUDED_PREFIX)]
    if not files:
        return 0
    return (
        1
        if subprocess.run(["shellcheck", "-S", "error", *files], cwd=root).returncode
        else 0
    )


if __name__ == "__main__":
    sys.exit(lint(pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT))
