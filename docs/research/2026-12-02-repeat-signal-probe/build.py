# Builds the three boards of the #1068 probe: each a shipped board of this repo
# with the instrumented constraint appended. See README.md beside this file.
#
#   uv run docs/research/2026-12-02-repeat-signal-probe/build.py <out dir>

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
EXAMPLES = HERE.parents[2] / "examples"
sys.path.insert(0, str(EXAMPLES / "_shared"))
from sm_document import code_constraint, write_link
from sudoku_kit.link_codec import decode_puzzle

# The sudoku control is the no-ring sudoku shape (the up-to-n board: boxes,
# given digits and the rows-and-columns backend) without its own rule.
BOARDS = {
    "fillomino": ("fillomino", lambda c: True),
    "isofill": ("isofill", lambda c: True),
    "sudoku": (
        "up-to-n",
        lambda c: (
            c["type"] in (0, 1)
            or c.get("definition", {}).get("name") == "Grid Rows and Columns"
        ),
    ),
}
# The drawn lines, as (row, column): a bent line that leaves its first box, and
# a three-cell diagonal inside it.
LINES = [
    [(0, 0), (1, 1), (2, 2), (3, 3), (4, 3)],
    [(0, 0), (1, 1), (2, 2)],
]


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    for name, (example, keep) in BOARDS.items():
        doc = decode_puzzle(
            (EXAMPLES / example / "PUZZLE_LINK.txt").read_text().strip()
        )
        puzzle = doc["puzzle"]
        groups = [
            {"cells": [r * puzzle["width"] + c for r, c in line], "value": ""}
            for line in LINES
        ]
        probe = code_constraint(
            "Repeat probe",
            (HERE / "main.js").read_text(),
            [("RepeatProbeComponent", (HERE / "RepeatProbeComponent.js").read_text())],
            groups=groups,
            named=True,
        )
        puzzle["constraints"] = [c for c in puzzle["constraints"] if keep(c)] + [probe]
        write_link(doc, out / f"{name}.txt")
        print(
            f"{name}: {puzzle['width']}x{puzzle['height']}, digits "
            f"{puzzle.get('minDigit', 1)}-{puzzle.get('maxDigit', 9)}, from {example}, "
            + ", ".join(
                c.get("definition", {}).get("name") or f"type {c['type']}"
                for c in puzzle["constraints"]
            )
        )


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
