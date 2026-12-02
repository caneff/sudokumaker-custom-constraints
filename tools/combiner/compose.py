# One build request in, one answer out: the puzzle doc of a base with a stack
# of constraints on it, or the reasons it is refused. The board's parts are the
# shared builders' (examples/_shared/), and each constraint's code is read from
# its example's directory, so a built board carries what the tree holds now.
#
# An outside-clue constraint puts a ring of clue cells around the base
# (ringed.py); the base's width and height are the grid's, without the ring.
#
# The document is a "custom" one at every size: the live editor opens a
# "sudoku" document as 9x9 whatever its width says
# (docs/research/368-up-to-n-setup-throw.md), so the rows and columns ship as
# grid-rowcol.js, as on every no-ring board.

import pathlib
import sys

EXAMPLES = pathlib.Path(__file__).resolve().parents[2] / "examples"
sys.path.insert(0, str(EXAMPLES / "_shared"))

from catalog import CATALOG
from document import NO_RING_RULES_PREFIX, RULES_PREFIX
from fit import BLOCKED, OUTSIDE, BaseError, fits, sudoku_base
from manifest import load_manifest
from minify import minify_file
from no_ring import grid_backend_constraint
from ringed import ringed_puzzle
from sm_document import code_constraint, puzzle_doc

BY_KEY = {entry.key: entry for entry in CATALOG}
HOUSE_GAC = "house-gac"
# The constraints whose main code reads drawn groups. The others read the whole
# grid and declare no input.
DRAWN = {"greatest-line", "index-lines", "paired-diagonals", "up-to-n"}

INTS = ("width", "height", "min_digit", "max_digit")
FIELDS = {"base", *INTS, "box", "addons", "house_gac"}


class BadRequest(ValueError):
    """A request that is not in the build request's shape."""


def _check_shape(request):
    if not isinstance(request, dict) or set(request) != FIELDS:
        raise BadRequest(f"a build request has exactly the fields {sorted(FIELDS)}")
    # `type(...) is int`: a JSON true is a Python int.
    if any(type(request[key]) is not int for key in INTS):
        raise BadRequest(f"{', '.join(INTS)} are whole numbers")
    box = request["box"]
    if box is not None and not (
        isinstance(box, list) and len(box) == 2 and all(type(n) is int for n in box)
    ):
        raise BadRequest("box is null or [height, width]")
    addons = request["addons"]
    known = set(BY_KEY) - {HOUSE_GAC}
    if not isinstance(addons, list) or any(
        not isinstance(key, str) or key not in known for key in addons
    ):
        raise BadRequest(f"addons is a list of {sorted(known)}")
    if len(set(addons)) != len(addons):
        raise BadRequest("addons names a constraint twice")
    if not isinstance(request["house_gac"], bool):
        raise BadRequest("house_gac is true or false")


def answer(request):
    """The answer to a build request, a dict of JSON values: `fit` (every
    constraint's fit for the base, and for the ring of the first outside-clue
    constraint asked for) and `box` (the [height, width] in use, null for none),
    then `doc`, or `refusals`, one {name, reason} each. A base that cannot work
    is refused by itself, with no fit to show. Raises BadRequest when `request`
    is not a build request."""
    _check_shape(request)
    if request["base"] != "sudoku":
        reason = f"only a sudoku base is built so far, not {request['base']!r}"
        return {"refusals": [{"name": "Base", "reason": reason}]}
    try:
        base = sudoku_base(*(request[key] for key in INTS), request["box"])
    except BaseError as e:
        return {"refusals": [{"name": "Base", "reason": str(e)}]}
    outside = next((key for key in request["addons"] if key in OUTSIDE), None)
    fit = fits(base, BY_KEY.get(outside))
    keys = [*request["addons"], *([HOUSE_GAC] if request["house_gac"] else [])]
    refusals = [
        {"name": BY_KEY[key].name, "reason": fit[key]["reason"]}
        for key in keys
        if fit[key]["status"] == BLOCKED
    ]
    built = {"refusals": refusals} if refusals else {"doc": build(base, keys)}
    return {"fit": fit, "box": base.box, **built}


def build(base, keys):
    """The empty template of `base` carrying the constraints `keys`."""
    rules = [entry for entry in map(BY_KEY.get, keys) if entry.key != HOUSE_GAC]
    outside = next((key for key in keys if key in OUTSIDE), None)
    if outside:
        puzzle = ringed_puzzle(base, outside, HOUSE_GAC in keys)
        # House GAC's version for a ringed board came with the ring.
        rest = [key for key in keys if key not in (outside, HOUSE_GAC)]
        puzzle["constraints"] += map(_constraint, rest)
        prefix = RULES_PREFIX
    else:
        puzzle = _plain_puzzle(base, keys)
        prefix = NO_RING_RULES_PREFIX
    puzzle["name"] = " + ".join(entry.name for entry in rules) or "Sudoku"
    puzzle["comment"] = "\n".join([prefix, *(f"{e.name}: {e.rule}" for e in rules)])
    return puzzle_doc(puzzle, sudokupad_export=True)


def _plain_puzzle(base, keys):
    """The puzzle of `base` with no ring, its name and rules text left out."""
    constraints = [{"type": 0}, grid_backend_constraint(), *map(_constraint, keys)]
    if base.box:
        constraints.insert(0, {"type": 1, "regions": _regions(base)})
    return {
        "name": "",
        "author": "",
        "comment": "",
        "type": "custom",
        "width": base.width,
        "height": base.height,
        "minDigit": base.min_digit,
        "maxDigit": base.max_digit,
        "cells": [{} for _ in range(base.width * base.height)],
        "constraints": constraints,
    }


def _regions(base):
    """Each cell's box, row by row, the boxes numbered the same way."""
    box_height, box_width = base.box
    return [
        r // box_height * (base.width // box_width) + c // box_width
        for r in range(base.height)
        for c in range(base.width)
    ]


def _constraint(key):
    """The constraint `key` ships on its own example's board, with no groups."""
    directory = EXAMPLES / key
    manifest = load_manifest(directory)
    component = manifest.timed_component
    home = EXAMPLES / "_shared" if manifest.shared_component else directory
    return code_constraint(
        manifest.constraint_name or BY_KEY[key].name,
        minify_file(directory / "main.js"),
        [(component, minify_file(home / f"{component}.js"))],
        groups=[] if key in DRAWN else None,
        named=True,
    )
