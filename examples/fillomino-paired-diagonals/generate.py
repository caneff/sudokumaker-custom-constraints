# Generate a paired diagonal fillomino: a random solved fillomino grid, pairs of
# diagonal clues placed on it, then givens carved down. Seeds are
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
# Node), counted on the carved givens. A board the app cannot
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
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "_shared"))
sys.path.insert(0, str(HERE))

from board_model import fillomino, unique_solution
from build_link import board_doc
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
    """Up to `count` pairs, as [(value, killer slot, say slot)]. Only a list
    that holds a pair whose say clue depends on digit-splitting and a clue
    longer than the exact walk is returned, else None."""
    pairs = choose_pairs(rng, candidate_pairs(grid, slots), count)
    long = exact_length_cap()
    has_split = any(splits(grid, say, v) for v, _, say in pairs)
    has_long = any(len(s[2]) > long for _, *two in pairs for s in two)
    return pairs if has_split and has_long else None


def make_board(seed, width, height, count):
    """(board, grid, pairs, outcome) for `seed`: `pairs` is None when no
    qualifying layout was placed, and `outcome` is carve's (givens, unproven),
    or None when the full grid is not the board's one solution."""
    rng = random.Random(seed)
    board = fillomino.Board.of(width, height, cap=CAP)
    rows = fillomino.sample(board, seed)
    grid = {(r, c): rows[r][c] for r in range(height) for c in range(width)}
    pairs = place_pairs(rng, grid, all_clue_slots(width, height), count)
    if pairs is None:
        return board, grid, None, None
    clues = clues_of(pairs)
    outcome = carve(
        rng, grid, lambda givens: unique_solution(board, clues, givens, CARVE_LIMIT)
    )
    return board, grid, pairs, outcome


def record(seed, board, grid, pairs):
    return {
        "seed": seed,
        "width": board.width,
        "height": board.height,
        "cap": board.cap,
        "grid": [[grid[r, c] for c in range(board.width)] for r in range(board.height)],
        "pairs": pairs_json(pairs),
    }


def main(argv):
    p = search_parser(pairs=6)
    p.add_argument("--width", type=int, default=9)
    p.add_argument("--height", type=int, default=7)
    args = p.parse_args(argv)
    counter = SearchCount(args.hi + 1) if args.hi is not None else None

    def attempt(seed):
        board, grid, pairs, outcome = make_board(
            seed, args.width, args.height, args.pairs
        )
        if pairs is None:
            outcome = "no split-dependent clue and long diagonal to place"
        elif outcome is None:
            outcome = "no unique board"
        return (board, grid), pairs, outcome

    seed, (board, grid), pairs, givens = search(
        args,
        counter,
        attempt,
        lambda held, pairs, givens: board_doc(held[0], clue_dicts(pairs), givens),
    )
    write_best(args.out, record(seed, board, grid, pairs), givens)
    print(f"best: seed {seed}, {len(givens)} givens; wrote {args.out}")


if __name__ == "__main__":
    main(sys.argv[1:])
