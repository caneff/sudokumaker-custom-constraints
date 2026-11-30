# The shipped board: gen.json is a legal paired diagonal layout, CP-SAT proves it
# unique, and PUZZLE_LINK.txt is exactly what build_link.py writes from it, so
# the code embedded in the link is the code in the tree.

import itertools
import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from build_link import (
    CONSTRAINT_NAME,
    RULE,
    SHARED_COMPONENT,
    TIMED_COMPONENT,
    board_doc,
    build,
    check,
    read_gen,
)
from diagonal_model import N, unique_solution
from document import NO_RING_RULES_PREFIX
from link_swap import swap_build
from paired_diagonal_board import all_clue_slots, drawing
from sudoku_kit.link_codec import decode_puzzle, encode_link

LINK = HERE / "PUZZLE_LINK.txt"
GEN = HERE / "gen.json"
# Seconds one removal proof may take: each shipped one needs under 0.3.
MINIMALITY_LIMIT = 30


def raises(fn, phrase):
    try:
        fn()
    except AssertionError as e:
        assert phrase in str(e), e
    else:
        raise AssertionError(f"expected a failure naming {phrase!r}")


def geometry_holds():
    """all_clue_slots: every diagonal once per end, walked from the arrow."""
    slots = all_clue_slots(N)
    assert len(slots) == 4 * (2 * N - 1), len(slots)
    for (orow, ocol), (dr, dc), cells in slots:
        assert not (0 <= orow < N and 0 <= ocol < N), "an arrow on the grid"
        assert cells[0] == (orow + dr, ocol + dc), (
            "the diagonal does not start at the arrow"
        )
        assert all(b == (a[0] + dr, a[1] + dc) for a, b in itertools.pairwise(cells))
        last = cells[-1]
        assert not (0 <= last[0] + dr < N and 0 <= last[1] + dc < N), "stops short"
    ends = {}
    for _, _, cells in slots:
        ends[frozenset(cells)] = ends.get(frozenset(cells), 0) + 1
    assert set(ends.values()) == {2}, "a diagonal is not reached from both its ends"
    corner = [c for _, _, c in slots if len(c) == 1]
    assert len(corner) == 8, "the one-cell diagonals are two per far corner"
    print(f"geometry: {len(slots)} arrow slots")


if __name__ == "__main__":
    geometry_holds()
    grid, clues, givens = read_gen(GEN)
    cells = {(r, c): int(grid[r][c]) for r in range(N) for c in range(N)}

    # The layout: every value on exactly two clues, no outside cell used
    # twice, and each clue's cells the walked diagonal.
    values = [c["value"] for c in clues]
    assert all(values.count(v) == 2 for v in values), "a value is not on two clues"
    outside = [c["outside"] for c in clues]
    assert len(outside) == len(set(outside)), "two arrows share an outside cell"
    print(f"layout: {len(clues)} clues, {len(set(values))} pairs")

    # Unique, and minimal: dropping any one given leaves several solutions
    # (each proof is well under a second; a timeout fails the test).
    model_clues = [(c["value"], c["cells"]) for c in clues]
    assert unique_solution(model_clues, givens) == cells, "not the board's one solution"
    for cell in givens:
        rest = {k: v for k, v in givens.items() if k != cell}
        assert unique_solution(model_clues, rest, MINIMALITY_LIMIT) is None, (
            f"the given at {cell} is not needed"
        )
    print(f"CP-SAT: unique and minimal, {len(givens)} givens")

    committed = LINK.read_text().strip()
    link, doc = build()
    check(link, doc)
    assert link == committed, "PUZZLE_LINK.txt is not what build_link.py writes"
    p = decode_puzzle(committed)["puzzle"]
    assert p["comment"] == NO_RING_RULES_PREFIX + RULE
    assert p["comment"].startswith("Normal sudoku rules apply. Each arrow")
    shown = {
        divmod(i, N): c["value"] for i, c in enumerate(p["cells"]) if c.get("given")
    }
    assert shown == givens, "the link's givens are not gen.json's"
    (mine,) = [c for c in p["constraints"] if c.get("name") == CONSTRAINT_NAME]
    assert [(g["value"], g["cells"]) for g in mine["input"]["groups"]] == [
        (c["value"], [r * N + col for r, col in c["cells"]]) for c in clues
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        assert swap_build(LINK, SHARED_COMPONENT, tmp / "same.txt") == committed

        # Code drift: a changed component builds a different link.
        # The copy sits beside a copy of the readings it `#include`s.
        (tmp / "_shared").mkdir()
        (tmp / "_shared" / "paired-diagonal.js").write_text(
            (SHARED_COMPONENT.parent / "paired-diagonal.js").read_text()
        )
        (tmp / "x").mkdir()
        drifted = tmp / "x" / f"{TIMED_COMPONENT}.js"
        source = SHARED_COMPONENT.read_text()
        drifted.write_text(
            source.replace("EXACT_LENGTH_CAP = 6", "EXACT_LENGTH_CAP = 5")
        )
        assert drifted.read_text() != source, "the drift fixture changed nothing"
        assert build(component_path=drifted)[0] != committed, (
            "drifted code built the same link"
        )

        gen = json.loads(GEN.read_text())
        loose = tmp / "loose.json"
        loose.write_text(json.dumps(dict(gen, givens=[])))
        raises(lambda: build(puzzle_path=loose), "not uniquely solvable")

        r, c = next((r, c) for r in range(N) for c in range(N) if (r, c) in givens)
        row = gen["grid"][r]
        wrong = tmp / "wrong.json"
        wrong.write_text(
            json.dumps(
                dict(
                    gen,
                    grid=[
                        *gen["grid"][:r],
                        row[:c] + str(int(row[c]) % 9 + 1) + row[c + 1 :],
                        *gen["grid"][r + 1 :],
                    ],
                )
            )
        )
        raises(lambda: build(puzzle_path=wrong), "not uniquely solvable")

    # The check catches an arrow left out and a symbol drawn on the grid.
    bad = board_doc(clues, givens)
    drawn = next(c for c in bad["puzzle"]["constraints"] if c["type"] == 2002)
    arrow_at = next(
        i
        for i, s in enumerate(drawn["symbols"])
        if drawn["params"][s[2]]["type"] == "arrow"
    )
    removed = drawn["symbols"].pop(arrow_at)
    raises(lambda: check(encode_link(bad), bad), "every clue has an arrow")
    drawn["symbols"].insert(arrow_at, [4.5, 4.5, removed[2]])
    raises(lambda: check(encode_link(bad), bad), "a symbol sits on the grid")

    # Every direction's arrow angle is one the editor writes (docs/patterns.md).
    angles = sorted(
        q["angle"] for q in drawing(clues)["params"] if q["type"] == "arrow"
    )
    assert angles == [-135, -45, 45, 135], angles
    print("PASS")
