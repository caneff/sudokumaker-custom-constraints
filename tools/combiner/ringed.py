# A base with one ring of clue cells around it, carrying the outside-clue
# constraints: the frame builder's own board (examples/_shared/lanes.py),
# holding no digit at all. What differs per constraint is its example's `SPEC`.
#
# One constraint alone takes every ring cell as its clue, the global lane. Two
# or more each ship on the chosen lane (docs/line-contract.md) with no cell
# chosen: the setter selects each one's clue cells in SudokuMaker.

import sys
from dataclasses import dataclass, replace

from example_module import EXAMPLES, example_module
from fit import SUDOKU

sys.path.insert(0, str(EXAMPLES / "_shared"))

from board import Board, make_lines
from lanes import RingGlobal

# Every chosen lane's refusal of a cell that is no clue cell, as a path from an
# example's directory.
REFUSE_SELECTION = "../_shared/RefuseSelectionComponent.js"


@dataclass(frozen=True)
class CombinerLane(RingGlobal):
    """A ring lane no example ships a board on, for `build_doc` alone: it has no
    committed link to check or rebuild. `chosen` is the chosen lane with its one
    group still to be drawn."""

    files_shipped: tuple[str, ...]
    chosen: bool
    backend: str

    def components(self):
        return self.files_shipped

    def drawn(self, board):
        return [] if self.chosen else None


def _lane(base, key, spec, alone):
    """The lane that ships the constraint `key`, `alone` on the ring or not."""
    one_clue = spec.local_components or ()
    # Skyscrapers' pair component checks nothing on a line that is not 1 to its
    # own length. There each clue gets the one-sided component instead, which
    # assumes nothing about its line.
    one_sided = key == "skyscraper" and not base.lines_are_one_to_n
    if alone:
        if not one_sided:
            return RingGlobal(spec)
        return CombinerLane(spec, tuple(one_clue), False, "main-global-one-sided.js")
    # A selected clue's far end may be no clue, so the one-clue component ships
    # beside the pair component.
    rule = one_clue if one_sided else dict.fromkeys([*spec.components, *one_clue])
    backend = "main-chosen-one-sided.js" if one_sided else "main-chosen.js"
    return CombinerLane(spec, (*rule, REFUSE_SELECTION), True, backend)


def ringed_puzzle(base, keys, house_gac):
    """The puzzle (a document's "puzzle" value) of `base` inside a ring of
    clue cells for the outside-clue constraints `keys`, at least one. The name,
    the rules text and the rule of a base that is no sudoku are the caller's to
    add."""
    specs = [example_module(key, "build_size").SPEC for key in keys]
    first, *others = [
        _lane(base, key, spec, alone=len(keys) == 1)
        for key, spec in zip(keys, specs, strict=True)
    ]

    def cages(interior):
        asked = [spec.extra_cages for spec in specs if spec.extra_cages]
        return [cage for extra in asked for cage in extra(interior)]

    # The first one's lane builds the whole board, so its Spec takes what the
    # others ask of the board.
    spec = replace(
        first.spec,
        # Hit Counts needs a 0 in the ring, and its cage keeps it out of the
        # grid. A base whose own digits include 0 keeps it in the grid too.
        min_digit=min(base.min_digit, *(spec.min_digit for spec in specs)),
        extra_cages=cages if base.min_digit > 0 else None,
        box_regions=base.box is not None,
        rowcol_houses=base.kind == SUDOKU,
        house_gac=frozenset({base.width} if house_gac else ()),
        comment_fn=lambda *_, **_shape: "",
    )
    # With no boxes the builder leaves the regions out, so the shape is unread.
    box_height, box_width = base.box or (1, 1)
    board = Board(
        n=base.width,
        bh=box_height,
        bw=box_width,
        grid=[],
        clue={},
        givens={},
        active=set(),
        lines=make_lines(base.width, base.height),
        height=base.height,
        digits=base.max_digit,
    )
    puzzle = replace(first, spec=spec).build_doc(board)["puzzle"]
    puzzle["constraints"] += [
        lane.example_constraint(lane.drawn(board)) for lane in others
    ]
    return puzzle
