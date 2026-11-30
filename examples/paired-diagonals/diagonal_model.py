# The paired diagonal clue board as a CP-SAT model, on a 9x9 classic sudoku:
# the diagonal geometry the builder and the generator share, and the proof that
# a board is unique. The readings themselves are
# examples/_shared/paired_diagonal_model.py's; this file only walks the
# diagonals and posts one pair per clue value. The builder walks its own
# diagonals here, never the bundle's outer-clue helper, whose corner clues are
# wrong on a non-square board (spec #1043).

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "_shared"))
from paired_diagonal_model import DigitCounts, add_pair
from sudoku_kit.cpsat import boxes, solve_unique, sudoku_model

N = 9
DIRECTIONS = [(1, 1), (1, -1), (-1, 1), (-1, -1)]


def all_clue_slots(n=N):
    """Every place a diagonal clue can sit, as (outside, direction, cells):
    `outside` the (row, column) of the cell just outside the grid where the
    arrow stands, `direction` the (row step, column step) it points along, and
    `cells` the diagonal's cells in walking order from the arrow to the far
    edge. Each diagonal appears once per end; a corner cell's one-cell
    diagonal is reached from two outside cells."""
    slots = []
    for dr, dc in DIRECTIONS:
        for r in range(n):
            for c in range(n):
                if 0 <= r - dr < n and 0 <= c - dc < n:
                    continue  # not the first cell of a diagonal in this direction
                cells = []
                rr, cc = r, c
                while 0 <= rr < n and 0 <= cc < n:
                    cells.append((rr, cc))
                    rr, cc = rr + dr, cc + dc
                slots.append(((r - dr, c - dc), (dr, dc), cells))
    return slots


def build_model(clues, givens=()):
    """(model, x) for sudoku with `givens` ({(row, column): digit}) and the
    paired diagonal rule on `clues`, a list of (value, cells) where `value` is
    the clue string and `cells` the diagonal's (row, column) cells. Every value
    must be on exactly two clues."""
    by_value = {}
    for value, cells in clues:
        by_value.setdefault(value, []).append([tuple(cell) for cell in cells])
    bad = {v: len(d) for v, d in by_value.items() if len(d) != 2}
    assert not bad, f"clue values not on exactly two clues: {bad}"
    m, x = sudoku_model(N, boxes(N, 3, 3))
    for cell, v in dict(givens).items():
        m.Add(x[cell] == v)
    counts = DigitCounts(m, 1, N)
    for k, (value, (a, b)) in enumerate(by_value.items()):
        add_pair(m, counts, value, [x[c] for c in a], value, [x[c] for c in b], f"p{k}")
    return m, x


def unique_solution(clues, givens, limit=60):
    """The board's one solution as {(row, column): digit}, or None when it has
    none or several. Raises TimeoutError on no verdict."""
    m, x = build_model(clues, givens)
    first, unique = solve_unique(m, x, limit)
    return first if unique else None


def rows_of(solution):
    return ["".join(str(solution[r, c]) for c in range(N)) for r in range(N)]


def prove_recorded(clues, givens, grid):
    """Assert the board is unique and its one solution is `grid` (rows of
    digit strings)."""
    solution = unique_solution(clues, givens)
    assert solution is not None, "the board is not uniquely solvable"
    assert rows_of(solution) == grid, "the gen JSON's grid is not the board's solution"
    return solution
