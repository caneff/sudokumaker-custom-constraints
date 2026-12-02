# Build the Index Lines board's link from gen.json, or swap a candidate
# component into the committed link for `just time` (docs/real-app-timing.md).
#
#   uv run examples/index-lines/build_link.py [--out FILE]
#   uv run examples/index-lines/build_link.py --catalog --out FILE
#   uv run examples/index-lines/build_link.py [--catalog] --gen FILE --out FILE
#   uv run examples/index-lines/build_link.py --component FILE --out FILE [--board LINK]
#   uv run examples/index-lines/build_link.py --refresh
#
# The board is ChinStrap's catalog example (gen.json's `source`): a 9x9
# "sudoku" document, so the app gives it rows, columns and boxes itself, and
# it has no ring. Each line is one drawn group of the Index Lines
# constraint, its cells from the line's start, and is drawn again as a
# cosmetic line with a diamond on its first cell, in the catalog board's
# colours. Building proves the board unique with CP-SAT first.
#
# --catalog builds the same board on the catalog's composition instead
# (catalog-backend.txt, built-ins only, no component of ours): the baseline the
# README's timing rows compare against. --gen builds another board recorded
# in gen.json's shape instead, such as timing_board.json, the hunted board the
# second pair of timing rows is measured on.

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from document import NO_RING_RULES_PREFIX
from index_model import N, prove_recorded
from link_swap import swap_main
from manifest import load_manifest
from minify import minify_file
from sm_document import assert_round_trips, code_constraint, puzzle_doc
from sudoku_kit.link_codec import encode_link

MANIFEST = load_manifest(HERE)
CONSTRAINT_NAME = MANIFEST.constraint_name
TIMED_COMPONENT = MANIFEST.timed_component
# The second component main.js registers: it prunes nothing and only counts in
# the app's branch-cell ranking.
RANK_COMPONENT = "IndexLineRankComponent"
RULE = (
    "On an index line, the digit in the Nth cell along the line (starting "
    "from the diamond) is the position along the line where the digit N "
    "appears. E.g. 3214 is a valid line: the 1st digit, 3, says the 3rd "
    "digit is a 1. Index lines by Marty Sears;"
)


def rules(author):
    """The board's rules text, crediting `author` (the gen JSON's) for it."""
    return f"{NO_RING_RULES_PREFIX}{RULE} this board by {author}."


# The catalog board's light blue, for the lines and their start diamonds.
COLOUR = "#9ae9f6ff"
LINE_STYLE = {"thickness": 0.15, "color": COLOUR}
DIAMOND = {
    "type": "rectangle",
    "width": 0.5,
    "height": 0.5,
    "angle": 45,
    "strokeWidth": 0,
    "stroke": "#000000",
    "fill": COLOUR,
}
# The catalog's own backend for this rule, verbatim: per line, a
# ConsecutiveDigitsSet, a PredefinedCandidates of 1..L and one Index per cell
# (docs/research/2026-11-30-index-lines-prior-art.md). A text file, not .js,
# so the linter leaves its style as the catalog wrote it.
CATALOG_BACKEND = (HERE / "catalog-backend.txt").read_text()


def read_gen(puzzle_path):
    """(grid rows, lines, givens, author) from a gen JSON: `lines` as lists of
    (row, column) from each line's start, `givens` as {(row, column): digit}."""
    spec = json.loads(pathlib.Path(puzzle_path).read_text())
    lines = [[tuple(cell) for cell in line] for line in spec["lines"]]
    givens = {(r, c): int(spec["grid"][r][c]) for r, c in spec["clues"]}
    return spec["grid"], lines, givens, spec["author"]


def board_doc(
    lines,
    givens,
    author,
    component_path=HERE / f"{TIMED_COMPONENT}.js",
    *,
    catalog=False,
):
    """The board's document, credited to `author`: `givens` the only filled
    cells, one drawn group, one cosmetic line and one start diamond per line.
    `catalog` swaps in CATALOG_BACKEND and ships no component."""
    cells = [
        {"value": givens[r, c], "given": True} if (r, c) in givens else {}
        for r in range(N)
        for c in range(N)
    ]
    groups = [{"cells": [r * N + c for r, c in line], "value": ""} for line in lines]
    backend, components = (
        (CATALOG_BACKEND, [])
        if catalog
        else (
            minify_file(HERE / "main.js"),
            [
                (TIMED_COMPONENT, minify_file(component_path)),
                (RANK_COMPONENT, minify_file(HERE / f"{RANK_COMPONENT}.js")),
            ],
        )
    )
    return puzzle_doc(
        {
            "name": CONSTRAINT_NAME,
            "author": author,
            "comment": rules(author),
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
                    CONSTRAINT_NAME, backend, components, groups=groups, named=True
                ),
                {
                    "type": 2000,
                    "lines": [
                        [{"x": c + 0.5, "y": r + 0.5} for r, c in line]
                        for line in lines
                    ],
                    "style": LINE_STYLE,
                },
                {
                    "type": 2002,
                    "params": [DIAMOND],
                    "symbols": [
                        [c + 0.5, r + 0.5] for r, c in (line[0] for line in lines)
                    ],
                },
            ],
        }
    )


def build(
    component_path=HERE / f"{TIMED_COMPONENT}.js",
    puzzle_path=HERE / "gen.json",
    *,
    catalog=False,
):
    grid, lines, givens, author = read_gen(puzzle_path)
    prove_recorded(lines, givens, grid)
    doc = board_doc(lines, givens, author, component_path, catalog=catalog)
    return encode_link(doc), doc


def check(link, doc):
    p = assert_round_trips(link, doc)["puzzle"]
    assert (p["type"], p["width"], p["height"]) == ("sudoku", N, N)
    assert p["comment"] == rules(p["author"])
    assert all(c.get("given") or c == {} for c in p["cells"]), (
        "a non-given cell holds a value"
    )
    mine = [
        c
        for c in p["constraints"]
        if c.get("definition", {}).get("name") == CONSTRAINT_NAME
    ]
    assert len(mine) == 1, "expected exactly one Index Lines constraint"
    groups = [g["cells"] for g in mine[0]["input"]["groups"]]
    (drawn,) = [c for c in p["constraints"] if c["type"] == 2000]
    centres = [
        [int(pt["y"]) * N + int(pt["x"]) for pt in points] for points in drawn["lines"]
    ]
    assert centres == groups, (
        "a cosmetic line does not run through its group from its start"
    )
    (marks,) = [c for c in p["constraints"] if c["type"] == 2002]
    starts = [int(y) * N + int(x) for x, y in marks["symbols"]]
    assert starts == [g[0] for g in groups], "a diamond is not on its line's first cell"


def write(out, *, catalog=False, puzzle_path=HERE / "gen.json"):
    link, doc = build(puzzle_path=puzzle_path, catalog=catalog)
    check(link, doc)
    pathlib.Path(out).write_text(link + "\n")
    print(f"wrote {out} ({len(link)} chars)")


def rebuild(args, parser):
    if (args.catalog or args.gen) and args.out is None:
        parser.error("--catalog and --gen build a comparison link; give --out")
    write(
        args.out or HERE / "PUZZLE_LINK.txt",
        catalog=args.catalog,
        puzzle_path=args.gen or HERE / "gen.json",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--catalog",
        action="store_true",
        help="build the board on the catalog's composition (needs --out)",
    )
    p.add_argument(
        "--gen",
        help="build the board recorded in this gen JSON instead (needs --out)",
    )
    swap_main(HERE, p, rebuild)
