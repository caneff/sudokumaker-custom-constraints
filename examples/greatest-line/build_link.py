# Build the Greatest Line board's link from gen.json, or swap a candidate
# component into the committed link for `just time` (docs/real-app-timing.md).
#
#   uv run examples/greatest-line/build_link.py [--puzzle gen.json] [--out FILE]
#   uv run examples/greatest-line/build_link.py --component FILE --out FILE [--board LINK]
#   uv run examples/greatest-line/build_link.py --refresh
#
# The board is a 9x9 "sudoku" document: the app gives it rows, columns and
# boxes itself, and it has no ring. Each line is one drawn group of the Greatest
# Line constraint, and is drawn again as an olive cosmetic line through its
# cells' centres, since a drawn group shows nothing in the app. Building proves
# the board unique with CP-SAT first (line_model.prove_recorded).

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from document import NO_RING_RULES_PREFIX
from line_model import N, prove_recorded
from link_swap import swap_main
from manifest import load_manifest
from minify import minify_file
from sm_document import assert_round_trips, code_constraint, puzzle_doc
from sudoku_kit.link_codec import encode_link

MANIFEST = load_manifest(HERE)
CONSTRAINT_NAME = MANIFEST.constraint_name
TIMED_COMPONENT = MANIFEST.timed_component
RULE = (
    "Along each line, exactly one cell is greater than the sum of any two "
    "other cells on that line. Which cell this is must be determined."
)
# Olive green, thick and semi-transparent; the thermometer's default thickness.
LINE_STYLE = {"thickness": 0.3, "color": "#808000a0"}


def read_gen(puzzle_path):
    """(grid rows, lines, givens) from a gen JSON: `lines` as lists of
    (row, column), `givens` as {(row, column): digit}."""
    spec = json.loads(pathlib.Path(puzzle_path).read_text())
    lines = [[tuple(cell) for cell in line] for line in spec["lines"]]
    givens = {(r, c): int(spec["grid"][r][c]) for r, c in spec["clues"]}
    return spec["grid"], lines, givens


def board_doc(
    lines,
    givens,
    component_path=HERE / f"{TIMED_COMPONENT}.js",
    *,
    regions=None,
    extra=(),
    name=CONSTRAINT_NAME,
    author="",
    comment=NO_RING_RULES_PREFIX + RULE,
):
    """The board's document: `givens` the only filled cells, one drawn group
    and one cosmetic line per line. `regions` (cell lists) replaces the 3x3
    boxes, and `extra` constraints follow the board's own; build_fixtures.py
    passes both, with an LMD board's `name`, `author` and `comment`."""
    region_of = (
        [(r // 3) * 3 + c // 3 for r in range(N) for c in range(N)]
        if regions is None
        else _region_indices(regions)
    )
    cells = [
        {"value": givens[r, c], "given": True} if (r, c) in givens else {}
        for r in range(N)
        for c in range(N)
    ]
    groups = [{"cells": [r * N + c for r, c in line], "value": ""} for line in lines]
    drawn = [[{"x": c + 0.5, "y": r + 0.5} for r, c in line] for line in lines]
    return puzzle_doc(
        {
            "name": name,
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
                {"type": 1, "regions": region_of},
                code_constraint(
                    CONSTRAINT_NAME,
                    minify_file(HERE / "main.js"),
                    [(TIMED_COMPONENT, minify_file(component_path))],
                    groups=groups,
                    named=True,
                ),
                {
                    "name": "Greatest Lines",
                    "type": 2000,
                    "lines": drawn,
                    "style": LINE_STYLE,
                },
                *extra,
            ],
        }
    )


def _region_indices(regions):
    """Each cell's region index, row by row, from `regions` (cell lists)."""
    index = {cell: k for k, region in enumerate(regions) for cell in region}
    assert len(index) == N * N, "the regions do not cover the board once"
    return [index[r, c] for r in range(N) for c in range(N)]


def build(component_path=HERE / f"{TIMED_COMPONENT}.js", puzzle_path=HERE / "gen.json"):
    grid, lines, givens = read_gen(puzzle_path)
    prove_recorded(lines, givens, grid)
    doc = board_doc(lines, givens, component_path)
    return encode_link(doc), doc


def check(link, doc):
    p = assert_round_trips(link, doc)["puzzle"]
    assert (p["type"], p["width"], p["height"]) == ("sudoku", N, N)
    assert p["comment"] == NO_RING_RULES_PREFIX + RULE
    assert all(c.get("given") or c == {} for c in p["cells"]), (
        "a non-given cell holds a value"
    )
    mine = [
        c
        for c in p["constraints"]
        if c.get("definition", {}).get("name") == CONSTRAINT_NAME
    ]
    assert len(mine) == 1, "expected exactly one Greatest Line constraint"
    assert [c["name"] for c in mine[0]["definition"]["components"]] == [TIMED_COMPONENT]
    (drawn,) = [c for c in p["constraints"] if c["type"] == 2000]
    groups = mine[0]["input"]["groups"]
    assert len(drawn["lines"]) == len(groups), "every group is drawn once"
    for points, group in zip(drawn["lines"], groups, strict=True):
        centres = [int(pt["y"]) * N + int(pt["x"]) for pt in points]
        assert centres == group["cells"], (
            "a cosmetic line does not run through its group"
        )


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
