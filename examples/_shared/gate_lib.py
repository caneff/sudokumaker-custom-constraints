# Shared helper for tests that need to know what a `just` recipe or the seam
# runner (`tests/all.sh`) actually runs. Used by gate.test.py (check vs
# check-full), ci_workflow.test.py (the CI matrix vs check-full),
# pages_workflow.test.py (code_of only),
# recipe_discovery.test.py and seam_runner.test.py, so all of them compare
# against the same ground truth.

import functools
import json
import os
import pathlib
import shutil
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]


def code_of(text):
    """A workflow without its full-line comments."""
    return "\n".join(ln for ln in text.splitlines() if not ln.lstrip().startswith("#"))


STUB = '#!/bin/sh\necho "$(basename "$0") $*" >> "$GATE_LOG"\n'

# The stand-in for Pants. It logs like the others and answers the runner's
# three questions. Which test targets are there: what the real Pants said.
# What does a diff affect: the addresses in $GATE_PANTS_CHANGED, and a failure
# when that file is not there. Run these targets: one result line per target,
# as the real Pants prints it, but none for $GATE_PANTS_UNREPORTED.
PANTS_STUB = (
    STUB
    + """case " $* " in
  *" --changed-since="*)
    [ -r "$GATE_PANTS_CHANGED" ] || { echo "planted: no answer" >&2; exit 1; }
    cat "$GATE_PANTS_CHANGED" ;;
  *" list "*) cat "$GATE_PANTS_TARGETS" ;;
  *" test "*)
    for arg; do
      case $arg in
        -* | test | "$GATE_PANTS_UNREPORTED") ;;
        *) echo "✓ $arg succeeded in 0.00s." ;;
      esac
    done
    exit "${GATE_PANTS_TEST_STATUS:-0}" ;;
esac
"""
)

TOOLS = ("node", "npx", "uv", "uvx", "python3", "pants")

# The two root targets tests/pants_prelude.py puts under every wired suite, as
# a scratch tree's root BUILD file declares them.
ROOT_BUILD = (
    'files(name="uvproject", sources=["pyproject.toml", "uv.lock"])\n'
    'files(name="runner", sources=[".gitignore", "pants.toml", "tests/all.sh", '
    '"tests/pants_prelude.py"])\n'
)

# The shared tests that cannot run in Pants's sandbox, one per line:
# `<test file> <reason>`. An entry stays on the runner's own loop for good.
EXCEPTIONS = "tests/sandbox-exceptions.txt"


def sandbox_exceptions(root=ROOT):
    """The exception list under `root`: test file -> why it cannot run in the
    sandbox. An entry with no reason, or a file named twice, fails here."""
    listed = {}
    for line in (root / EXCEPTIONS).read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        file, _, reason = line.partition(" ")
        assert reason.strip(), f"{EXCEPTIONS}: {file} has no reason"
        assert file not in listed, f"{EXCEPTIONS}: {file} is listed twice"
        listed[file] = reason.strip()
    return listed


def pants(*args, root=ROOT, env=None):
    """The real Pants, run from `root` with its work directory outside the
    tree and removed afterwards: a test leaves no `.pants.d/` behind. `env`
    adds to the environment."""
    with tempfile.TemporaryDirectory() as workdir:
        return subprocess.run(
            ["pants", *args],
            cwd=root,
            env={**os.environ, **(env or {}), "PANTS_WORKDIR": workdir},
            capture_output=True,
            text=True,
        )


def suite_of(address):
    """The suite a test target runs, as the runner names it: the target of
    `uv run <directory>/<file>` or `node <directory>/<file>` is
    `<directory>:<file>` (tests/pants_prelude.py)."""
    directory, file = address.split(":")
    run = "uv run" if file.endswith(".py") else "node"
    return f"{run} {directory}/{file}"


@functools.cache
def pants_suites(root=ROOT):
    """The suites Pants runs in its sandbox under `root`: target address ->
    the suite, read from the real Pants. The command each target runs must
    start that suite's tool on that suite's file. A tree with no pants.toml
    has none."""
    if not (root / "pants.toml").exists():
        return {}
    r = pants("--filter-target-type=test_shell_command", "peek", "::", root=root)
    assert r.returncode == 0, f"pants peek failed in {root}:\n{r.stderr}"
    suites = {}
    for target in json.loads(r.stdout or "[]"):
        suite = suite_of(target["address"])
        tool, file = suite.rsplit(" ", 1)
        said = target["command"].split()
        assert said[-1] == file and tool.split()[0] in said, (
            f"{target['address']} runs `{target['command']}`, not {suite}"
        )
        suites[target["address"]] = suite
    return suites


@functools.cache
def pants_selectors(root=ROOT):
    """The selector targets under `root` (`<directory>:<file>.selects`,
    tests/pants_prelude.py), read from the real Pants: what the runner asks
    beside the test targets, to know which suite a diff selects by a selector
    and which has none. A tree with no pants.toml has none."""
    if not (root / "pants.toml").exists():
        return ()
    r = pants("--filter-target-type=target", "list", "::", root=root)
    assert r.returncode == 0, f"pants list failed in {root}:\n{r.stderr}"
    found = tuple(r.stdout.splitlines())
    assert all(a.endswith(".selects") for a in found), (
        f"a generic target that is no selector: {found}"
    )
    return found


def path_without(names, scratch):
    """PATH with `names` not on it. A directory that holds one of them is
    replaced by a copy in `scratch` of its other entries, as symlinks: in
    Pants's sandbox the PATH is one directory holding every tool, so dropping
    the directory would drop `bash` with the name."""
    dirs = []
    for i, d in enumerate(os.environ["PATH"].split(os.pathsep)):
        if not any(os.access(pathlib.Path(d) / n, os.X_OK) for n in names):
            dirs.append(d)
            continue
        kept = pathlib.Path(scratch) / f"path{i}"
        kept.mkdir()
        for entry in pathlib.Path(d).iterdir():
            if entry.name not in names:
                (kept / entry.name).symlink_to(entry)
        dirs.append(str(kept))
    return os.pathsep.join(dirs)


def fixture_git_env():
    """The environment for a git call in a fixture repo: the caller's `GIT_*`
    variables dropped, so an outer hook's repo never leaks in, and a fixed
    author and committer identity."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    for who in ("AUTHOR", "COMMITTER"):
        env[f"GIT_{who}_NAME"] = "fixture"
        env[f"GIT_{who}_EMAIL"] = "fixture@example.invalid"
    return env


def fixture_git(tree, *args):
    """Run `git *args` in the fixture repo `tree` under `fixture_git_env`, and
    return its stripped stdout; a failing call fails the test with git's
    stderr."""
    r = subprocess.run(
        ["git", *args],
        cwd=tree,
        env=fixture_git_env(),
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, f"git {args} failed in the fixture:\n{r.stderr}"
    return r.stdout.strip()


def run_logged(
    argv,
    root=ROOT,
    real=(),
    absent=(),
    changed=None,
    unreported="",
    runs_log=None,
    pants_status="",
    env=None,
):
    """Run `argv` from `root` with node, npx, uv, uvx, python3 and pants replaced by
    stubs that log their argv and exit 0, except the names in `real`; a name in
    `absent` is on the PATH neither as a stub nor for real. The Pants stub
    answers "what does the diff affect" with the addresses in `changed`, and
    fails that question when `changed` is None; it reports every target it is
    told to run as passed, except `unreported`. The runner's own run log
    (`SEAM_RUNS_LOG`) is `runs_log`, or a file in the scratch directory, so a
    test run never writes the developer's real one. `pants_status` makes the
    Pants stub's `test` call exit with it after reporting every target; `env`
    adds to the environment, a value of None removing the name. Returns the finished
    process and the log, one line per stubbed call, in order."""
    with tempfile.TemporaryDirectory() as tmp:
        bin_dir = pathlib.Path(tmp) / "bin"
        bin_dir.mkdir()
        targets = pathlib.Path(tmp) / "targets"
        targets.write_text("")
        affected = pathlib.Path(tmp) / "changed"
        if changed is not None:
            affected.write_text("".join(f"{a}\n" for a in changed))
        for name in TOOLS:
            if name in real or name in absent:
                continue
            if name == "pants":
                targets.write_text(
                    "".join(
                        f"{a}\n" for a in (*pants_suites(root), *pants_selectors(root))
                    )
                )
            stub = bin_dir / name
            stub.write_text(PANTS_STUB if name == "pants" else STUB)
            stub.chmod(0o755)
        log = pathlib.Path(tmp) / "log"
        log.touch()
        run_env = {
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{path_without(absent, tmp)}",
            "GATE_LOG": str(log),
            "GATE_PANTS_TARGETS": str(targets),
            "GATE_PANTS_CHANGED": str(affected),
            "GATE_PANTS_UNREPORTED": unreported,
            "GATE_PANTS_TEST_STATUS": str(pants_status or 0),
            "SEAM_RUNS_LOG": str(runs_log or pathlib.Path(tmp) / "seam-runs.jsonl"),
        }
        for name, value in (env or {}).items():
            if value is None:
                run_env.pop(name, None)
            else:
                run_env[name] = value
        r = subprocess.run(argv, cwd=root, env=run_env, capture_output=True, text=True)
        return r, log.read_text().splitlines()


def by_mechanism(log, root=ROOT):
    """Splits a log into the suites the runner's own loop ran and the suites
    it sent through Pants, each as the suite's command, in order. The
    runner's questions to Pants are not suites and are in neither."""
    loop, pants = [], []
    for line in log:
        tool, *args = line.split()
        if tool != "pants":
            loop.append(line)
        elif "test" in args:
            for address in args[args.index("test") + 1 :]:
                assert address in pants_suites(root), f"no Pants test target {address}"
                pants.append(pants_suites(root)[address])
        else:
            assert "list" in args, f"the runner calls Pants for something else: {line}"
    return loop, pants


def run_stubbed(argv, root=ROOT, real=(), **stub):
    """`run_logged`, with each suite sent through Pants read back as the
    command it runs: the suites `argv` ran, by either mechanism, in order."""
    r, log = run_logged(argv, root, real, **stub)
    loop, pants = by_mechanism(log, root)
    return r, loop + pants


def just_executable():
    just = os.environ.get("JUST") or shutil.which("just")
    assert just, "no just executable: set JUST or put just on PATH"
    return just


def commands(recipe, root=ROOT):
    """The commands `just <recipe>` runs from `root`, one string each, in order."""
    r, ran = run_stubbed(
        [just_executable(), "--justfile", str(root / "justfile"), recipe], root
    )
    assert r.returncode == 0, f"just {recipe} failed:\n{r.stdout}{r.stderr}"
    return ran


def gate_tree(tmp):
    """A scratch tree holding the gate itself -- the justfile and the seam
    runner it calls -- and no test file."""
    tree = pathlib.Path(tmp)
    shutil.copy(ROOT / "justfile", tree / "justfile")
    shutil.copytree(ROOT / "tests", tree / "tests")
    return tree


def runner_listing(*args, root=ROOT):
    """The suites `tests/all.sh --list <args>` names from `root`, in order."""
    r = subprocess.run(
        ["bash", "tests/all.sh", "--list", *args],
        cwd=root,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, f"tests/all.sh --list {args} failed:\n{r.stderr}"
    return r.stdout.splitlines()
