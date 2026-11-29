# The CP-SAT Greatest Line model against hand-built lines on one solved grid:
# legal lines accepted, rule-breaking ones rejected, the tie G == a + b
# included. Then a random sweep checks the model, and line_model's own
# `rule_holds`, against `stated`, the rule written here from the rules text,
# on lines drawn over random grids.

import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from carve import make_grid
from line_model import build_model, rule_holds
from ortools.sat.python import cp_model
from sudoku_kit.cpsat import SOLVED, solver

GRID = [
    "197523468",
    "526948713",
    "438716952",
    "319854627",
    "652397184",
    "784162539",
    "941235876",
    "275689341",
    "863471295",
]
CELLS = {(r, c): int(GRID[r][c]) for r in range(9) for c in range(9)}

# (name, line, legal): each line a king-move path on GRID, its digits after it.
HAND_LINES = [
    ("three cells, one box", [(0, 0), (0, 1), (1, 1)], True),  # 1 9 2
    ("three cells, no cell big enough", [(0, 1), (0, 2), (1, 2)], False),  # 9 7 6
    ("the tie 8 = 5 + 3", [(3, 3), (3, 4), (4, 3)], False),  # 8 5 3
    ("a repeated 1 across boxes", [(6, 2), (5, 3), (5, 4)], True),  # 1 1 6
    (
        "six cells, bare",
        [(3, 1), (4, 2), (5, 3), (4, 4), (5, 5), (4, 6)],
        True,
    ),  # 1 2 1 9 2 1
    (
        "six cells, 9 below 7 + 6",
        [(3, 1), (4, 2), (5, 3), (4, 4), (4, 5), (3, 6)],
        False,
    ),  # 1 2 1 9 7 6
]


def stated(digits):
    """Exactly one cell is greater than the sum of any two other cells."""
    winners = [
        i
        for i, g in enumerate(digits)
        if all(
            g > digits[a] + digits[b]
            for a in range(len(digits))
            for b in range(a + 1, len(digits))
            if i not in (a, b)
        )
    ]
    return len(winners) == 1


def model_accepts(grid, lines):
    """Whether the model admits `grid` under `lines`: True on a solution,
    False on a proven INFEASIBLE. Any other status (a timeout's UNKNOWN) is no
    verdict and fails the test rather than reading as a rejection."""
    m, _x = build_model(lines, grid)
    status = solver(10).Solve(m)
    if status in SOLVED:
        return True
    assert status == cp_model.INFEASIBLE, (
        f"no verdict on {lines}: {cp_model.CpSolverStatus.Name(status)}"
    )
    return False


def random_path(rng, length):
    path = [(rng.randrange(9), rng.randrange(9))]
    while len(path) < length:
        r, c = path[-1]
        steps = [
            (r + dr, c + dc)
            for dr in (-1, 0, 1)
            for dc in (-1, 0, 1)
            if 0 <= r + dr < 9 and 0 <= c + dc < 9 and (r + dr, c + dc) not in path
        ]
        if not steps:
            return None
        path.append(rng.choice(steps))
    return path


if __name__ == "__main__":
    assert model_accepts(CELLS, []), "the hand grid is not a sudoku"
    for name, line, legal in HAND_LINES:
        digits = [CELLS[cell] for cell in line]
        assert stated(digits) == legal, f"{name}: the hand verdict is wrong"
        assert model_accepts(CELLS, [line]) == legal, (
            f"{name}: the model says {not legal} on {digits}"
        )
    legal_lines = [line for _name, line, legal in HAND_LINES if legal]
    assert model_accepts(CELLS, legal_lines[:2]), "two legal lines together"
    print(f"hand lines: {len(HAND_LINES)} verdicts match")

    rng = random.Random(1005)
    seen = {True: 0, False: 0}
    for _ in range(300):
        rows = make_grid(rng, 9, 3, 3)
        grid = {(r, c): rows[r][c] for r in range(9) for c in range(9)}
        line = random_path(rng, rng.randint(3, 6))
        if line is None:
            continue
        digits = [grid[cell] for cell in line]
        want = stated(digits)
        assert rule_holds(digits) == want, f"rule_holds disagrees on {digits}"
        assert model_accepts(grid, [line]) == want, f"model disagrees on {line}"
        seen[want] += 1
    assert seen[True] and seen[False], f"the sweep missed a verdict: {seen}"
    print(f"random lines: {seen[True]} legal, {seen[False]} broken, all agree")
    print("PASS")
