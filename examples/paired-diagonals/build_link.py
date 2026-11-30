# Build the paired diagonal clue board's link from gen.json, or swap a candidate
# component into the committed link for `just time` (docs/real-app-timing.md).
#
#   uv run examples/paired-diagonals/build_link.py [--puzzle gen.json] [--out FILE]
#   uv run examples/paired-diagonals/build_link.py --component FILE --out FILE [--board LINK]
#   uv run examples/paired-diagonals/build_link.py --refresh
#
# The board is a 9x9 "sudoku" document: the app gives it rows, columns and
# boxes itself, and it has no ring. Each clue is one group of the custom
# constraint, its cells the diagonal walked from the clue's arrow by this
# folder's own geometry (diagonal_model.all_clue_slots). A group draws nothing
# in the app, so every clue is also drawn outside the grid by a type-2002
# cosmetic symbols constraint: its value as text and an arrow pointing along
# the diagonal (docs/patterns.md, the arrow's document shape). Building proves
# the board unique with CP-SAT first (diagonal_model.prove_recorded).

import argparse
import json
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from diagonal_model import DIRECTIONS, N, all_clue_slots, prove_recorded
from document import NO_RING_RULES_PREFIX
from link_swap import swap_main
from manifest import load_manifest
from minify import minify_file
from no_ring import LABEL_STYLE
from sm_document import assert_round_trips, code_constraint, puzzle_doc
from sudoku_kit.link_codec import encode_link

MANIFEST = load_manifest(HERE)
CONSTRAINT_NAME = MANIFEST.constraint_name
TIMED_COMPONENT = MANIFEST.timed_component
SHARED_COMPONENT = HERE.parent / "_shared" / f"{TIMED_COMPONENT}.js"
RULE = (
    "Each arrow points along a diagonal to the far edge of the grid, and each "
    "number is on exactly two arrows. One of the two is a little killer and "
    "the other is a look-and-say clue, and which is which must be worked "
    "out. Little killer: the digits on the diagonal add up to the number. "
    "Look-and-say: read the number as pairs of a count and a digit, so 2315 "
    "means two 3s and one 5; a digit the number does not name may appear any "
    "number of times, and a count of 0 means that digit does not appear. "
    "Digits may repeat on a diagonal in both. A cell of 10 or more counts "
    "each of its digits on its own (a 12 is a 1 and a 2), though every cell "
    "here is 1 to 9. Neither arrow may satisfy both readings: a little "
    "killer diagonal does not also read as its look-and-say clue, and a "
    "look-and-say diagonal does not also add up to its number."
)
# Where the arrow and the text stand in their outside cell, as a fraction of a
# cell along the diagonal's direction from the cell's centre: the arrow on the
# grid side and the text away from it, so the two never overlap.
ARROW_SHIFT = 0.28
TEXT_SHIFT = -0.2
ARROW_STYLE = {
    "type": "arrow",
    "length": 0.3,
    "headSize": 0.12,
    "strokeWidth": 0.02,
    "stroke": "#000000",
    "fill": "#ffffff",
}


def read_gen(puzzle_path):
    """(grid rows, clues, givens) from a gen JSON. `clues` is one dict per
    clue, in the file's order: its `value`, its `outside` cell, its
    `direction` and its `cells` walked from the arrow. `givens` is
    {(row, column): digit}."""
    spec = json.loads(pathlib.Path(puzzle_path).read_text())
    slots = {(o, d): cells for o, d, cells in all_clue_slots()}
    clues = []
    for pair in spec["pairs"]:
        for arrow in pair["arrows"]:
            key = (tuple(arrow["outside"]), tuple(arrow["direction"]))
            assert key in slots, f"no diagonal starts at {key}"
            clues.append(
                {
                    "value": pair["value"],
                    "outside": key[0],
                    "direction": key[1],
                    "cells": slots[key],
                }
            )
    givens = {(r, c): int(spec["grid"][r][c]) for r, c in spec["givens"]}
    return spec["grid"], clues, givens


def drawing(clues):
    """The type-2002 cosmetic symbols of every clue: an arrow and the clue's
    value as text, both in the clue's outside cell. `params` holds the four
    arrow angles then one text style per clue value (a pair shares one), and
    `symbols` one point per arrow and per text, each indexing `params`."""
    angles = sorted(
        {math.degrees(math.atan2(dr, dc)) for dr, dc in DIRECTIONS}, reverse=True
    )
    params = [{**ARROW_STYLE, "angle": round(a)} for a in angles]
    text_index = {}
    symbols = []
    for clue in clues:
        (orow, ocol), (dr, dc) = clue["outside"], clue["direction"]
        centre = (ocol + 0.5, orow + 0.5)
        angle = round(math.degrees(math.atan2(dr, dc)))
        symbols.append(
            [
                centre[0] + ARROW_SHIFT * dc,
                centre[1] + ARROW_SHIFT * dr,
                next(i for i, p in enumerate(params) if p["angle"] == angle),
            ]
        )
        if clue["value"] not in text_index:
            text_index[clue["value"]] = len(params)
            params.append({**LABEL_STYLE, "text": clue["value"]})
        symbols.append(
            [
                centre[0] + TEXT_SHIFT * dc,
                centre[1] + TEXT_SHIFT * dr,
                text_index[clue["value"]],
            ]
        )
    return {
        "name": "Paired Diagonal Clue arrows",
        "type": 2002,
        "params": params,
        "symbols": symbols,
    }


def board_doc(
    clues,
    givens,
    component_path=SHARED_COMPONENT,
    *,
    author="",
    comment=NO_RING_RULES_PREFIX + RULE,
):
    """The board's document: `givens` the only filled cells, one group and one
    arrow with its text per clue."""
    cells = [
        {"value": givens[r, c], "given": True} if (r, c) in givens else {}
        for r in range(N)
        for c in range(N)
    ]
    groups = [
        {"cells": [r * N + c for r, c in clue["cells"]], "value": clue["value"]}
        for clue in clues
    ]
    return puzzle_doc(
        {
            "name": CONSTRAINT_NAME,
            "author": author,
            "comment": comment,
            "type": "sudoku",
            "width": N,
            "height": N,
            "minDigit": 1,
            "maxDigit": N,
            "cells": cells,
            "constraints": [
                {"type": 0},
                {
                    "type": 1,
                    "regions": [
                        (r // 3) * 3 + c // 3 for r in range(N) for c in range(N)
                    ],
                },
                code_constraint(
                    CONSTRAINT_NAME,
                    minify_file(HERE / "main.js"),
                    [(TIMED_COMPONENT, minify_file(component_path))],
                    groups=groups,
                    named=True,
                ),
                drawing(clues),
            ],
        }
    )


def build(component_path=SHARED_COMPONENT, puzzle_path=HERE / "gen.json"):
    grid, clues, givens = read_gen(puzzle_path)
    prove_recorded([(c["value"], c["cells"]) for c in clues], givens, grid)
    doc = board_doc(clues, givens, component_path)
    return encode_link(doc), doc


def check(link, doc):
    p = assert_round_trips(link, doc)["puzzle"]
    assert (p["type"], p["width"], p["height"]) == ("sudoku", N, N)
    assert p["comment"] == NO_RING_RULES_PREFIX + RULE
    assert all(c.get("given") or c == {} for c in p["cells"]), (
        "a non-given cell holds a value"
    )
    (mine,) = [
        c
        for c in p["constraints"]
        if c.get("definition", {}).get("name") == CONSTRAINT_NAME
    ]
    assert [c["name"] for c in mine["definition"]["components"]] == [TIMED_COMPONENT]
    groups = mine["input"]["groups"]
    (drawn,) = [c for c in p["constraints"] if c["type"] == 2002]
    texts = {i: q["text"] for i, q in enumerate(drawn["params"]) if q["type"] == "text"}
    arrows = {i for i, q in enumerate(drawn["params"]) if q["type"] == "arrow"}
    drawn_texts = [texts[s[2]] for s in drawn["symbols"] if s[2] in texts]
    assert drawn_texts == [g["value"] for g in groups], (
        "every clue's value is drawn once"
    )
    assert sum(s[2] in arrows for s in drawn["symbols"]) == len(groups), (
        "every clue has an arrow"
    )
    for x, y, _ in drawn["symbols"]:
        assert not (0 < x < N and 0 < y < N), "a symbol sits on the grid"


def write(puzzle_path, out):
    link, doc = build(puzzle_path=puzzle_path)
    check(link, doc)
    pathlib.Path(out).write_text(link + "\n")
    print(f"wrote {out} ({len(link)} chars)")


def rebuild(args, _parser):
    write(args.puzzle, args.out or HERE / "PUZZLE_LINK.txt")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--puzzle", default=HERE / "gen.json")
    swap_main(HERE, p, rebuild)
