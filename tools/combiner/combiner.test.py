# Tests for the constraint combiner, at its two seams: the build request, sent
# over HTTP to the server started in this process, and the vendored SudokuMaker
# bundle in Node, which loads each built doc with a known solution as givens.
#
#   uv run tools/combiner/combiner.test.py
#
# An empty template's line constraints have nothing to check, so the bundle
# cases also draw groups on the built doc, as a setter would: clues that are
# true of the solution must be accepted, and one false clue per add-on must be
# refused. The clues are read off the grids by hand, never by a component.
#
# Not covered: the page in a browser and the live app (hand-run).

import copy
import json
import pathlib
import sys
import threading
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "examples/_shared"))
from component_scan import describe_mismatch, mismatch
from search_count import SearchCount
from server import make_server

REQUEST = {
    "base": "sudoku",
    "width": 9,
    "height": 9,
    "min_digit": 1,
    "max_digit": 9,
    "box": None,
    "addons": [],
    "house_gac": False,
}
PLAIN = ["greatest-line", "index-lines", "paired-diagonals", "up-to-n"]
ALL_FIVE = [*PLAIN, "dutch-flatmates"]
COMPONENTS = {
    "Greatest Line": ["GreatestLineComponent"],
    "Index Lines": ["IndexLinesComponent"],
    "Paired Diagonal Clues": ["PairedDiagonalComponent"],
    "Up to N": ["UpToNComponent"],
    "Dutch Flatmates": ["DutchFlatmatesComponent"],
    "House GAC (standalone)": ["HouseGacComponent"],
}

# Every 5 has a 1 above it or a 9 below it.
GRID_9 = (
    "197523468526948713438716952319854627652397184784162539941235876275689341863471295"
)
GRID_6 = "465321132654543162216435624513351246"
# 4 wide, 6 tall, boxes 3 tall and 2 wide.
GRID_4X6 = "142525363614415252636341"


def post(url, body):
    """(status, answer) of one POST; `body` is sent as JSON, or as it is when
    it is bytes."""
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    request = urllib.request.Request(f"{url}/build", data=data, method="POST")
    try:
        with urllib.request.urlopen(request) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def built(url, **changes):
    status, answer = post(url, {**REQUEST, **changes})
    assert status == 200, f"{changes}: {status} {answer}"
    assert "refusals" not in answer, answer
    return answer


def refused(url, **changes):
    """The refusals of a build request, as {name: reason}."""
    status, answer = post(url, {**REQUEST, **changes})
    assert status == 200 and "doc" not in answer, f"{changes} was not refused: {status}"
    return {r["name"]: r["reason"] for r in answer["refusals"]}


def customs(doc):
    """The doc's custom constraints, by name."""
    return {
        c["definition"]["name"]: c
        for c in doc["puzzle"]["constraints"]
        if c["type"] == 1000
    }


def regions(doc):
    found = [c["regions"] for c in doc["puzzle"]["constraints"] if c["type"] == 1]
    assert len(found) <= 1, "more than one regions constraint"
    return found[0] if found else None


def a_stack_of_all_five_is_built(url):
    puzzle = built(url, addons=ALL_FIVE, house_gac=True)["doc"]["puzzle"]
    doc = {"puzzle": puzzle}
    assert (puzzle["width"], puzzle["height"]) == (9, 9)
    assert (puzzle["minDigit"], puzzle["maxDigit"]) == (1, 9)
    assert puzzle["cells"] == [{}] * 81, "a template holds no digit"
    assert {"type": 0} in puzzle["constraints"], "the app lists no givens without it"
    assert regions(doc) == [
        int(d) for d in ("000111222" * 3 + "333444555" * 3 + "666777888" * 3)
    ]
    found = customs(doc)
    assert set(found) == {*COMPONENTS, "Grid Rows and Columns"}, sorted(found)
    for name, want in COMPONENTS.items():
        definition = found[name]["definition"]
        shipped = [c["name"] for c in definition["components"]]
        assert shipped == want, f"{name} ships {shipped}"
        problems = describe_mismatch(*mismatch(shipped, definition["backend"]["code"]))
        assert not problems, f"{name}: {problems}"
    for name in ("Greatest Line", "Index Lines", "Paired Diagonal Clues", "Up to N"):
        assert found[name]["input"] == {"groups": []}, (
            f"{name} is not an empty template"
        )


def each_addon_alone_is_built(url):
    for key, name in zip(ALL_FIVE, COMPONENTS, strict=False):
        doc = built(url, addons=[key])["doc"]
        assert set(customs(doc)) == {name, "Grid Rows and Columns"}, key
        assert doc["puzzle"]["name"] == name


def the_board_is_the_size_asked(url):
    """Size, digit range and boxes. `row` is the box of each cell of the rows
    of the board, written out."""
    for width, height, digits, box, rows in (
        (6, 6, (1, 6), None, ["000111"] * 2 + ["222333"] * 2 + ["444555"] * 2),
        (4, 6, (1, 6), None, ["0011"] * 3 + ["2233"] * 3),
        (6, 4, (0, 9), None, ["000111"] * 2 + ["222333"] * 2),
        (6, 6, (1, 6), [3, 2], ["001122"] * 3 + ["334455"] * 3),
        (7, 7, (1, 7), None, None),
        (7, 7, (1, 9), None, None),
    ):
        got = built(
            url,
            width=width,
            height=height,
            min_digit=digits[0],
            max_digit=digits[1],
            box=box,
            addons=PLAIN,
        )
        case = f"{width}x{height} {digits} {box}"
        puzzle = got["doc"]["puzzle"]
        assert (puzzle["width"], puzzle["height"]) == (width, height), case
        assert (puzzle["minDigit"], puzzle["maxDigit"]) == digits, case
        assert len(puzzle["cells"]) == width * height, case
        want = rows and [int(d) for d in "".join(rows)]
        assert regions(got["doc"]) == want, f"{case}: {regions(got['doc'])}"
        assert (got["box"] is None) == (rows is None), case
        assert set(customs(got["doc"])) == {
            *list(COMPONENTS)[:4],
            "Grid Rows and Columns",
        }
    for side, box in (
        (4, [2, 2]),
        (8, [2, 4]),
        (9, [3, 3]),
        (10, [2, 5]),
        (12, [3, 4]),
        (5, None),
    ):
        got = built(url, width=side, height=side, max_digit=side)["box"]
        assert got == box, f"{side}x{side} gets boxes {got}"


def the_rules_text_is_one_line_per_addon(url):
    def lines(**changes):
        comment = built(url, **changes)["doc"]["puzzle"]["comment"]
        assert comment.startswith("Normal sudoku rules apply. "), comment
        return [line.split(":")[0].strip() for line in comment.split("\n")]

    assert lines() == ["Normal sudoku rules apply."]
    assert lines(addons=["up-to-n", "dutch-flatmates"], house_gac=True) == [
        "Normal sudoku rules apply.",
        "Up to N",
        "Dutch Flatmates",
    ]


def what_does_not_fit_is_refused_by_name(url):
    got = refused(url, width=6, addons=ALL_FIVE, house_gac=True)
    assert set(got) == {"Dutch Flatmates", "House GAC"}, got
    assert got["Dutch Flatmates"] == "needs a square board, and this one is 6x9"
    assert got["House GAC"] == "only for a 9x9 board with 3x3 boxes"
    for changes in (
        {"width": 6, "height": 6, "max_digit": 6},
        {"width": 9, "height": 9, "box": [1, 9]},
        {"width": 8, "height": 8},
    ):
        assert set(refused(url, house_gac=True, **changes)) == {"House GAC"}, changes
    assert "up to 16" in refused(url, house_gac=True, max_digit=17)["House GAC"]
    built(url, house_gac=True, max_digit=16)

    # 0-8 has the nine digits a 9-cell row needs, but no 9 for a 9-cell index line.
    got = refused(url, min_digit=0, max_digit=8, addons=PLAIN)
    assert set(got) == {"Index Lines"}, got
    assert "stop at 8" in got["Index Lines"]
    assert (
        "start at 2"
        in refused(url, min_digit=2, max_digit=10, addons=PLAIN)["Index Lines"]
    )
    built(url, min_digit=0, max_digit=9, addons=["index-lines"])
    for key, name in (("skyscraper", "Skyscrapers"), ("squishdoku", "Squishdoku")):
        assert set(refused(url, addons=[key])) == {name}


def a_base_that_cannot_work_is_refused(url):
    for changes, said in (
        ({"max_digit": 8}, "needs 9 different digits"),
        ({"max_digit": 30}, "not a range within 0-29"),
        ({"min_digit": -1}, "not a range within 0-29"),
        ({"min_digit": 5, "max_digit": 4}, "not a range"),
        ({"width": 0}, "no cells"),
        ({"box": [2, 4]}, "do not tile"),
        ({"box": [0, 3]}, "do not tile"),
        ({"box": [3, 9]}, "a box of 27 cells"),
        ({"base": "isofill"}, "only a sudoku base"),
    ):
        got = refused(url, **changes)
        assert set(got) == {"Base"} and said in got["Base"], f"{changes}: {got}"


def a_body_that_is_no_build_request_is_an_error(url):
    missing = {k: v for k, v in REQUEST.items() if k != "house_gac"}
    for body, said in (
        (b"not json", "Expecting value"),
        ([], "exactly the fields"),
        (missing, "exactly the fields"),
        ({**REQUEST, "width": "9"}, "whole numbers"),
        ({**REQUEST, "box": [3]}, "box is null"),
        ({**REQUEST, "addons": ["no-such"]}, "addons is a list"),
        ({**REQUEST, "addons": ["house-gac"]}, "addons is a list"),
        ({**REQUEST, "addons": ["up-to-n", "up-to-n"]}, "twice"),
        ({**REQUEST, "house_gac": None}, "house_gac is"),
    ):
        status, answer = post(url, body)
        assert status == 400 and said in answer["error"], f"{body}: {status} {answer}"


def every_answer_carries_the_fit_of_every_row(url):
    """The table's fit comes from the same answer as the doc: each row of the
    page has one, a blocked one its reason, and it agrees with the build."""
    fit = built(url, width=6, height=9, addons=["up-to-n"])["fit"]
    blocked = {key for key, f in fit.items() if f["status"] == "blocked"}
    assert all(bool(f["reason"]) == (key in blocked) for key, f in fit.items()), fit
    assert set(fit) - blocked == set(PLAIN), fit
    examples = HERE.parents[1] / "examples"
    assert all((examples / key / "example.toml").is_file() for key in fit)
    with urllib.request.urlopen(url) as r:
        page = r.read().decode()
    assert all(f'"key": "{key}"' in page for key in fit), "a fit with no row"


def filled(doc, grid, groups=()):
    """`doc` with `grid` as its givens and `groups` drawn: (constraint name,
    cells, typed value) each."""
    doc = copy.deepcopy(doc)
    doc["puzzle"]["cells"] = [{"value": int(d), "given": True} for d in grid]
    drawn = customs(doc)
    for name, cells, value in groups:
        drawn[name]["input"]["groups"].append({"cells": cells, "value": value})
    return doc


def accepts(solver, doc):
    """Does the app's solver take the filled board as a solution? A throw in
    any of the board's code is raised, not read as a refusal."""
    try:
        solver.count(doc)
        return True
    except RuntimeError as e:
        if "rejected the initial grid" in str(e) or "found 0 solutions" in str(e):
            return False
        raise


# Clues true of GRID_9, as a setter would draw them: (constraint, cells, value).
TRUE_9 = [
    ("Greatest Line", [10, 11, 12], ""),  # 2 6 9: 9 > 2 + 6
    ("Index Lines", [56, 57, 58], ""),  # 1 2 3
    # 7 9 1 4 1 3 6 adds up to 31; 8 1 9 4 9 1 1 7 8 holds three 1s.
    ("Paired Diagonal Clues", [2, 12, 22, 32, 42, 52, 62], "31"),
    ("Paired Diagonal Clues", [8, 16, 24, 32, 40, 48, 56, 64, 72], "31"),
    ("Up to N", [36, 37], "6"),  # row 5 is 6 5 ...: 6 before the 5
]
# One false clue per drawn add-on.
FALSE_9 = [
    [("Greatest Line", [3, 4, 5], "")],  # 5 2 3: 5 = 2 + 3
    [("Index Lines", [0, 1], "")],  # 1 9
    [
        ("Paired Diagonal Clues", [2, 12, 22, 32, 42, 52, 62], "32"),
        ("Paired Diagonal Clues", [8, 16, 24, 32, 40, 48, 56, 64, 72], "32"),
    ],
    [("Up to N", [36, 37], "7")],
]


def the_app_accepts_a_known_solution(url, solver):
    nine = built(url, addons=ALL_FIVE, house_gac=True)["doc"]
    assert accepts(solver, filled(nine, GRID_9)), "the empty 9x9 refuses its solution"
    assert accepts(solver, filled(nine, GRID_9, TRUE_9)), "true clues are refused"
    for clues in FALSE_9:
        assert not accepts(solver, filled(nine, GRID_9, clues)), f"{clues} is accepted"
    # 1 and 2 swapped: still a sudoku, and the 5s lose the 1s above them.
    swapped = GRID_9.translate(str.maketrans("12", "21"))
    assert not accepts(solver, filled(nine, swapped)), (
        "a 5 with no flatmate is accepted"
    )
    plain = built(url, addons=PLAIN, house_gac=True)["doc"]
    assert accepts(solver, filled(plain, swapped))

    six = built(
        url, width=6, height=6, max_digit=6, addons=["greatest-line", "up-to-n"]
    )["doc"]
    true = [
        ("Greatest Line", [15, 16, 17], ""),  # 1 6 2
        ("Up to N", [6, 7], "4"),  # row 2 is 1 3 2 ...: 1 + 3 before the 2
    ]
    assert accepts(solver, filled(six, GRID_6)), "the empty 6x6 refuses its solution"
    assert accepts(solver, filled(six, GRID_6, true))
    for clue in (("Greatest Line", [6, 7, 8], ""), ("Up to N", [6, 7], "5")):
        assert not accepts(solver, filled(six, GRID_6, [clue])), f"{clue} is accepted"


def the_app_reads_the_rows_columns_and_boxes(url, solver):
    """On a board that is not square: each kind of house refuses a grid that
    breaks only it, and with no boxes asked of the app none is enforced."""
    doc = built(url, width=4, height=6, max_digit=6, addons=PLAIN)["doc"]
    assert accepts(solver, filled(doc, GRID_4X6))

    rows = [GRID_4X6[i : i + 4] for i in range(0, 24, 4)]
    boxes_broken = "".join(r[0] + r[2] + r[1] + r[3] for r in rows)
    assert not accepts(solver, filled(doc, boxes_broken)), "boxes are not houses"
    # A 5x5 gets no boxes: any latin square is a solution, and breaking its
    # rows alone or its columns alone is not.
    five = built(url, width=5, height=5, max_digit=5)["doc"]
    latin = "1234523451345124512351234"
    assert accepts(solver, filled(five, latin))
    assert not accepts(solver, filled(five, "12345" * 5)), "columns are not houses"
    by_column = "".join(d * 5 for d in "12345")
    assert not accepts(solver, filled(five, by_column)), "rows are not houses"


def main():
    server = make_server()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}"
    for case in (
        a_stack_of_all_five_is_built,
        each_addon_alone_is_built,
        the_board_is_the_size_asked,
        the_rules_text_is_one_line_per_addon,
        what_does_not_fit_is_refused_by_name,
        a_base_that_cannot_work_is_refused,
        a_body_that_is_no_build_request_is_an_error,
        every_answer_carries_the_fit_of_every_row,
    ):
        case(url)
    solver = SearchCount(1000)
    the_app_accepts_a_known_solution(url, solver)
    the_app_reads_the_rows_columns_and_boxes(url, solver)
    solver.close()
    server.shutdown()
    print("combiner.test.py: ok")


if __name__ == "__main__":
    main()
