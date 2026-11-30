# The CP-SAT Index Lines model against the rule as the rules text states it:
# on a line in row 1, every filling of 1..4 and some fillings past 1..4 are
# feasible exactly when the digit in cell i is the position of digit i.

import itertools
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from index_model import build_model
from sudoku_kit.cpsat import SOLVED, solver


def stated(digits):
    """The Nth cell's digit is the position along the line of digit N."""
    return all(
        1 <= d <= len(digits) and digits[d - 1] == i + 1 for i, d in enumerate(digits)
    )


def feasible(line, digits):
    m, x = build_model([line])
    for cell, d in zip(line, digits, strict=True):
        m.Add(x[cell] == d)
    return solver(10).Solve(m) in SOLVED


if __name__ == "__main__":
    line = [(0, c) for c in range(4)]
    cases = [*itertools.permutations(range(1, 5)), (1, 2, 3, 5), (5, 2, 3, 4)]
    legal = 0
    for digits in cases:
        assert feasible(line, digits) == stated(digits), digits
        legal += stated(digits)
    # The involutions of 1..4: identity, six swaps, three double swaps.
    assert legal == 10, legal
    # The witness's two 3-cycles, on a bent line: neither is legal.
    bent = [(0, 0), (1, 1), (0, 2)]
    assert not feasible(bent, (2, 3, 1)) and not feasible(bent, (3, 1, 2))
    assert feasible(bent, (3, 2, 1))
    print(f"model: {len(cases)} fillings, {legal} legal")
    print("PASS")
