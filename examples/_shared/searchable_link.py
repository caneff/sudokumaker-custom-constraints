# Turn a finished puzzle link into a searchable link: one the app must
# actually search, not just verify.
#
# A shared/finished SudokuMaker link stores the whole solution in the cells
# (every non-given cell already holds its answer). Loaded as-is, the app's
# "check unique" solver only confirms an already-filled grid -- tens of
# milliseconds, no search. To time the real solver you must first empty the
# interior so it solves from the givens.
#
# To compare two code variants, empty each half of a same-board pair -- the
# "ours" link and the "original" link an example's build_original.py writes.
#
#   uv run examples/_shared/searchable_link.py empty a.txt a_searchable.txt
#
# The interior is the grid minus its outer ring (row/col 0 and W-1). The ring
# holds the outside clues (Numbered Rooms, Skyscraper), so it stays; only inner
# non-given cells lose their stored value.
#
#   uv run examples/_shared/searchable_link.py strip a.txt a_searchable.txt
#
# `strip` is the stricter mode: keep only given cells, drop every value and
# pencil mark from the rest. Use it for any puzzle whose clues are all givens
# (ISOFILL). Timing with entered values present is not a timing: the app then
# reports a verdict "based on already entered values" and the solver never
# searches.
#
# Why does `empty` keep the whole ring instead of "keep givens, empty the rest"?
# Because a clue is not always a given. Numbered Rooms stores its 36 outside
# clues as non-given cell VALUES in the ring, not as givens -- and no ring cell
# is a given at all: even the four corners, which belong to no line, are held
# by a component rather than filled in.
# Empty every non-given cell and you delete the clues -- verified:
# the app then reports the puzzle "not unique". The given flag does not separate
# clue from solution here, so we separate them by position instead.

import pathlib
import sys

from sudoku_kit.link_codec import decode_puzzle, encode_link

_CLASSIC_SIZE = 9


def board_size(doc):
    """(width, height), read as gridfind's boundary.py reads it: `width` (with
    `height`), else `size` for a square board, else the classic 9x9 the app
    leaves both out of. Raises ValueError when the cells do not fill it."""
    puzzle = doc["puzzle"]
    if "width" in puzzle:
        w = puzzle["width"]
        h = puzzle.get("height", w)
    else:
        w = h = puzzle.get("size", _CLASSIC_SIZE)
    if len(puzzle["cells"]) != w * h:
        raise ValueError(
            f"{len(puzzle['cells'])} cells do not match a {w}x{h} board; "
            "refusing to guess the ring"
        )
    return w, h


def empty_interior(doc):
    """Drop the stored value from every inner non-given cell. Returns doc."""
    w, h = board_size(doc)
    for i, cell in enumerate(doc["puzzle"]["cells"]):
        row, col = divmod(i, w)
        inner = 0 < row < h - 1 and 0 < col < w - 1
        if inner and not cell.get("given"):
            cell.clear()
    return doc


def strip_to_givens(doc):
    """Clear every non-given cell entirely (value, pencil marks, all). Returns doc."""
    for cell in doc["puzzle"]["cells"]:
        if not cell.get("given"):
            cell.clear()
    return doc


MODES = {"empty": empty_interior, "strip": strip_to_givens}


def check_searchable(doc, ring_clues=False):
    """Raise ValueError unless every non-given cell is empty. With ring_clues,
    outer-ring cells may keep a value (edge-clue puzzles store clues there).
    This is the gate: a timing run on a grid with entered values or pencil
    marks is not a timing, and the app says so in its verdict."""
    w, h = board_size(doc)
    bad = []
    for i, cell in enumerate(doc["puzzle"]["cells"]):
        if cell.get("given") or not cell:
            continue
        row, col = divmod(i, w)
        on_ring = row in (0, h - 1) or col in (0, w - 1)
        if ring_clues and on_ring and set(cell) == {"value"}:
            continue
        bad.append(i)
    if bad:
        raise ValueError(
            f"{len(bad)} non-given cells hold values or pencil marks "
            f"(first: {bad[:5]}); strip the link first (searchable_link.py strip)"
        )


def empty_link_file(src_path, out_path, mode="empty"):
    """Read the link at src_path, apply the mode, check it, write it to out_path."""
    doc = MODES[mode](decode_puzzle(pathlib.Path(src_path).read_text().strip()))
    check_searchable(doc, ring_clues=(mode == "empty"))
    pathlib.Path(out_path).write_text(encode_link(doc))


def main(argv):
    if len(argv) != 4 or argv[1] not in MODES:
        raise SystemExit("usage: searchable_link.py empty|strip <src_link> <out_link>")
    _, mode, src, out = argv
    empty_link_file(src, out, mode)
    print(f"wrote {out}")


if __name__ == "__main__":
    main(sys.argv)
