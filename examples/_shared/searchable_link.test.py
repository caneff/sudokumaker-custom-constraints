# empty_interior drops inner non-given values, keeps givens and the outer
# ring. empty_link_file wraps it as a file-to-file step (used by both this
# module's own CLI and examples/_shared/time_example.py).
#
#   uv run examples/_shared/searchable_link.test.py

import copy
import pathlib
import tempfile

from searchable_link import (
    check_searchable,
    empty_interior,
    empty_link_file,
    strip_to_givens,
)
from sudoku_kit.link_codec import decode_puzzle, encode_link

HERE = pathlib.Path(__file__).parent
SRC = HERE.parent / "skyscraper" / "PUZZLE_LINK_6x6.txt"
ISO_SRC = HERE.parent / "isofill" / "PUZZLE_LINK.txt"
CLASSIC_SRC = HERE.parent / "greatest-line" / "PUZZLE_LINK.txt"  # 9x9


def dirty(src, out):
    """Write `src` back with a value in every non-given cell.

    Every shipped link is given-only — check_layout.py enforces it — so the
    searchable-link steps have nothing to strip from one. These fixtures put
    the entered values back, which is the board shape the searchable-link
    steps exist to clean up.
    """
    doc = decode_puzzle(src.read_text().rstrip("\n"))
    for i, c in enumerate(doc["puzzle"]["cells"]):
        if not c.get("given"):
            c["value"] = i % 9 + 1
    out.write_text(encode_link(doc))
    return out


if __name__ == "__main__":
    fixtures = tempfile.TemporaryDirectory()
    LINK_FILE = dirty(SRC, pathlib.Path(fixtures.name) / "link.txt")
    ISO = dirty(ISO_SRC, pathlib.Path(fixtures.name) / "iso.txt")

    doc = decode_puzzle(LINK_FILE.read_text().rstrip("\n"))
    w, h = doc["puzzle"]["width"], doc["puzzle"]["height"]
    before = copy.deepcopy(doc["puzzle"]["cells"])
    inner_filled = [
        i
        for i, c in enumerate(before)
        if 0 < i // w < h - 1 and 0 < i % w < w - 1 and not c.get("given")
    ]
    assert inner_filled, "fixture has no inner non-given cells to empty"
    ring_valued = [
        i
        for i, c in enumerate(before)
        if (i // w in (0, h - 1) or i % w in (0, w - 1)) and "value" in c
    ]
    assert ring_valued, "fixture has no ring cell holding a value to keep"

    empty_interior(doc)
    cells = doc["puzzle"]["cells"]

    for i in inner_filled:
        assert "value" not in cells[i], f"inner cell {i} kept its value"
    for i, c in enumerate(cells):
        if c.get("given"):
            assert "value" in c, f"given cell {i} lost its value"
        on_ring = i // w in (0, h - 1) or i % w in (0, w - 1)
        if on_ring and "value" in before[i]:
            assert "value" in c, f"outer-ring cell {i} lost its value"

    # strip keeps only given cells; every other cell is empty
    doc2 = decode_puzzle(LINK_FILE.read_text().rstrip("\n"))
    strip_to_givens(doc2)
    for i, c in enumerate(doc2["puzzle"]["cells"]):
        if c.get("given"):
            assert "value" in c, f"strip: given cell {i} lost its value"
        else:
            assert c == {}, f"strip: non-given cell {i} not empty: {c}"
    assert any(c.get("given") for c in doc2["puzzle"]["cells"]), (
        "strip removed all givens"
    )

    with tempfile.TemporaryDirectory() as tmp:
        out = pathlib.Path(tmp) / "searchable.txt"
        empty_link_file(LINK_FILE, out)
        via_file = decode_puzzle(out.read_text().rstrip("\n"))
        assert via_file == doc, "empty_link_file did not match empty_interior"

    # check_searchable: the enforcement. A link with entered values is
    # refused; a searchable one passes; ring values pass only with ring_clues.
    shipped = decode_puzzle(ISO.read_text().rstrip("\n"))
    # every non-given cell holding anything is one the refusal must count
    held = sum(1 for c in shipped["puzzle"]["cells"] if c and not c.get("given"))
    assert held, "fixture has no entered cells for the refusal to count"
    try:
        check_searchable(shipped)
        raise AssertionError("check_searchable accepted a link with entered values")
    except ValueError as e:
        assert f"{held} non-given cells" in str(e), str(e)
    check_searchable(strip_to_givens(decode_puzzle(ISO.read_text().rstrip("\n"))))
    ring_kept = empty_interior(decode_puzzle(ISO.read_text().rstrip("\n")))
    try:
        check_searchable(ring_kept)
        raise AssertionError("check_searchable accepted ring values without ring_clues")
    except ValueError as e:
        assert "non-given cells" in str(e), str(e)
    check_searchable(ring_kept, ring_clues=True)

    # empty clears pencil marks from inner cells, not just values
    marked = decode_puzzle(LINK_FILE.read_text().rstrip("\n"))
    inner = next(i for i in inner_filled)
    marked["puzzle"]["cells"][inner]["pencilMarks"] = [1, 2]
    empty_interior(marked)
    assert marked["puzzle"]["cells"][inner] == {}, "empty left pencil marks"

    # empty_link_file refuses to write a link that is not searchable: an
    # outer-ring cell holding a value AND pencil marks survives `empty` (the
    # ring is kept) but is not a bare clue, so the check must raise and leave
    # no output file behind.
    ring_marked = decode_puzzle(LINK_FILE.read_text().rstrip("\n"))
    ring_cell = next(
        i
        for i in range(w)  # top row
        if not ring_marked["puzzle"]["cells"][i].get("given")
    )
    ring_marked["puzzle"]["cells"][ring_cell] = {"value": 3, "pencilMarks": [1, 2]}
    with tempfile.TemporaryDirectory() as tmp:
        src = pathlib.Path(tmp) / "marked.txt"
        src.write_text(encode_link(ring_marked))
        out = pathlib.Path(tmp) / "searchable.txt"
        try:
            empty_link_file(src, out, "empty")
            raise AssertionError("empty_link_file wrote a link that is not searchable")
        except ValueError as e:
            assert "non-given cells" in str(e), str(e)
        assert not out.exists(), "a refused link must not leave an output file"

        # while `strip` clears that same cell and writes a searchable link
        empty_link_file(src, out, "strip")
        assert check_searchable(decode_puzzle(out.read_text())) is None

    # The app leaves width/height out of a classic 9x9 document: strip and
    # empty must read that as 9x9, not raise KeyError (#1012).
    classic = decode_puzzle(CLASSIC_SRC.read_text().rstrip("\n"))
    assert classic["puzzle"]["width"] == classic["puzzle"]["height"] == 9
    for i in range(81):
        classic["puzzle"]["cells"][i].setdefault("value", i % 9 + 1)
    del classic["puzzle"]["width"], classic["puzzle"]["height"]
    with tempfile.TemporaryDirectory() as tmp:
        src = pathlib.Path(tmp) / "classic.txt"
        src.write_text(encode_link(classic))
        out = pathlib.Path(tmp) / "classic_strip.txt"
        empty_link_file(src, out, "strip")
        stripped = decode_puzzle(out.read_text())
        for i, c in enumerate(stripped["puzzle"]["cells"]):
            if not c.get("given"):
                assert c == {}, f"classic strip: cell {i} not empty: {c}"
        empty_link_file(src, out, "empty")
        emptied = decode_puzzle(out.read_text())["puzzle"]["cells"]
        assert emptied[40] == {}, "classic empty kept an inner value"

    # A non-9 square board is written as `size: N` with no width (C1), and a
    # size that disagrees with the cell count is refused, never guessed (S1).
    six = {"puzzle": {"size": 6, "cells": [{"value": 1} for _ in range(36)]}}
    empty_interior(six)
    cells6 = six["puzzle"]["cells"]
    assert all(cells6[r * 6 + c] == {} for r in range(1, 5) for c in range(1, 5))
    assert cells6[0] == {"value": 1}, "ring cell lost its value"
    for bad in (
        {"puzzle": {"size": 6, "cells": [{} for _ in range(81)]}},
        {"puzzle": {"cells": [{} for _ in range(36)]}},
        {"puzzle": {"width": 6, "cells": [{} for _ in range(81)]}},
    ):
        try:
            empty_interior(bad)
            raise AssertionError("a size that does not match the cells was accepted")
        except ValueError as e:
            assert "cells" in str(e), str(e)

    print("ok")
