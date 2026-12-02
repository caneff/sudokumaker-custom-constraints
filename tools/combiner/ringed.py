# A base with one ring of clue cells around it, carrying one outside-clue
# constraint: the frame builder's own global board (examples/_shared/lanes.py),
# holding no digit at all. What differs per constraint is its example's `SPEC`.

import importlib.util
import pathlib
import sys
from dataclasses import replace

EXAMPLES = pathlib.Path(__file__).resolve().parents[2] / "examples"
sys.path.insert(0, str(EXAMPLES / "_shared"))

from board import Board, make_lines
from lanes import RingGlobal


class OneSidedGlobal(RingGlobal):
    """Skyscrapers on a board whose lines are not all 1 to their own length.
    The two-clue component checks nothing on such a line, so each clue gets the
    one-sided component, which assumes nothing about its line."""

    backend = "main-global-one-sided.js"

    def components(self):
        return self.spec.local_components


def ringed_puzzle(base, key, house_gac):
    """The puzzle (a document's "puzzle" value) of `base` inside a ring whose
    every cell is a clue of the constraint `key`. The name and rules text are
    the caller's to write."""
    spec = _spec(key)
    spec = replace(
        spec,
        # Hit Counts needs a 0 in the ring, and its cage keeps it out of the
        # grid. A base whose own digits include 0 keeps it in the grid too.
        min_digit=min(spec.min_digit, base.min_digit),
        extra_cages=None if base.min_digit == 0 else spec.extra_cages,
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
    lane = RingGlobal
    if key == "skyscraper" and not base.lines_are_one_to_n:
        lane = OneSidedGlobal
    return lane(spec).build_doc(board)["puzzle"]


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
