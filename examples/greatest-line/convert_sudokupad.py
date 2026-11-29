# A one-off SudokuPad reader for the Greatest Line timing fixtures (#1006):
# a SudokuPad puzzle's decoded JSON in, the board it describes out. It reads
# the two formats the four LMD fixtures come in and only what they use:
#
# - "scl", SudokuPad's own JSON (`cells`, `regions`, `lines` drawn through
#   cell centres as `wayPoints`, black dots as round black `overlays`);
# - "fpuz", f-puzzles JSON (`grid` with per-cell `value` and `region`, `line`
#   as lists of "R<r>C<c>" names).
#
# Anything else the puzzle carries is refused, so a constraint is never
# dropped silently. Lines of other colours are decoration (Olive Garden's
# garden, Dorlir's Line's frame) and are left out: a fixture names the colour
# of its rule lines. Not a general importer (spec #1002, Out of Scope).
#
#   uv run examples/greatest-line/convert_sudokupad.py <sudokupad id> > sudokupad/<board>.json
#
# fetches a puzzle from sudokupad.app and prints its decoded JSON: how the
# saved puzzles under sudokupad/ were made. Only that step decodes
# lz-string, through `lzstring`, the package sudoku-kit already brings into
# the project environment; the converter reads the saved JSON.

import itertools
import json
import math
import re
import sys
import urllib.request
from typing import NamedTuple

N = 9
DOT_RATIO = 2  # a black Kropki dot: one digit is double the other
SCL_KEYS = {"id", "metadata", "cages", "cells", "regions", "lines", "overlays"}
FPUZ_KEYS = {
    "size",
    "title",
    "author",
    "ruleset",
    "grid",
    "line",
    "solution",
    "disabledlogic",
    "truecandidatesoptions",
}


class Board(NamedTuple):
    title: str
    regions: list  # lists of (row, column), one per region
    givens: dict  # {(row, column): digit}
    lines: list  # lists of (row, column), in line order, each cell once
    dots: list  # ((row, column), (row, column), ratio)
    solution: list  # nine strings of digits, the setter's recorded solution


def convert(data, line_color):
    """The Board `data` (a decoded SudokuPad puzzle) describes, its lines the
    ones drawn in `line_color`. Raises ValueError on a feature it does not
    carry, and when no line has `line_color`."""
    board = _fpuz(data, line_color) if "grid" in data else _scl(data, line_color)
    if not board.lines:
        raise ValueError(f"no line is drawn in {line_color}")
    return board


def _refuse_unknown(data, known):
    extra = sorted(k for k, v in data.items() if k not in known and v)
    if extra:
        raise ValueError(f"the puzzle carries what the converter does not: {extra}")


def _scl(data, line_color):
    _refuse_unknown(data, SCL_KEYS)
    if data.get("cages"):
        raise ValueError("the puzzle has cages")
    meta = data["metadata"]
    givens = {
        (r, c): int(cell["value"])
        for r, row in enumerate(data["cells"])
        for c, cell in enumerate(row)
        if "value" in cell
    }
    regions = [[tuple(cell) for cell in region] for region in data["regions"]]
    lines = [
        _cells_on(line["wayPoints"])
        for line in data["lines"]
        if line["color"] == line_color
    ]
    dots = [_dot(o) for o in data.get("overlays", [])]
    sol = meta["solution"]
    return Board(
        meta["title"],
        regions,
        givens,
        lines,
        dots,
        [sol[r * N : (r + 1) * N] for r in range(N)],
    )


def _cells_on(way_points):
    """The cells whose centres the polyline through `way_points` ((row,
    column) pairs) passes, in order, each once: a closed loop lists its
    start once, and a corner the line is drawn from is no cell."""
    cells = []
    for (r0, c0), (r1, c1) in itertools.pairwise(way_points):
        dr, dc = r1 - r0, c1 - c0
        if dr and dc and abs(dr) != abs(dc):
            raise ValueError(
                f"a segment off the 45-degree grid: {(r0, c0)}->{(r1, c1)}"
            )
        steps = round(2 * max(abs(dr), abs(dc)))
        for k in range(steps + 1):
            r, c = r0 + dr * k / steps, c0 + dc * k / steps
            if _is_centre(r) and _is_centre(c):
                cell = (int(r), int(c))
                if cell not in cells:
                    cells.append(cell)
    return cells


def _is_centre(v):
    return math.isclose(v % 1, 0.5)


def _dot(overlay):
    """The pair a round black overlay on a cell edge marks."""
    if not (overlay.get("rounded") and overlay.get("backgroundColor") == "#000000"):
        raise ValueError(f"an overlay that is no black dot: {overlay}")
    r, c = overlay["center"]
    a = (math.floor(r - 0.5), math.floor(c - 0.5))
    b = (math.ceil(r - 0.5), math.ceil(c - 0.5))
    if a == b or abs(a[0] - b[0]) + abs(a[1] - b[1]) != 1:
        raise ValueError(f"a dot on no edge between two cells: {overlay}")
    return (a, b, DOT_RATIO)


def _fpuz(data, line_color):
    _refuse_unknown(data, FPUZ_KEYS)
    if data["size"] != N:
        raise ValueError(f"a {data['size']}x{data['size']} board")
    givens, region_of = {}, {}
    for r, row in enumerate(data["grid"]):
        for c, cell in enumerate(row):
            if cell.get("given"):
                givens[r, c] = int(cell["value"])
            region_of[r, c] = cell.get("region", (r // 3) * 3 + c // 3)
    regions = [
        [cell for cell in sorted(region_of) if region_of[cell] == k] for k in range(N)
    ]
    lines = [
        [_cell_named(name) for name in path]
        for entry in data.get("line", [])
        if entry.get("outlineC") == line_color
        for path in entry["lines"]
    ]
    sol = "".join(str(d) for d in data["solution"])
    return Board(
        data["title"],
        regions,
        givens,
        lines,
        [],
        [sol[r * N : (r + 1) * N] for r in range(N)],
    )


def _cell_named(name):
    m = re.fullmatch(r"R(\d+)C(\d+)", name)
    if m is None:
        raise ValueError(f"not an f-puzzles cell name: {name!r}")
    return (int(m[1]) - 1, int(m[2]) - 1)


def decode(text):
    """A SudokuPad puzzle string ("scl..." or "fpuz...") as its JSON."""
    from lzstring import LZString

    for prefix in ("fpuz", "scl"):
        if text.startswith(prefix):
            return json.loads(LZString.decompressFromBase64(text[len(prefix) :]))
    raise ValueError(f"not a SudokuPad puzzle string: {text[:16]!r}")


def fetch(puzzle_id):
    url = f"https://sudokupad.app/api/puzzle/{puzzle_id}"
    request = urllib.request.Request(url, headers={"User-Agent": "puzzle-converter"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return decode(response.read().decode().strip())


if __name__ == "__main__":
    print(json.dumps(fetch(sys.argv[1]), indent=1))
