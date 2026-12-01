# The Index Lines rule as a CP-SAT model, on a 9x9 classic sudoku. The
# uniqueness proof builds this one model, so the rule has one CP-SAT home
# (CODING_STANDARDS.md, "The rule has one home"). Its other homes are
# IndexLinesComponent.js and the statements in index_model.test.py and
# fixture.mjs that check the two against it.
#
# On a line of cells c1..cL, listed from the start, the digit in c_i is the
# position of digit i: x[c_{x[c_i]}] = i. An element constraint per cell says
# it, with the position as a 0-based index into the line.

from sudoku_kit.cpsat import boxes, solve_unique, sudoku_model

N = 9


def build_model(lines, givens=()):
    """(model, x) for sudoku with `givens` ({(row, column): digit}) and the
    Index Lines rule on each of `lines` (lists of (row, column) from the
    line's start). `x` maps (row, column) to its variable."""
    m, x = sudoku_model(N, boxes(N, 3, 3))
    for cell, v in dict(givens).items():
        m.Add(x[cell] == v)
    for k, line in enumerate(lines):
        cells = [x[tuple(cell)] for cell in line]
        n = len(cells)
        for i, v in enumerate(cells):
            at = m.NewIntVar(0, n - 1, f"at{k}_{i}")
            m.Add(at == v - 1)
            m.AddElement(at, cells, i + 1)
    return m, x


# CP-SAT's time limit, in seconds, for each solve of the uniqueness proof.
LIMIT = 60


def unique_solution(lines, givens):
    """The board's one solution as {(row, column): digit}, or None when it has
    none or several. Raises TimeoutError on no verdict."""
    m, x = build_model(lines, givens)
    first, unique = solve_unique(m, x, LIMIT)
    return first if unique else None


def rows_of(solution):
    return ["".join(str(solution[r, c]) for c in range(N)) for r in range(N)]


def prove_recorded(lines, givens, grid):
    """Assert the board is unique and its one solution is `grid` (rows of
    digit strings)."""
    solution = unique_solution(lines, givens)
    assert solution is not None, "the board is not uniquely solvable"
    assert rows_of(solution) == grid, "the gen JSON's grid is not the board's solution"
