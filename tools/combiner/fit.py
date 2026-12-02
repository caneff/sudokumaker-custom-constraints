# The base a board is built on, and the one definition of which constraints fit
# it (spec #1067's fit matrix). The server answers every build request with
# `fits(base)`, so the page shows exactly what the build refuses.

from dataclasses import dataclass

from bareboard import MAX_DIGIT
from catalog import CATALOG

ALLOWED, BLOCKED = "allowed", "blocked"

# HouseGacComponent.js's own cap on the digits it counts.
HOUSE_GAC_MAX_DIGIT = 16


class BaseError(ValueError):
    """A base no board can be built on; the message is the reason shown."""


@dataclass(frozen=True)
class Base:
    """A sudoku base that can work. `box` is the boxes' (height, width), or
    None for a size no rectangular box shape tiles."""

    width: int
    height: int
    min_digit: int
    max_digit: int
    box: tuple[int, int] | None

    @property
    def lines_are_one_to_n(self):
        """Does every row and column hold exactly the digits 1 to its length?"""
        return self.min_digit == 1 and self.width == self.height == self.max_digit


def sudoku_base(width, height, min_digit, max_digit, box=None):
    """The sudoku base of that size. `box` overrides the (height, width) the
    size picks. Raises BaseError when no board fits."""
    if width < 1 or height < 1:
        raise BaseError(f"a {width}x{height} board has no cells")
    if not 0 <= min_digit <= max_digit <= MAX_DIGIT:
        raise BaseError(
            f"digits {min_digit}-{max_digit} are not a range within 0-{MAX_DIGIT}"
        )
    side, digits = max(width, height), max_digit - min_digit + 1
    if side > digits:
        raise BaseError(
            f"a line of {side} cells needs {side} different digits, and "
            f"{min_digit}-{max_digit} has {digits}"
        )
    if box is None:
        box = default_box(width, height)
    else:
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
    return Base(width, height, min_digit, max_digit, box)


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


def _index_lines(base):
    if base.min_digit > 1:
        return f"a line holds the digit 1, and the board's digits start at {base.min_digit}"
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
    """Every cell of an edge row starts a column, and its digit is a position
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


def _always(_base):
    return None


# The constraints whose clues sit in a ring of cells around the grid. One alone
# on a board reads every ring cell as its own clue; two or more share the ring,
# and each reads the cells the setter selects for it (ringed.py). What a base
# blocks is the same either way.
OUTSIDE = frozenset(
    {"hit-counts", "numbered-rooms", "outside-sudoku", "running-start", "skyscraper"}
)

# What a sudoku base blocks: each constraint's check answers the reason it does
# not fit, or None. One with no check is not built on this base.
SUDOKU = {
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
NOT_BUILT = "the combiner does not build this one yet"
FIXED = "comes as fixed templates only"


def fits(base, outside=frozenset()):
    """Every catalog entry's fit for `base`: {key: {status, reason}}. `outside`
    holds the keys of the outside-clue constraints on the board, none for a
    board with no clue ring. An allowed entry's reason is empty, or says what
    sharing the ring asks of the setter."""

    def fit(entry):
        note = ""
        if entry.templates:
            blocked = FIXED
        elif entry.key not in SUDOKU:
            blocked = NOT_BUILT
        else:
            blocked = SUDOKU[entry.key](base)
            if entry.key in OUTSIDE:
                note = SHARES_THE_RING if outside - {entry.key} else ""
            elif outside:
                blocked = blocked or ON_A_RING[entry.key]
        if blocked:
            return {"status": BLOCKED, "reason": blocked}
        return {"status": ALLOWED, "reason": note}

    return {entry.key: fit(entry) for entry in CATALOG}
