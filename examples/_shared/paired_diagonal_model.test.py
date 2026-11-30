"""The JS readings (paired-diagonal.js) and the CP-SAT pair model
(paired_diagonal_model.py) accept exactly the same fillings, on random short
diagonals: multi-digit values, 0 counts and 0-count pairs that hit inside a
multi-digit value, a leading 0, odd-length, repeated-digit and unparsable
clues, the two diagonals of one pair crossing, and two pairs whose diagonals
cross, in the same role and in different roles. A filling of two pairs is
accepted when each pair's reading holds; the model builds both pairs on one
set of digit counts.

    uv run examples/_shared/paired_diagonal_model.test.py
"""

import json
import pathlib
import random
import subprocess
import sys

from ortools.sat.python import cp_model

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import paired_diagonal_model as model_under_test

SEED = 1045
TWO_PAIR_CASES = 200
RANGES = [(1, 9), (1, 12), (8, 13), (0, 11)]

JS_DRIVER = """
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'))
const out = cases.map(c => {
  const accepted = []
  const values = Array(c.cells).fill(c.lo)
  while (true) {
    const holds = p => pairReading(p.clueA, p.a.map(i => values[i]), p.clueB, p.b.map(i => values[i]))
    if (c.pairs.every(holds)) accepted.push(values.slice())
    let k = c.cells - 1
    while (k >= 0 && values[k] === c.hi) values[k--] = c.lo
    if (k < 0) break
    values[k]++
  }
  return accepted
})
console.log(JSON.stringify(out))
"""


class Pair:
    def __init__(self, clue_a, a, clue_b, b):
        self.clue_a, self.a, self.clue_b, self.b = clue_a, a, clue_b, b

    def as_json(self):
        return {"clueA": self.clue_a, "a": self.a, "clueB": self.clue_b, "b": self.b}

    def __repr__(self):
        return f"{self.clue_a!r}/{self.clue_b!r} on cells {self.a}/{self.b}"


class Case:
    def __init__(self, pairs, cells, lo, hi):
        self.pairs, self.cells, self.lo, self.hi = pairs, cells, lo, hi

    @classmethod
    def one(cls, clue_a, clue_b, a, b, cells, lo, hi):
        return cls([Pair(clue_a, a, clue_b, b)], cells, lo, hi)

    def as_json(self):
        return {
            "pairs": [p.as_json() for p in self.pairs],
            "cells": self.cells,
            "lo": self.lo,
            "hi": self.hi,
        }


def js_accepts(cases):
    source = (HERE / "paired-diagonal.js").read_text()
    out = subprocess.run(
        ["node", "-e", source + JS_DRIVER],
        input=json.dumps([c.as_json() for c in cases]),
        capture_output=True,
        text=True,
        check=True,
    )
    return [{tuple(f) for f in fillings} for fillings in json.loads(out.stdout)]


def model_accepts(case):
    model = cp_model.CpModel()
    cells = [model.NewIntVar(case.lo, case.hi, f"c{i}") for i in range(case.cells)]
    counts = model_under_test.DigitCounts(model, case.lo, case.hi)
    for k, pair in enumerate(case.pairs):
        model_under_test.add_pair(
            model,
            counts,
            pair.clue_a,
            [cells[i] for i in pair.a],
            pair.clue_b,
            [cells[i] for i in pair.b],
            f"pair{k}",
        )
    found = set()

    class Collect(cp_model.CpSolverSolutionCallback):
        def on_solution_callback(self):
            found.add(tuple(self.Value(c) for c in cells))

    solver = cp_model.CpSolver()
    solver.parameters.enumerate_all_solutions = True
    solver.parameters.num_workers = 1
    status = solver.Solve(model, Collect())
    assert status in (cp_model.OPTIMAL, cp_model.INFEASIBLE), (
        f"the enumeration did not finish: {solver.StatusName(status)}"
    )
    return found


def random_clue(rng, digits):
    """A clue over the digits the board can hold. Two characters dominate,
    since only those read as a feasible sum and a feasible look-and-say clue at
    once; the malformed kinds are mixed in."""
    kind = rng.random()
    if kind < 0.07:
        return rng.choice(["", "1x", "x1", "-3", "2 3", "211"])
    if kind < 0.14:  # a digit named twice
        d = rng.choice(digits)
        return f"{rng.randint(0, 2)}{d}{rng.randint(0, 2)}{d}"
    if kind < 0.20:  # odd length
        return "".join(str(rng.randint(0, 3)) for _ in range(rng.choice([1, 3])))
    if kind < 0.35:  # a leading 0: the sum d, and "no d"
        return f"0{rng.choice(digits)}"
    if kind < 0.85:
        return f"{rng.randint(1, 4)}{rng.choice(digits)}"
    named = rng.sample(digits, 2)
    return "".join(f"{rng.randint(0, 3)}{d}" for d in named)


def random_pair_clue(rng, diagonals, cells, lo, hi, digits):
    """Mostly the sum of a random filling of one of the diagonals, which the
    other diagonal may then satisfy as look-and-say (`12`: sum 12, one 2)."""
    if rng.random() < 0.7:
        filling = [rng.randint(lo, hi) for _ in range(cells)]
        return str(sum(filling[i] for i in rng.choice(diagonals))).zfill(2)
    return random_clue(rng, digits)


def random_case(rng):
    lo, hi = rng.choice(RANGES)
    cells = rng.randint(2, 4)
    shape = rng.choice(["apart", "cross", "same-length-cross", "one-cell"])
    cells_a = list(range(rng.randint(1, 2)))
    if shape == "apart":
        cells_b = list(range(len(cells_a), cells)) or [cells - 1]
    elif shape == "one-cell":
        cells_b = [0]
    else:  # at least one cell in both
        cells_b = sorted(rng.sample(range(cells), rng.randint(1, min(3, cells))))
        if not set(cells_b) & set(cells_a):
            cells_b = sorted(set(cells_b) | {cells_a[0]})
    if shape == "cross":
        cells_a = sorted(set(cells_a) | {max(cells_b)})
    used = sorted(set(cells_a) | set(cells_b))
    cells = max(used) + 1
    digits = sorted({int(ch) for v in range(lo, hi + 1) for ch in str(v)})
    clue_a = random_pair_clue(rng, [cells_a, cells_b], cells, lo, hi, digits)
    clue_b = clue_a if rng.random() < 0.8 else random_clue(rng, digits)
    return Case.one(clue_a, clue_b, cells_a, cells_b, cells, lo, hi)


def random_two_pair_case(rng):
    """Two pairs with different clues on 3 or 4 cells, a diagonal of the
    second sharing a cell with a diagonal of the first."""
    lo, hi = rng.choice(RANGES)
    cells = rng.randint(3, 4)
    digits = sorted({int(ch) for v in range(lo, hi + 1) for ch in str(v)})

    def diagonal():
        return sorted(rng.sample(range(cells), rng.randint(1, 2)))

    first, second = [diagonal(), diagonal()], [diagonal(), diagonal()]
    if not any(set(d) & set(e) for d in first for e in second):
        k = rng.randrange(2)
        second[k] = sorted(set(second[k]) | {rng.choice(rng.choice(first))})
    clue_1 = random_pair_clue(rng, first, cells, lo, hi, digits)
    clue_2 = clue_1
    while clue_2 == clue_1:
        clue_2 = random_pair_clue(rng, second, cells, lo, hi, digits)
    return Case(
        [
            Pair(clue_1, first[0], clue_1, first[1]),
            Pair(clue_2, second[0], clue_2, second[1]),
        ],
        cells,
        lo,
        hi,
    )


def crossing_roles(case, filling):
    """For an accepted filling of a two-pair case, the kinds of crossing
    between the pairs' diagonals: "same" when the two crossing diagonals are
    both the sum or both the look-and-say clue, "other" when not. In an
    accepted filling the diagonal that sums to its clue is the sum."""

    def roles(pair):
        return [
            (d, sum(filling[i] for i in d) == int(pair.clue_a))
            for d in (pair.a, pair.b)
        ]

    first, second = case.pairs
    return {
        "same" if r == s else "other"
        for d, r in roles(first)
        for e, s in roles(second)
        if set(d) & set(e)
    }


# Cases the random draw could miss, with a hand-derived answer: a filling the
# pair accepts, or None when it accepts nothing.
NAMED = {
    # `01` is a sum only of 1, which holds a 1 and so is not "no 1s": a
    # 0-count pair hitting inside a value leaves the pair empty
    "no-ones": (Case.one("01", "01", [0, 1], [1], 2, 1, 12), None),
    # `03`: A = 3 is the sum, B = 1, 1 has no 3 and sums to 2
    "no-threes": (Case.one("03", "03", [0], [1, 2], 3, 1, 5), (3, 1, 1)),
    # two diagonals of one pair crossing at cell 1: 1 + 11 = 12 holds no 2,
    # and 2 + 1 holds one
    "crossing": (Case.one("12", "12", [0, 1], [1, 2], 3, 1, 12), (2, 1, 11)),
    # one diagonal cannot be a sum and not a sum at once
    "same-diagonal": (Case.one("12", "12", [0, 1], [0, 1], 2, 1, 12), None),
    # an odd-length clue and a clue naming a digit twice are no look-and-say clue
    "odd": (Case.one("211", "211", [0, 1], [1], 2, 1, 12), None),
    "digit-twice": (Case.one("1121", "1121", [0, 1], [1], 2, 1, 12), None),
}


def the_js_and_the_model_accept_the_same_fillings():
    rng = random.Random(SEED)
    two_pair = [random_two_pair_case(rng) for _ in range(TWO_PAIR_CASES)]
    cases = (
        [case for case, _ in NAMED.values()]
        + [random_case(rng) for _ in range(600)]
        + two_pair
    )
    sizes = []
    accepted_by_case = []
    for case, from_js in zip(cases, js_accepts(cases), strict=True):
        from_model = model_accepts(case)
        assert from_js == from_model, (
            f"clues {case.pairs} "
            f"range {case.lo}..{case.hi}: JS-only {sorted(from_js - from_model)[:3]}, "
            f"model-only {sorted(from_model - from_js)[:3]}"
        )
        sizes.append(len(from_js))
        accepted_by_case.append(from_js)
    nonempty = sum(1 for n in sizes if n)
    assert nonempty >= 40 and len(sizes) - nonempty >= 10, (
        f"the draw is vacuous: {nonempty} of {len(sizes)} cases accept something"
    )
    for name, (_, member), accepted in zip(
        NAMED, NAMED.values(), accepted_by_case[: len(NAMED)], strict=True
    ):
        assert (member in accepted) if member else not accepted, name
    kinds = {
        kind
        for case, accepted in zip(
            two_pair, accepted_by_case[-len(two_pair) :], strict=True
        )
        for filling in accepted
        for kind in crossing_roles(case, filling)
    }
    assert kinds == {"same", "other"}, (
        f"two-pair crossings met only in roles {sorted(kinds)}"
    )


def model_reading(kind, clue, values):
    """The model's verdict on one reading of `clue` over fixed `values`."""
    model = cp_model.CpModel()
    lo, hi = min(values), max(values)
    cells = [model.NewIntVar(v, v, f"c{i}") for i, v in enumerate(values)]
    counts = model_under_test.DigitCounts(model, lo, hi)
    if kind == "sum":
        lit = model_under_test.sum_reading(model, clue, cells, "r")
    else:
        lit = model_under_test.look_and_say_reading(model, counts, clue, cells, "r")
    solver = cp_model.CpSolver()
    assert solver.Solve(model) == cp_model.OPTIMAL
    return bool(solver.Value(lit))


def the_spec_examples_hold_in_the_model():
    # the same answers as paired-diagonal.test.mjs gives for the JS readings
    assert model_reading("say", "211213", [12, 13])
    assert not model_reading("say", "211213", [12, 3])
    for v in [1, 10, 11, 12, 21]:
        assert not model_reading("say", "01", [v]), f"01 rules out {v}"
    assert model_reading("say", "01", [2]) and model_reading("say", "01", [20])
    assert not model_reading("say", "1003", [3]), "a 3 supplies no 0"
    assert model_reading("say", "1301", [3])
    assert model_reading("sum", "03", [3]), "03 as a sum means 3"


if __name__ == "__main__":
    the_js_and_the_model_accept_the_same_fillings()
    the_spec_examples_hold_in_the_model()
    print("paired_diagonal_model.test.py: ok")
