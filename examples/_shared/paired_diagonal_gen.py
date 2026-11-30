# What the generators of the paired diagonal examples share (spec #1043): how
# a pair is placed and a board carved, the clue shapes the builders read, the
# gen.json pairs, and the seed loop with its flags. Each example's generate.py
# adds its own board (a sudoku grid, a fillomino) and its own candidate filter
# around these; the readings are paired_diagonal_model.py's.

import argparse
import json
import pathlib
import sys
import time


def carve(rng, grid, unique):
    """(givens, unproven) from `grid` ({(r, c): digit}), or None when even the
    full grid is not the board's one solution. `unique(givens)` is the
    example's proof: the board's one solution, or None when it has none or
    several, raising TimeoutError on no verdict.

    Givens are removed one at a time, in a random order, while the board stays
    unique. Every removal proved within the limit leaves several solutions
    (one that failed once fails on any subset), so the givens are minimal for
    CP-SAT except the `unproven` cells: a given whose removal proof timed out
    is kept, and listed."""
    if unique(grid) != grid:
        return None
    givens = dict(grid)
    unproven = []
    cells = list(givens)
    rng.shuffle(cells)
    for cell in cells:
        trial = {k: v for k, v in givens.items() if k != cell}
        try:
            if unique(trial) is not None:
                givens = trial
        except TimeoutError:
            unproven.append(cell)
    return givens, unproven


def choose_pairs(rng, options, count):
    """Up to `count` pairs from `options`, {value: (killer slots, say slots)},
    each value used once and no outside cell twice, as
    [(value, killer slot, say slot)]."""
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
    return [(v, slot[2]) for v, *two in pairs for slot in two]


def clue_dicts(pairs):
    """The builder's clue shape (`clues_from_gen`'s) for `pairs`."""
    return [
        {"value": v, "outside": slot[0], "direction": slot[1], "cells": slot[2]}
        for v, *two in pairs
        for slot in two
    ]


def pairs_json(pairs):
    """The gen.json `pairs` of `pairs`."""
    return [
        {
            "value": v,
            "arrows": [
                {"outside": list(slot[0]), "direction": list(slot[1])} for slot in two
            ],
        }
        for v, *two in pairs
    ]


def clues_from_gen(spec_pairs, slots):
    """The builder's clue dicts for a gen.json's `pairs`, each arrow's cells
    looked up in `slots` (all_clue_slots') by its outside cell and direction."""
    walked = {(o, d): cells for o, d, cells in slots}
    clues = []
    for pair in spec_pairs:
        for arrow in pair["arrows"]:
            key = (tuple(arrow["outside"]), tuple(arrow["direction"]))
            assert key in walked, f"no diagonal starts at {key}"
            clues.append(
                {
                    "value": pair["value"],
                    "outside": key[0],
                    "direction": key[1],
                    "cells": walked[key],
                }
            )
    return clues


def search_parser(pairs):
    """The flags both generators take; `pairs` is the default pair count."""
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=1, help="first seed to try")
    p.add_argument("--budget", type=float, default=600, help="seconds to search")
    p.add_argument("--seeds", type=int, default=None, help="stop after this many seeds")
    p.add_argument("--pairs", type=int, default=pairs, help="pairs to place")
    p.add_argument(
        "--hi",
        type=int,
        default=None,
        help="keep only boards the app's search finishes within this many branch points",
    )
    p.add_argument("--out", type=pathlib.Path, required=True)
    return p


def search(args, counter, attempt, doc_of):
    """Try seeds from `args.seed` until the budget or the seed count runs out
    and return the kept board with the fewest givens, as
    (seed, held, pairs, givens), or exit when none was kept.

    `attempt(seed)` is (held, pairs, outcome): `held` is whatever the example
    needs back (its board and grid); `outcome` is (givens, unproven)
    from `carve`, or a string saying why there is no board. `doc_of(held,
    pairs, givens)` is the puzzle document `counter` (a SearchCount or None)
    counts; a board past `--hi` branch points is dropped, never given extra
    givens."""
    deadline = time.monotonic() + args.budget
    best, seed = None, args.seed
    while time.monotonic() < deadline and (
        args.seeds is None or seed - args.seed < args.seeds
    ):
        started = time.monotonic()
        held, pairs, outcome = attempt(seed)
        givens = None
        if isinstance(outcome, str):
            verdict = outcome
        else:
            givens, unproven = outcome
            verdict = f"{len(pairs)} pairs, {len(givens)} givens"
            if unproven:
                verdict += f" ({len(unproven)} kept on a proof timeout)"
        if givens is not None and counter is not None:
            result = counter.count(doc_of(held, pairs, givens))
            shown = f">{args.hi}" if result["capped"] else result["branchPoints"]
            verdict += f", {shown} branch points"
            if result["capped"] or result["branchPoints"] > args.hi:
                givens = None
                verdict += ", dropped"
        print(
            f"seed {seed}: {verdict} ({time.monotonic() - started:.0f} s)", flush=True
        )
        if givens is not None and (best is None or len(givens) < len(best[3])):
            best = (seed, held, pairs, givens)
        seed += 1
    if counter is not None:
        counter.close()
    if best is None:
        sys.exit(f"no board in seeds {args.seed}..{seed - 1}")
    return best


def write_best(out, record, givens):
    """Write `record` (the example's gen.json dict, without givens) with the
    sorted `givens` to `out`."""
    out.write_text(
        json.dumps({**record, "givens": sorted([r, c] for r, c in givens)}, indent=1)
        + "\n"
    )
