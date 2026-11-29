# The app-timing driver shared by `just time`, `just time-link` and
# count_calls.py: runs app-solve.mjs on a link (app_solve), interleaves the
# reps (run_app_solve, combine_reps), and builds the paste-ready rows and the
# two-row ship verdict (build_row, build_link_row, ship_verdict). It knows
# nothing about examples or candidate components; time_example.py resolves
# those and calls it. The row format is pinned in docs/real-app-timing.md.

import json
import pathlib
import re
import statistics
import subprocess
import sys

HERE = pathlib.Path(__file__).parent
APP_SOLVE = HERE / "app-solve.mjs"
JSON_LINE = re.compile(r"^JSON: (.+)$", re.MULTILINE)
REPS = 3
INF = float("inf")
# A link the app refuted ("Puzzle is impossible" / "This puzzle is broken"):
# a verdict with no time, since neither readout prints a "took" (ADR 0001).
# It stands in a row's ms cell where a median would.
REFUTED = "refuted"


def read_app_solve_json(stdout):
    """app-solve.mjs's JSON line, parsed. Raises when there is none."""
    m = JSON_LINE.search(stdout)
    if not m:
        raise RuntimeError(f"app-solve.mjs printed no JSON line:\n{stdout}")
    return json.loads(m.group(1))


def check_app_solve_result(link_path, data):
    """`data` back, or a loud failure naming link_path: every rep timed out
    (median null and the link not `refuted`: a refuted link has a verdict and
    no time, so a null median is no timeout), or the app version could not be
    read. The one owner of the timeout verdict: combine_reps's aggregate of
    interleaved one-rep calls, and the one-rep caller path."""
    if data["median"] is None and not data.get("refuted"):
        # Name app-solve.mjs's fixed 300s per-rep wait (solveOpen's default
        # timeoutMs in app-session.mjs) and the rep counts, so a reader learns
        # the app never finished a solve without opening the harness.
        raise RuntimeError(
            f"app-solve.mjs: {link_path}: all {data['repsRun']} reps hit the "
            f"300s per-rep timeout ({data['repsTimedOut']} timed out)"
        )
    return check_version(link_path, data)


def check_version(link_path, data):
    """`data` back, or a loud failure naming link_path when the app version
    could not be read: a row without it cannot name the build it measured."""
    if data["version"] is None:
        raise RuntimeError(
            f"app-solve.mjs could not read the app version for {link_path}"
        )
    return data


def app_solve(link_path, reps, ring_clues=False, after_logical=False):
    """Run app-solve.mjs on `link_path` and return its stdout: the one place
    the Python tools build the driver's argv (count_calls, run_app_solve).
    after_logical runs the app's logical solver to its fixpoint first. Raises
    RuntimeError naming the link when the driver exits non-zero."""
    cmd = ["node", str(APP_SOLVE), str(link_path), str(reps)]
    if ring_clues:
        cmd.append("--ring-clues")
    if after_logical:
        cmd.append("--after-logical")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"app-solve.mjs failed on {link_path}:\n"
            f"{result.stdout[-800:]}{result.stderr[-800:]}"
        )
    # The driver's busy-machine warning (#387) goes to stderr; a success must
    # not swallow it, or `just time` prints a row with no sign the box was busy.
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)
    return result.stdout


def rep_order(links, rnd):
    """The order one round times `links` in: the lead alternates by round
    (first link first in round 0), so neither always gets the colder slot."""
    return links if rnd % 2 == 0 else links[::-1]


def run_app_solve(
    baseline_link, candidate_link=None, ring_clues=False, after_logical=False
):
    """Time the links REPS times each, interleaved as docs/real-app-timing.md
    requires: every round times one rep of each link, and the lead alternates
    (baseline first in round 1) so neither always gets the colder slot. Returns
    (baseline, candidate): each combine_reps's result over that link's own reps,
    candidate None when `candidate_link` is None. A rep that times out is left
    out of its link's median, and a link whose every rep timed out raises."""
    links = [baseline_link] + ([candidate_link] if candidate_link else [])
    data = {link: [] for link in links}
    for rnd in range(REPS):
        for link in rep_order(links, rnd):
            stdout = app_solve(link, 1, ring_clues, after_logical)
            data[link].append(read_app_solve_json(stdout))
    timed = [combine_reps(link, data[link]) for link in links]
    return timed[0], (timed[1] if candidate_link else None)


def combine_reps(link_path, reps):
    """One link's {median, version, repsRun, repsTimedOut, repsRefuted, refuted}
    from its one-rep driver results, judged by check_app_solve_result: every
    rep that finished or refuted must carry the app version, and a link with
    none finished and none refuted is a timeout. A refuted rep has a verdict and
    no time. A link is `refuted` when every rep refuted it; with non-deterministic
    solve off, reps that disagree (some refuted, some timed or timed out) are a
    contradiction the row would hide, so it raises. The median is the upper
    middle, matching `median` in app-solve-lib.mjs, recomputed here because the
    driver only ever sees one rep per call."""
    finished = [r for r in reps if r["median"] is not None]
    refuted_reps = [r for r in reps if r.get("repsRefuted")]
    if refuted_reps and len(refuted_reps) != len(reps):
        raise RuntimeError(
            f"app-solve.mjs: {link_path}: reps disagree: {len(refuted_reps)} "
            f"refuted, {len(finished)} timed, "
            f"{len(reps) - len(refuted_reps) - len(finished)} timed out"
        )
    for r in finished + refuted_reps:
        check_version(link_path, r)
    settings = {r.get("logicSteps") for r in reps}
    if len(settings) > 1:
        shown = ", ".join(sorted(repr(v) for v in settings))
        raise RuntimeError(
            f"app-solve.mjs: {link_path}: reps disagree on logic steps: {shown}"
        )
    done = [r["median"] for r in finished]
    refuted = bool(refuted_reps)
    versioned = finished or refuted_reps
    data = {
        "median": statistics.median_high(done) if done else None,
        "version": versioned[0]["version"] if versioned else None,
        # The finder's "Logical steps to try before brute-forcing" setting the
        # driver pinned and read back (#1026); None when no rep read one.
        "logicSteps": settings.pop() if settings else None,
        "repsRun": len(reps),
        "repsRefuted": len(refuted_reps),
        "refuted": refuted,
        "repsTimedOut": len(reps) - len(finished) - len(refuted_reps),
        # The driver's machine-load verdict (#387): any rep read busy, and the
        # worst reading, so the pasted row can say the box was not quiet.
        "busy": any(r.get("busy") for r in reps),
        "maxLoad": max(
            (
                v
                for r in reps
                for pair in r.get("loads", [])
                for v in (pair.get("before"), pair.get("after"))
                if v is not None
            ),
            default=None,
        ),
        "loadThreshold": next(
            (r["loadThreshold"] for r in reps if "loadThreshold" in r), None
        ),
    }
    return check_app_solve_result(link_path, data)


def busy_note(*timed):
    """` (BUSY load 27.7 > 16)` when any of the timed links' reps read a busy
    machine, else ''. It goes on the pasted row's verdict cell, so a row taken
    on a loaded box says so after the terminal is gone (#387)."""
    hot = [t for t in timed if t and t.get("busy")]
    if not hot:
        return ""
    worst = max(t["maxLoad"] for t in hot if t.get("maxLoad") is not None)
    return f" (BUSY load {worst:.1f} > {hot[0]['loadThreshold']:g})"


def _row(date, version, board, baseline, candidate, ratio, verdict):
    """The one 7-column paste-ready row, shared by build_row and
    build_link_row so the two cannot drift apart."""
    return f"| {date} | {version} | {board} | {baseline} | {candidate} | {ratio} | {verdict} |"


def ratio_cell(ratio):
    """The ratio cell of a row: the one formatter build_row and build_link_row
    share. None (a 0ms baseline against a 0ms candidate) is `—`, INF is `∞`."""
    return "—" if ratio is None else "∞" if ratio == INF else f"{ratio:.2f}"


def build_row(date, version, board, baseline_ms, candidate_ms=None, note=""):
    """The paste-ready row, its verdict and its ratio. candidate_ms=None means
    byte-equal code: baseline-only row, verdict BASELINE, ratio None. PASS
    means candidate_ms <= 0.9 x baseline_ms on this row alone; the two-row
    ship rule is ship_verdict's job, and it reads the ratio returned here. A
    0ms baseline has no ratio: NO TIME when the candidate is 0ms too, FAIL
    when it is not. `note` (busy_note, "" when the box was quiet) follows the
    verdict cell, the verdict word unchanged."""
    if candidate_ms is None:
        verdict, candidate_cell, ratio = "BASELINE", "—", None
    else:
        ratio = row_ratio(baseline_ms, candidate_ms)
        verdict = "NO TIME" if ratio is None else "PASS" if ratio <= 0.9 else "FAIL"
        candidate_cell = ms_cell(candidate_ms)
    shown = (
        "—" if candidate_ms is None else ratio_shown(baseline_ms, candidate_ms, ratio)
    )
    row = _row(
        date,
        version,
        board,
        ms_cell(baseline_ms),
        candidate_cell,
        shown,
        verdict + note,
    )
    return row, verdict, ratio


def build_link_row(date, version, board, a_ms, b_ms, note):
    """`just time-link`'s paste-ready row, same columns as build_row. The
    verdict cell holds no ship verdict -- no candidate component is involved,
    so the two-row rule does not apply. With one link (b_ms None) the
    candidate and ratio cells are empty; with two, the ratio is b/a
    (row_ratio: a 0ms `a` has none, or INF). `note` (busy_note, "" when the
    box was quiet) follows the verdict cell."""
    if b_ms is None:
        b_cell, shown = "—", "—"
    else:
        b_cell = ms_cell(b_ms)
        shown = ratio_shown(a_ms, b_ms, row_ratio(a_ms, b_ms))
    return _row(date, version, board, ms_cell(a_ms), b_cell, shown, f"—{note}")


def row_ms(timed):
    """A timed link's value for a row cell: its median, or REFUTED."""
    return REFUTED if timed.get("refuted") else timed["median"]


def setting_cell(link_path, timed):
    """A row's version cell: the app version, then the finder's logical-steps
    setting the run used (`v2026.10.05-abc, logic steps: none`, #1026). That
    setting decides whether a hard board finishes, so a row that does not name
    it cannot be compared with another. Raises naming link_path when the
    driver read no setting."""
    if timed.get("logicSteps") is None:
        raise RuntimeError(
            f"app-solve.mjs could not read the logic-steps setting for {link_path}"
        )
    return f"{timed['version']}, logic steps: {timed['logicSteps']}"


def time_modes(baseline_link, candidate_link, ring_clues, labels, make_row):
    """Both modes timed, the cold row then the after-logical row
    (docs/real-app-timing.md), and what `make_row` built for each, in that
    order. `labels` is the (cold, after-logical) board-cell pair;
    `make_row(version, label, baseline_ms, candidate_ms, note)` is a row
    builder with its date bound (build_row or build_link_row), and every row
    gets the busy note and setting_cell's version cell through it. The one place the two modes are looped,
    shared by `just time` and `just time-link`."""
    built = []
    for after_logical, label in zip((False, True), labels, strict=True):
        base, cand = run_app_solve(
            baseline_link, candidate_link, ring_clues, after_logical
        )
        built.append(
            make_row(
                setting_cell(baseline_link, base),
                label,
                row_ms(base),
                row_ms(cand) if cand else None,
                busy_note(base, cand),
            )
        )
    return built


def ratio_shown(baseline_ms, candidate_ms, ratio):
    """The ratio cell: `—` when either side refuted (no time to divide by),
    else ratio_cell. The one place both row builders read."""
    return "—" if REFUTED in (baseline_ms, candidate_ms) else ratio_cell(ratio)


def ms_cell(ms):
    """A row's time cell: `<ms>ms`, or the refuted verdict, which has no time.
    A row's `*_ms` values are an int of milliseconds or the REFUTED sentinel."""
    return "refuted (no time)" if ms == REFUTED else f"{ms}ms"


def row_ratio(baseline_ms, candidate_ms):
    """One row's candidate/baseline ratio. A 0ms baseline has no ratio: None
    when the candidate is 0ms too (nothing was timed on this row), INF when it
    is not -- the app used to finish this board without searching and now does
    not, which is the regression the row exists to catch, not a free pass."""
    # A refutation has no time (docs/real-app-timing.md). Both refuted times
    # nothing. A baseline that solved the board has a solution, so a candidate
    # that refutes it dropped that solution (unsound), and a baseline that
    # refuted what the candidate now solves changed the board's answer: either
    # way the pair is a regression, never a pass.
    if REFUTED in (baseline_ms, candidate_ms):
        return None if baseline_ms == candidate_ms else INF
    if baseline_ms:
        return candidate_ms / baseline_ms
    return None if candidate_ms == 0 else INF


def ship_verdict(ratios):
    """The two-row rule (docs/real-app-timing.md): a change ships when it
    clears 0.9x on one of the two rows and stays within 1.1x on the other.
    A None ratio (see row_ratio) places no constraint, so the other row
    decides; INF is past 1.1x and sinks the change. All None means nothing
    was timed."""
    real = [r for r in ratios if r is not None]
    if not real:
        return "NO TIME"
    return "SHIP" if min(real) <= 0.9 and max(real) <= 1.1 else "NO SHIP"
