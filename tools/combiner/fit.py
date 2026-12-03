# The base a board is built on, and the one definition of which constraints fit
# it (spec #1067's fit matrix). The server answers every build request with
# `fits(base)`, so the page shows exactly what the build refuses.

from dataclasses import dataclass

from bareboard import MAX_DIGIT
from catalog import CATALOG

# An untested constraint is built as an allowed one is: no puzzle here has it on
# that base, and nothing known rules it out there. It rests on the line kind
# check: SudokuMaker answers that any line of these bases can repeat a digit
# (docs/research/2026-12-02-repeat-signal-probe/), so a constraint reasons with
# no house.
ALLOWED, UNTESTED, BLOCKED = "allowed", "untested", "blocked"

SUDOKU, ISOFILL, FILLOMINO, NO_RULE = "sudoku", "isofill", "fillomino", "none"
# Each base type, as a reason names it.
KINDS = {
    SUDOKU: "a sudoku base",
    ISOFILL: "an ISOFILL base",
    FILLOMINO: "a fillomino base",
    NO_RULE: "a base with no rule",
}

# The longest side a board may have. The components count positions and digits
# in 32-bit masks, and Hit Counts' wrap past 30 cells in a line, where it rules
# out true solutions.
MAX_SIDE = 29

# HouseGacComponent.js's own cap on the digits it counts.
HOUSE_GAC_MAX_DIGIT = 16


class BaseError(ValueError):
    """A base no board can be built on; the message is the reason shown."""


@dataclass(frozen=True)
class Base:
    """A base that can work. `kind` is one of KINDS. `box` is the boxes'
    (height, width), or None for a size no rectangular box shape tiles and for
    every base but a sudoku."""

    kind: str
    width: int
    height: int
    min_digit: int
    max_digit: int
    box: tuple[int, int] | None

    @property
    def lines_are_one_to_n(self):
        """Does every row and column hold exactly the digits 1 to its length?"""
        return (
            self.kind == SUDOKU
            and self.min_digit == 1
            and self.width == self.height == self.max_digit
        )


def make_base(kind, width, height, min_digit, max_digit, box=None):
    """The base of that kind and size. `box` overrides the (height, width) a
    sudoku's size picks. Raises BaseError when no board fits."""
    if width < 1 or height < 1:
        raise BaseError(f"a {width}x{height} board has no cells")
    if max(width, height) > MAX_SIDE:
        raise BaseError(f"a side of {max(width, height)} cells is past {MAX_SIDE}")
    # A fillomino digit is its region's size.
    lowest = 1 if kind == FILLOMINO else 0
    if not lowest <= min_digit <= max_digit <= MAX_DIGIT:
        raise BaseError(
            f"digits {min_digit}-{max_digit} are not a range within "
            f"{lowest}-{MAX_DIGIT}"
        )
    if kind == SUDOKU:
        box = _sudoku_box(width, height, min_digit, max_digit, box)
    elif box is not None:
        raise BaseError("only a sudoku base has boxes")
    if kind == FILLOMINO and min_digit > 1:
        raise BaseError(f"a fillomino's digits start at 1, not {min_digit}")
    digits = max_digit - min_digit + 1
    if kind == ISOFILL and width * height % digits:
        raise BaseError(
            f"{width * height} cells do not split evenly among the {digits} digits "
            f"{min_digit}-{max_digit}"
        )
    return Base(kind, width, height, min_digit, max_digit, box)


def _sudoku_box(width, height, min_digit, max_digit, box):
    """The boxes of a sudoku base: `box` if it fits, the size's own for None."""
    side, digits = max(width, height), max_digit - min_digit + 1
    if side > digits:
        raise BaseError(
            f"a line of {side} cells needs {side} different digits, and "
            f"{min_digit}-{max_digit} has {digits}"
        )
    if box is None:
        return default_box(width, height)
    box_height, box_width = box
    if min(box) < 1 or height % box_height or width % box_width:
        raise BaseError(
            f"boxes {box_height} tall and {box_width} wide do not tile a board "
            f"{width} wide and {height} tall"
        )
    if box_height * box_width > digits:
        raise BaseError(
            f"a box of {box_height * box_width} cells needs as many different "
            f"digits, and {min_digit}-{max_digit} has {digits}"
        )
    return box


def default_box(width, height):
    """The (height, width) of the boxes a size gets: as many cells as the
    longer side, so a box holds what the longest line holds, the nearest to
    square, and wide rather than tall (6x6 gets 2x3). None when no such box at
    least 2 cells each way tiles the board."""
    cells = max(width, height)
    shapes = [
        (h, cells // h)
        for h in range(2, cells // 2 + 1)
        if cells % h == 0 and height % h == 0 and width % (cells // h) == 0
    ]
    return min(shapes, key=lambda s: (abs(s[0] - s[1]), s[0]), default=None)


def _has_a_1(base):
    if base.min_digit > 1:
        return f"a line holds the digit 1, and the board's digits start at {base.min_digit}"
    return None


def _index_lines(base):
    if reason := _has_a_1(base):
        return reason
    side = max(base.width, base.height)
    if base.max_digit < side:
        return (
            f"a line of {side} cells holds the digits 1-{side}, and the board's "
            f"digits stop at {base.max_digit}"
        )
    return None


def _square_only(base):
    if base.width != base.height:
        return f"needs a square board, and this one is {base.width}x{base.height}"
    return None


def _house_gac(base):
    if (base.width, base.height, base.box) != (9, 9, (3, 3)):
        return "only for a 9x9 board with 3x3 boxes"
    if base.max_digit > HOUSE_GAC_MAX_DIGIT:
        return (
            f"takes digits up to {HOUSE_GAC_MAX_DIGIT}, and the board's go to "
            f"{base.max_digit}"
        )
    return None


def _numbered_rooms(base):
    """What Numbered Rooms needs on a sudoku when every ring cell is its clue.
    Every cell of an edge row starts a column, and its digit is a position
    in that column. The row's digits all differ, so they are as many positions
    as the board is wide, all within its height; the same holds the other way
    round. Only a square board with the digits 1 to its side leaves room."""
    if reason := _square_only(base):
        return reason
    if base.min_digit > 1 or base.max_digit < base.width:
        return (
            f"the first cell of each line is a position from 1 to {base.width}, so "
            f"the board needs the digits 1-{base.width}, and it has "
            f"{base.min_digit}-{base.max_digit}"
        )
    return None


def _first_cell_positions(base):
    """The same off sudoku: a corner cell starts a row and a
    column, so its digit is a position in both. Digits may repeat, so one digit
    that low is enough."""
    side = min(base.width, base.height)
    if base.min_digit > side:
        return (
            f"the first cell of each line is a position, from 1 to {side} in the "
            f"shortest, and the board's digits start at {base.min_digit}"
        )
    return None


def _some_position(base):
    """What Numbered Rooms needs when the setter selects its clue cells: one
    line that can start with a position in it."""
    side = max(base.width, base.height)
    if base.min_digit > side:
        return (
            f"the first cell of a clued line is a position, up to {side} in the "
            f"longest, and the board's digits start at {base.min_digit}"
        )
    return None


def _outside_sudoku(base):
    if base.box is None:
        return (
            "its clue is read off the first box of a line, and this base has no boxes"
        )
    return None


def _counts_from_1(base):
    if base.min_digit > 1:
        return (
            f"a clue counts up from 1, and the board's digits start at {base.min_digit}"
        )
    return None


def _hit_counts(base):
    if base.min_digit > 1:
        return (
            "a clue counts up from 0, which only a board of digits from 0 or 1 can "
            f"hold, and this one's digits start at {base.min_digit}"
        )
    return None


def _no_houses(_base):
    return (
        "takes every row, column and box to be all different, and this base has "
        "none that are"
    )


def _always(_base):
    return None


def _climb_note(base):
    """Skyscrapers and Running Start count a line's climbing digits, and a line
    long enough to hold every digit from 0 can climb through one more than the
    highest."""
    most = base.max_digit + 1
    if base.min_digit == 0 and max(base.width, base.height) >= most:
        return (
            f"a line that climbs through all {most} digits has the clue {most}, "
            f"which is no digit of this board, so no clued line can do that"
        )
    return None


def _up_to_n_note(base):
    """Up to N's main code throws on a clue whose line number is no digit."""
    side = max(base.width, base.height)
    missing = [
        n for n in range(1, side + 1) if not base.min_digit <= n <= base.max_digit
    ]
    if not missing:
        return None
    lines = ", ".join(map(str, missing))
    return (
        f"leave the rows and columns numbered {lines} without a clue: the board has no such digit "
        "to aim at, and SudokuMaker then drops every Up to N clue"
    )


# The constraints whose clues sit in a ring of cells around the grid. One alone
# on a board reads every ring cell as its own clue; two or more share the ring,
# and each reads the cells the setter selects for it (ringed.py).
OUTSIDE = frozenset(
    {"hit-counts", "numbered-rooms", "outside-sudoku", "running-start", "skyscraper"}
)

# What a sudoku base blocks: each constraint's check answers the reason it does
# not fit, or None.
ON_SUDOKU = {
    "greatest-line": _always,
    "index-lines": _index_lines,
    "paired-diagonals": _always,
    "up-to-n": _always,
    "dutch-flatmates": _square_only,
    "house-gac": _house_gac,
    "numbered-rooms": _numbered_rooms,
    "skyscraper": _counts_from_1,
    "outside-sudoku": _outside_sudoku,
    "running-start": _counts_from_1,
    "hit-counts": _hit_counts,
}
# What every other base blocks.
OFF_SUDOKU = {
    **ON_SUDOKU,
    # A line may be drawn as short as the digits allow.
    "index-lines": _has_a_1,
    "house-gac": _no_houses,
    "numbered-rooms": _first_cell_positions,
}
# What blocks one that shares the ring, where that is less than it is alone: the
# setter leaves out the ring cells that cannot hold its clue.
ON_A_SHARED_RING = {"numbered-rooms": _some_position}
# What the setter must know of a constraint that fits: a check like the above,
# whose answer is shown beside the fit.
NOTES = {
    "skyscraper": _climb_note,
    "running-start": _climb_note,
    "up-to-n": _up_to_n_note,
}
# The constraints some shipped puzzle here has on a base that is no sudoku
# (examples/fillomino-paired-diagonals, examples/isofill-skyscraper). Any other
# that fits one is untested.
TESTED_OFF_SUDOKU = {(FILLOMINO, "paired-diagonals"), (ISOFILL, "skyscraper")}
# May a constraint that fits the base also share a board with a clue ring? The
# reason it may not, or None. It follows from where the constraint takes its
# cells: one that reads whole lines of the board, or every cell, takes the ring
# cells for cells of the grid, and rules out true solutions.
ON_A_RING = {
    # The cells of the drawn lines. The houses it reasons with are the ones the
    # solver reports, and no house holds a ring cell.
    "greatest-line": None,
    # The cells of the drawn lines.
    "index-lines": None,
    # The cells of the drawn diagonals.
    "paired-diagonals": None,
    # Whole rows and columns from the board's edge, and N is the line's number
    # counted from that edge.
    "up-to-n": "reads its lines from the board's edge, and that is the clue ring here",
    # Every cell of the board.
    "dutch-flatmates": (
        "checks every cell of the board, and a 5 in the clue ring needs no flatmate"
    ),
    # Its version for a ringed board (_shared/house-gac.js) reads the rows and
    # columns without their ring cells.
    "house-gac": None,
}
SHARES_THE_RING = (
    "shares the clue ring: each outside-clue constraint reads only the ring "
    "cells you select for it in SudokuMaker"
)
FIXED = "comes as fixed templates only"
IS_A_BASE = "is a base, not a constraint to add: pick it as the base type"


def fits(base, outside=frozenset()):
    """Every catalog entry's fit for `base`: {key: {status, reason}}. `outside`
    holds the keys of the outside-clue constraints on the board, none for a
    board with no clue ring. The reason of an entry that fits says why it is
    untested, what this base asks of the setter, and what sharing the ring
    does, or is empty."""
    checks = ON_SUDOKU if base.kind == SUDOKU else OFF_SUDOKU

    def fit(entry):
        shares = entry.key in OUTSIDE and bool(outside - {entry.key})
        if entry.templates:
            blocked = FIXED
        elif entry.key in KINDS:
            blocked = IS_A_BASE
        else:
            check = checks[entry.key]
            if shares:
                check = ON_A_SHARED_RING.get(entry.key, check)
            blocked = check(base)
            if outside and entry.key not in OUTSIDE:
                blocked = blocked or ON_A_RING[entry.key]
        if blocked:
            return {"status": BLOCKED, "reason": blocked}
        tested = base.kind == SUDOKU or (base.kind, entry.key) in TESTED_OFF_SUDOKU
        notes = [
            None if tested else f"no puzzle here has it on {KINDS[base.kind]}",
            NOTES.get(entry.key, _always)(base),
            SHARES_THE_RING if shares else None,
        ]
        return {
            "status": ALLOWED if tested else UNTESTED,
            "reason": "; ".join(filter(None, notes)),
        }

    return {entry.key: fit(entry) for entry in CATALOG}
