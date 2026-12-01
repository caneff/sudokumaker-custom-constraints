"""The CP-SAT model of one paired diagonal clue (spec #1043).

Two clues carry the same value and each points along a diagonal. One is a
little killer and the other a look-and-say clue, and neither satisfies both
readings. The readings are paired-diagonal.js's, to the letter:

- The sum reading: the cells' whole values add up to the clue read as a plain
  number (`03` is 3).
- The look-and-say reading: the clue is count-digit pairs, every decimal digit
  of every cell value counts on its own, a 0-count pair forbids its digit
  everywhere, a digit the clue does not name is free, and a clue of odd length
  or naming a digit twice is false.
- A clue that is not all decimal digits satisfies neither.

paired_diagonal_model.test.py holds this model and the JS to the same fillings.
"""

import re


def clue_parses(clue):
    return re.fullmatch(r"[0-9]+", clue) is not None


def _constant(model, truth, name):
    lit = model.NewBoolVar(name)
    model.Add(lit == int(truth))
    return lit


def _reify_equal(model, expr, target, name):
    """A literal that is true exactly when `expr == target`."""
    lit = model.NewBoolVar(name)
    model.Add(expr == target).OnlyEnforceIf(lit)
    model.Add(expr != target).OnlyEnforceIf(lit.Not())
    return lit


def _reify_all(model, lits, name):
    """A literal that is true exactly when every literal in `lits` is."""
    out = model.NewBoolVar(name)
    model.AddBoolAnd(lits).OnlyEnforceIf(out)
    model.AddBoolOr([lit.Not() for lit in lits]).OnlyEnforceIf(out.Not())
    return out


class DigitCounts:
    """Per cell variable, how many times each decimal digit appears in its
    value, shared by every clue that reads the cell (a crossing cell is
    counted once)."""

    def __init__(self, model, lo, hi):
        self.model = model
        self.lo = lo
        self.hi = hi
        self._cache = {}

    def of(self, cell, digit):
        """An expression for the count of `digit` in the value of `cell`."""
        key = (cell.Index(), digit)
        if key not in self._cache:
            table = [str(v).count(str(digit)) for v in range(self.lo, self.hi + 1)]
            if max(table) == 0:
                self._cache[key] = 0
            else:
                count = self.model.NewIntVar(0, max(table), f"n{digit}_{cell.Index()}")
                self.model.AddAllowedAssignments(
                    [cell, count],
                    [(v, table[v - self.lo]) for v in range(self.lo, self.hi + 1)],
                )
                self._cache[key] = count
        return self._cache[key]


def sum_reading(model, clue, cells, name):
    """A literal that is true exactly when `cells` add up to `clue`."""
    if not clue_parses(clue):
        return _constant(model, False, name)
    return _reify_equal(model, sum(cells), int(clue), name)


def look_and_say_reading(model, counts, clue, cells, name):
    """A literal that is true exactly when `cells` satisfy `clue` as look-and-say."""
    if not clue_parses(clue) or len(clue) % 2:
        return _constant(model, False, name)
    pairs = [(int(clue[i]), int(clue[i + 1])) for i in range(0, len(clue), 2)]
    digits = [digit for _, digit in pairs]
    if len(set(digits)) != len(digits):
        return _constant(model, False, name)
    held = [
        _reify_equal(
            model,
            sum(counts.of(cell, digit) for cell in cells),
            count,
            f"{name}_{digit}",
        )
        for count, digit in pairs
    ]
    return _reify_all(model, held, name)


def add_pair(model, counts, clue_a, cells_a, clue_b, cells_b, name):
    """Post one pair on `cells_a` / `cells_b` (cell variables, a crossing cell
    given in both lists) and return the literal "clue A is the little killer".

    True: A satisfies the sum and not the look-and-say reading, and B the
    look-and-say and not the sum. False: the other way round."""
    sum_a = sum_reading(model, clue_a, cells_a, f"{name}_sumA")
    say_a = look_and_say_reading(model, counts, clue_a, cells_a, f"{name}_sayA")
    sum_b = sum_reading(model, clue_b, cells_b, f"{name}_sumB")
    say_b = look_and_say_reading(model, counts, clue_b, cells_b, f"{name}_sayB")
    a_is_killer = model.NewBoolVar(f"{name}_aIsKiller")
    for lit in (sum_a, say_a.Not(), say_b, sum_b.Not()):
        model.AddImplication(a_is_killer, lit)
    for lit in (sum_b, say_b.Not(), say_a, sum_a.Not()):
        model.AddImplication(a_is_killer.Not(), lit)
    return a_is_killer
