# Generate a paired diagonal clue board: a random solved grid, pairs of diagonal
# clues placed on it, then givens carved to CP-SAT minimality. Seeds are tried
# until the time budget or the seed count runs out, and the board with the
# fewest givens is written to --out. Nothing writes gen.json unless --out
# names it.
#
# A pair is two clues with one value, one diagonal a little killer and the
# other a look-and-say clue. Placement picks candidates with a cheap filter (a
# two-character value `cd` is "c copies of the digit d" on one diagonal and a
# sum of 10c+d on the other), but the CP-SAT model of the readings
# (diagonal_model.py) is the judge: a board whose solution grid the model
# rejects is dropped, so the filter is only ever a speed-up.
#
#   uv run examples/paired-diagonals/generate.py --out FILE [--seed N] [--budget S] [--seeds K] [--pairs K]
#
# --hi N asks for a board the app's own search finishes within N branch points
# (examples/_shared/bundle-search-count.mjs: the app's default solver settings,
# in Node). A carved board has so few givens that the app's search is lost in
# it, so givens are added back, one at a time in a random order, until the
# count is within N: the kept board has the fewest givens that get there.
#
# One core: every CP-SAT proof is one worker, and the search count runs in one
# Node process kept open for the run.

import argparse
import json
import pathlib
import random
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from build_link import board_doc
from carve import make_grid
from diagonal_model import N, all_clue_slots, unique_solution

# Seconds a proof may take before the carve keeps that given.
CARVE_LIMIT = 10


def digit_counts(values):
    counts = [0] * 10
    for v in values:
        for ch in str(v):
            counts[int(ch)] += 1
    return counts


def candidate_pairs(grid):
    """{value: (killer slots, say slots)} on the solved `grid` ({(r, c): digit}):
    the two-character values some diagonal sums to and some other diagonal
    reads as `cd`. A speed-up filter only; the model decides."""
    killers, says = {}, {}
    for slot in all_clue_slots():
        values = [grid[cell] for cell in slot[2]]
        total = sum(values)
        counts = digit_counts(values)
        if 10 <= total <= 99 and counts[total % 10] != total // 10:
            killers.setdefault(str(total), []).append(slot)
        for d in range(1, 10):
            if 10 * counts[d] + d != total:
                says.setdefault(f"{counts[d]}{d}", []).append(slot)
    return {v: (killers[v], says[v]) for v in killers if v in says}


def place_pairs(rng, grid, count):
    """Up to `count` pairs of slots, each value used once and no outside cell
    twice, as [(value, slot, slot)] with the killer-side slot first."""
    options = candidate_pairs(grid)
    values = sorted(options)
    rng.shuffle(values)
    pairs, used = [], set()
    for v in values:
        if len(pairs) == count:
            break
        killer, say = rng.choice(options[v][0]), rng.choice(options[v][1])
        if killer[0] in used or say[0] in used or killer[0] == say[0]:
            continue
        used.update([killer[0], say[0]])
        pairs.append((v, killer, say))
    return pairs


def clues_of(pairs):
    """The model's clue list: (value, cells) per clue."""
    return [(v, slot[2]) for v, *slots in pairs for slot in slots]


def carve(rng, grid, clues):
    """Givens removed one at a time, in a random order, while the board stays
    unique: the result is CP-SAT minimal, since removing any one more given
    leaves several solutions (a removal that failed once fails on any subset).
    None when even the full grid is not this board's one solution."""
    if unique_solution(clues, grid, CARVE_LIMIT) != grid:
        return None
    givens = dict(grid)
    cells = list(givens)
    rng.shuffle(cells)
    for cell in cells:
        trial = {k: v for k, v in givens.items() if k != cell}
        try:
            if unique_solution(clues, trial, CARVE_LIMIT) is not None:
                givens = trial
        except TimeoutError:
            pass
    return givens


def clue_dicts(pairs):
    """The builder's clue shape (build_link.read_gen's) for `pairs`."""
    return [
        {"value": v, "outside": slot[0], "direction": slot[1], "cells": slot[2]}
        for v, *slots in pairs
        for slot in slots
    ]


class SearchCount:
    """The app's own search, counted, in one Node process kept open for the
    run: one board document in per line, one JSON answer out. A board past
    `cap` branch points is stopped there and answered `capped`."""

    def __init__(self, cap):
        self.proc = subprocess.Popen(
            [
                "node",
                str(HERE.parent / "_shared" / "bundle-search-count.mjs"),
                str(cap),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )

    def count(self, pairs, givens):
        """{'branchPoints', 'solutions', 'capped'} for the board."""
        doc = board_doc(clue_dicts(pairs), givens)
        self.proc.stdin.write(json.dumps(doc) + "\n")
        self.proc.stdin.flush()
        answer = self.proc.stdout.readline()
        if not answer:
            raise RuntimeError("bundle-search-count.mjs ended without an answer")
        result = json.loads(answer)
        if "error" in result:
            raise RuntimeError(f"the app's solver rejected a board: {result['error']}")
        # A board CP-SAT proved unique has one solution; an uncapped search
        # that finds another count means the component pruned a true digit.
        if not result["capped"] and result["solutions"] != 1:
            raise RuntimeError(
                f"the app's search found {result['solutions']} solutions on a unique board"
            )
        return result

    def close(self):
        self.proc.stdin.close()
        self.proc.wait()


def add_givens(rng, grid, pairs, givens, counter, hi):
    """`givens` with solution digits added back, one at a time in a random
    order, until the app's search is within `hi` branch points. Returns
    (givens, branch points), or None when every cell is given and the search
    is still past `hi`."""
    givens = dict(givens)
    spare = [cell for cell in grid if cell not in givens]
    rng.shuffle(spare)
    while True:
        result = counter.count(pairs, givens)
        if not result["capped"] and result["branchPoints"] <= hi:
            return givens, result["branchPoints"]
        if not spare:
            return None
        cell = spare.pop()
        givens[cell] = grid[cell]


def make_board(seed, count):
    rng = random.Random(seed)
    rows = make_grid(rng, N, 3, 3)
    grid = {(r, c): rows[r][c] for r in range(N) for c in range(N)}
    pairs = place_pairs(rng, grid, count)
    givens = carve(rng, grid, clues_of(pairs))
    return grid, pairs, givens


def to_json(seed, grid, pairs, givens):
    return {
        "seed": seed,
        "grid": ["".join(str(grid[r, c]) for c in range(N)) for r in range(N)],
        "pairs": [
            {
                "value": v,
                "arrows": [
                    {"outside": list(slot[0]), "direction": list(slot[1])}
                    for slot in slots
                ],
            }
            for v, *slots in pairs
        ],
        "givens": sorted([r, c] for r, c in givens),
    }


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=1, help="first seed to try")
    p.add_argument("--budget", type=float, default=600, help="seconds to search")
    p.add_argument("--seeds", type=int, default=None, help="stop after this many seeds")
    p.add_argument("--pairs", type=int, default=10, help="pairs to place")
    p.add_argument(
        "--hi",
        type=int,
        default=None,
        help="add givens until the app's search is within this many branch points",
    )
    p.add_argument("--out", type=pathlib.Path, required=True)
    args = p.parse_args(argv)
    counter = SearchCount(args.hi + 1) if args.hi is not None else None
    deadline = time.monotonic() + args.budget
    best, seed = None, args.seed
    while time.monotonic() < deadline and (
        args.seeds is None or seed - args.seed < args.seeds
    ):
        grid, pairs, givens = make_board(seed, args.pairs)
        note = ""
        if givens is not None and counter is not None:
            eased = add_givens(
                random.Random(seed), grid, pairs, givens, counter, args.hi
            )
            if eased is None:
                givens = None
            else:
                givens, branch_points = eased
                note = f" ({branch_points} branch points)"
        print(
            f"seed {seed}: {len(pairs)} pairs, "
            + ("no unique board" if givens is None else f"{len(givens)} givens{note}"),
            flush=True,
        )
        if givens is not None and (best is None or len(givens) < len(best[3])):
            best = (seed, grid, pairs, givens)
        seed += 1
    if counter is not None:
        counter.close()
    if best is None:
        sys.exit(f"no board in seeds {args.seed}..{seed - 1}")
    args.out.write_text(json.dumps(to_json(*best), indent=1) + "\n")
    print(f"best: seed {best[0]}, {len(best[3])} givens; wrote {args.out}")


if __name__ == "__main__":
    main(sys.argv[1:])
