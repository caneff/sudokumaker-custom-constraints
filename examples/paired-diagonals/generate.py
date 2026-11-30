# Generate a paired diagonal clue board: a random solved grid, pairs of diagonal
# clues placed on it, then givens carved down. Seeds are tried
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
# --hi N keeps only boards the app's own search finishes within N branch points
# (examples/_shared/bundle-search-count.mjs: the app's default solver settings,
# in Node), counted on the carved givens. A board the app cannot
# finish is dropped, never given extra givens: the givens are fixed inputs and
# the component adapts to them (AGENTS.md, "Shipped digit range").
#
# The carve is minimal for CP-SAT: every removal it tried within CARVE_LIMIT
# leaves several solutions. A given whose removal proof timed out is kept, and
# the run prints how many (paired_diagonal_gen.carve).
#
# One core: every CP-SAT proof is one worker, and the search count runs in one
# Node process kept open for the run.

import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from build_link import board_doc
from carve import make_grid
from diagonal_model import N, unique_solution
from paired_diagonal_board import all_clue_slots
from paired_diagonal_gen import (
    carve,
    choose_pairs,
    clue_dicts,
    clues_of,
    pairs_json,
    search,
    search_parser,
    write_best,
)
from search_count import SearchCount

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
    for slot in all_clue_slots(N):
        values = [grid[cell] for cell in slot[2]]
        total = sum(values)
        counts = digit_counts(values)
        if 10 <= total <= 99 and counts[total % 10] != total // 10:
            killers.setdefault(str(total), []).append(slot)
        for d in range(1, 10):
            if 10 * counts[d] + d != total:
                says.setdefault(f"{counts[d]}{d}", []).append(slot)
    return {v: (killers[v], says[v]) for v in killers if v in says}


def make_board(seed, count):
    """(grid, pairs, outcome) for `seed`: `outcome` is carve's (givens,
    unproven), or None when the full grid is not the board's one solution."""
    rng = random.Random(seed)
    rows = make_grid(rng, N, 3, 3)
    grid = {(r, c): rows[r][c] for r in range(N) for c in range(N)}
    pairs = choose_pairs(rng, candidate_pairs(grid), count)
    clues = clues_of(pairs)
    return (
        grid,
        pairs,
        carve(rng, grid, lambda givens: unique_solution(clues, givens, CARVE_LIMIT)),
    )


def record(seed, grid, pairs):
    return {
        "seed": seed,
        "grid": ["".join(str(grid[r, c]) for c in range(N)) for r in range(N)],
        "pairs": pairs_json(pairs),
    }


def main(argv):
    p = search_parser(pairs=10)
    args = p.parse_args(argv)
    counter = SearchCount(args.hi + 1) if args.hi is not None else None

    def attempt(seed):
        grid, pairs, outcome = make_board(seed, args.pairs)
        return grid, pairs, "no unique board" if outcome is None else outcome

    seed, grid, pairs, givens = search(
        args,
        counter,
        attempt,
        lambda _grid, pairs, givens: board_doc(clue_dicts(pairs), givens),
    )
    write_best(args.out, record(seed, grid, pairs), givens)
    print(f"best: seed {seed}, {len(givens)} givens; wrote {args.out}")


if __name__ == "__main__":
    main(sys.argv[1:])
