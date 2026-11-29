# The four LMD timing fixtures (#1006): each converted SudokuPad puzzle has
# exactly one solution under line_model's CP-SAT model, and it is the
# solution the setter recorded, which catches a bad conversion. Each committed
# timing-fixture-*.txt is exactly what build_fixtures.py writes, so its board
# and its embedded code are the tree's.

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from build_fixtures import FIXTURES, board_of, build, link_path
from line_model import rows_of, unique_solution
from sudoku_kit.link_codec import decode_puzzle

# The setter and LMD id each fixture credits, from the ticket's table.
CREDITS = {
    "greatest-line": ("Prof.Dori", "000R9F"),
    "dorlirs-line": ("marty_sears", "000RCY"),
    "quartet": ("Qodec", "000VFR"),
    "olive-garden": ("marty_sears", "000V80"),
}


def test_each_fixture_is_unique_and_solves_to_the_setters_grid():
    assert sorted(f.slug for f in FIXTURES) == sorted(CREDITS)
    for f in FIXTURES:
        board = board_of(f)
        solution = unique_solution(
            board.lines, board.givens, regions=board.regions, dots=board.dots
        )
        assert solution is not None, f"{f.slug}: not uniquely solvable"
        assert rows_of(solution) == board.solution, f"{f.slug}: another solution"
        print(f"ok {f.slug}: unique, the setter's solution")


def test_a_wrong_dot_breaks_uniqueness():
    # Without its black dot Olive Garden is not unique, so the model reads the
    # dot (and a dot dropped in conversion would fail the test above).
    (olive,) = [f for f in FIXTURES if f.slug == "olive-garden"]
    board = board_of(olive)
    assert board.dots
    solution = unique_solution(board.lines, board.givens, regions=board.regions)
    assert solution is None, "Olive Garden is unique without its dot"


def test_committed_links_are_the_builders():
    for f in FIXTURES:
        link = build(f)
        committed = link_path(f).read_text().strip()
        assert committed == link, f"{link_path(f).name} is stale: rebuild it"
        comment = decode_puzzle(link)["puzzle"]["comment"]
        assert comment.startswith("Normal sudoku rules apply."), comment
        setter, lmd = CREDITS[f.slug]
        assert setter in comment and lmd in comment, comment


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_")]
    for name, fn in tests:
        fn()
        print(f"ok {name}")
    print(f"{len(tests)} passed")
