# The SudokuPad converter, offline: each saved SudokuPad puzzle under
# sudokupad/ in, the board it describes out. Expected values are read off the
# puzzles as SudokuPad draws them (docs/research/2026-11-23-greatest-line-
# lmd-puzzles.md), never recomputed the way the converter computes them. The
# fetch from SudokuPad is not tested.

import copy
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from convert_sudokupad import convert

SAVED = HERE / "sudokupad"

# The nine 3x3 boxes, written out: box k holds the cells r, c with
# (r // 3) * 3 + c // 3 == k.
BOX_ROWS = [
    "000111222",
    "000111222",
    "000111222",
    "333444555",
    "333444555",
    "333444555",
    "666777888",
    "666777888",
    "666777888",
]


def saved(name):
    return json.loads((SAVED / f"{name}.json").read_text())


def region_rows(board):
    """The board's regions as nine strings of region indices, numbered in the
    order the regions are listed."""
    index = {cell: k for k, region in enumerate(board.regions) for cell in region}
    return ["".join(str(index[r, c]) for c in range(9)) for r in range(9)]


def test_scl_lines_are_the_olive_lines():
    board = convert(saved("greatest-line"), line_color="#9ab973ff")
    assert board.title == "The Greatest Line"
    assert len(board.lines) == 9
    # The long line, R5C1 up to R1C1, along to R1C5 and down to R3C5.
    assert board.lines[0] == [
        (4, 0), (3, 0), (2, 0), (1, 0), (0, 0),
        (0, 1), (0, 2), (0, 3), (0, 4), (1, 4), (2, 4),
    ]  # fmt: skip
    assert board.lines[1] == [(1, 1), (2, 1), (3, 1), (4, 1)]
    assert region_rows(board) == BOX_ROWS
    assert board.givens == {}
    assert board.dots == []
    assert board.solution[0] == "943216758"


def test_scl_lines_of_another_colour_are_left_out():
    # Dorlir's Line draws three green frame lines (one #9ecf74ff, two
    # #cce38bff) off the cell centres beside its nine olive lines.
    data = saved("dorlirs-line")
    colours = sorted(line["color"] for line in data["lines"])
    assert colours.count("#9eb370ff") == 9 and len(colours) == 12
    board = convert(data, line_color="#9eb370ff")
    assert len(board.lines) == 9
    # A diagonal step, R4C3 to R7C5.
    assert board.lines[2] == [(3, 2), (4, 3), (5, 4), (6, 4)]


def test_scl_closed_loops_list_each_cell_once():
    board = convert(saved("olive-garden"), line_color="#b0cf89ff")
    assert len(board.lines) == 12
    # A triangle closed back on R4C3.
    assert [(3, 2), (3, 3), (2, 2)] in board.lines
    # The diamond around R6C8, drawn from that cell's corner: the corner is no
    # cell of the line.
    assert [(5, 6), (6, 7), (5, 8), (4, 7)] in board.lines


def test_scl_black_dot_is_a_ratio_two_pair():
    board = convert(saved("olive-garden"), line_color="#b0cf89ff")
    # The dot between R5C3 and R5C4.
    assert board.dots == [((4, 2), (4, 3), 2)]


def test_scl_givens_and_irregular_regions():
    data = copy.deepcopy(saved("greatest-line"))
    data["cells"][2][7] = {"value": 5}
    # Swap R1C3 and R1C4 between boxes 1 and 2.
    regions = data["regions"]
    regions[0][regions[0].index([0, 2])] = [0, 3]
    regions[1][regions[1].index([0, 3])] = [0, 2]
    board = convert(data, line_color="#9ab973ff")
    assert board.givens == {(2, 7): 5}
    assert region_rows(board)[0] == "001011222"


def test_fpuzzles_lines_and_solution():
    board = convert(saved("quartet"), line_color="#B5CB99")
    assert board.title == "Quartet"
    assert len(board.lines) == 14
    assert board.lines[0] == [(5, 3), (5, 2), (5, 1), (5, 0)]
    assert board.lines[11] == [(6, 4), (6, 5), (7, 5)]
    assert region_rows(board) == BOX_ROWS
    assert board.givens == {}
    assert board.solution[0] == "815264397"


def test_fpuzzles_givens_and_irregular_regions():
    data = copy.deepcopy(saved("quartet"))
    data["grid"][8][0] = {"value": 7, "given": True}
    # f-puzzles numbers a cell's region from 0; a cell with no "region" key is
    # in its box.
    data["grid"][0][2]["region"] = 1
    data["grid"][0][3]["region"] = 0
    board = convert(data, line_color="#B5CB99")
    assert board.givens == {(8, 0): 7}
    assert region_rows(board)[0] == "001011222"


def refused(data, line_color, reason):
    """Assert that converting `data` raises a ValueError naming `reason`."""
    try:
        convert(data, line_color=line_color)
    except ValueError as e:
        assert reason in str(e), f"refused for another reason: {e}"
    else:
        raise AssertionError(f"converted a puzzle that should be refused: {reason}")


def test_a_colour_no_line_has_is_refused():
    refused(saved("greatest-line"), "#123456ff", "#123456ff")


# Each feature the converter does not carry is refused, never dropped: one
# edited copy of a saved puzzle per refusal.


def test_scl_unknown_feature_is_refused():
    data = copy.deepcopy(saved("greatest-line"))
    data["arrows"] = [{"wayPoints": [[0.5, 0.5], [1.5, 1.5]]}]
    refused(data, "#9ab973ff", "['arrows']")


def test_scl_cages_are_refused():
    data = copy.deepcopy(saved("greatest-line"))
    data["cages"] = [{"cells": [[0, 0], [0, 1]], "value": "5"}]
    refused(data, "#9ab973ff", "cages")


def test_scl_overlay_that_is_no_black_dot_is_refused():
    data = copy.deepcopy(saved("olive-garden"))
    data["overlays"][0]["backgroundColor"] = "#FFFFFF"
    refused(data, "#b0cf89ff", "no black dot")


def test_scl_segment_off_the_45_degree_grid_is_refused():
    data = copy.deepcopy(saved("greatest-line"))
    line = next(x for x in data["lines"] if x["color"] == "#9ab973ff")
    line["wayPoints"] = [[0.5, 0.5], [1.5, 2.5]]
    refused(data, "#9ab973ff", "off the 45-degree grid")


def test_fpuzzles_unknown_feature_is_refused():
    data = copy.deepcopy(saved("quartet"))
    data["thermometer"] = [{"lines": [["R1C1", "R1C2"]]}]
    refused(data, "#B5CB99", "['thermometer']")


def test_fpuzzles_malformed_cell_name_is_refused():
    data = copy.deepcopy(saved("quartet"))
    entry = next(x for x in data["line"] if x.get("outlineC") == "#B5CB99")
    entry["lines"][0][0] = "r1c1"
    refused(data, "#B5CB99", "not an f-puzzles cell name")


if __name__ == "__main__":
    tests = [(k, v) for k, v in dict(globals()).items() if k.startswith("test_")]
    for name, fn in tests:
        fn()
        print(f"ok {name}")
    print(f"{len(tests)} passed")
