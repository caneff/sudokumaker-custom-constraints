# generate.py's two modes. Band mode rebuilds gen.json's board (seed 3072, the
# flags gen.json's "rebuild" names) from the real board maker, with a stub
# counter that answers in band; the real count, 38 281 branch points, takes
# 56 s and is recorded in docs/research/2026-11-29-greatest-line-30s-hunt/README.md.
# The default mode still makes a logic-finishing board from seed 173, without
# comparing it to gen.json. Band mode, with a stubbed counter, keeps exactly the boards whose branch points fall in the band, edges
# included, writes them to --out only, and refuses to run without one.

import contextlib
import io
import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from generate import band_verdict, main, parse_args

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


class LogicAlwaysFinishes:
    def finishes(self, lines, givens):
        return True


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


# Default mode: the real maker, seed 173, one seed: a board logic finishes, and
# gen.json is where --out points when it is not given.
assert parse_args([]).out == GEN
with tempfile.TemporaryDirectory() as tmp:
    out = pathlib.Path(tmp) / "board.json"
    shown = run(
        ["--seed", "173", "--seeds", "1", "--out", str(out)],
        logic=LogicAlwaysFinishes(),
    )
    board = json.loads(out.read_text())
    assert board["seed"] == 173 and len(board["clues"]) > 0, board
    assert "seed 173:" in shown and "logic finishes" in shown, shown
print("default mode: seed 173 yields a board logic finishes")


class AlwaysInBand:
    def count(self, lines, givens):
        return {"branchPoints": 38281, "solutions": 1, "capped": False}


# gen.json rebuilds from its seed and the flags it records: the real maker,
# band mode, a stub counter that keeps the board.
gen = json.loads(GEN.read_text())
rebuild = gen.pop("rebuild")
assert rebuild["mode"] == "band" and rebuild["band"] == [20000, 80000]
with tempfile.TemporaryDirectory() as tmp:
    out = pathlib.Path(tmp) / "band.json"
    run(
        [
            "--keep",
            "band",
            "--band",
            *map(str, rebuild["band"]),
            "--seed",
            str(rebuild["seed"]),
            "--seeds",
            "1",
            "--lines",
            str(rebuild["lines"]),
            "--out",
            str(out),
        ],
        counter=AlwaysInBand(),
    )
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

# Band mode needs its own --out and a band; a band with no board exits non-zero
# and writes nothing.
for argv in (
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
