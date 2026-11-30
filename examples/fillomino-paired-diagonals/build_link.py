# Build the paired diagonal fillomino's link from gen.json, or swap a candidate
# component into the committed link for `just time` (docs/real-app-timing.md).
#
#   uv run examples/fillomino-paired-diagonals/build_link.py [--puzzle gen.json] [--out FILE]
#   uv run examples/fillomino-paired-diagonals/build_link.py --component FILE --out FILE [--board LINK]
#   uv run examples/fillomino-paired-diagonals/build_link.py --refresh
#
# The board is a houseless W x H "custom" document, as the fillomino example's
# is (no rows, columns or boxes), offering the digits 1 to `cap`. Each clue is
# one group of the custom constraint, its cells the diagonal walked from the
# clue's arrow by the shared geometry (paired_diagonal_board.all_clue_slots).
# The groups draw nothing, so every clue is also drawn outside the grid by the
# shared type-2002 cosmetic symbols: its value as text and an arrow along the
# diagonal. Building proves the board unique with CP-SAT first
# (board_model.prove_recorded).

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from board_model import fillomino, prove_recorded
from link_swap import swap_main
from manifest import load_manifest
from minify import minify_file
from paired_diagonal_board import all_clue_slots, drawing, groups_of
from sm_document import assert_round_trips, code_constraint, puzzle_doc
from sudoku_kit.link_codec import encode_link

MANIFEST = load_manifest(HERE)
CONSTRAINT_NAME = MANIFEST.constraint_name
TIMED_COMPONENT = MANIFEST.timed_component
SHARED_COMPONENT = HERE.parent / "_shared" / f"{TIMED_COMPONENT}.js"
FILLOMINO_COMPONENT = HERE.parent / "fillomino" / "FillominoComponent.js"
# Fillomino is not sudoku, so the rules text carries no sudoku sentence.
RULE = (
    "Fillomino: Place a digit from 1-{cap} in every cell. Orthogonally "
    "connected cells with the same digit are regions; the number of cells in "
    "a region has to equal its digit. Two regions of the same size may not "
    "touch orthogonally. "
    "Paired diagonal clues: each arrow points along a diagonal to the far "
    "edge of the grid, and each number is on exactly two arrows. One of the "
    "two is a little killer and the other is a look-and-say clue, and which "
    "is which must be worked out. Little killer: the digits on the diagonal "
    "add up to the number. Look-and-say: read the number as pairs of a count "
    "and a digit, so 2315 means two 3s and one 5; a digit the number does not "
    "name may appear any number of times, and a count of 0 means that digit "
    "does not appear. Digits may repeat on a diagonal in both. A cell of 10 "
    "or more counts each of its digits on its own: a 12 is a 1 and a 2, and a "
    "10 is a 1 and a 0. Neither arrow may satisfy both readings: a little "
    "killer diagonal does not also read as its look-and-say clue, and a "
    "look-and-say diagonal does not also add up to its number."
)


def read_gen(puzzle_path):
    """(board, grid rows, clues, givens) from a gen JSON. `board` is the
    fillomino.Board, `grid` its rows of ints, `clues` one dict per clue in the
    file's order (its `value`, `outside` cell, `direction` and `cells` walked
    from the arrow) and `givens` {(row, column): digit}."""
    spec = json.loads(pathlib.Path(puzzle_path).read_text())
    board = fillomino.Board.of(spec["width"], spec["height"], cap=spec["cap"])
    assert [len(row) for row in spec["grid"]] == [board.width] * board.height
    slots = {(o, d): cells for o, d, cells in all_clue_slots(board.width, board.height)}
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
    givens = {(r, c): spec["grid"][r][c] for r, c in spec["givens"]}
    return board, spec["grid"], clues, givens


def board_doc(
    board,
    clues,
    givens,
    component_paths=(FILLOMINO_COMPONENT, SHARED_COMPONENT),
    *,
    author="",
    keep_comments=False,
):
    """The board's document: `givens` the only filled cells, one group and one
    arrow with its text per clue, and the digits 1 to the board's cap on offer.
    `component_paths` are the two component files, the fillomino's first."""
    cells = [
        {"value": givens[r, c], "given": True} if (r, c) in givens else {}
        for r in range(board.height)
        for c in range(board.width)
    ]
    names = ["FillominoComponent", TIMED_COMPONENT]
    return puzzle_doc(
        {
            "name": CONSTRAINT_NAME,
            "author": author,
            "comment": RULE.format(cap=board.cap),
            "type": "custom",
            "width": board.width,
            "height": board.height,
            "minDigit": 1,
            "maxDigit": board.cap,
            "cells": cells,
            "constraints": [
                {"type": 0},
                code_constraint(
                    CONSTRAINT_NAME,
                    minify_file(HERE / "main.js", keep_comments),
                    [
                        (name, minify_file(path, keep_comments))
                        for name, path in zip(names, component_paths, strict=True)
                    ],
                    groups=groups_of(clues, board.width),
                    named=True,
                ),
                drawing(clues),
            ],
        }
    )


def build(
    component_paths=(FILLOMINO_COMPONENT, SHARED_COMPONENT),
    puzzle_path=None,
    *,
    prove=True,
):
    board, grid, clues, givens = read_gen(puzzle_path or HERE / "gen.json")
    if prove:
        prove_recorded(board, [(c["value"], c["cells"]) for c in clues], givens, grid)
    doc = board_doc(board, clues, givens, component_paths)
    return encode_link(doc), doc


def check(link, doc):
    p = assert_round_trips(link, doc)["puzzle"]
    width, height = p["width"], p["height"]
    assert p["type"] == "custom" and width != height, "a non-square custom board"
    assert (p["minDigit"], p["maxDigit"]) == (1, 29)
    assert p["comment"] == RULE.format(cap=29)
    assert not any("houses" in k for k in p)
    assert all(c.get("given") or c == {} for c in p["cells"]), (
        "a non-given cell holds a value"
    )
    assert p["constraints"][0] == {"type": 0}, "given-digits constraint missing"
    (mine,) = [
        c
        for c in p["constraints"]
        if c.get("definition", {}).get("name") == CONSTRAINT_NAME
    ]
    assert [c["name"] for c in mine["definition"]["components"]] == [
        "FillominoComponent",
        TIMED_COMPONENT,
    ]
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
        assert not (0 < x < width and 0 < y < height), "a symbol sits on the grid"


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
