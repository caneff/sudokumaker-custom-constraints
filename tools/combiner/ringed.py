# A base with one ring of clue cells around it, carrying the outside-clue
# constraints: the frame builder's own board (examples/_shared/lanes.py),
# holding no digit at all. What differs per constraint is its example's `SPEC`.
#
# One constraint alone takes every ring cell as its clue, the global lane. Two
# or more each ship on the chosen lane (docs/line-contract.md) with no cell
# chosen: the setter selects each one's clue cells in SudokuMaker.

import importlib.util
import pathlib
import sys
from dataclasses import replace

EXAMPLES = pathlib.Path(__file__).resolve().parents[2] / "examples"
sys.path.insert(0, str(EXAMPLES / "_shared"))

from board import Board, make_lines
from lanes import RingGlobal

# Every chosen lane's refusal of a cell that is no clue cell, as a path from an
# example's directory.
REFUSE_SELECTION = "../_shared/RefuseSelectionComponent.js"


class OneSidedGlobal(RingGlobal):
    """Skyscrapers on a board whose lines are not all 1 to their own length.
    The two-clue component checks nothing on such a line, so each clue gets the
    one-sided component, which assumes nothing about its line."""

    backend = "main-global-one-sided.js"

    def components(self):
        return self.spec.local_components


class Chosen(RingGlobal):
    """The chosen lane with its one group still to be drawn. A chosen clue's
    far end may be no clue, so it ships the one-clue component beside the
    two-clue one."""

    backend = "main-chosen.js"

    def drawn(self, board):
        return []

    def components(self):
        rule = [*self.spec.components, *(self.spec.local_components or [])]
        return [*dict.fromkeys(rule), REFUSE_SELECTION]


class OneSidedChosen(Chosen):
    """`Chosen`, where `OneSidedGlobal` is the global lane."""

    backend = "main-chosen-one-sided.js"

    def components(self):
        return [*self.spec.local_components, REFUSE_SELECTION]


def _lane(base, key, alone):
    """The lane that ships the constraint `key`, `alone` on the ring or not."""
    if key == "skyscraper" and not base.lines_are_one_to_n:
        return OneSidedGlobal if alone else OneSidedChosen
    return RingGlobal if alone else Chosen


def ringed_puzzle(base, keys, house_gac):
    """The puzzle (a document's "puzzle" value) of `base` inside a ring of
    clue cells for the outside-clue constraints `keys`, at least one. The name
    and rules text are the caller's to write."""
    specs = [_spec(key) for key in keys]
    first, *others = [
        _lane(base, key, alone=len(keys) == 1)(spec)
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


def _spec(key):
    """The `SPEC` of examples/<key>/build_size.py, loaded under its own name:
    every example has a build_size.py."""
    name = f"{key.replace('-', '_')}_build_size"
    if name not in sys.modules:
        found = importlib.util.spec_from_file_location(
            name, EXAMPLES / key / "build_size.py"
        )
        module = importlib.util.module_from_spec(found)
        sys.modules[name] = module
        found.loader.exec_module(module)
    return sys.modules[name].SPEC
