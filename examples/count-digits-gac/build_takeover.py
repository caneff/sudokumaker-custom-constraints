# Build the boards that carry the takeover constraint
# (takeover/main-takeover.js): the custom constraint a setter copies onto their
# own puzzle, and the boards it is timed on.
#
#   takeover/PUZZLE_LINK.txt
#       sparse/'s board with the app's built-in CountDigits rules, and the
#       takeover constraint after them. Its baseline is the same board without
#       it, sparse/PUZZLE_LINK_original.txt.
#   takeover/quadruples/PUZZLE_LINK.txt, PUZZLE_LINK_original.txt
#       a sudoku carrying drawn quadruples, with and without the takeover.
#
#   uv run examples/count-digits-gac/build_takeover.py
#       rebuild the three links from the committed gens
#   uv run examples/count-digits-gac/build_takeover.py --search SEED
#       draw a fresh quadruple board into --gen. The grid comes from CP-SAT's
#       portfolio search, which is not reproducible from the seed: the committed
#       gen.json is the artifact.

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "_shared"))
from board_kit import N, board_doc, search_parser, write_gen
from board_kit import search as search_board
from count_board import CANDIDATE_NAME, COMPONENT
from minify import minify_file, minify_js
from ortools.sat.python import cp_model
from sm_document import code_constraint, write_link
from sudoku_kit.cpsat import boxes, sudoku_model
from sudoku_kit.link_codec import decode_puzzle

BOARD_DIR = HERE / "takeover"
QUAD_DIR = BOARD_DIR / "quadruples"
GEN = QUAD_DIR / "gen.json"
BACKEND = BOARD_DIR / "main-takeover.js"
# The count-digits board with the app's built-in rules, as sparse/ ships it.
SPARSE = HERE / "sparse" / "PUZZLE_LINK_original.txt"
REQUIRED_COMPONENT = HERE / "RequiredDigitsGacComponent.js"
CONSTRAINT_NAME = "Stronger count and required digits"
QUADRUPLE = 303
RULES = (
    "Normal sudoku rules apply. The digits in a circle on a corner all appear "
    "among the four cells around it."
)


def takeover_constraint():
    """The constraint as a setter gets it. The main code keeps its comments:
    they are where a reader who opens it learns to keep it last."""
    return code_constraint(
        CONSTRAINT_NAME,
        minify_js(BACKEND.read_text(), base_dir=BOARD_DIR, keep_comments=True),
        [
            (CANDIDATE_NAME, minify_file(COMPONENT)),
            (REQUIRED_COMPONENT.stem, minify_file(REQUIRED_COMPONENT)),
        ],
        named=True,
    )


def cells_of(corner):
    """The four cells around inner corner (row, col), 0-based by its top-left
    cell."""
    r, c = corner
    return [(r, c), (r, c + 1), (r + 1, c), (r + 1, c + 1)]


def quadruple_constraint(groups):
    # A corner's id counts the (N + 1) x (N + 1) grid of cell corners.
    return {
        "type": QUADRUPLE,
        "clues": [
            {
                "corner": (g["corner"][0] + 1) * (N + 1) + g["corner"][1] + 1,
                "digits": g["digits"],
            }
            for g in groups
        ],
    }


def model(groups, givens):
    """Sudoku plus, per quadruple, each listed digit in at least as many of the
    four cells as the circle lists it."""
    m, x = sudoku_model(N, boxes(N, 3, 3))
    for (r, c), v in givens.items():
        m.Add(x[r, c] == v)
    for index, g in enumerate(groups):
        for digit in sorted(set(g["digits"])):
            holds = []
            for cell in cells_of(g["corner"]):
                b = m.NewBoolVar(f"q{index}_{digit}_{cell}")
                values = cp_model.Domain.FromValues([digit])
                m.AddLinearExpressionInDomain(x[cell], values).OnlyEnforceIf(b)
                m.AddLinearExpressionInDomain(
                    x[cell], values.complement()
                ).OnlyEnforceIf(b.Not())
                holds.append(b)
            m.Add(sum(holds) >= g["digits"].count(digit))
    return m, x


def make_groups(rng, grid, n_groups, n_digits):
    """`n_groups` circles on distinct inner corners, each listing `n_digits`
    of the solution digits around it."""
    corners = rng.sample([(r, c) for r in range(N - 1) for c in range(N - 1)], n_groups)
    return [
        {
            "corner": list(corner),
            "digits": sorted(
                rng.sample([grid[r][c] for r, c in cells_of(corner)], n_digits)
            ),
        }
        for corner in sorted(corners)
    ]


def search(seed, n_groups=24, n_digits=2):
    return search_board(
        seed, lambda rng, grid: make_groups(rng, grid, n_groups, n_digits), model
    )


def quadruple_doc(gen, takeover):
    return board_doc(
        "Quadruples",
        RULES,
        gen,
        [
            quadruple_constraint(gen["groups"]),
            *([takeover_constraint()] if takeover else []),
        ],
    )


def sparse_doc():
    doc = decode_puzzle(SPARSE.read_text().strip())
    doc["puzzle"]["constraints"].append(takeover_constraint())
    return doc


def build(out_dir=BOARD_DIR, gen_path=GEN):
    """Write the three links under `out_dir`, laid out as takeover/ is."""
    gen = json.loads(pathlib.Path(gen_path).read_text())
    quad_out = out_dir / "quadruples"
    quad_out.mkdir(parents=True, exist_ok=True)
    written = {
        out_dir / "PUZZLE_LINK.txt": sparse_doc(),
        quad_out / "PUZZLE_LINK.txt": quadruple_doc(gen, True),
        quad_out / "PUZZLE_LINK_original.txt": quadruple_doc(gen, False),
    }
    for path, doc in written.items():
        write_link(doc, path)
    return list(written)


if __name__ == "__main__":
    p = search_parser(GEN, 24, out_help="directory for the links (default: takeover/)")
    p.add_argument("--digits", type=int, default=2)
    args = p.parse_args()
    if args.search is not None:
        write_gen(args.gen, search(args.search, args.groups, args.digits))
    else:
        out = pathlib.Path(args.out) if args.out else BOARD_DIR
        for path in build(out, args.gen):
            print(f"wrote {path}")
