# The shipped board: gen.json is ChinStrap's catalog board, CP-SAT proves it
# unique (and plain sudoku on its givens not), and PUZZLE_LINK.txt is exactly
# what build_link.py writes from it, so the code embedded in the link is the
# code in the tree. --catalog builds the same board on the catalog's backend.

import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

import build_link
from build_link import (
    CATALOG_BACKEND,
    CONSTRAINT_NAME,
    TIMED_COMPONENT,
    board_doc,
    build,
    check,
    read_gen,
)
from index_model import N, unique_solution
from link_swap import swap_build
from sudoku_kit.link_codec import decode_puzzle, encode_link

LINK = HERE / "PUZZLE_LINK.txt"
GEN = HERE / "gen.json"
TIMING = HERE / "timing_board.json"


def raises(fn, phrase):
    try:
        fn()
    except AssertionError as e:
        assert phrase in str(e), e
    else:
        raise AssertionError(f"expected a failure naming {phrase!r}")


if __name__ == "__main__":
    grid, lines, givens, author = read_gen(GEN)
    cells = {(r, c): int(grid[r][c]) for r in range(N) for c in range(N)}

    # The catalog board: 5 lines of 8, 5, 6, 6 and 4 cells, no cell on two,
    # and 12 givens. That the solution keeps the rule on each line is the
    # model's to say (index_model.py, held to the rule by index_model.test.py),
    # and the uniqueness proof below asks it.
    assert [len(line) for line in lines] == [8, 5, 6, 6, 4]
    used = [cell for line in lines for cell in line]
    assert len(used) == len(set(used)), "two lines share a cell"
    assert len(givens) == 12

    assert unique_solution(lines, givens) == cells, "not the board's one solution"
    assert unique_solution([], givens) is None, "plain sudoku alone is unique"
    print(f"CP-SAT: unique, {len(givens)} givens; plain sudoku is not")

    committed = LINK.read_text().strip()
    link, doc = build()
    check(link, doc)
    assert link == committed, "PUZZLE_LINK.txt is not what build_link.py writes"
    p = decode_puzzle(committed)["puzzle"]
    assert p["comment"].startswith("Normal sudoku rules apply. On an index line")
    shown = {
        divmod(i, N): c["value"] for i, c in enumerate(p["cells"]) if c.get("given")
    }
    assert shown == givens, "the link's givens are not gen.json's"
    (mine,) = [c for c in p["constraints"] if c.get("name") == CONSTRAINT_NAME]
    assert [g["cells"] for g in mine["input"]["groups"]] == [
        [r * N + c for r, c in line] for line in lines
    ]
    assert [c["name"] for c in mine["definition"]["components"]] == [TIMED_COMPONENT]

    # --catalog: the same board, the catalog's backend, no component.
    catalog_link, catalog_doc = build(catalog=True)
    check(catalog_link, catalog_doc)
    (theirs,) = [
        c
        for c in decode_puzzle(catalog_link)["puzzle"]["constraints"]
        if c.get("name") == CONSTRAINT_NAME
    ]
    assert theirs["definition"]["backend"]["code"] == CATALOG_BACKEND
    assert "new IndexComponent(" in CATALOG_BACKEND
    assert theirs["definition"]["components"] == []
    assert theirs["input"] == mine["input"]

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
            source.replace("const EXACT_MAX_CELLS = 16", "const EXACT_MAX_CELLS = 15")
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

    # The hunted timing board (README ## Timing) builds on either backend:
    # CP-SAT proves it unique and the check passes, crediting the hunt.
    for catalog in (False, True):
        link, doc = build(puzzle_path=TIMING, catalog=catalog)
        check(link, doc)
        assert doc["puzzle"]["author"] == "a CP-SAT hunt (#1054)"

    # So does each board of the zero-given set (README ## Timing), on either.
    boards = sorted((HERE / "zero_given").glob("k*.json"))
    assert [b.stem for b in boards] == ["k11", "k2", "k22", "k24", "k8"]
    for board in boards:
        for catalog in (False, True):
            check(*build(puzzle_path=board, catalog=catalog))

    # The check catches a line drawn from its far end, and a misplaced diamond.
    bad = board_doc(lines, givens, author)
    shapes = next(c for c in bad["puzzle"]["constraints"] if c["type"] == 2000)["lines"]
    shapes[0] = list(reversed(shapes[0]))
    raises(lambda: check(encode_link(bad), bad), "from its start")
    bad = board_doc(lines, givens, author)
    marks = next(c for c in bad["puzzle"]["constraints"] if c["type"] == 2002)[
        "symbols"
    ]
    marks[0] = [marks[0][0] + 1, marks[0][1]]
    raises(lambda: check(encode_link(bad), bad), "diamond")

    # write() checks what it builds before it writes, in both modes: a build
    # that returns the misplaced-diamond board is refused, and nothing lands.
    real_build = build_link.build
    build_link.build = lambda **_: (encode_link(bad), bad)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for catalog in (False, True):
                out = pathlib.Path(tmp) / f"out-{catalog}.txt"
                raises(
                    lambda o=out, c=catalog: build_link.write(o, catalog=c), "diamond"
                )
                assert not out.exists(), "write() wrote a link its check refused"
    finally:
        build_link.build = real_build
    print("PASS")
