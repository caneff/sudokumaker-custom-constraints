# Generate the Greatest Line board: a random solved grid, lines of 3 to 6 cells
# grown on it by king moves where the grid's digits keep the rule, then givens
# carved to CP-SAT minimality. A board counts only if the app's own logical
# solver finishes it (examples/_shared/bundle-logic.mjs, in Node). Seeds are
# tried until the time budget runs out; the board with the fewest givens among
# those logic finishes is written to gen.json, the board `build_link.py`
# encodes.
#
#   uv run examples/greatest-line/generate.py [--seed N] [--budget S] [--lines K] [--out gen.json]
#
# One core: every CP-SAT proof is one worker, and the logic runs in one Node
# process kept open for the run.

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


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=1, help="first seed to try")
    p.add_argument("--budget", type=float, default=600, help="seconds to search")
    p.add_argument("--lines", type=int, default=16, help="lines to place")
    p.add_argument("--out", default=HERE / "gen.json")
    args = p.parse_args()
    deadline = time.monotonic() + args.budget
    logic = Logic()
    best = None
    seed = args.seed
    while time.monotonic() < deadline:
        grid, lines, givens = make_board(seed, args.lines)
        solved = logic.finishes(lines, givens)
        print(
            f"seed {seed}: {len(lines)} lines, {len(givens)} givens, "
            + ("logic finishes" if solved else "logic stalls"),
            flush=True,
        )
        if solved and (best is None or len(givens) < len(best[3])):
            best = (seed, grid, lines, givens)
        seed += 1
    logic.close()
    if best is None:
        sys.exit(f"no board logic finishes in seeds {args.seed}..{seed - 1}")
    pathlib.Path(args.out).write_text(json.dumps(to_json(*best), indent=1) + "\n")
    print(f"best: seed {best[0]}, {len(best[3])} givens; wrote {args.out}")
