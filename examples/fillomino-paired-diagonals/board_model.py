# The paired diagonal fillomino as a CP-SAT model, and the proof that a board is
# unique. The fillomino rule is fillomino/generate.py's model, the pair readings
# are examples/_shared/paired_diagonal_model.py's (digit-splitting counts
# included), and the diagonals come from the board's clues as the builder walks
# them (examples/_shared/paired_diagonal_board.py).

import importlib.util
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
from paired_diagonal_model import DigitCounts, add_pair
from sudoku_kit import cpsat


def _fillomino():
    """fillomino/generate.py, loaded under its own name: this folder has a
    generate.py too."""
    path = HERE.parent / "fillomino" / "generate.py"
    spec = importlib.util.spec_from_file_location("fillomino_generate", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


fillomino = _fillomino()


def build_model(board, clues, givens=()):
    """(model, x) for the fillomino `board` (a fillomino.Board) with `givens`
    ({(row, column): digit}) and the paired diagonal rule on `clues`, a list
    of (value, cells) where `value` is the clue string and `cells` the
    diagonal's (row, column) cells. Every value must be on exactly two clues."""
    by_value = {}
    for value, cells in clues:
        by_value.setdefault(value, []).append([tuple(cell) for cell in cells])
    bad = {v: len(d) for v, d in by_value.items() if len(d) != 2}
    assert not bad, f"clue values not on exactly two clues: {bad}"
    m, x = fillomino.model(board, dict(givens))
    counts = DigitCounts(m, 1, board.cap)
    for k, (value, (a, b)) in enumerate(by_value.items()):
        add_pair(m, counts, value, [x[c] for c in a], value, [x[c] for c in b], f"p{k}")
    return m, x


def unique_solution(board, clues, givens, limit=60):
    """The board's one solution as {(row, column): digit}, or None when it has
    none or several. Raises TimeoutError on no verdict."""
    m, x = build_model(board, clues, givens)
    first, unique = cpsat.solve_unique(m, x, limit)
    return first if unique else None


def rows_of(board, solution):
    return [[solution[r, c] for c in range(board.width)] for r in range(board.height)]


def prove_recorded(board, clues, givens, grid):
    """Assert the board is unique and its one solution is `grid` (rows of
    ints)."""
    solution = unique_solution(board, clues, givens, limit=cpsat_limit())
    assert solution is not None, "the board is not uniquely solvable"
    assert rows_of(board, solution) == grid, (
        "the gen JSON's grid is not the board's solution"
    )
    return solution


def cpsat_limit():
    """Seconds a recorded board's proof may take (a shipped board is proved
    once, so this is the generous limit)."""
    return 1200
