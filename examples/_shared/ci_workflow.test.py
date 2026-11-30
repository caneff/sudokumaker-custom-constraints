# CI's gate: a push or pull request runs one `narrowed` leg (`bash tests/all.sh
# --changed <base>`), and the full `check-full` coverage runs nightly as four
# legs (and by hand). This proves both without a YAML parser (this file's
# layout is ours to keep simple) and without trusting text a comment could
# supply: comment lines are dropped first, the matrix expression is evaluated
# for each event, each step's `if:` guard is read, and the Narrowed seam step's
# script is run for real against a stub `tests/all.sh` for each kind of base.
# The coverage claim is checked the way gate.test.py checks it -- by running
# each scheduled recipe through gate_lib.commands() and diffing against
# `just check-full`.
#
#   uv run examples/_shared/ci_workflow.test.py

import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).parent))

from gate_lib import commands, fixture_git_env

WORKFLOW = ROOT / ".github/workflows/ci.yml"


ZEROS = "0" * 40


def code_of(text):
    """The workflow without its full-line comments."""
    return "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))


def matrix_for(text, event):
    """The `recipe` list the matrix expression yields for an event.

    The expression is `fromJSON(<cond> && '[..]' || '[..]')`; GitHub's `&&`
    and `||` return their operands like Python's `and` and `or`, so the
    expression is evaluated as Python with the event comparisons filled in.
    """
    m = re.search(r"recipe:\s*\$\{\{\s*fromJSON\((.*)\)\s*\}\}", text)
    assert m, "ci.yml has no `recipe: ${{ fromJSON(...) }}` matrix"
    expr = re.sub(
        r"github\.event_name == '(\w+)'",
        lambda g: str(g.group(1) == event),
        m.group(1),
    )
    assert re.fullmatch(r"[\w\s()&|'\[\]\",-]*", expr), f"unreadable matrix: {expr}"
    return json.loads(eval(expr.replace("&&", " and ").replace("||", " or ")))


def job_blocks(text):
    """Map job name -> its indented body, read from the `jobs:` section.

    A job is a two-space-indented `name:` key under a top-level `jobs:`.
    Narrow on purpose (no PyYAML here): this file's layout is ours to keep.
    """
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.rstrip() == "jobs:"), None)
    assert start is not None, "ci.yml has no top-level `jobs:` section"
    blocks, name = {}, None
    for ln in lines[start + 1 :]:
        if ln and not ln.startswith(" "):
            break
        m = re.match(r"  ([A-Za-z0-9_-]+):\s*$", ln)
        if m:
            name = m.group(1)
            blocks[name] = []
        elif name:
            blocks[name].append(ln)
    return {k: "\n".join(v) for k, v in blocks.items()}


def step_lines(body):
    """Each step's `uses:`/`run:` line, with the list dash stripped."""
    out = []
    for ln in body.splitlines():
        m = re.match(r"\s*(?:- )?((?:uses|run):\s.*?)\s*$", ln)
        if m:
            out.append(m.group(1))
    return out


def steps_of(body):
    """The job's steps as dicts of `name`, `if`, `uses`, `run`, `env`, `with`.

    A step starts at a `      - ` line; a key holds its inline value, or for
    a `|` block, `env:` and `with:` the more-indented lines under it.
    """
    steps, cur, key = [], None, None
    for ln in body.splitlines():
        m = re.match(r"      - (\w+):\s*(.*)$", ln)
        if m:
            cur = {}
            steps.append(cur)
            key, cur[m.group(1)] = m.group(1), m.group(2)
            continue
        m = re.match(r"        (\w+):\s*(.*)$", ln)
        if m and cur is not None:
            key, cur[m.group(1)] = m.group(1), m.group(2)
        elif cur is not None and key and ln.startswith("          "):
            cur[key] = cur[key].removeprefix("|") + "\n" + ln[10:]
    return steps


def step(steps, name):
    found = [s for s in steps if s.get("name", "").startswith(name)]
    assert len(found) == 1, f"expected one '{name}' step, found {len(found)}"
    return found[0]


def run_narrowed(script, event, base_ref, before):
    """Run the Narrowed seam script against a stub `tests/all.sh`; the stub
    prints its argv, so what the script chose to call is the output."""
    with tempfile.TemporaryDirectory() as d:
        env = fixture_git_env()

        def git(*a):
            return subprocess.run(
                ["git", *a], cwd=d, env=env, check=True, capture_output=True, text=True
            ).stdout.strip()

        git("init", "-q")
        git("config", "user.email", "t@example.com")
        git("config", "user.name", "t")
        (pathlib.Path(d) / "tests").mkdir()
        (pathlib.Path(d) / "tests/all.sh").write_text('echo "ALL $*"\n')
        git("add", "-A")
        git("commit", "-qm", "base")
        head = git("rev-parse", "HEAD")
        git("update-ref", "refs/remotes/origin/main", head)
        env.update(BASE_REF=base_ref, BEFORE=before.replace("<HEAD>", head))
        out = subprocess.run(
            ["bash", "-c", script.replace("${{ github.event_name }}", event)],
            cwd=d,
            env=env,
            capture_output=True,
            text=True,
        )
        assert out.returncode == 0, f"{event}: {out.stderr}"
        return out.stdout, head


if __name__ == "__main__":
    raw = WORKFLOW.read_text()
    text = code_of(raw)

    # Triggers: per-change runs on push and pull_request, the full matrix on a
    # nightly cron and by hand. No full run per change (Chris, 2026-10-16).
    for trigger in ("push:", "pull_request:", "schedule:", "workflow_dispatch:"):
        assert re.search(rf"^  {trigger}", text, re.M), f"ci.yml lacks `{trigger}`"
    assert re.search(r"-\s*cron:", text), "ci.yml's schedule has no cron"

    # What each event runs: one narrowed leg per change, the full recipes else.
    for event in ("push", "pull_request"):
        assert matrix_for(text, event) == ["narrowed"], (
            f"a {event} must run only the narrowed leg, got {matrix_for(text, event)}"
        )
    recipes = matrix_for(text, "schedule")
    assert recipes == matrix_for(text, "workflow_dispatch") and recipes, (
        "a scheduled and a hand run must run the same, non-empty, full recipe list"
    )
    assert "narrowed" not in recipes, (
        "the full run is the recipes, not the narrowed leg"
    )

    # Shared setup: one steps template for every matrix leg, not one copied
    # per job. The gate job's own steps hold each setup step exactly once, and
    # no other job repeats it.
    jobs = job_blocks(text)
    assert "gate" in jobs, f"ci.yml has no `gate` job (jobs: {sorted(jobs)})"
    gate_steps = step_lines(jobs["gate"])
    other_steps = [
        ln for name, body in jobs.items() if name != "gate" for ln in step_lines(body)
    ]
    # An action step is matched by its name, not its pinned version: a routine
    # bump must not fail the test, and a copy pinned to another version in
    # another job must still be caught.
    for shared in (
        r"uses: actions/checkout@\S+",
        r"uses: actions/setup-node@\S+",
        r"run: npm ci",
        r"uses: astral-sh/setup-uv@\S+",
        r"run: uv sync",
        # The seam runner sends wired suites through Pants, and exits 2 on a
        # leg that has none installed.
        r"uses: pantsbuild/actions/init-pants@\S+",
    ):
        in_gate = [ln for ln in gate_steps if re.fullmatch(shared, ln)]
        in_others = [ln for ln in other_steps if re.fullmatch(shared, ln)]
        assert len(in_gate) == 1, (
            f"expected one shared '{shared}' step in the gate job, found {len(in_gate)}"
        )
        assert not in_others, (
            f"'{shared}' is copied into another job ({in_others}); "
            "the gate matrix is the one home"
        )

    # Every leg's Pants call uses the runner's 4 cores (#872): a job-level env
    # reaches the narrowed step and the recipe step alike. The box default in
    # pants.toml stays one core ("the gate is one core").
    job_env = re.search(r"^    env:\n((?:      \S.*\n)+)", jobs["gate"] + "\n", re.M)
    assert job_env, "the gate job has no job-level `env:` block"
    assert re.search(
        r"^      PANTS_PROCESS_EXECUTION_LOCAL_PARALLELISM: 4\s*$",
        job_env.group(1),
        re.M,
    ), (
        f"the gate job must set PANTS_PROCESS_EXECUTION_LOCAL_PARALLELISM: 4: {job_env.group(1)}"
    )
    assert re.search(
        r"^process_execution_local_parallelism = 1\s*$",
        (ROOT / "pants.toml").read_text(),
        re.M,
    ), "pants.toml must keep process_execution_local_parallelism = 1"

    steps = steps_of(jobs["gate"])
    # ...and no step overrides it, which would put that leg back on one core.
    for s in steps:
        assert "PANTS_PROCESS_EXECUTION_LOCAL_PARALLELISM" not in s.get("env", ""), (
            f"step '{s.get('name')}' overrides the job-level Pants parallelism"
        )
    # A suite run through Pants shells out to `just`, so every leg has one on PATH.
    assert step(steps, "Install just")["run"] == "uv tool install rust-just"
    # Each leg-specific step guards on its own leg.
    narrowed = step(steps, "Narrowed seam")
    assert narrowed["if"] == "matrix.recipe == 'narrowed'", narrowed["if"]
    recipe_step = step(steps, "Gate (")
    assert recipe_step["if"] == "matrix.recipe != 'narrowed'", recipe_step["if"]
    assert recipe_step["run"] == "uvx --from rust-just just ${{ matrix.recipe }}"
    # Chromium is restored from a cache keyed on the locked Playwright
    # version, downloaded only on a miss; the apt packages install every run
    # because the cache does not restore system packages (#1003).
    lock = json.loads((ROOT / "package-lock.json").read_text())
    locked = lock["packages"]["node_modules/playwright"]["version"]
    version = step(steps, "Playwright version")
    # The step is run for real: it prints the locked version, and fails
    # closed when the lockfile has no Playwright entry (an empty key would
    # restore a stale browser after an upgrade).
    with tempfile.TemporaryDirectory() as d:
        out = pathlib.Path(d) / "out"
        env = {**os.environ, "GITHUB_OUTPUT": str(out)}
        ran = subprocess.run(
            ["bash", "-e", "-c", version["run"]], cwd=ROOT, env=env, capture_output=True
        )
        assert ran.returncode == 0, ran.stderr
        assert out.read_text().strip() == f"version={locked}", out.read_text()
        (pathlib.Path(d) / "package-lock.json").write_text(json.dumps({"packages": {}}))
        out.write_text("")
        ran = subprocess.run(
            ["bash", "-e", "-c", version["run"]], cwd=d, env=env, capture_output=True
        )
        assert ran.returncode != 0, "a lockfile with no playwright entry must fail"
        assert out.read_text() == "", "no version may be written on failure"
    cache = step(steps, "Cache Chromium")
    assert re.fullmatch(r"actions/cache@\S+", cache["uses"]), cache["uses"]
    assert cache["with"].count("path: ~/.cache/ms-playwright") == 1, cache["with"]
    key = re.search(r"key: (.*)", cache["with"]).group(1)
    assert f"steps.{version['id']}.outputs.version " in key, (
        f"key lacks the version: {key}"
    )
    download = step(steps, "Download Chromium")
    assert download["run"] == "npx playwright install chromium", download["run"]
    assert download["if"].endswith(
        f"steps.{cache['id']}.outputs.cache-hit != 'true'"
    ), f"the download must run only on a cache miss: {download['if']}"
    deps = step(steps, "Install Chromium system")
    assert deps["run"] == "npx playwright install-deps chromium", deps["run"]
    assert "cache-hit" not in deps["if"], "system packages install on every run"
    for s in (version, cache, download, deps):
        for leg in ("check", "narrowed"):
            assert f"matrix.recipe == '{leg}'" in s["if"], (
                f"the {leg} leg can run app-session.test.mjs and needs Chromium"
            )
    assert not any("playwright install --with-deps" in x.get("run", "") for x in steps)
    print(f"playwright {locked}: cache key and miss-only download: ok")

    # The run log of every leg lands at one path the job uploads (#845).
    pointed = step(steps, "Point the seam run log")["run"]
    m = re.search(r'SEAM_RUNS_LOG=\$RUNNER_TEMP/(\S+?)" >> "\$GITHUB_ENV"', pointed)
    assert m, f"no step sets SEAM_RUNS_LOG through GITHUB_ENV: {pointed}"
    upload = step(steps, "Upload seam run log")
    assert upload["if"] == "always()" and "actions/upload-artifact" in upload["uses"]
    assert upload["with"].count("path: ${{ runner.temp }}/" + m.group(1)) == 1, (
        "the upload must read the path SEAM_RUNS_LOG points at"
    )
    assert "if-no-files-found" not in upload["with"], (
        "a leg that wrote no run log must warn (the default), not pass silently"
    )

    # The narrowed leg's script, run for real: the base is the PR base on a
    # pull request and `before` on a push; an all-zeros or unknown `before`
    # widens to the bare full seam and says so in the log.
    script = narrowed["run"]
    out, head = run_narrowed(script, "pull_request", "main", "")
    assert out.strip() == "ALL --changed origin/main", out
    out, head = run_narrowed(script, "push", "", "<HEAD>")
    assert out.strip() == f"ALL --changed {head}", out
    for before in (ZEROS, "1" * 40):
        out, head = run_narrowed(script, "push", "", before)
        assert out.splitlines()[-1] == "ALL ", (
            f"no usable base must run the full seam: {out}"
        )
        assert "widening to the full seam" in out, (
            f"the widening must be in the log: {out}"
        )

    # The coverage claim: the union of every matrix recipe's commands must
    # equal the set `just check-full` runs. The set difference catches a
    # command missing from the matrix (a heavy test dropped off it never runs
    # in CI) and a step check-full never runs. It cannot see a command two
    # recipes both run: the sets collapse duplicates.
    full = set(commands("check-full"))
    split = set()
    for recipe in recipes:
        split |= set(commands(recipe))

    missing = full - split
    assert not missing, f"CI matrix does not run: {sorted(missing)}"

    extra = split - full
    assert not extra, f"CI matrix runs steps check-full does not: {sorted(extra)}"

    print(f"ci_workflow.test.py: {len(recipes)} scheduled recipes cover check-full: ok")
