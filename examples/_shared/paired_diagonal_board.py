# What every board of paired diagonal clues shares (spec #1043): where a clue
# can sit on a W x H board, the groups that carry the clues, and the cosmetic
# arrows and labels that draw them. Each example's builder adds its own board
# (a sudoku, a fillomino) around these; the readings are
# paired_diagonal_model.py's and the component's.
#
# The walk is this file's own, never the bundle's outer-clue helper, whose
# corner clues are wrong on a non-square board.

import math

from no_ring import LABEL_STYLE

DIRECTIONS = [(1, 1), (1, -1), (-1, 1), (-1, -1)]

# Where the arrow and the text stand in their outside cell, as a fraction of a
# cell along the diagonal's direction from the cell's centre: the arrow on the
# grid side and the text away from it, so the two never overlap.
ARROW_SHIFT = 0.28
TEXT_SHIFT = -0.2
ARROW_STYLE = {
    "type": "arrow",
    "length": 0.3,
    "headSize": 0.12,
    "strokeWidth": 0.02,
    "stroke": "#000000",
    "fill": "#ffffff",
}


def all_clue_slots(width, height=None):
    """Every place a diagonal clue can sit on a `width` x `height` board
    (`height` defaults to `width`), as (outside, direction, cells): `outside`
    the (row, column) of the cell just outside the grid where the arrow
    stands, `direction` the (row step, column step) it points along, and
    `cells` the diagonal's cells in walking order from the arrow to the far
    edge. Each diagonal appears once per end; a corner cell's one-cell
    diagonal is reached from two outside cells."""
    height = width if height is None else height
    slots = []
    for dr, dc in DIRECTIONS:
        for r in range(height):
            for c in range(width):
                if 0 <= r - dr < height and 0 <= c - dc < width:
                    continue  # not the first cell of a diagonal in this direction
                cells = []
                rr, cc = r, c
                while 0 <= rr < height and 0 <= cc < width:
                    cells.append((rr, cc))
                    rr, cc = rr + dr, cc + dc
                slots.append(((r - dr, c - dc), (dr, dc), cells))
    return slots


def groups_of(clues, width):
    """The custom constraint's groups: one per clue, its value the clue and
    its cells the diagonal's cell ids (row * width + column)."""
    return [
        {"cells": [r * width + c for r, c in clue["cells"]], "value": clue["value"]}
        for clue in clues
    ]


def drawing(clues):
    """The type-2002 cosmetic symbols of every clue: an arrow and the clue's
    value as text, both in the clue's outside cell. `clues` is one dict per
    clue with its `value`, `outside` cell and `direction`. `params` holds the
    four arrow angles then one text style per clue value (a pair shares one),
    and `symbols` one point per arrow and per text, each indexing `params`."""
    angles = sorted(
        {math.degrees(math.atan2(dr, dc)) for dr, dc in DIRECTIONS}, reverse=True
    )
    params = [{**ARROW_STYLE, "angle": round(a)} for a in angles]
    text_index = {}
    symbols = []
    for clue in clues:
        (orow, ocol), (dr, dc) = clue["outside"], clue["direction"]
        centre = (ocol + 0.5, orow + 0.5)
        angle = round(math.degrees(math.atan2(dr, dc)))
        symbols.append(
            [
                centre[0] + ARROW_SHIFT * dc,
                centre[1] + ARROW_SHIFT * dr,
                next(i for i, p in enumerate(params) if p["angle"] == angle),
            ]
        )
        if clue["value"] not in text_index:
            text_index[clue["value"]] = len(params)
            params.append({**LABEL_STYLE, "text": clue["value"]})
        symbols.append(
            [
                centre[0] + TEXT_SHIFT * dc,
                centre[1] + TEXT_SHIFT * dr,
                text_index[clue["value"]],
            ]
        )
    return {
        "name": "Paired Diagonal Clue arrows",
        "type": 2002,
        "params": params,
        "symbols": symbols,
    }
