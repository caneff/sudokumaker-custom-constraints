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

from build_fixtures import (
    EIGHT_COLUMNS_LINES,
    FIXTURES,
    board_of,
    build,
    build_eight_columns,
    edge_id,
    eight_columns_path,
    link_path,
)
from line_model import build_model, rows_of, unique_solution
from ortools.sat.python import cp_model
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


def test_olive_gardens_dot_is_the_apps_ratio_edge():
    # The app reads edge id e on a 9-wide board as the point
    # (x, y) = (e % 9, e // 18 + 0.5) when e % 18 < 9, else
    # (e % 9 + 0.5, e // 18 + 1), and a dot there touches the two cells
    # either side of it. The dot between R5C3 and R5C4 sits at (3, 4.5):
    # e = 4 * 18 + 3 = 75. The pair R1C1 over R2C1 meets at (0.5, 1): e = 9.
    (olive,) = [f for f in FIXTURES if f.slug == "olive-garden"]
    puzzle = decode_puzzle(link_path(olive).read_text().strip())["puzzle"]
    (dots,) = [c for c in puzzle["constraints"] if c["type"] == 201]
    assert dots["clues"] == [{"edge": 75, "value": 2}]
    assert edge_id((0, 0), (1, 0)) == 9


def test_committed_links_are_the_builders():
    for f in FIXTURES:
        link = build(f)
        committed = link_path(f).read_text().strip()
        assert committed == link, f"{link_path(f).name} is stale: rebuild it"
        comment = decode_puzzle(link)["puzzle"]["comment"]
        assert comment.startswith("Normal sudoku rules apply."), comment
        setter, lmd = CREDITS[f.slug]
        assert setter in comment and lmd in comment, comment


def test_eight_columns_is_chriss_board_and_has_no_solution():
    # The lines of https://sudokumaker.app/p/qHHjcNFR6w, decoded 2026-11-28,
    # as cell ids: no givens, and CP-SAT finds no filling at all.
    groups = [[r * 9 + c for r, c in line] for line in EIGHT_COLUMNS_LINES]
    assert sorted(groups) == sorted(
        [[c + 9 * r for r in range(c % 2, c % 2 + 4)] for c in range(8)]
    )
    assert groups[0] == [0, 9, 18, 27] and groups[1] == [10, 19, 28, 37]
    model, _ = build_model(EIGHT_COLUMNS_LINES, {})
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 60
    solver.parameters.num_workers = 1
    assert solver.Solve(model) == cp_model.INFEASIBLE
    puzzle = decode_puzzle(eight_columns_path().read_text().strip())["puzzle"]
    assert all(cell == {} for cell in puzzle["cells"]), "a fixture cell is entered"
    assert eight_columns_path().read_text().strip() == build_eight_columns(), (
        f"{eight_columns_path().name} is stale: rebuild it"
    )


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_")]
    for name, fn in tests:
        fn()
        print(f"ok {name}")
    print(f"{len(tests)} passed")
