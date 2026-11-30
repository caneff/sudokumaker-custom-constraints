# Generate a paired diagonal fillomino: a random solved fillomino grid, pairs of
# diagonal clues placed on it, then givens carved to CP-SAT minimality. Seeds are
# tried until the time budget or the seed count runs out, and the board with
# the fewest givens is written to --out. Nothing writes gen.json unless --out
# names it.
#
# A pair is two clues with one value, one diagonal a little killer and the
# other a look-and-say clue. Placement picks candidates with a cheap filter (a
# two-character value `cd` is "c copies of the digit d" on one diagonal, each
# digit of a cell counted on its own, and a sum of 10c+d on the other), but the
# CP-SAT model (board_model.py) is the judge: a board whose solution grid the
# model rejects is dropped, so the filter is only ever a speed-up.
#
# A board is kept only if it needs what the spec asks of this puzzle: at least
# one look-and-say clue whose count differs from the count of whole cells (so a
# digit inside a value of 10 or more is counted) and at least one diagonal
# longer than the component's exact walk (the long-diagonal fallback).
#
#   uv run examples/fillomino-paired-diagonals/generate.py --out FILE [--seed N] [--budget S] [--seeds K] [--pairs K] [--width W] [--height H] [--hi N]
#
# --hi N keeps only boards the app's own search finishes within N branch points
# (examples/_shared/search_count.py: the app's default solver settings, in
# Node), counted on the board's CP-SAT-minimal givens. A board the app cannot
# finish is dropped, never given extra givens: the givens are fixed inputs and
# the component adapts to them (AGENTS.md, "Shipped digit range").
#
# One core: every CP-SAT proof is one worker, and the search count runs in one
# Node process kept open for the run.

import argparse
import json
import pathlib
import random
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from board_model import fillomino, unique_solution
from build_link import board_doc
from paired_diagonal_board import all_clue_slots
from search_count import SearchCount

# Seconds a proof may take before the carve keeps that given.
CARVE_LIMIT = 20
# The digit range the app supports, shipped whole (AGENTS.md).
CAP = 29


def exact_length_cap():
    """The component's own EXACT_LENGTH_CAP: a diagonal longer than this takes
    the long-diagonal fallback."""
    source = (HERE.parent / "_shared" / "PairedDiagonalComponent.js").read_text()
    return int(re.search(r"const EXACT_LENGTH_CAP = (\d+)", source).group(1))


def digit_count(values, digit):
    """How often `digit` appears among the decimal digits of `values`."""
    return sum(str(v).count(str(digit)) for v in values)


def candidate_pairs(grid, slots):
    """{value: (killer slots, say slots)} on the solved `grid` ({(r, c): digit}):
    the two-character values some diagonal sums to and some other diagonal
    reads as `cd`, a count `c` of the digit `d` among its cells' digits. A
    speed-up filter only; the model decides."""
    killers, says = {}, {}
    for slot in slots:
        values = [grid[cell] for cell in slot[2]]
        total = sum(values)
        if 10 <= total <= 99 and digit_count(values, total % 10) != total // 10:
            killers.setdefault(str(total), []).append(slot)
        for d in range(10):
            count = digit_count(values, d)
            if 1 <= count <= 9 and 10 * count + d != total:
                says.setdefault(f"{count}{d}", []).append(slot)
    return {v: (killers[v], says[v]) for v in killers if v in says}


def splits(grid, slot, value):
    """Whether `slot` read as the look-and-say clue `value` counts a digit
    inside a value of 10 or more: the count of cells equal to the digit is not
    the clue's count."""
    count, digit = int(value[0]), int(value[1])
    return sum(grid[c] == digit for c in slot[2]) != count


def place_pairs(rng, grid, slots, count):
    """Up to `count` pairs of slots, each value used once and no outside cell
    twice, as [(value, killer slot, say slot)]. Only a list that holds a pair
    whose say clue depends on digit-splitting and a clue longer than the exact
    walk is returned, else None."""
    options = candidate_pairs(grid, slots)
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
    long = exact_length_cap()
    has_split = any(splits(grid, say, v) for v, _, say in pairs)
    has_long = any(len(s[2]) > long for _, *two in pairs for s in two)
    return pairs if has_split and has_long else None


def clues_of(pairs):
    """The model's clue list: (value, cells) per clue."""
    return [(v, slot[2]) for v, *two in pairs for slot in two]


def carve(rng, board, grid, clues):
    """Givens removed one at a time, in a random order, while the board stays
    unique: the result is CP-SAT minimal, since removing any one more given
    leaves several solutions (a removal that failed once fails on any subset).
    None when even the full grid is not this board's one solution."""
    if unique_solution(board, clues, grid, CARVE_LIMIT) != grid:
        return None
    givens = dict(grid)
    cells = list(givens)
    rng.shuffle(cells)
    for cell in cells:
        trial = {k: v for k, v in givens.items() if k != cell}
        try:
            if unique_solution(board, clues, trial, CARVE_LIMIT) is not None:
                givens = trial
        except TimeoutError:
            pass
    return givens


def clue_dicts(pairs):
    """The builder's clue shape (build_link.read_gen's) for `pairs`."""
    return [
        {"value": v, "outside": slot[0], "direction": slot[1], "cells": slot[2]}
        for v, *two in pairs
        for slot in two
    ]


def make_board(seed, width, height, count):
    rng = random.Random(seed)
    board = fillomino.Board.of(width, height, cap=CAP)
    rows = fillomino.sample(board, seed)
    grid = {(r, c): rows[r][c] for r in range(height) for c in range(width)}
    pairs = place_pairs(rng, grid, all_clue_slots(width, height), count)
    if pairs is None:
        return board, grid, None, None
    return board, grid, pairs, carve(rng, board, grid, clues_of(pairs))


def to_json(seed, board, grid, pairs, givens):
    return {
        "seed": seed,
        "width": board.width,
        "height": board.height,
        "cap": board.cap,
        "grid": [[grid[r, c] for c in range(board.width)] for r in range(board.height)],
        "pairs": [
            {
                "value": v,
                "arrows": [
                    {"outside": list(slot[0]), "direction": list(slot[1])}
                    for slot in two
                ],
            }
            for v, *two in pairs
        ],
        "givens": sorted([r, c] for r, c in givens),
    }


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=1, help="first seed to try")
    p.add_argument("--budget", type=float, default=600, help="seconds to search")
    p.add_argument("--seeds", type=int, default=None, help="stop after this many seeds")
    p.add_argument("--pairs", type=int, default=6, help="pairs to place")
    p.add_argument("--width", type=int, default=9)
    p.add_argument("--height", type=int, default=7)
    p.add_argument(
        "--hi",
        type=int,
        default=None,
        help="keep only boards the app's search finishes within this many branch points",
    )
    p.add_argument("--out", type=pathlib.Path, required=True)
    args = p.parse_args(argv)
    counter = SearchCount(args.hi + 1) if args.hi is not None else None
    deadline = time.monotonic() + args.budget
    best, seed = None, args.seed
    while time.monotonic() < deadline and (
        args.seeds is None or seed - args.seed < args.seeds
    ):
        started = time.monotonic()
        board, grid, pairs, givens = make_board(
            seed, args.width, args.height, args.pairs
        )
        if pairs is None:
            verdict = "no split-dependent clue and long diagonal to place"
        elif givens is None:
            verdict = "no unique board"
        else:
            verdict = f"{len(pairs)} pairs, {len(givens)} givens"
        if givens is not None and counter is not None:
            clues = clue_dicts(pairs)
            result = counter.count(board_doc(board, clues, givens))
            shown = f">{args.hi}" if result["capped"] else result["branchPoints"]
            verdict += f", {shown} branch points"
            if result["capped"] or result["branchPoints"] > args.hi:
                givens = None
                verdict += ", dropped"
        print(
            f"seed {seed}: {verdict} ({time.monotonic() - started:.0f} s)", flush=True
        )
        if givens is not None and (best is None or len(givens) < len(best[4])):
            best = (seed, board, grid, pairs, givens)
        seed += 1
    if counter is not None:
        counter.close()
    if best is None:
        sys.exit(f"no board in seeds {args.seed}..{seed - 1}")
    args.out.write_text(json.dumps(to_json(*best), indent=1) + "\n")
    print(f"best: seed {best[0]}, {len(best[4])} givens; wrote {args.out}")


if __name__ == "__main__":
    main(sys.argv[1:])
