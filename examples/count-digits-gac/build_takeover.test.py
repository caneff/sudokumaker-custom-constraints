# The takeover boards: the quadruple gen is a unique puzzle under CP-SAT with a
# rule that bites, every committed link rebuilds byte for byte, and each
# candidate differs from its baseline by the takeover constraint alone.

import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "_shared"))

from board_kit import givens_of
from build_takeover import (
    BOARD_DIR,
    GEN,
    SPARSE,
    build,
    cells_of,
    model,
    takeover_constraint,
)
from count_test_kit import counter_for, full_givens
from sudoku_kit.link_codec import decode_puzzle
from untouched import leaves_untouched

LINKS = [
    "PUZZLE_LINK.txt",
    "quadruples/PUZZLE_LINK.txt",
    "quadruples/PUZZLE_LINK_original.txt",
]

count_solutions = counter_for(model)


def constraints_of(path):
    return decode_puzzle(path.read_text().strip())["puzzle"]["constraints"]


def check_board(gen):
    for g in gen["groups"]:
        around = [gen["grid"][r][c] for r, c in cells_of(g["corner"])]
        for digit in g["digits"]:
            assert g["digits"].count(digit) <= around.count(digit), (
                f"the circle at {g['corner']} lists a digit the solution lacks"
            )
    assert count_solutions(gen["groups"], givens_of(gen)) == 1, (
        "not unique under the CP-SAT model"
    )


def check_rule_is_enforced(gen):
    """The solution satisfies a circle, and a circle listing a digit its four
    cells lack is infeasible against that solution."""
    full = full_givens(gen)
    g = gen["groups"][0]
    assert count_solutions([g], full) == 1, "the solution breaks its own circle"
    around = {gen["grid"][r][c] for r, c in cells_of(g["corner"])}
    absent = min(set(range(1, 10)) - around)
    moved = {**g, "digits": [*g["digits"], absent]}
    assert count_solutions([moved], full) == 0, "a wrong circle is still feasible"


def check_rebuild():
    committed = [BOARD_DIR / name for name in LINKS]
    with tempfile.TemporaryDirectory() as tmp, leaves_untouched(committed) as before:
        build(pathlib.Path(tmp))
        for name in LINKS:
            assert (pathlib.Path(tmp) / name).read_bytes() == before[
                BOARD_DIR / name
            ], f"{name} does not reproduce"


def check_pairs():
    for candidate, baseline in [
        ("PUZZLE_LINK.txt", SPARSE),
        (
            "quadruples/PUZZLE_LINK.txt",
            BOARD_DIR / "quadruples" / "PUZZLE_LINK_original.txt",
        ),
    ]:
        ours = constraints_of(BOARD_DIR / candidate)
        assert ours[-1] == takeover_constraint(), f"{candidate}: takeover not last"
        assert ours[:-1] == constraints_of(baseline), (
            f"{candidate}: differs from its baseline beyond the takeover"
        )


if __name__ == "__main__":
    gen = json.loads(GEN.read_text())
    check_board(gen)
    check_rule_is_enforced(gen)
    check_rebuild()
    check_pairs()
    print("ok")
