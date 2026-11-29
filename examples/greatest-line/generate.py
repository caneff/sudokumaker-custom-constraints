# Generate the Greatest Line board: a random solved grid, lines of 3 to 6 cells
# grown on it by king moves where the grid's digits keep the rule, then givens
# carved to CP-SAT minimality. A board counts only if the app's own logical
# solver finishes it (examples/_shared/bundle-logic.mjs, in Node). Seeds are
# tried until the time budget runs out; the board with the fewest givens among
# those logic finishes is written to gen.json, the board `build_link.py`
# encodes.
#
#   uv run examples/greatest-line/generate.py [--seed N] [--budget S] [--seeds K] [--lines K] [--out gen.json]
#   uv run examples/greatest-line/generate.py --keep band --band LO HI --out FILE ...
#
# Band mode (#1036) keeps the boards the app's own search handles in LO to HI
# branch points (examples/_shared/bundle-search-count.mjs: the app's default
# solver settings, no logic steps), to find a board that takes a chosen time
# to solve. It writes every in-band board to --out, never to gen.json: the
# shipped board is swapped by hand. The default mode is unchanged.
#
# One core: every CP-SAT proof is one worker, and the logic or the search
# count runs in one Node process kept open for the run.

import argparse
import itertools
import json
import pathlib
import random
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
SHARED = HERE.parent / "_shared"
sys.path.insert(0, str(SHARED))
sys.path.insert(0, str(HERE))

from build_link import board_doc
from carve import make_grid
from line_model import N, rule_holds, unique_solution

MIN_CELLS = 3
MAX_CELLS = 6
# How many tries the line placer gets, per line wanted, before it settles for
# the lines it has.
PLACE_TRIES = 2000


def king_steps(cell):
    r, c = cell
    return [
        (r + dr, c + dc)
        for dr in (-1, 0, 1)
        for dc in (-1, 0, 1)
        if (dr, dc) != (0, 0) and 0 <= r + dr < N and 0 <= c + dc < N
    ]


def crossing(a, b):
    """The diagonal step that would cross the step a -> b, or None when a -> b
    is orthogonal."""
    if a[0] == b[0] or a[1] == b[1]:
        return None
    return frozenset({(a[0], b[1]), (b[0], a[1])})


def grow_line(rng, grid, used, diagonals):
    """One line of MIN_CELLS to MAX_CELLS free cells on which `grid` keeps the
    rule, as a king-move path that crosses no diagonal step already drawn; or
    None. A line never touches itself out of order either, so it draws as one
    clean stroke."""
    length = rng.randint(MIN_CELLS, MAX_CELLS)
    free = [(r, c) for r in range(N) for c in range(N) if (r, c) not in used]
    if not free:
        return None
    path = [rng.choice(free)]
    own = set()
    while len(path) < length:
        steps = [
            s
            for s in king_steps(path[-1])
            if s not in used
            and s not in path
            and crossing(path[-1], s) not in diagonals | own
            # adjacent only to the cell before it: no shortcut back
            and not any(p in king_steps(s) for p in path[:-1])
        ]
        if not steps:
            return None
        step = rng.choice(steps)
        if crossing(path[-1], step):
            own.add(frozenset({path[-1], step}))
        path.append(step)
    if not rule_holds([grid[cell] for cell in path]):
        return None
    return path


def place_lines(rng, grid, count):
    lines, used, diagonals = [], set(), set()
    for _ in range(count * PLACE_TRIES):
        if len(lines) == count:
            break
        line = grow_line(rng, grid, used, diagonals)
        if line is None:
            continue
        lines.append(line)
        used.update(line)
        for a, b in itertools.pairwise(line):
            if crossing(a, b):
                diagonals.add(frozenset({a, b}))
    return lines


class SearchCount:
    """The app's own search, counted: bundle-search-count.mjs in one Node
    process kept open for the whole run. A board past `cap` branch points is
    stopped there and answered `capped`."""

    def __init__(self, cap):
        self.proc = subprocess.Popen(
            ["node", str(SHARED / "bundle-search-count.mjs"), str(cap)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )

    def count(self, lines, givens):
        """{'branchPoints', 'solutions', 'capped'} for the board."""
        self.proc.stdin.write(json.dumps(board_doc(lines, givens)) + "\n")
        self.proc.stdin.flush()
        answer = self.proc.stdout.readline()
        if not answer:
            raise RuntimeError("bundle-search-count.mjs ended without an answer")
        result = json.loads(answer)
        if "error" in result:
            raise RuntimeError(f"the app's solver rejected a board: {result['error']}")
        # A board CP-SAT proved unique has one solution; an uncapped search
        # that finds another count means the component pruned a true digit.
        if not result["capped"] and result["solutions"] != 1:
            raise RuntimeError(
                f"the app's search found {result['solutions']} solutions on a unique board"
            )
        return result

    def close(self):
        self.proc.stdin.close()
        self.proc.wait()


def band_verdict(result, lo, hi):
    """'in', 'below' or 'above' for one count: a capped search stopped past
    HI, so it is above."""
    if result["capped"] or result["branchPoints"] > hi:
        return "above"
    return "in" if result["branchPoints"] >= lo else "below"


class Logic:
    """The app's logical solver, one Node process kept open for the whole run."""

    def __init__(self):
        self.proc = subprocess.Popen(
            ["node", str(SHARED / "bundle-logic.mjs")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )

    def finishes(self, lines, givens):
        """Whether logic fills every cell of the board."""
        self.proc.stdin.write(json.dumps(board_doc(lines, givens)) + "\n")
        self.proc.stdin.flush()
        answer = self.proc.stdout.readline()
        if not answer:
            raise RuntimeError("bundle-logic.mjs ended without an answer")
        result = json.loads(answer)
        if "error" in result:
            raise RuntimeError(f"the app's solver rejected a board: {result['error']}")
        return result["solved"]

    def close(self):
        self.proc.stdin.close()
        self.proc.wait()


def carve(rng, grid, lines):
    """Givens removed one at a time, in a random order, while the board stays
    unique: the result is CP-SAT minimal, since removing any one more given
    leaves several solutions (a removal that failed once fails on any subset)."""
    givens = dict(grid)
    cells = list(givens)
    rng.shuffle(cells)
    for cell in cells:
        trial = {k: v for k, v in givens.items() if k != cell}
        if unique_solution(lines, trial) is not None:
            givens = trial
    return givens


def make_board(seed, count):
    rng = random.Random(seed)
    rows = make_grid(rng, N, 3, 3)
    grid = {(r, c): rows[r][c] for r in range(N) for c in range(N)}
    lines = place_lines(rng, grid, count)
    return grid, lines, carve(rng, grid, lines)


def to_json(seed, grid, lines, givens):
    return {
        "seed": seed,
        "grid": ["".join(str(grid[r, c]) for c in range(N)) for r in range(N)],
        "lines": [[list(cell) for cell in line] for line in lines],
        "clues": sorted([r, c] for r, c in givens),
    }


def parse_args(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=1, help="first seed to try")
    p.add_argument("--budget", type=float, default=600, help="seconds to search")
    p.add_argument("--seeds", type=int, default=None, help="stop after this many seeds")
    p.add_argument("--lines", type=int, default=12, help="lines to place")
    p.add_argument(
        "--out", default=None, help="default gen.json; required in band mode"
    )
    p.add_argument(
        "--keep",
        choices=["logic", "band"],
        default="logic",
        help="logic: boards the app's logical solver finishes (default); band: boards in --band",
    )
    p.add_argument(
        "--band",
        type=int,
        nargs=2,
        metavar=("LO", "HI"),
        help="branch points, inclusive",
    )
    args = p.parse_args(argv)
    if args.keep == "band":
        if args.band is None or args.out is None:
            p.error("--keep band needs --band LO HI and an explicit --out")
        if args.band[0] > args.band[1]:
            p.error("--band LO is above HI")
    elif args.band is not None:
        p.error("--band is band mode's: add --keep band")
    args.out = pathlib.Path(args.out) if args.out else HERE / "gen.json"
    return args


def hunt_logic(args, logic, make):
    """The default mode: the logic-finishing board with the fewest givens."""
    deadline = time.monotonic() + args.budget
    best = None
    seed = args.seed
    while time.monotonic() < deadline and (
        args.seeds is None or seed - args.seed < args.seeds
    ):
        grid, lines, givens = make(seed, args.lines)
        solved = logic.finishes(lines, givens)
        print(
            f"seed {seed}: {len(lines)} lines, {len(givens)} givens, "
            + ("logic finishes" if solved else "logic stalls"),
            flush=True,
        )
        if solved and (best is None or len(givens) < len(best[3])):
            best = (seed, grid, lines, givens)
        seed += 1
    if best is None:
        sys.exit(f"no board logic finishes in seeds {args.seed}..{seed - 1}")
    args.out.write_text(json.dumps(to_json(*best), indent=1) + "\n")
    print(f"best: seed {best[0]}, {len(best[3])} givens; wrote {args.out}")


def hunt_band(args, counter, make):
    """Band mode: every board whose branch points fall in the band, one
    progress line per candidate; they are all written to --out, in seed order."""
    lo, hi = args.band
    deadline = time.monotonic() + args.budget
    kept = []
    seed = args.seed
    while time.monotonic() < deadline and (
        args.seeds is None or seed - args.seed < args.seeds
    ):
        grid, lines, givens = make(seed, args.lines)
        result = counter.count(lines, givens)
        verdict = band_verdict(result, lo, hi)
        shown = f">{hi}" if result["capped"] else str(result["branchPoints"])
        print(
            f"seed {seed}: {len(lines)} lines, {len(givens)} givens, {shown} branch points, "
            + ("in band" if verdict == "in" else f"{verdict} band"),
            flush=True,
        )
        if verdict == "in":
            kept.append(
                {
                    **to_json(seed, grid, lines, givens),
                    "branchPoints": result["branchPoints"],
                }
            )
        seed += 1
    if not kept:
        sys.exit(
            f"no board in {lo}..{hi} branch points in seeds {args.seed}..{seed - 1}"
        )
    doc = {"band": [lo, hi], "lines": args.lines, "candidates": kept}
    args.out.write_text(json.dumps(doc, indent=1) + "\n")
    print(f"{len(kept)} in band; wrote {args.out}")


def main(argv, *, logic=None, counter=None, make=make_board):
    """`logic`, `counter` and `make` are the run's three collaborators, passed
    by a test to stub them; a run builds the real ones."""
    args = parse_args(argv)
    if args.keep == "band":
        own = counter is None
        counter = counter or SearchCount(args.band[1])
        try:
            hunt_band(args, counter, make)
        finally:
            if own:
                counter.close()
    else:
        own = logic is None
        logic = logic or Logic()
        try:
            hunt_logic(args, logic, make)
        finally:
            if own:
                logic.close()


if __name__ == "__main__":
    main(sys.argv[1:])
