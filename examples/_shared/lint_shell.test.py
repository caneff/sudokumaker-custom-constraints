# lint_shell runs shellcheck at error severity over the tracked shell files
# (#1001). Fixtures build small temp trees; a missing shellcheck is a failure,
# never a pass, and dated research scripts are the one stated exclusion.
#
#   uv run examples/_shared/lint_shell.test.py

import pathlib
import subprocess
import tempfile

import lint_shell

CLEAN = "#!/bin/sh\necho ok\n"
# SC1073 and friends: a syntax error is error severity.
BROKEN = "#!/bin/sh\nif then fi\n"
# SC2086 is info severity only: below the bar.
INFO_ONLY = "#!/bin/sh\nx=a\necho $x\n"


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

    # an error in a tracked script fails
    with tempfile.TemporaryDirectory() as tmp:
        root = tree(tmp, {"a.sh": CLEAN, "sub/b.sh": BROKEN})
        assert lint_shell.lint(root) == 1

    # a dated research script is excluded; an error there does not fail
    with tempfile.TemporaryDirectory() as tmp:
        root = tree(tmp, {"a.sh": CLEAN, "docs/research/2026-01-01-x/r.sh": BROKEN})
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

    print("lint_shell: ok")
