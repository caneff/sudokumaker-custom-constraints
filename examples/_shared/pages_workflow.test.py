# The Pages workflow deploys `site/` unchanged (#1064): it runs on a push to
# main that touches site/** and by hand, uses the official Pages actions, and
# uploads `site` with no build step. Read without a YAML parser (this file's
# layout is ours to keep simple), with full-line comments dropped first and each
# match anchored to the start of its line, so a comment cannot supply a passing
# line.
#
#   uv run examples/_shared/pages_workflow.test.py

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from gate_lib import code_of

WORKFLOW = ROOT / ".github/workflows/pages.yml"


def block(text, key, indent=0):
    """The lines indented deeper than a `key:` line at `indent`, or None."""
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        if ln == " " * indent + key + ":":
            body = []
            for nxt in lines[i + 1 :]:
                if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= indent:
                    break
                body.append(nxt)
            return "\n".join(body)
    return None


def main():
    assert WORKFLOW.exists(), f"{WORKFLOW.relative_to(ROOT)} does not exist"
    code = code_of(WORKFLOW.read_text())

    on = block(code, "on")
    assert on is not None, "no top-level `on:`"
    push = block(on, "push", 2)
    assert push is not None, "no push trigger"
    assert re.search(r"branches:\s*\[\s*main\s*\]", push), "push is not limited to main"
    paths = block(push, "paths", 4)
    assert paths is not None, "push has no paths filter"
    assert [p.strip() for p in paths.splitlines() if p.strip()] == ["- site/**"], (
        f"push paths are not exactly site/**: {paths!r}"
    )
    assert re.search(r"^  workflow_dispatch:", on, re.M), "no workflow_dispatch trigger"
    assert "pull_request" not in on, "a pull request must not deploy"

    perms = block(code, "permissions")
    assert perms is not None, "no top-level permissions"
    got = sorted(p.strip() for p in perms.splitlines() if p.strip())
    assert got == ["contents: read", "id-token: write", "pages: write"], got

    conc = block(code, "concurrency")
    assert conc is not None and re.search(r"^\s*group:\s*pages\s*$", conc, re.M), (
        "no `pages` concurrency group"
    )

    for action in ("configure-pages", "upload-pages-artifact", "deploy-pages"):
        assert re.search(rf"^\s*(-\s+)?uses:\s*actions/{action}@v\d+", code, re.M), (
            f"no actions/{action}"
        )
    upload = code.split("actions/upload-pages-artifact", 1)[1]
    assert re.search(r"path:\s*site/?\s*$", upload.split("uses:")[0], re.M), (
        "upload path is not site"
    )
    assert not re.search(r"^\s*(-\s+)?run:", code, re.M), (
        "a build step crept in: the page is hand-written"
    )
    assert re.search(r"environment:\s*\n\s*name:\s*github-pages", code), (
        "deploy job has no github-pages environment"
    )

    print("pages_workflow.test.py: ok")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as e:
        print(f"FAIL: {e}")
        sys.exit(1)
