# Build the Greatest Line timing fixtures. The four LMD boards (#1006): each saved
# SudokuPad puzzle under sudokupad/ is converted (convert_sudokupad.py),
# proved unique by CP-SAT with the setter's solution as its one answer
# (line_model.py), and written as timing-fixture-<board>.txt, which
# `just time greatest-line --board timing-fixture-<board>.txt` times.
#
# Fixtures are timing data only: never shared as puzzles, and never minted
# as short links. Each credits its setter and LMD id in its rules text.
#
# The fifth, eight-columns (#1007), is Chris's board, built from its
# geometry: no givens, and 8 vertical lines of 4 cells, in columns 0, 2, 4, 6
# on rows 0-3 and columns 1, 3, 5, 7 on rows 1-4 (0-based), as the app wrote it
# at https://sudokumaker.app/p/qHHjcNFR6w. It has no solution (CP-SAT:
# infeasible), so timing it times the app ruling every filling out.
#
#   uv run examples/greatest-line/build_fixtures.py

import json
import pathlib
import sys
from typing import NamedTuple

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))


from build_link import RULE, board_doc
from convert_sudokupad import convert
from document import NO_RING_RULES_PREFIX
from line_model import N, rows_of, unique_solution
from sm_document import assert_round_trips
from sudoku_kit.link_codec import encode_link

DOT_RULE = " If a black dot sits between two digits, one is double the other."
# The app's ratio-dot constraint, as its editor creates one, its clues added.
RATIO_TYPE = 201


class Fixture(NamedTuple):
    slug: str  # sudokupad/<slug>.json in, timing-fixture-<slug>.txt out
    setter: str  # as LMD names the setter
    lmd_id: str
    line_color: str  # the colour SudokuPad draws the rule lines in


FIXTURES = [
    Fixture("greatest-line", "Prof.Dori", "000R9F", "#9ab973ff"),
    Fixture("dorlirs-line", "marty_sears", "000RCY", "#9eb370ff"),
    Fixture("quartet", "Qodec", "000VFR", "#B5CB99"),
    Fixture("olive-garden", "marty_sears", "000V80", "#b0cf89ff"),
]


EIGHT_COLUMNS = "eight-columns"
EIGHT_COLUMNS_LINES = [[(r, c) for r in range(c % 2, c % 2 + 4)] for c in range(8)]


def build_eight_columns():
    """Chris's eight-column board's link: no givens, the lines above."""
    doc = board_doc(
        EIGHT_COLUMNS_LINES,
        {},
        comment=NO_RING_RULES_PREFIX
        + RULE
        + " Timing fixture, not for sharing: eight columns, Chris's board (#1007).",
    )
    link = encode_link(doc)
    assert_round_trips(link, doc)
    return link


def eight_columns_path():
    return HERE / f"timing-fixture-{EIGHT_COLUMNS}.txt"


def board_of(fixture):
    data = json.loads((HERE / "sudokupad" / f"{fixture.slug}.json").read_text())
    return convert(data, fixture.line_color)


def link_path(fixture):
    return HERE / f"timing-fixture-{fixture.slug}.txt"


def edge_id(a, b):
    """The app's id for the edge between orthogonal neighbours `a` and `b`
    ((row, column)): row * 2N + column of the right cell for a pair side by
    side, row * 2N + N + column for the upper cell of a pair one above the
    other (the app's getCoordsFromId, read in the recorded app)."""
    (r0, c0), (r1, c1) = sorted([a, b])
    if r0 == r1 and c1 == c0 + 1:
        return r0 * 2 * N + c1
    if c0 == c1 and r1 == r0 + 1:
        return r0 * 2 * N + N + c0
    raise ValueError(f"{a} and {b} share no edge")


def ratio_dots(dots):
    return {
        "type": RATIO_TYPE,
        "clues": [{"edge": edge_id(a, b), "value": ratio} for a, b, ratio in dots],
        "negative": [],
        "overrideNegativeDifferences": True,
    }


def comment(fixture, board):
    return (
        NO_RING_RULES_PREFIX
        + RULE
        + (DOT_RULE if board.dots else "")
        + f" Timing fixture, not for sharing: {board.title} by {fixture.setter},"
        f" Logic Masters Deutschland {fixture.lmd_id}."
    )


def build(fixture):
    """The fixture's link, after proving its board unique with the setter's
    solution as the one answer."""
    board = board_of(fixture)
    solution = unique_solution(
        board.lines, board.givens, regions=board.regions, dots=board.dots
    )
    assert solution is not None, f"{fixture.slug}: not uniquely solvable"
    assert rows_of(solution) == board.solution, f"{fixture.slug}: another solution"
    doc = board_doc(
        board.lines,
        board.givens,
        regions=board.regions,
        extra=[ratio_dots(board.dots)] if board.dots else [],
        name=board.title,
        author=fixture.setter,
        comment=comment(fixture, board),
    )
    link = encode_link(doc)
    assert_round_trips(link, doc)
    return link


if __name__ == "__main__":
    for f in FIXTURES:
        link = build(f)
        link_path(f).write_text(link + "\n")
        print(f"wrote {link_path(f).name} ({len(link)} chars)")
    link = build_eight_columns()
    eight_columns_path().write_text(link + "\n")
    print(f"wrote {eight_columns_path().name} ({len(link)} chars)")
