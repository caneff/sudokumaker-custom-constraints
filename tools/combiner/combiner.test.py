# Tests for the constraint combiner, at its two seams: the build request, sent
# over HTTP to the server started in this process, and the vendored SudokuMaker
# bundle in Node, which loads each built doc with a known solution as givens.
#
#   uv run tools/combiner/combiner.test.py
#
# An empty template's line constraints have nothing to check, so the bundle
# cases also draw groups on the built doc, as a setter would: clues that are
# true of the solution must be accepted, and one false clue per add-on must be
# refused. The clues are read off the grids by the rules as written, never by a
# component.
#
# Not covered: the page in a browser and the live app (hand-run).

import contextlib
import copy
import io
import itertools
import json
import pathlib
import sys
import threading
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "examples/_shared"))
import server
from component_scan import describe_mismatch, mismatch
from search_count import SearchCount
from sudoku_kit import link_codec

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

# The outside-clue constraints: the custom constraint each puts on the board,
# and the components its example's global backend registers.
OUTSIDE = {
    "skyscraper": ("Skyscrapers", ["SkyscraperPairComponent"]),
    "numbered-rooms": ("Numbered Rooms", ["NumberedRoomsComponent"]),
    "outside-sudoku": ("Custom Outside Sudoku", ["OutsideSudokuComponent"]),
    "running-start": (
        "Running Start",
        ["RunningStartComponent", "RunningStartPairComponent"],
    ),
    "hit-counts": (
        "Hit Counts",
        ["HitCountsPairComponent", "SideSumComponent", "SideHitMatchingComponent"],
    ),
}
# What each registers when it reads only the ring cells the setter selects.
CHOSEN = {
    "skyscraper": ["SkyscraperPairComponent", "SkyscraperOneSidedComponent"],
    "numbered-rooms": ["NumberedRoomsComponent"],
    "outside-sudoku": ["OutsideSudokuComponent"],
    "running-start": ["RunningStartComponent", "RunningStartPairComponent"],
    "hit-counts": [
        "HitCountsPairComponent",
        "SideSumComponent",
        "SideHitMatchingComponent",
        "HitCountsComponent",
    ],
}
CHOSEN = {key: [*names, "RefuseSelectionComponent"] for key, names in CHOSEN.items()}
FRAME = ["Frame Rows and Columns", "Frame Corners"]
# The constraint every built board ends with, which is no rule of the puzzle.
TAKEOVER = "Stronger count and required digits"

# The bases with no rows, columns or boxes as houses, each at a size that is not
# square: the request, then the rule that ships as a constraint, if any.
HOUSELESS = {
    "isofill": (
        {"width": 6, "height": 4, "min_digit": 0, "max_digit": 5},
        {"ISOFILL": ["IsofillComponent"]},
    ),
    "fillomino": (
        {"width": 9, "height": 7, "max_digit": 29},
        {"Fillomino": ["FillominoComponent"]},
    ),
    "none": ({"width": 5, "height": 3, "max_digit": 12}, {}),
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
    """The doc's custom constraints, by name, but for the takeover, which is
    on every board (every_board_ends_with_the_takeover)."""
    return {
        c["definition"]["name"]: c
        for c in doc["puzzle"]["constraints"]
        if c["type"] == 1000 and c["definition"]["name"] != TAKEOVER
    }


def ships_what_it_registers(constraint, components, where):
    """It carries exactly `components`, and its code registers each of them."""
    definition = constraint["definition"]
    shipped = [c["name"] for c in definition["components"]]
    assert sorted(shipped) == sorted(components), f"{where} ships {shipped}"
    problems = describe_mismatch(*mismatch(shipped, definition["backend"]["code"]))
    assert not problems, f"{where}: {problems}"


def regions(doc):
    found = [c["regions"] for c in doc["puzzle"]["constraints"] if c["type"] == 1]
    assert len(found) <= 1, "more than one regions constraint"
    return found[0] if found else None


def every_board_ends_with_the_takeover(url):
    """Listed last: it upgrades only the components of constraints above it."""
    isofill = HOUSELESS["isofill"][0]
    for changes in (
        {},
        {"addons": ALL_FIVE, "house_gac": True},
        {"addons": ["hit-counts"]},
        {"addons": ["skyscraper", "hit-counts", "greatest-line"], "house_gac": True},
        *({"base": base, **shape} for base, (shape, _) in HOUSELESS.items()),
        {"base": "isofill", **isofill, "addons": ["skyscraper"]},
    ):
        constraints = built(url, **changes)["doc"]["puzzle"]["constraints"]
        last = constraints[-1]
        assert last.get("definition", {}).get("name") == TAKEOVER, (
            f"{changes} ends with {last}"
        )
        ships_what_it_registers(
            last, ["CountDigitsGacComponent", "RequiredDigitsGacComponent"], changes
        )
        names = [c.get("definition", {}).get("name") for c in constraints]
        assert names.count(TAKEOVER) == 1, f"{changes}: {names}"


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
        ships_what_it_registers(found[name], want, name)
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


def ring(width, height):
    """The cell ids of a ringed board's grid, row by row, for a grid that size."""
    across = width + 2
    return [r * across + c for r in range(1, height + 1) for c in range(1, width + 1)]


def an_outside_clue_constraint_puts_a_ring_round_the_grid(url):
    inner = ring(9, 9)
    for key, (name, components) in OUTSIDE.items():
        doc = built(url, addons=[key], house_gac=True)["doc"]
        puzzle = doc["puzzle"]
        assert (puzzle["width"], puzzle["height"]) == (11, 11), key
        assert puzzle["cells"] == [{}] * 121, f"{key}: a template holds no digit"
        assert {"type": 0} in puzzle["constraints"], key
        boxes = regions(doc)
        assert [boxes[c] for c in inner] == [
            int(d) for d in ("000111222" * 3 + "333444555" * 3 + "666777888" * 3)
        ], key
        assert {boxes[c] for c in set(range(121)) - set(inner)} == {-1}, key
        found = customs(doc)
        assert set(found) == {name, *FRAME, "House GAC"}, f"{key}: {sorted(found)}"
        ships_what_it_registers(found[name], components, key)
        assert found[name]["input"] == {}, f"{key}: every ring cell is a clue"
        drawn = [c["name"] for c in puzzle["constraints"] if c["type"] == 2000]
        assert drawn[-1] == "Grid Outer Border", f"{key}: the ring is not drawn"
        comment = puzzle["comment"]
        assert comment.startswith("Normal sudoku rules apply on the inner grid. "), key
        assert len(comment.split("\n")) == 2, f"{key}: {comment}"


def a_ring_goes_round_a_board_that_is_not_square(url):
    """4 wide and 6 tall. Its lines are not all 1 to their own length, where the
    skyscraper pair component checks nothing, so the one-sided one ships."""
    base = {"width": 4, "height": 6, "max_digit": 6}
    for key, components in (
        ("skyscraper", ["SkyscraperOneSidedComponent"]),
        ("running-start", OUTSIDE["running-start"][1]),
        ("hit-counts", OUTSIDE["hit-counts"][1]),
        ("outside-sudoku", OUTSIDE["outside-sudoku"][1]),
    ):
        doc = built(url, addons=[key], **base)["doc"]
        puzzle = doc["puzzle"]
        assert (puzzle["width"], puzzle["height"]) == (6, 8), key
        assert puzzle["cells"] == [{}] * 48 and puzzle["maxDigit"] == 6, key
        boxes = regions(doc)
        assert [boxes[c] for c in ring(4, 6)] == [
            int(d) for d in "0011" * 3 + "2233" * 3
        ], key
        ships_what_it_registers(customs(doc)[OUTSIDE[key][0]], components, key)
    doc = built(url, width=7, height=7, max_digit=7, addons=["skyscraper"])["doc"]
    assert regions(doc) is None, "a base with no boxes has regions"
    # Square, with a digit more than a line has cells.
    doc = built(url, max_digit=10, addons=["skyscraper"])["doc"]
    definition = customs(doc)["Skyscrapers"]["definition"]
    assert definition["components"][0]["name"] == "SkyscraperOneSidedComponent"


def hit_counts_keeps_0_out_of_the_grid(url):
    def zero(**changes):
        """The doc's lowest digit, and the cells of its cages."""
        puzzle = built(url, **changes)["doc"]["puzzle"]
        cages = [
            (cage["value"], cage["cells"])
            for c in puzzle["constraints"]
            if c["type"] == 304
            for cage in c["cages"]
        ]
        return puzzle["minDigit"], cages

    # "00" is a look-and-say cage: zero 0s.
    assert zero(addons=["hit-counts"]) == (0, [("00", ring(9, 9))])
    assert zero(addons=["hit-counts"], width=6, height=4, max_digit=6) == (
        0,
        [("00", ring(6, 4))],
    )
    assert zero(addons=["hit-counts"], min_digit=0) == (0, []), "0 is the base's own"
    assert zero(addons=["skyscraper"]) == (1, [])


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
    for key, name, said in (
        ("isofill", "ISOFILL", "pick it as the base"),
        ("fillomino", "Fillomino", "pick it as the base"),
        ("squishdoku", "Squishdoku", "fixed templates only"),
    ):
        got = refused(url, addons=[key])
        assert set(got) == {name} and said in got[name], got


def an_outside_clue_constraint_is_refused_where_it_cannot_work(url):
    """By base. The rectangle has one more digit than its longer side, so only
    its shape stands in Numbered Rooms' way."""
    rectangle = {"width": 6, "height": 4, "max_digit": 7}
    for key, changes, name, said in (
        ("outside-sudoku", {"width": 7, "height": 7}, "Outside Sudoku", "has no boxes"),
        ("numbered-rooms", rectangle, "Numbered Rooms", "needs a square board"),
        ("numbered-rooms", {"min_digit": 0, "max_digit": 8}, "Numbered Rooms", "1-9"),
        ("numbered-rooms", {"min_digit": 2, "max_digit": 10}, "Numbered Rooms", "1-9"),
        ("skyscraper", {"min_digit": 2, "max_digit": 10}, "Skyscrapers", "start at 2"),
        (
            "running-start",
            {"min_digit": 2, "max_digit": 10},
            "Running Start",
            "start at 2",
        ),
        ("hit-counts", {"min_digit": 2, "max_digit": 10}, "Hit Counts", "start at 2"),
    ):
        got = refused(url, addons=[key], **changes)
        assert set(got) == {name} and said in got[name], f"{key} {changes}: {got}"
    built(url, addons=["numbered-rooms"], min_digit=0, max_digit=12)
    built(url, addons=["outside-sudoku"], min_digit=2, max_digit=10)


def outside_clue_constraints_share_a_ring(url):
    """Two or more on one board: each is there to be told which ring cells are
    its clues, and has none yet. One alone reads every ring cell."""
    pairs = [list(pair) for pair in itertools.permutations(OUTSIDE, 2)]
    for keys in [*pairs, list(OUTSIDE)]:
        doc = built(url, addons=keys, house_gac=True)["doc"]
        puzzle = doc["puzzle"]
        assert (puzzle["width"], puzzle["height"]) == (11, 11), keys
        assert puzzle["cells"] == [{}] * 121, f"{keys}: a template holds no digit"
        found = customs(doc)
        names = [OUTSIDE[key][0] for key in keys]
        assert set(found) == {*names, *FRAME, "House GAC"}, f"{keys}: {sorted(found)}"
        assert len(puzzle["comment"].split("\n")) == 1 + len(keys), keys
        for key, name in zip(keys, names, strict=True):
            assert found[name]["input"] == {"groups": []}, f"{keys}: {name}"
            ships_what_it_registers(found[name], CHOSEN[key], f"{keys}: {name}")
        # Hit Counts brings its 0 and the cage that keeps it out of the grid,
        # wherever it stands in the list.
        cages = [c["cages"][0]["value"] for c in puzzle["constraints"] if "cages" in c]
        want = (0, ["00"]) if "hit-counts" in keys else (1, [])
        assert (puzzle["minDigit"], cages) == want, keys
    for changes in (
        {"width": 4, "height": 6, "max_digit": 6},
        {"max_digit": 10},
        {"min_digit": 0},
    ):
        doc = built(url, addons=["skyscraper", "running-start"], **changes)["doc"]
        ships_what_it_registers(
            customs(doc)["Skyscrapers"],
            ["SkyscraperOneSidedComponent", "RefuseSelectionComponent"],
            f"Skyscrapers on {changes}",
        )


def the_fit_says_which_constraints_share_a_ring(url):
    """Beside another outside-clue constraint, the row says that the setter
    picks its clue cells. Alone on the ring, or with no ring, it says nothing."""

    def notes(*addons):
        fit = built(url, addons=list(addons))["fit"]
        assert all(fit[key]["status"] == "allowed" for key in OUTSIDE), fit
        return {key for key in OUTSIDE if "cells you select" in fit[key]["reason"]}

    assert notes() == notes("greatest-line") == set()
    assert notes("running-start") == set(OUTSIDE) - {"running-start"}
    assert notes("running-start", "hit-counts") == set(OUTSIDE)
    # What the base rules out stays out, with its own reason.
    got = refused(url, addons=["skyscraper", "outside-sudoku"], width=7, height=7)
    assert set(got) == {"Outside Sudoku"} and "no boxes" in got["Outside Sudoku"], got


def the_fit_says_which_constraints_share_a_ringed_board(url):
    """Up to N reads whole rows and Dutch Flatmates every cell, so a ring cell
    would be read as a cell of the grid. The others read only what is drawn."""
    for key in OUTSIDE:
        fit = built(url, addons=[key])["fit"]
        shared = {k for k in [*ALL_FIVE, "house-gac"] if fit[k]["status"] == "allowed"}
        assert shared == {
            "greatest-line",
            "index-lines",
            "paired-diagonals",
            "house-gac",
        }, f"{key}: {shared}"
    got = refused(url, addons=["skyscraper", *ALL_FIVE])
    assert set(got) == {"Up to N", "Dutch Flatmates"}, got
    assert all("clue ring" in reason for reason in got.values()), got


def a_base_with_no_houses_is_built(url):
    for base, (shape, rule) in HOUSELESS.items():
        doc = built(url, base=base, **shape, addons=PLAIN)["doc"]
        puzzle = doc["puzzle"]
        width, height = shape["width"], shape["height"]
        assert (puzzle["width"], puzzle["height"]) == (width, height), base
        digits = shape.get("min_digit", 1), shape["max_digit"]
        assert (puzzle["minDigit"], puzzle["maxDigit"]) == digits, base
        assert puzzle["type"] == "custom", base
        assert puzzle["cells"] == [{}] * (width * height), base
        # Nothing else is there: no regions, and no rows or columns.
        kinds = [c["type"] for c in puzzle["constraints"]]
        # The one past the rule and the add-ons is the takeover.
        assert sorted(kinds) == [0] + [1000] * (len(rule) + len(PLAIN) + 1), base
        found = customs(doc)
        assert set(found) == {*rule, *list(COMPONENTS)[:4]}, f"{base}: {set(found)}"
        for name, want in {**rule, **COMPONENTS}.items():
            if name in found:
                ships_what_it_registers(found[name], want, f"{base}: {name}")


def a_base_with_no_houses_opens_with_its_own_rule(url):
    def comment(base, *addons):
        doc = built(url, base=base, **HOUSELESS[base][0], addons=list(addons))["doc"]
        assert "sudoku" not in doc["puzzle"]["comment"].lower(), base
        return doc["puzzle"]["name"], doc["puzzle"]["comment"].split("\n")

    name, (rule,) = comment("isofill")
    assert name == "ISOFILL"
    assert "into 6 regions, each with 4 orthogonally" in rule and "0-5" in rule, rule
    name, (rule, line) = comment("fillomino", "greatest-line")
    assert name == "Fillomino + Greatest Line"
    assert rule.startswith("Fillomino: Place a digit from 1-29 in every cell."), rule
    assert line.startswith("Greatest Line: "), line
    name, lines = comment("none", "greatest-line", "up-to-n")
    assert name == "Greatest Line + Up to N"
    assert [line.split(":")[0] for line in lines] == ["Greatest Line", "Up to N"]
    assert comment("none") == ("No base rule", [""])


def the_fit_on_a_base_with_no_houses(url):
    """The fit matrix's other column. Every base here is square, so only the
    matrix stands in a constraint's way."""
    square = {
        "isofill": {"width": 10, "height": 10, "min_digit": 0},
        "fillomino": {"width": 9, "height": 9, "max_digit": 29},
        "none": {"width": 9, "height": 9},
    }
    for base, shape in square.items():
        fit = built(url, base=base, **shape)["fit"]
        # A blocked row has its reason, and so has an untested one.
        assert all(f["reason"] or f["status"] == "allowed" for f in fit.values()), fit
        rows = {
            status: {key for key, f in fit.items() if f["status"] == status}
            for status in ("allowed", "untested")
        }
        sure = {"fillomino": {"paired-diagonals"}, "isofill": {"skyscraper"}}
        sure = sure.get(base, set())
        fitting = {*ALL_FIVE, *OUTSIDE} - {"outside-sudoku"}
        assert rows == {"allowed": sure, "untested": fitting - sure}, (base, rows)
        assert "all different" in fit["house-gac"]["reason"], fit["house-gac"]
        assert "no boxes" in fit["outside-sudoku"]["reason"], fit["outside-sudoku"]
        # An untested one is built when asked for.
        assert len(customs(built(url, base=base, **shape, addons=ALL_FIVE)["doc"])) == (
            len(ALL_FIVE) + len(HOUSELESS[base][1])
        )
        got = refused(
            url, base=base, **shape, house_gac=True, addons=["outside-sudoku"]
        )
        assert set(got) == {"House GAC", "Outside Sudoku"}, got
    for base, (shape, _) in HOUSELESS.items():
        got = refused(url, base=base, **shape, addons=ALL_FIVE)
        assert set(got) == {"Dutch Flatmates"} and "square" in got["Dutch Flatmates"]
    # A line shorter than the board's side may still be drawn, down to the
    # digit range that has no 1 for any line.
    built(url, base="none", width=12, height=12, addons=["index-lines"])
    got = refused(url, base="none", min_digit=2, addons=["index-lines"])
    assert "start at 2" in got["Index Lines"], got


def a_ring_goes_round_a_base_with_no_houses(url):
    """Each outside-clue constraint that fits, with the base's own rule beside
    it: no rows, columns or boxes, and the one-sided skyscraper component."""
    for base, (shape, rule) in HOUSELESS.items():
        width, height = shape["width"], shape["height"]
        for key in set(OUTSIDE) - {"outside-sudoku"}:
            case = f"{key} on {base}"
            doc = built(url, base=base, **shape, addons=[key])["doc"]
            puzzle = doc["puzzle"]
            size = width + 2, height + 2
            assert (puzzle["width"], puzzle["height"]) == size, case
            assert puzzle["cells"] == [{}] * (size[0] * size[1]), case
            assert puzzle["maxDigit"] == shape["max_digit"], case
            assert regions(doc) is None, case
            name, components = OUTSIDE[key]
            if key == "skyscraper":
                components = ["SkyscraperOneSidedComponent"]
            found = customs(doc)
            assert set(found) == {*rule, name, "Frame Corners"}, f"{case}: {set(found)}"
            for title, want in {**rule, name: components}.items():
                ships_what_it_registers(found[title], want, f"{case}: {title}")
            assert "sudoku" not in puzzle["comment"].lower(), case
            lines = puzzle["comment"].split("\n")
            assert lines[-1].startswith(f"{key_name(key)}: "), case
            assert ["inner grid only" in line for line in lines[:-1]] == [True] * len(
                rule
            ), f"{case}: {lines}"
    # The shipped example carries both rules on one constraint.
    shipped = link_codec.decode_puzzle(
        (HERE.parents[1] / "examples/isofill-skyscraper/PUZZLE_LINK.txt")
        .read_text()
        .strip()
    )
    doc = built(url, base="isofill", addons=["skyscraper"])["doc"]
    assert registered(doc) == registered(shipped)


def key_name(key):
    """The add-on's name on the page, which its line of the rules text opens
    with."""
    return {"outside-sudoku": "Outside Sudoku"}.get(key, OUTSIDE[key][0])


def registered(doc):
    """Every custom component the doc ships, with its code."""
    return {
        c["name"]: c["code"]
        for constraint in customs(doc).values()
        for c in constraint["definition"]["components"]
    }


def the_rules_text_settles_ties_where_a_line_can_repeat(url):
    for key, said in (("skyscraper", "is hidden."), ("running-start", "ends the run.")):
        for base, shape in (
            *((b, s) for b, (s, _) in HOUSELESS.items()),
            ("sudoku", {}),
        ):
            doc = built(url, base=base, **shape, addons=[key])["doc"]
            tie = doc["puzzle"]["comment"].endswith(said)
            assert tie == (base != "sudoku"), f"{key} on {base}"


def hit_counts_handles_0_on_a_base_with_no_houses(url):
    def zero(base, **changes):
        puzzle = built(url, base=base, addons=["hit-counts"], **changes)["doc"][
            "puzzle"
        ]
        cages = [c["cages"] for c in puzzle["constraints"] if c["type"] == 304]
        return puzzle["minDigit"], cages

    ten = {"width": 10, "height": 10, "min_digit": 0}
    assert zero("isofill", **ten) == (0, [])
    for base, shape in (
        ("fillomino", {"width": 9, "height": 7, "max_digit": 29}),
        ("isofill", {"width": 9, "height": 9}),
        ("none", {"width": 5, "height": 3}),
    ):
        cage = {"value": "00", "cells": ring(shape["width"], shape["height"])}
        assert zero(base, **shape) == (0, [[cage]]), base


def what_stands_in_an_outside_clue_s_way_off_sudoku(url):
    """Digits that start too high for the clue, or for a position in a line. No
    base here has to be square."""
    low = {"base": "none", "width": 6, "height": 4, "max_digit": 9}
    for key, min_digit, said in (
        ("skyscraper", 2, "start at 2"),
        ("running-start", 2, "start at 2"),
        ("hit-counts", 2, "start at 2"),
        ("numbered-rooms", 5, "1 to 4"),
        ("outside-sudoku", 1, "no boxes"),
    ):
        got = refused(url, **low, min_digit=min_digit, addons=[key])
        assert set(got) == {key_name(key)}, got
        assert said in got[key_name(key)], got
    built(url, **low, min_digit=4, addons=["numbered-rooms"])


def sharing_a_ring_off_sudoku_still_says_to_select_the_cells(url):
    fit = built(url, base="isofill", addons=["skyscraper", "hit-counts"])["fit"]
    assert "cells you select" in fit["skyscraper"]["reason"]
    assert "cells you select" in fit["hit-counts"]["reason"]
    assert "no puzzle here" in fit["hit-counts"]["reason"]
    assert fit["skyscraper"]["status"] == "allowed"
    # Up to N and Dutch Flatmates read ring cells as grid cells on any base.
    assert {key for key in ALL_FIVE if fit[key]["status"] == "blocked"} == {
        "up-to-n",
        "dutch-flatmates",
    }


def numbered_rooms_takes_any_sudoku_when_it_shares_the_ring(url):
    """Alone, every edge cell must be a position; sharing, only the lines whose
    clue the setter selects."""
    for changes in (
        {"width": 4, "height": 6, "max_digit": 6},
        {"min_digit": 0, "max_digit": 8},
        {"min_digit": 9, "max_digit": 17},
    ):
        assert set(refused(url, addons=["numbered-rooms"], **changes)) == {
            "Numbered Rooms"
        }
        addons = ["numbered-rooms", "outside-sudoku"]
        built(url, addons=addons, **changes)
    got = refused(url, addons=addons, min_digit=10, max_digit=18)
    assert set(got) == {"Numbered Rooms"} and "start at 10" in got["Numbered Rooms"]


def the_fit_warns_where_a_true_clue_is_no_digit(url):
    """A clue of Skyscrapers or Running Start can be one more than the highest
    digit when 0 is a digit too, and Up to N aims at a line's own number."""
    climbs = ("skyscraper", "running-start")

    def warned(**changes):
        fit = built(url, **changes)["fit"]
        assert all(fit[key]["status"] != "blocked" for key in (*climbs, "up-to-n"))
        return (
            ["climbs through all" in fit[key]["reason"] for key in climbs],
            "without a clue" in fit["up-to-n"]["reason"],
        )

    both, neither = [True, True], [False, False]
    assert warned() == warned(min_digit=0) == (neither, False)
    assert warned(min_digit=0, max_digit=8) == (both, True)
    ten = {"base": "isofill", "width": 10, "height": 10, "min_digit": 0}
    assert warned(**ten) == (both, True)
    # Every line is shorter than the digits are many.
    none = {"base": "none", "width": 6, "height": 4, "min_digit": 0}
    assert warned(**none, max_digit=6) == (neither, False)
    assert warned(**none, max_digit=5) == (both, True)
    assert warned(**none, max_digit=3) == (both, True)
    fit = built(url, **none, max_digit=3)["fit"]
    assert "all 4 digits has the clue 4" in fit["skyscraper"]["reason"]
    assert "numbered 4, 5, 6 without" in fit["up-to-n"]["reason"]


def the_answer_says_what_the_setter_still_selects(url):
    for addons, ring, select in (
        (["greatest-line"], False, []),
        (["outside-sudoku", "greatest-line"], True, []),
        (["outside-sudoku", "skyscraper"], True, ["Outside Sudoku", "Skyscrapers"]),
    ):
        answer = built(url, addons=addons)
        assert (answer["ring"], answer["select"]) == (ring, select), addons


def a_fault_of_the_combiner_is_named(url):
    """The page shows the reason, not a connection that drops."""

    def broken(request):
        raise AssertionError("main-ringed.js has moved on")

    real, server.answer = server.answer, broken
    try:
        with contextlib.redirect_stderr(io.StringIO()) as terminal:
            status, answer = post(url, REQUEST)
    finally:
        server.answer = real
    assert status == 500 and "main-ringed.js has moved on" in answer["error"], answer
    assert "Traceback" in terminal.getvalue()


def a_base_that_cannot_work_is_refused(url):
    for changes, said in (
        ({"max_digit": 8}, "needs 9 different digits"),
        ({"max_digit": 30}, "not a range within 0-29"),
        ({"min_digit": -1}, "not a range within 0-29"),
        ({"min_digit": 5, "max_digit": 4}, "not a range"),
        ({"width": 0}, "no cells"),
        ({"base": "none", "width": 30}, "a side of 30 cells is past 29"),
        ({"base": "fillomino", "height": 40}, "a side of 40 cells is past 29"),
        ({"box": [2, 4]}, "do not tile"),
        ({"box": [0, 3]}, "do not tile"),
        ({"box": [3, 9]}, "a box of 27 cells"),
        # 81 cells among ten digits, and 100 among 11.
        ({"base": "isofill", "min_digit": 0}, "81 cells do not split evenly"),
        (
            {"base": "isofill", "width": 10, "height": 10, "max_digit": 11},
            "100 cells do not split evenly",
        ),
        ({"base": "isofill", "max_digit": 30}, "not a range within 0-29"),
        ({"base": "fillomino", "max_digit": 30}, "not a range within 1-29"),
        ({"base": "fillomino", "min_digit": 0}, "not a range within 1-29"),
        ({"base": "fillomino", "min_digit": 2}, "start at 1"),
        ({"base": "none", "max_digit": 30}, "not a range within 0-29"),
        ({"base": "none", "height": 0}, "no cells"),
        ({"base": "none", "box": [3, 3]}, "only a sudoku base has boxes"),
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
        # A JSON true is a Python int.
        ({**REQUEST, "width": True}, "whole numbers"),
        ({**REQUEST, "box": [3]}, "box is null"),
        ({**REQUEST, "box": [True, 9]}, "box is null"),
        ({**REQUEST, "base": "kakuro"}, "base is one of"),
        ({**REQUEST, "base": ["none"]}, "base is one of"),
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
    assert set(fit) - blocked == {
        *PLAIN,
        *(set(OUTSIDE) - {"numbered-rooms"}),
    }, fit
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
    any of the board's code is raised, not read as a refusal, and a search
    stopped at its cap is neither answer."""
    try:
        result = solver.count(doc)
    except RuntimeError as e:
        if "rejected the initial grid" in str(e) or "found 0 solutions" in str(e):
            return False
        raise
    assert not result["capped"], f"the search was stopped, no answer: {result}"
    return True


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


# 9 wide, 7 tall, values above 9: the grid of examples/fillomino-paired-diagonals.
FILLOMINO_9X7 = [
    *[3, 1, 12, 12, 12, 12, 12, 12, 12],
    *[3, 16, 12, 12, 12, 12, 12, 16, 1],
    *[3, 16, 16, 16, 16, 16, 16, 16, 16],
    *[9, 9, 9, 1, 2, 16, 6, 6, 16],
    *[9, 1, 9, 9, 2, 6, 6, 6, 16],
    *[9, 2, 2, 9, 9, 6, 16, 16, 16],
    *[4, 4, 4, 4, 3, 3, 3, 2, 2],
]
ISOFILL_6X4 = "001122001122334455334455"
# No rule but the clues': rows and columns repeat digits freely. Every 5 has a 1
# above it or a 9 below it.
REPEATS_5X5 = "1111155555123459944922222"


def swapped(grid, a, b):
    grid = list(grid)
    grid[a], grid[b] = grid[b], grid[a]
    return grid


def the_app_accepts_a_solution_on_a_base_with_no_houses(url, solver):
    """Lines and diagonals that repeat digits, true of the grid, are taken, one
    false clue per constraint is not, and neither is a grid that breaks the
    base's own rule."""
    doc = built(
        url, base="fillomino", **HOUSELESS["fillomino"][0], addons=["paired-diagonals"]
    )["doc"]
    # 3 16 12 adds up to 31; 4 2 9 2 16 12 12 holds three 1s.
    arrows = [[18, 10, 2], [55, 47, 39, 31, 23, 15, 7]]
    pair = [("Paired Diagonal Clues", cells, "31") for cells in arrows]
    wrong = [("Paired Diagonal Clues", cells, "32") for cells in arrows]
    assert accepts(solver, filled(doc, FILLOMINO_9X7, pair)), "fillomino"
    assert not accepts(solver, filled(doc, FILLOMINO_9X7, wrong)), "fillomino: 32"
    # The last two cells of the last row and the row above, on no diagonal.
    broken = swapped(FILLOMINO_9X7, 53, 62)
    assert not accepts(solver, filled(doc, broken, pair)), "regions of a wrong size"

    doc = built(
        url, base="isofill", **HOUSELESS["isofill"][0], addons=["greatest-line"]
    )["doc"]
    line = [("Greatest Line", [4, 10, 16], "")]  # 2 2 5
    wrong = [("Greatest Line", [2, 3, 4], "")]  # 1 1 2: 2 = 1 + 1
    assert accepts(solver, filled(doc, ISOFILL_6X4, line)), "ISOFILL"
    assert not accepts(solver, filled(doc, ISOFILL_6X4, wrong)), "ISOFILL: 1 1 2"
    broken = swapped(ISOFILL_6X4, 0, 23)
    assert not accepts(solver, filled(doc, broken, line)), "a digit in two parts"

    doc = built(url, base="none", width=5, height=5, addons=ALL_FIVE)["doc"]
    diagonals = [[19, 23], [0, 6, 12, 18, 24]]  # 9 2, and 1 5 3 4 2 with one 1
    true = [
        ("Greatest Line", [0, 1, 5], ""),  # 1 1 5
        ("Index Lines", [10, 11, 12], ""),  # 1 2 3
        ("Up to N", [15, 16], "18"),  # row 4 is 9 9 4 ...: 9 + 9 before the 4
        *[("Paired Diagonal Clues", cells, "11") for cells in diagonals],
    ]
    assert accepts(solver, filled(doc, REPEATS_5X5, true)), "no base rule"
    for wrong in (
        [("Greatest Line", [5, 6, 0], "")],  # 5 5 1
        [("Index Lines", [0, 1, 2], "")],  # 1 1 1
        [("Up to N", [15, 16], "19")],
        [("Paired Diagonal Clues", cells, "12") for cells in diagonals],
    ):
        assert not accepts(solver, filled(doc, REPEATS_5X5, wrong)), f"{wrong}"
    # A 5 on the bottom row, under a 9.
    assert not accepts(solver, filled(doc, [*REPEATS_5X5[:24], 5])), "no flatmate"


# The clues true of a grid, by side: the left and right ones row by row, the top
# and bottom ones column by column. Outside Sudoku takes any digit of the first
# box; these are the highest. Last, for each side, a digit that is not a true
# clue of its last line.
CLUES_9 = {
    "skyscraper": (("233223142", "243331432", "513243332", "243432413"), "3334"),
    "numbered-rooms": (("147975679", "975977217", "161346631", "511111364"), "1121"),
    "outside-sudoku": (("968968978", "879789849", "598948968", "975689896"), "7777"),
    "running-start": (("211112121", "113121322", "211222311", "122222311"), "2322"),
    "hit-counts": (("121111002", "100301130", "130021020", "121112100"), "1111"),
}
CLUES_4X6 = {
    "skyscraper": (("332221", "112223", "6342", "1224"), "2433"),
    "outside-sudoku": (("456456", "564564", "3636", "6363"), "1214"),
    "running-start": (("222111", "111222", "6322", "1122"), "2111"),
    "hit-counts": (("111010", "100102", "6000", "0202"), "1111"),
}


def ringed(doc, grid, clues, groups=()):
    """`doc` with `grid` as the givens inside its ring, `clues` as the ring's
    (left, right, top, bottom) and `groups` drawn at their cells in the grid.
    The corners stay empty: no clue sits there."""
    doc = copy.deepcopy(doc)
    cells = doc["puzzle"]["cells"]
    across, down = doc["puzzle"]["width"], doc["puzzle"]["height"]
    inner = ring(across - 2, down - 2)
    left, right, top, bottom = clues
    values = dict(zip(inner, grid, strict=True))
    for r, (a, b) in enumerate(zip(left, right, strict=True), start=1):
        values[r * across], values[r * across + across - 1] = a, b
    for c, (a, b) in enumerate(zip(top, bottom, strict=True), start=1):
        values[c], values[(down - 1) * across + c] = a, b
    for cell, digit in values.items():
        cells[cell] = {"value": int(digit), "given": True}
    drawn = customs(doc)
    for name, at, value in groups:
        group = {"cells": [inner[c] for c in at], "value": value}
        drawn[name]["input"]["groups"].append(group)
    return doc


def the_app_accepts_a_solution_inside_its_clues(url, solver):
    """Each rule's true clues are taken, and one wrong clue on any side is not:
    the app reads all four sides, on a square board and on one that is not."""
    for grid, base, sides in (
        (GRID_9, {"house_gac": True}, CLUES_9),
        (GRID_4X6, {"width": 4, "height": 6, "max_digit": 6}, CLUES_4X6),
    ):
        for key, (clues, false) in sides.items():
            doc = built(url, addons=[key], **base)["doc"]
            assert accepts(solver, ringed(doc, grid, clues)), (
                f"{key} refuses the true clues {clues}"
            )
            for side in range(4):
                wrong = list(clues)
                wrong[side] = clues[side][:-1] + false[side]
                assert not accepts(solver, ringed(doc, grid, wrong)), (
                    f"{key} accepts {wrong}"
                )


# Grids with no houses: the base, its shape, the grid, and the clues true of it
# as in CLUES_9. The first ISOFILL holds a 0 and has lines that start with no
# position, so Numbered Rooms has no clues there.
REPEATING = (
    (
        {"base": "isofill", "width": 6, "height": 4, "min_digit": 0, "max_digit": 5},
        ISOFILL_6X4,
        {
            "skyscraper": ("3333", "1111", "222222", "111111"),
            "running-start": ("1111", "1111", "111111", "111111"),
            "hit-counts": ("0022", "1111", "112211", "000000"),
        },
    ),
    (
        {"base": "isofill", "width": 4, "height": 4, "max_digit": 4},
        "1122112233443344",
        {
            "skyscraper": ("2222", "1111", "2222", "1111"),
            "numbered-rooms": ("1144", "2233", "1122", "1122"),
            "running-start": ("1111", "1111", "1111", "1111"),
            "hit-counts": ("1111", "1111", "2222", "0000"),
        },
    ),
    (
        {"base": "fillomino", "width": 4, "height": 4, "max_digit": 29},
        "1333444423332122",
        {
            "skyscraper": ("2121", "1111", "2222", "2333"),
            "numbered-rooms": ("1431", "3432", "1333", "2133"),
            "running-start": ("2121", "1111", "2222", "1333"),
            "hit-counts": ("2110", "1111", "1111", "1100"),
        },
    ),
    (
        {"base": "none", "width": 4, "height": 3, "max_digit": 4},
        "123142133122",
        {
            "skyscraper": ("311", "222", "2112", "2222"),
            "numbered-rooms": ("132", "122", "1221", "1113"),
            "running-start": ("311", "211", "2112", "2212"),
            "hit-counts": ("310", "111", "2101", "0210"),
        },
    ),
)


def the_app_accepts_clues_round_a_base_with_no_houses(url, solver):
    """Each rule's true clues are taken round a grid whose lines repeat digits,
    and one wrong clue on any side is not. With the ring left blank the solver
    finds one solution, so no rule drops a true clue on the way."""
    for base, grid, sides in REPEATING:
        for key, clues in sides.items():
            case = f"{key} on {base}"
            doc = built(url, addons=[key], **base)["doc"]
            assert accepts(solver, ringed(doc, grid, clues)), f"{case}: {clues}"
            blank = ringed(doc, grid, [""] * 4)
            assert accepts(solver, blank), f"{case}: the blank ring"
            for side in range(4):
                wrong = list(clues)
                wrong[side] = clues[side][:-1] + (
                    "2" if clues[side][-1] == "1" else "1"
                )
                assert not accepts(solver, ringed(doc, grid, wrong)), f"{case}: {wrong}"
        # The base's own rule still holds inside the ring.
        if base["base"] != "none":
            key, clues = "skyscraper", sides["skyscraper"]
            doc = built(url, addons=[key], **base)["doc"]
            broken = [*grid[:-1], grid[0]]
            blank = ringed(doc, broken, [""] * 4)
            assert not accepts(solver, blank), f"{base}: a broken grid is accepted"


def the_app_finds_the_grid_from_its_corners_and_clues(url, solver):
    """Boards the corners and one rule's clues decide: the solver must reach the
    grid through the other cells, so no rule drops a digit it needs. An ISOFILL
    of 1-4 with Hit Counts is one, where the board's digits are 0-4."""
    decided = ["hit-counts", "numbered-rooms", "running-start"]
    for (base, grid, sides), keys in zip(
        REPEATING,
        (["hit-counts"], decided, [*decided, "skyscraper"], ["numbered-rooms"]),
        strict=True,
    ):
        width, cells = base["width"], ring(base["width"], base["height"])
        corners = {cells[i] for i in (0, width - 1, -width, -1)}
        for key in keys:
            doc = ringed(built(url, addons=[key], **base)["doc"], grid, sides[key])
            for cell in set(cells) - corners:
                doc["puzzle"]["cells"][cell] = {}
            assert accepts(solver, doc), f"{key} on {base}"


def the_app_accepts_a_shared_ring_round_an_isofill(url, solver):
    """Skyscrapers on the rows and Hit Counts on the columns, with a drawn line
    in the grid beside them."""
    base, grid, sides = REPEATING[1]
    addons = ["skyscraper", "hit-counts", "greatest-line"]
    doc = built(url, addons=addons, **base)["doc"]
    rows = [r * 6 + end for r in range(1, 5) for end in (0, 5)]
    columns = [r * 6 + c for c in range(1, 5) for r in (0, 5)]
    for key, cells in (("skyscraper", rows), ("hit-counts", columns)):
        groups = customs(doc)[OUTSIDE[key][0]]["input"]["groups"]
        groups.append({"cells": cells, "value": ""})
    clues = (*sides["skyscraper"][:2], *sides["hit-counts"][2:])
    line = [("Greatest Line", [0, 1, 8], "")]  # 1 1 3
    assert accepts(solver, ringed(doc, grid, clues, line))
    assert not accepts(
        solver, ringed(doc, grid, clues, [("Greatest Line", [0, 1, 2], "")])
    )
    for side in range(4):
        wrong = list(clues)
        wrong[side] = clues[side][:-1] + ("2" if clues[side][-1] == "1" else "1")
        assert not accepts(solver, ringed(doc, grid, wrong, line)), wrong


def the_app_accepts_two_rules_on_one_ring(url, solver):
    """Two outside-clue rules, every ordered pair of them, each on its own half
    of the ring and true there. Neither may read the other's clues, and one
    wrong clue on any side is refused by the rule that owns it."""
    for grid, (width, height), base, sides in (
        (GRID_9, (9, 9), {"house_gac": True}, CLUES_9),
        (GRID_4X6, (4, 6), {"width": 4, "height": 6, "max_digit": 6}, CLUES_4X6),
    ):
        across, half = width + 2, (height // 2, width // 2)
        left = [r * across for r in range(1, height + 1)]
        right = [cell + across - 1 for cell in left]
        top = list(range(1, width + 1))
        bottom = [(height + 1) * across + c for c in top]
        # The first rule has both ends of the upper rows and the second both
        # ends of the right-hand columns; every other line has one of each.
        # Each has one whole side.
        firsts = [*left, *right[: half[0]], *top[: half[1]]]
        seconds = [*right[half[0] :], *top[half[1] :], *bottom]
        for first, second in itertools.permutations(sides, 2):
            (a, a_false), (b, b_false) = sides[first], sides[second]
            clues = (
                a[0],
                a[1][: half[0]] + b[1][half[0] :],
                a[2][: half[1]] + b[2][half[1] :],
                b[3],
            )
            false = a_false[0] + b_false[1:]
            doc = built(url, addons=[first, second], **base)["doc"]
            for key, cells in ((first, firsts), (second, seconds)):
                groups = customs(doc)[OUTSIDE[key][0]]["input"]["groups"]
                groups.append({"cells": cells, "value": ""})
            case = f"{first} and {second} on {width}x{height}"
            assert accepts(solver, ringed(doc, grid, clues)), (
                f"{case}: the true clues {clues} are refused"
            )
            for side in range(4):
                wrong = list(clues)
                wrong[side] = clues[side][:-1] + false[side]
                assert not accepts(solver, ringed(doc, grid, wrong)), (
                    f"{case}: {wrong} is accepted"
                )
            # A cell of the grid is no clue cell: the app stops the board.
            for key in (first, second):
                stray = copy.deepcopy(doc)
                group = customs(stray)[OUTSIDE[key][0]]["input"]["groups"][0]
                group["cells"].append(across + 1)
                assert not accepts(solver, ringed(stray, grid, clues)), (
                    f"{case}: {key} takes a cell of the grid as a clue"
                )


def the_app_accepts_one_numbered_room_on_a_rectangle(url, solver):
    """Row 1's left clue is the one numbered room, and every other ring cell is
    a skyscraper clue. Row 1 is 1 4 2 5, so its first cell holds the clue."""
    addons = ["skyscraper", "numbered-rooms"]
    doc = built(url, width=4, height=6, max_digit=6, addons=addons)["doc"]
    left = [r * 6 for r in range(1, 7)]
    others = [*left[1:], *(c + 5 for c in left), *range(1, 5), *range(43, 47)]
    for key, cells in (("numbered-rooms", left[:1]), ("skyscraper", others)):
        groups = customs(doc)[OUTSIDE[key][0]]["input"]["groups"]
        groups.append({"cells": cells, "value": ""})
    rows, *sides = CLUES_4X6["skyscraper"][0]
    for clue, true in (("1", True), ("4", False)):
        board = ringed(doc, GRID_4X6, (clue + rows[1:], *sides))
        assert accepts(solver, board) == true, clue


def the_app_accepts_drawn_constraints_on_a_ringed_board(url, solver):
    """The plain-grid constraints the fit lets onto a ringed board, beside the
    rule whose clues are in the ring."""
    on_a_ring = ["greatest-line", "index-lines", "paired-diagonals"]
    true = [clue for clue in TRUE_9 if clue[0] != "Up to N"]
    false = [clues for clues in FALSE_9 if clues[0][0] != "Up to N"]
    for key in ("skyscraper", "hit-counts"):
        doc = built(url, addons=[key, *on_a_ring], house_gac=True)["doc"]
        clues = CLUES_9[key][0]
        assert accepts(solver, ringed(doc, GRID_9, clues, true)), key
        for drawn in false:
            assert not accepts(solver, ringed(doc, GRID_9, clues, drawn)), (
                f"{key}: {drawn} is accepted"
            )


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
    running = server.make_server()
    host, port = running.server_address
    assert host == "127.0.0.1", f"the combiner listens past localhost: {host}"
    threading.Thread(target=running.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{port}"
    for case in (
        every_board_ends_with_the_takeover,
        a_stack_of_all_five_is_built,
        each_addon_alone_is_built,
        the_board_is_the_size_asked,
        the_rules_text_is_one_line_per_addon,
        an_outside_clue_constraint_puts_a_ring_round_the_grid,
        a_ring_goes_round_a_board_that_is_not_square,
        hit_counts_keeps_0_out_of_the_grid,
        what_does_not_fit_is_refused_by_name,
        an_outside_clue_constraint_is_refused_where_it_cannot_work,
        outside_clue_constraints_share_a_ring,
        the_fit_says_which_constraints_share_a_ring,
        the_fit_says_which_constraints_share_a_ringed_board,
        a_base_with_no_houses_is_built,
        a_base_with_no_houses_opens_with_its_own_rule,
        the_fit_on_a_base_with_no_houses,
        a_ring_goes_round_a_base_with_no_houses,
        the_rules_text_settles_ties_where_a_line_can_repeat,
        hit_counts_handles_0_on_a_base_with_no_houses,
        what_stands_in_an_outside_clue_s_way_off_sudoku,
        sharing_a_ring_off_sudoku_still_says_to_select_the_cells,
        numbered_rooms_takes_any_sudoku_when_it_shares_the_ring,
        the_fit_warns_where_a_true_clue_is_no_digit,
        the_answer_says_what_the_setter_still_selects,
        a_fault_of_the_combiner_is_named,
        a_base_that_cannot_work_is_refused,
        a_body_that_is_no_build_request_is_an_error,
        every_answer_carries_the_fit_of_every_row,
    ):
        case(url)
    solver = SearchCount(100_000)
    the_app_accepts_a_known_solution(url, solver)
    the_app_reads_the_rows_columns_and_boxes(url, solver)
    the_app_accepts_a_solution_on_a_base_with_no_houses(url, solver)
    the_app_accepts_a_solution_inside_its_clues(url, solver)
    the_app_accepts_clues_round_a_base_with_no_houses(url, solver)
    the_app_finds_the_grid_from_its_corners_and_clues(url, solver)
    the_app_accepts_a_shared_ring_round_an_isofill(url, solver)
    the_app_accepts_two_rules_on_one_ring(url, solver)
    the_app_accepts_one_numbered_room_on_a_rectangle(url, solver)
    the_app_accepts_drawn_constraints_on_a_ringed_board(url, solver)
    solver.close()
    running.shutdown()
    print("combiner.test.py: ok")


if __name__ == "__main__":
    main()
