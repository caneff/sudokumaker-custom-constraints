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


def _always(_base):
    return None


# What a sudoku base blocks: each constraint's check answers the reason it does
# not fit, or None. One with no check is not built on this base.
SUDOKU = {
    "greatest-line": _always,
    "index-lines": _index_lines,
    "paired-diagonals": _always,
    "up-to-n": _always,
    "dutch-flatmates": _square_only,
    "house-gac": _house_gac,
}
NOT_BUILT = "the combiner does not build this one yet"
FIXED = "comes as fixed templates only"


def fits(base):
    """Every catalog entry's fit for `base`: {key: {status, reason}}."""

    def fit(entry):
        if entry.templates:
            reason = FIXED
        elif entry.key in SUDOKU:
            reason = SUDOKU[entry.key](base)
        else:
            reason = NOT_BUILT
        return {"status": BLOCKED if reason else ALLOWED, "reason": reason or ""}

    return {entry.key: fit(entry) for entry in CATALOG}
