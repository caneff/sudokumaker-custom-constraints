# lint_shell runs shellcheck at error severity over the tracked shell files
# (#1001). Fixtures build small temp trees; a missing shellcheck is a failure,
# never a pass, and dated research scripts are the one stated exclusion.
#
#   uv run examples/_shared/lint_shell.test.py

import os
import pathlib
import subprocess
import sys
import tempfile

import lint_shell

CLEAN = "#!/bin/sh\necho ok\n"
# SC1073 and friends: a syntax error is error severity.
BROKEN = "#!/bin/sh\nif then fi\n"
# SC2086 is info severity only: below the bar.
INFO_ONLY = "#!/bin/sh\necho $1\n"


def tree(tmp, files):
    root = pathlib.Path(tmp)
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    return root


if __name__ == "__main__":
    # clean and info-only scripts pass
    with tempfile.TemporaryDirectory() as tmp:
        root = tree(tmp, {"a.sh": CLEAN, "sub/b.sh": INFO_ONLY})
        assert lint_shell.lint(root) == 0

    # an error in a tracked script fails, and shellcheck's own reason and the
    # file are printed (a bad flag or path exits non-zero too, with neither)
    with tempfile.TemporaryDirectory() as tmp:
        root = tree(tmp, {"a.sh": CLEAN, "sub/b.sh": BROKEN})
        err = []
        assert lint_shell.lint(root, err=err.append) == 1
        assert "sub/b.sh" in "".join(err) and "SC1" in "".join(err), err

    # a dated research script is excluded; an error there does not fail
    with tempfile.TemporaryDirectory() as tmp:
        root = tree(tmp, {"a.sh": CLEAN, "docs/research/2026-01-01-x/r.sh": BROKEN})
        assert lint_shell.lint(root) == 0

    # ...but an undated research folder is linted: the exclusion is the dated
    # folders alone
    with tempfile.TemporaryDirectory() as tmp:
        root = tree(tmp, {"a.sh": CLEAN, "docs/research/406-gac-demo/r.sh": BROKEN})
        assert lint_shell.lint(root) == 1

    # no tracked shell file at all is a pass
    with tempfile.TemporaryDirectory() as tmp:
        root = tree(tmp, {"readme.txt": "x\n"})
        assert lint_shell.lint(root) == 0

    # an untracked broken script is not the gate's business
    with tempfile.TemporaryDirectory() as tmp:
        root = tree(tmp, {"a.sh": CLEAN})
        (root / "u.sh").write_text(BROKEN)
        assert lint_shell.lint(root) == 0

    # a missing shellcheck fails, naming the install command
    with tempfile.TemporaryDirectory() as tmp:
        root = tree(tmp, {"a.sh": CLEAN})
        err = []
        code = lint_shell.lint(root, which=lambda _name: None, err=err.append)
        assert code == 1
        assert "sudo apt-get install shellcheck" in "".join(err), err

    # the script the gate runs: with no shellcheck on PATH it exits 1 and names
    # the install command
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run(
            [sys.executable, lint_shell.__file__],
            env={**os.environ, "PATH": tmp},
            capture_output=True,
            text=True,
        )
        assert r.returncode == 1, (r.returncode, r.stdout, r.stderr)
        assert "sudo apt-get install shellcheck" in r.stderr, r.stderr

    print("lint_shell: ok")
