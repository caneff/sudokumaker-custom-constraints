# The Greatest Line rule as a CP-SAT model, on a 9x9 classic sudoku. The
# generator and the uniqueness proof build this one model, so the rule has one
# CP-SAT home (CODING_STANDARDS.md, "The rule has one home"). Its other homes
# are GreatestLineComponent.js and the independent statements in
# line_model.test.py and fixture.mjs that check the two against it.
#
# A line's greatest cell G beats the sum of the two largest other cells. On a
# line of 3 or more cells "exactly one" follows, so the model posts only that
# some cell is such a G.

from itertools import combinations

from sudoku_kit.cpsat import boxes, solve_unique, sudoku_model

N = 9


def rule_holds(digits):
    """The rule on a full line of digits: some cell beats the two largest of
    the others."""
    return any(
        g > sum(sorted(digits[:i] + digits[i + 1 :])[-2:]) for i, g in enumerate(digits)
    )


def build_model(lines, givens=(), regions=None, dots=()):
    """(model, x) for sudoku with `givens` ({(row, column): digit}) and the
    Greatest Line rule on each of `lines` (lists of (row, column)). `x` maps
    (row, column) to its variable. `regions` (cell lists) replaces the 3x3
    boxes; each of `dots`, (cell, cell, ratio), says one digit of the pair is
    `ratio` times the other, a Kropki dot."""
    m, x = sudoku_model(N, boxes(N, 3, 3) if regions is None else regions)
    for cell, v in dict(givens).items():
        m.Add(x[cell] == v)
    for k, (a, b, ratio) in enumerate(dots):
        a_big = m.NewBoolVar(f"dot{k}")
        m.Add(x[a] == ratio * x[b]).OnlyEnforceIf(a_big)
        m.Add(x[b] == ratio * x[a]).OnlyEnforceIf(a_big.Not())
    for k, line in enumerate(lines):
        _post_line(m, x, [tuple(cell) for cell in line], k)
    return m, x


def _post_line(m, x, line, k):
    is_g = [m.NewBoolVar(f"g{k}_{i}") for i in range(len(line))]
    m.AddBoolOr(is_g)
    for i, g in enumerate(line):
        others = line[:i] + line[i + 1 :]
        for a, b in combinations(others, 2):
            m.Add(x[g] > x[a] + x[b]).OnlyEnforceIf(is_g[i])


def unique_solution(lines, givens, limit=60, regions=None, dots=()):
    """The board's one solution as {(row, column): digit}, or None when it has
    none or several. Raises TimeoutError on no verdict. `regions` and `dots`
    as build_model takes them."""
    m, x = build_model(lines, givens, regions, dots)
    first, unique = solve_unique(m, x, limit)
    return first if unique else None


def rows_of(solution):
    return ["".join(str(solution[r, c]) for c in range(N)) for r in range(N)]


def prove_recorded(lines, givens, grid):
    """Assert the board is unique and its one solution is `grid` (rows of
    digit strings)."""
    solution = unique_solution(lines, givens)
    assert solution is not None, "the board is not uniquely solvable"
    assert rows_of(solution) == grid, "the gen JSON's grid is not the board's solution"
    return solution
