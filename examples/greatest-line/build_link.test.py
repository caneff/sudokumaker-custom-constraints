# The shipped board: gen.json is a legal Greatest Line layout, CP-SAT proves it
# unique and carved to minimality, and PUZZLE_LINK.txt is exactly what
# build_link.py writes from it, so the code embedded in the link is the code in
# the tree.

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
    TIMED_COMPONENT,
    board_doc,
    build,
    check,
    read_gen,
)
from document import NO_RING_RULES_PREFIX
from line_model import N, rule_holds, unique_solution
from link_swap import swap_build
from sudoku_kit.link_codec import decode_puzzle, encode_link

LINK = HERE / "PUZZLE_LINK.txt"
GEN = HERE / "gen.json"


def king_adjacent(a, b):
    return a != b and abs(a[0] - b[0]) <= 1 and abs(a[1] - b[1]) <= 1


def raises(fn, phrase):
    try:
        fn()
    except AssertionError as e:
        assert phrase in str(e), e
    else:
        raise AssertionError(f"expected a failure naming {phrase!r}")


if __name__ == "__main__":
    grid, lines, givens = read_gen(GEN)
    cells = {(r, c): int(grid[r][c]) for r in range(N) for c in range(N)}

    # The layout #1002 asks for: lines of 3 to 6 cells, each step a king move,
    # no cell on two lines, and the solution keeping the rule on each.
    used = [cell for line in lines for cell in line]
    assert len(used) == len(set(used)), "two lines share a cell"
    for line in lines:
        assert 3 <= len(line) <= 6, f"a line of {len(line)} cells"
        assert all(king_adjacent(a, b) for a, b in itertools.pairwise(line)), line
        assert rule_holds([cells[cell] for cell in line]), f"the rule breaks on {line}"
    print(f"layout: {len(lines)} lines, {len(used)} cells")

    # Unique, and minimal: every given is needed.
    assert unique_solution(lines, givens) == cells, "not the board's one solution"
    for cell in givens:
        fewer = {k: v for k, v in givens.items() if k != cell}
        assert unique_solution(lines, fewer) is None, (
            f"the given at {cell} is not needed"
        )
    assert unique_solution([], givens) is None, "plain sudoku alone is unique"
    print(f"CP-SAT: unique, {len(givens)} givens, none removable; plain sudoku is not")

    committed = LINK.read_text().strip()
    link, doc = build()
    check(link, doc)
    assert link == committed, "PUZZLE_LINK.txt is not what build_link.py writes"
    p = decode_puzzle(committed)["puzzle"]
    assert p["comment"] == NO_RING_RULES_PREFIX + RULE
    assert p["comment"].startswith("Normal sudoku rules apply. Along each line")
    shown = {
        divmod(i, N): c["value"] for i, c in enumerate(p["cells"]) if c.get("given")
    }
    assert shown == givens, "the link's givens are not gen.json's"
    (mine,) = [c for c in p["constraints"] if c.get("name") == CONSTRAINT_NAME]
    assert [g["cells"] for g in mine["input"]["groups"]] == [
        [r * N + c for r, c in line] for line in lines
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        assert (
            swap_build(LINK, HERE / f"{TIMED_COMPONENT}.js", tmp / "same.txt")
            == committed
        )

        # Code drift: a changed component builds a different link.
        drifted = tmp / f"{TIMED_COMPONENT}.js"
        source = (HERE / f"{TIMED_COMPONENT}.js").read_text()
        drifted.write_text(
            source.replace("ENUMERATE_MAX_CELLS = 8", "ENUMERATE_MAX_CELLS = 7")
        )
        assert drifted.read_text() != source, "the drift fixture changed nothing"
        assert build(component_path=drifted)[0] != committed, (
            "drifted code built the same link"
        )

        gen = json.loads(GEN.read_text())
        loose = tmp / "loose.json"
        loose.write_text(json.dumps(dict(gen, clues=gen["clues"][1:])))
        raises(lambda: build(puzzle_path=loose), "not uniquely solvable")

        r, c = next((r, c) for r in range(N) for c in range(N) if (r, c) not in givens)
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
        raises(lambda: build(puzzle_path=wrong), "not the board's solution")

    # The check catches a cosmetic line drawn through the wrong cells.
    bad = board_doc(lines, givens)
    shapes = next(c for c in bad["puzzle"]["constraints"] if c["type"] == 2000)["lines"]
    shapes[0] = list(reversed(shapes[0]))
    raises(lambda: check(encode_link(bad), bad), "does not run through its group")
    print("PASS")
