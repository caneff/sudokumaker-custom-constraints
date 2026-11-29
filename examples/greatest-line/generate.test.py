# generate.py's two modes, and its search counter's refusals.
#
# - Band mode rebuilds gen.json's board from the command gen.json's "rebuild"
#   key records, with the real board maker and a stub counter that answers in
#   band. The real count, 38 281 branch points, takes 56 s; it is recorded in
#   docs/research/2026-11-29-greatest-line-30s-hunt/README.md.
# - The logic mode, with the app's real logical solver, still finds a board
#   logic finishes at seed 173.
# - Band mode, with a stubbed counter, keeps exactly the boards whose branch
#   points fall in the band, edges included, and writes them to --out.
# - Every mode refuses to run without --out.
# - The real counter refuses an uncapped answer with other than one solution.

import contextlib
import io
import json
import pathlib
import shlex
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from generate import SearchCount, band_verdict, main, parse_args

GEN = HERE / "gen.json"
GRID = [
    "197523468",
    "526948713",
    "438716952",
    "319854627",
    "652397184",
    "784162539",
    "941235876",
    "275689341",
    "863471295",
]


class CountsBySeed:
    """A counter that answers from a table keyed on the board's first given,
    which `fake_make` sets to the seed."""

    def __init__(self, table):
        self.table = table

    def count(self, lines, givens):
        branch_points = self.table[givens[0, 0]]
        if branch_points is None:
            return {"branchPoints": 101, "solutions": 0, "capped": True}
        return {"branchPoints": branch_points, "solutions": 1, "capped": False}


def fake_make(seed, count):
    grid = {(r, c): int(GRID[r][c]) for r in range(9) for c in range(9)}
    return grid, [[(0, 0), (0, 1), (0, 2)]], {(0, 0): seed}


def run(argv, **collaborators):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(argv, **collaborators)
    return out.getvalue()


# Logic mode: the real maker and the app's real logical solver, seed 173, one
# seed: a board logic finishes.
with tempfile.TemporaryDirectory() as tmp:
    out = pathlib.Path(tmp) / "board.json"
    shown = run(["--seed", "173", "--seeds", "1", "--out", str(out)])
    board = json.loads(out.read_text())
    assert board["seed"] == 173 and len(board["clues"]) > 0, board
    assert "seed 173:" in shown and "logic finishes" in shown, shown
print("logic mode: seed 173 yields a board logic finishes")


class AlwaysInBand:
    def count(self, lines, givens):
        return {"branchPoints": 38281, "solutions": 1, "capped": False}


# gen.json rebuilds from the command it records: the real maker, band mode, a
# stub counter that keeps the board.
gen = json.loads(GEN.read_text())
command = shlex.split(gen.pop("rebuild")["command"])
assert command[:3] == ["uv", "run", "examples/greatest-line/generate.py"], command
with tempfile.TemporaryDirectory() as tmp:
    out = pathlib.Path(tmp) / "band.json"
    argv = [str(out) if a == "<file>" else a for a in command[3:]]
    run(argv, counter=AlwaysInBand())
    (made,) = json.loads(out.read_text())["candidates"]
    del made["branchPoints"]
    assert made == gen, "gen.json no longer rebuilds from its seed and flags"
print("band mode: seed 3072 rebuilds gen.json's board")

# band_verdict: both edges are in; capped is above whatever the count says.
assert band_verdict({"branchPoints": 49, "capped": False}, 50, 400) == "below"
assert band_verdict({"branchPoints": 50, "capped": False}, 50, 400) == "in"
assert band_verdict({"branchPoints": 400, "capped": False}, 50, 400) == "in"
assert band_verdict({"branchPoints": 401, "capped": False}, 50, 400) == "above"
assert band_verdict({"branchPoints": 10, "capped": True}, 50, 400) == "above"

# Band mode: seeds 1..6 count 3, 50, 400, 5000 (above), capped and 120.
with tempfile.TemporaryDirectory() as tmp:
    out = pathlib.Path(tmp) / "band.json"
    counter = CountsBySeed({1: 3, 2: 50, 3: 400, 4: 5000, 5: None, 6: 120})
    shown = run(
        [
            "--keep",
            "band",
            "--band",
            "50",
            "400",
            "--seed",
            "1",
            "--seeds",
            "6",
            "--out",
            str(out),
        ],
        counter=counter,
        make=fake_make,
    )
    doc = json.loads(out.read_text())
    assert doc["band"] == [50, 400]
    assert [(c["seed"], c["branchPoints"]) for c in doc["candidates"]] == [
        (2, 50),
        (3, 400),
        (6, 120),
    ]
    assert "seed 1: 1 lines, 1 givens, 3 branch points, below band" in shown, shown
    assert "seed 5: 1 lines, 1 givens, >400 branch points, above band" in shown, shown
    assert shown.count("in band\n") == 3, shown
    assert "branchPoints" not in GEN.read_text(), (
        "gen.json is the shipped board, not a band file"
    )
print("band mode: keeps seeds 2, 3 and 6, edges included")

# Every mode needs --out, band mode a band too; a band with no board exits non-zero
# and writes nothing.
for argv in (
    [],
    ["--seed", "173"],
    ["--keep", "band", "--out", "x"],
    ["--keep", "band", "--band", "1", "9"],
    ["--band", "1", "9"],
):
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            parse_args(argv)
    except SystemExit as e:
        assert e.code == 2, argv
    else:
        raise AssertionError(f"{argv} was accepted")
with tempfile.TemporaryDirectory() as tmp:
    out = pathlib.Path(tmp) / "none.json"
    try:
        run(
            [
                "--keep",
                "band",
                "--band",
                "1000",
                "2000",
                "--seeds",
                "2",
                "--out",
                str(out),
            ],
            counter=CountsBySeed({1: 3, 2: 4}),
            make=fake_make,
        )
    except SystemExit as e:
        assert "no board in 1000..2000" in str(e.code)
    else:
        raise AssertionError("an empty band exited zero")
    assert not out.exists()
print("band mode: refusals ok")

# The real counter: an uncapped search that finds two solutions is refused, not
# read as a count. GRID with the four cells of a unique rectangle open (rows 0
# and 1, columns 5 and 8: digits 3 and 8 crossed, two boxes) and no lines has
# exactly two solutions.
grid = {(r, c): int(GRID[r][c]) for r in range(9) for c in range(9)}
rectangle = [(0, 5), (0, 8), (1, 5), (1, 8)]
assert sorted(grid[cell] for cell in rectangle) == [3, 3, 8, 8]
givens = {cell: v for cell, v in grid.items() if cell not in rectangle}
counter = SearchCount(1000)
try:
    counter.count([], givens)
except RuntimeError as e:
    assert "found 2 solutions on a unique board" in str(e), e
else:
    raise AssertionError("a two-solution board was counted")
finally:
    counter.close()
print("search counter: a two-solution board is refused")
