# One build request in, one answer out: the puzzle doc of a base with a stack
# of constraints on it, or the reasons it is refused. The board's parts are the
# shared builders' (examples/_shared/), and each constraint's code is read from
# its example's directory, so a built board carries what the tree holds now.
#
# Every board ends with count-digits-gac's takeover constraint
# (takeover/main-takeover.js), which is no rule of the puzzle: it swaps in
# stronger count and required-digits components where the board has them.
#
# Any outside-clue constraint puts one ring of clue cells around the base
# (ringed.py); the base's width and height are the grid's, without the ring.
#
# The document is a "custom" one at every size: the live editor opens a
# "sudoku" document as 9x9 whatever its width says
# (docs/research/368-up-to-n-setup-throw.md), so the rows and columns ship as
# grid-rowcol.js, as on every no-ring board.
#
# Every base but a sudoku is a bare board (examples/_shared/bareboard.py): no
# boxes, and no row or column is a house. ISOFILL and fillomino put their
# example's rule on it, over the grid alone when a clue ring goes round it.

import sys

from example_module import EXAMPLES, example_module

sys.path.insert(0, str(EXAMPLES / "_shared"))

from board import box_regions
from catalog import CATALOG
from document import NO_RING_RULES_PREFIX, RULES_PREFIX
from fit import (
    BLOCKED,
    ISOFILL,
    KINDS,
    NO_RULE,
    OUTSIDE,
    SUDOKU,
    BaseError,
    fits,
    make_base,
)
from manifest import load_manifest
from minify import minify_file
from no_ring import grid_backend_constraint
from ringed import ringed_puzzle
from sm_document import code_constraint, puzzle_doc

BY_KEY = {entry.key: entry for entry in CATALOG}
HOUSE_GAC = "house-gac"
# The line of examples/isofill/main-ringed.js that takes the board's lowest
# digit for the grid's.
BOARD_LOWEST = "const LOWEST_DIGIT = helpers.digits.minDigit"

INTS = ("width", "height", "min_digit", "max_digit")
FIELDS = {"base", *INTS, "box", "addons", "house_gac"}


class BadRequest(ValueError):
    """A request that is not in the build request's shape."""


def _check_shape(request):
    if not isinstance(request, dict) or set(request) != FIELDS:
        raise BadRequest(f"a build request has exactly the fields {sorted(FIELDS)}")
    if not isinstance(request["base"], str) or request["base"] not in KINDS:
        raise BadRequest(f"base is one of {sorted(KINDS)}")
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
    constraint's fit for the base, and for the clue ring the outside-clue
    constraints asked for put around it) and `box` (the [height, width] in use,
    null for none), then `refusals`, one {name, reason} each, or `doc` with
    `ring` (is there a clue ring?) and `select` (the names of the constraints
    whose clue cells the setter still has to select). A base that cannot work
    is refused by itself, with no fit to show. Raises BadRequest when `request`
    is not a build request."""
    _check_shape(request)
    try:
        base = make_base(
            request["base"], *(request[key] for key in INTS), request["box"]
        )
    except BaseError as e:
        return {"refusals": [{"name": "Base", "reason": str(e)}]}
    fit = fits(base, OUTSIDE.intersection(request["addons"]))
    keys = [*request["addons"], *([HOUSE_GAC] if request["house_gac"] else [])]
    refusals = [
        {"name": BY_KEY[key].name, "reason": fit[key]["reason"]}
        for key in keys
        if fit[key]["status"] == BLOCKED
    ]
    if refusals:
        return {"fit": fit, "box": base.box, "refusals": refusals}
    outside = [BY_KEY[key].name for key in keys if key in OUTSIDE]
    return {
        "fit": fit,
        "box": base.box,
        "doc": build(base, keys),
        "ring": bool(outside),
        "select": outside if len(outside) > 1 else [],
    }


def build(base, keys):
    """The empty template of `base` carrying the constraints `keys`, then the
    takeover."""
    rules = [entry for entry in map(BY_KEY.get, keys) if entry.key != HOUSE_GAC]
    outside = [key for key in keys if key in OUTSIDE]
    if outside:
        puzzle = ringed_puzzle(base, outside, HOUSE_GAC in keys)
        own_name, opening, own = _own_rule_in_a_ring(base)
        # House GAC's version for a ringed board came with the ring.
        rest = [key for key in keys if key not in (*outside, HOUSE_GAC)]
        puzzle["constraints"] += [*own, *map(_constraint, rest)]
    else:
        own_name, opening, own = _own_rule(base)
        puzzle = _plain_puzzle(base, [*own, *map(_constraint, keys)])
    names = [own_name, *(entry.name for entry in rules)]
    lines = [opening, *(_rule_line(entry, base) for entry in rules)]
    unnamed = "Sudoku" if base.kind == SUDOKU else "No base rule"
    puzzle["name"] = " + ".join(filter(None, names)) or unnamed
    puzzle["comment"] = "\n".join(filter(None, lines))
    # Last: it upgrades only the components of the constraints above it.
    takeover = example_module("count-digits-gac", "build_takeover")
    puzzle["constraints"].append(takeover.takeover_constraint())
    return puzzle_doc(puzzle, sudokupad_export=True)


def _rule_line(entry, base):
    """The constraint's line of the rules text."""
    ties = f" {entry.ties}" if entry.ties and base.kind != SUDOKU else ""
    return f"{entry.name}: {entry.rule}{ties}"


def _own_rule(base):
    """What a base with no ring brings before any constraint is added: its name
    in the title and its line of the rules text, each None for none, and its
    constraints."""
    if base.kind == SUDOKU:
        boxes = []
        if base.box:
            regions = box_regions(base.width, base.height, *base.box)
            boxes = [{"type": 1, "regions": regions}]
        return None, NO_RING_RULES_PREFIX, [*boxes, grid_backend_constraint()]
    if base.kind == NO_RULE:
        return None, None, []
    board, text = _bare_board(base)
    return board.name, text, [board.constraint()]


def _own_rule_in_a_ring(base):
    """`_own_rule` for the base's grid inside a ring of clue cells. The ring
    itself brings a sudoku's houses."""
    if base.kind == SUDOKU:
        return None, RULES_PREFIX, []
    if base.kind == NO_RULE:
        return None, None, []
    board, text = _bare_board(base)
    constraint = board.constraint(backend="main-ringed.js")
    if base.kind == ISOFILL:
        # Its regions are counted off the grid's digits, and the board's range
        # may hold a 0 for the clues alone.
        backend = constraint["definition"]["backend"]
        assert backend["code"].count(BOARD_LOWEST) == 1, "main-ringed.js has moved on"
        backend["code"] = backend["code"].replace(
            BOARD_LOWEST, f"const LOWEST_DIGIT = {base.min_digit}"
        )
    return board.name, f"{text} This covers the inner grid only.", [constraint]


def _bare_board(base):
    """The example board of an ISOFILL or fillomino base, and its rules text."""
    board = example_module(base.kind, "build_link").BOARD
    text = board.rules_text(base.width, base.height, base.min_digit, base.max_digit)
    return board, text


def _plain_puzzle(base, constraints):
    """The puzzle of `base` with no ring carrying `constraints`, its name and
    rules text left out."""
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
        # The given digits: without it the app lists none.
        "constraints": [{"type": 0}, *constraints],
    }


def _constraint(key):
    """The constraint `key` ships on its own example's board, with no groups:
    an empty list for main code that reads drawn ones, no input for the rest."""
    directory = EXAMPLES / key
    manifest = load_manifest(directory)
    component = manifest.timed_component
    home = EXAMPLES / "_shared" if manifest.shared_component else directory
    main = minify_file(directory / "main.js")
    return code_constraint(
        manifest.constraint_name or BY_KEY[key].name,
        main,
        [(component, minify_file(home / f"{component}.js"))],
        groups=[] if "input.groups" in main else None,
        named=True,
    )
