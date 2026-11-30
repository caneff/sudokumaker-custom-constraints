# The shipped board: gen.json is a legal paired diagonal layout on a non-square
# fillomino, CP-SAT proves it unique, it needs the digit-splitting rule and the
# long-diagonal fallback, and PUZZLE_LINK.txt is exactly what build_link.py
# writes from it, so the code embedded in the link is the code in the tree.

import json
import pathlib
import re
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from build_link import (
    CONSTRAINT_NAME,
    FILLOMINO_COMPONENT,
    RULE,
    SHARED_COMPONENT,
    TIMED_COMPONENT,
    build,
    check,
    read_gen,
)
from link_swap import swap_build
from sudoku_kit.link_codec import decode_puzzle

LINK = HERE / "PUZZLE_LINK.txt"
GEN = HERE / "gen.json"


def raises(fn, phrase):
    try:
        fn()
    except AssertionError as e:
        assert phrase in str(e), e
    else:
        raise AssertionError(f"expected a failure naming {phrase!r}")


def digits_of(values, digit):
    return sum(str(v).count(str(digit)) for v in values)


def reads(clue, values):
    """The (sum, look-and-say) readings of the two-character `clue` on
    `values`, each a bool, digit-splitting counts included."""
    count, digit = int(clue[0]), int(clue[1])
    return sum(values) == int(clue), digits_of(values, digit) == count


if __name__ == "__main__":
    board, grid, clues, givens = read_gen(GEN)
    cells = {
        (r, c): grid[r][c] for r in range(board.height) for c in range(board.width)
    }
    assert board.width != board.height, "the board is not square"
    assert board.cap == 29, "the shipped digit range is the app's widest, 1-29"
    assert max(cells.values()) >= 10, "no value above 9 on the board"

    # The layout: every value on exactly two clues, no outside cell used
    # twice, and each clue's cells the walked diagonal.
    values = [c["value"] for c in clues]
    assert all(values.count(v) == 2 for v in values), "a value is not on two clues"
    outside = [c["outside"] for c in clues]
    assert len(outside) == len(set(outside)), "two arrows share an outside cell"
    print(f"layout: {len(clues)} clues, {len(set(values))} pairs")

    # Each pair is one little killer and one look-and-say clue on the solution,
    # neither satisfying both readings.
    split_clues = 0
    for value in set(values):
        a, b = [[cells[p] for p in c["cells"]] for c in clues if c["value"] == value]
        (sum_a, say_a), (sum_b, say_b) = reads(value, a), reads(value, b)
        assert (sum_a and not say_a and say_b and not sum_b) or (
            sum_b and not say_b and say_a and not sum_a
        ), f"pair {value} is not one killer and one look-and-say clue"
        say = a if say_a else b
        digit = int(value[1])
        # The clue depends on digit-splitting when counting whole cells would
        # read it differently.
        split_clues += sum(v == digit for v in say) != int(value[0])
    assert split_clues >= 1, "no look-and-say clue counts a digit inside a value >= 10"
    print(
        f"digit-splitting: {split_clues} look-and-say clue(s) count a digit inside a value >= 10"
    )

    # The long-diagonal fallback: a diagonal longer than the exact walk.
    source = SHARED_COMPONENT.read_text()
    exact = int(re.search(r"const EXACT_LENGTH_CAP = (\d+)", source).group(1))
    longest = max(len(c["cells"]) for c in clues)
    assert longest > exact, f"no diagonal past the exact-walk cap {exact}"
    print(f"long diagonals: longest {longest} > cap {exact}")

    committed = LINK.read_text().strip()
    # build() proves the board unique with CP-SAT and that grid its one solution.
    link, doc = build()
    check(link, doc)
    assert link == committed, "PUZZLE_LINK.txt is not what build_link.py writes"
    p = decode_puzzle(committed)["puzzle"]
    print(f"CP-SAT: unique, {len(givens)} givens")
    assert p["comment"] == RULE.format(cap=board.cap)
    assert not p["comment"].startswith("Normal sudoku rules apply")
    shown = {
        divmod(i, board.width): c["value"]
        for i, c in enumerate(p["cells"])
        if c.get("given")
    }
    assert shown == givens, "the link's givens are not gen.json's"
    (mine,) = [c for c in p["constraints"] if c.get("name") == CONSTRAINT_NAME]
    assert [(g["value"], g["cells"]) for g in mine["input"]["groups"]] == [
        (c["value"], [r * board.width + col for r, col in c["cells"]]) for c in clues
    ]

    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        assert swap_build(LINK, SHARED_COMPONENT, tmp / "same.txt") == committed

        # Code drift: a changed component builds a different link.
        (tmp / "_shared").mkdir()
        (tmp / "_shared" / "paired-diagonal.js").write_text(
            (SHARED_COMPONENT.parent / "paired-diagonal.js").read_text()
        )
        (tmp / "x").mkdir()
        drifted = tmp / "x" / f"{TIMED_COMPONENT}.js"
        drifted.write_text(
            source.replace(f"EXACT_LENGTH_CAP = {exact}", "EXACT_LENGTH_CAP = 5")
        )
        assert drifted.read_text() != source, "the drift fixture changed nothing"
        assert build((FILLOMINO_COMPONENT, drifted), prove=False)[0] != committed, (
            "drifted code built the same link"
        )

        gen = json.loads(GEN.read_text())
        r, c = gen["givens"][0]
        wrong = tmp / "wrong.json"
        grid_wrong = [row[:] for row in gen["grid"]]
        grid_wrong[r][c] = grid_wrong[r][c] % board.cap + 1
        wrong.write_text(json.dumps(dict(gen, grid=grid_wrong)))
        raises(lambda: build(puzzle_path=wrong), "not uniquely solvable")
    print("PASS")
