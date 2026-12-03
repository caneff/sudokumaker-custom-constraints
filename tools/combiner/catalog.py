# Every constraint the combiner's page lists: its rule, what it takes, and its
# boards. `rule` is also the line a built board's rules text carries for it.
# What fits which base is fit.py's, not this file's.

from dataclasses import dataclass


@dataclass(frozen=True)
class Board:
    """A fixed board on SudokuMaker, by its short link's id."""

    label: str
    id: str
    note: str = ""


@dataclass(frozen=True)
class Entry:
    """One row of the table. `key` is the example's directory name. `timing`
    are the boards it is timed and tested on; `templates` are fixed empty
    boards opened as they are, for a constraint the combiner does not build.
    `ties` follows `rule` on a base whose lines can repeat a digit: how the
    component reads two equal ones (its ALLOW_TIES)."""

    key: str
    name: str
    rule: str
    sizes: str
    digits: str
    timing: tuple[Board, ...]
    templates: tuple[Board, ...] = ()
    ties: str = ""


CATALOG = (
    Entry(
        key="greatest-line",
        name="Greatest Line",
        rule="Along each line, exactly one cell is greater than the sum of any two other cells on that line.",
        sizes="any",
        digits="0-29",
        timing=(Board("9x9", "d8z8CCpNww"),),
    ),
    Entry(
        key="index-lines",
        name="Index Lines",
        rule="Along an index line, the digit in the Nth cell from the start (the diamond) is the position along the line where N appears. So 3214 is valid: the 1st digit, 3, says the 3rd digit is a 1.",
        sizes="any; a line is at most as long as the highest digit",
        digits="0-29",
        timing=(Board("9x9", "nqwDbwpMkj"),),
    ),
    Entry(
        key="paired-diagonals",
        name="Paired Diagonal Clues",
        rule="Each number sits on exactly two diagonal arrows. One is a little killer clue (the digits along its diagonal add up to it) and the other a look-and-say clue (2315 means two 3s and one 5). The solver works out which is which; neither arrow satisfies both readings.",
        sizes="any",
        digits="0-29",
        timing=(
            Board("9x9", "NFhGCqMCCF"),
            Board("fillomino 9x7", "Ff9pcbggCg"),
        ),
    ),
    Entry(
        key="up-to-n",
        name="Up to N",
        rule="A clue at the end of row or column N is the sum of the digits before the first N, read inward. A line that starts with its N has the clue 0.",
        sizes="any",
        digits="0-29",
        timing=(
            Board("4x4", "DQNKk8CWPn"),
            Board("6x6", "f6dGKzQqWz"),
            Board("9x9", "HF6cMBnL8P"),
            Board("9x9, fewer clues", "j7LdFQ6MGb", "The same solution with 13 clues"),
        ),
    ),
    Entry(
        key="dutch-flatmates",
        name="Dutch Flatmates",
        rule="Every 5 needs a flatmate: a 1 in the cell directly above it, or a 9 in the cell directly below it.",
        sizes="any square",
        digits="0-29",
        timing=(Board("9x9", "hcrRRwfW8H"),),
    ),
    Entry(
        key="house-gac",
        name="House GAC",
        rule="Adds no rule. A stronger filter for rows, columns and boxes: it removes every candidate no arrangement of the house can use.",
        sizes="9x9 with 3x3 boxes",
        digits="0-16",
        timing=(Board("9x9", "WczPF9Q7rp", "A plain sudoku carrying the helper"),),
    ),
    Entry(
        key="numbered-rooms",
        name="Numbered Rooms",
        rule="Read a row or column inward from an outside clue. The first cell's digit, k, says where to look: the kth cell holds the clue's digit. Blank clues are part of the solve.",
        sizes="any; square alone on a sudoku base",
        digits="0-29",
        timing=(
            Board("4x4", "PHgjMqGgqC"),
            Board("6x6", "MdKrnWftWQ"),
            Board("9x9", "7RG8BpM6Kn"),
            Board("6x6 drawn paths", "pKphRcMmQm"),
            Board("9x9 hard", "wc6cPHpwpc", "Every outside clue blank, with arrows"),
        ),
    ),
    Entry(
        key="skyscraper",
        name="Skyscrapers",
        rule="Each outside clue counts the buildings you see looking in along its row or column; a taller building hides every shorter one behind it. Blank clues are part of the solve.",
        sizes="any",
        digits="0-29",
        timing=(
            Board("4x4", "MdtWWrBQDh"),
            Board("6x6", "kT8NzhHbNR"),
            Board("9x9", "qMBQJ8n8QD"),
            Board("10x10", "RDRpn79MJH"),
            Board("6x6 drawn paths", "RzQWnKgz88"),
        ),
        ties="A building as tall as the tallest before it is hidden.",
    ),
    Entry(
        key="outside-sudoku",
        name="Outside Sudoku",
        rule="An outside clue's digit appears in the first box's worth of cells of its row or column, read inward: the first 3 on a 9x9.",
        sizes="any with boxes",
        digits="0-29",
        timing=(
            Board("4x4", "gRnQczfggw"),
            Board("6x6", "pcRjmR9bdM"),
            Board("9x9", "PrCTbKJfKH"),
            Board("9x9 drawn lines", "WtPQ9nbHNn"),
        ),
    ),
    Entry(
        key="running-start",
        name="Running Start",
        rule="An outside clue is the length of the first increasing run read inward from it. The row 142356789 gives 2 on the left (1, 4) and 1 on the right (9).",
        sizes="any",
        digits="0-29",
        timing=(
            Board("4x4", "fWb8nThPR7"),
            Board("6x6", "hFjhMMJQ6H"),
            Board("9x9", "TgW9FqGqQQ"),
            Board(
                "9x9 drawn paths", "QjKgjdkcjm", "SudokuMaker's solver takes about 20 s"
            ),
        ),
        ties="A digit equal to the one before it ends the run.",
    ),
    Entry(
        key="hit-counts",
        name="Hit Counts",
        rule="Read inward from a clue. A cell is a hit when its digit equals its distance from the clue: the first cell hits on a 1, the second on a 2. The clue counts the hits.",
        sizes="any",
        digits="0-29",
        timing=(
            Board("4x4", "66P9Ptrzqz"),
            Board("6x6", "fGQtBDwDgz"),
            Board("9x9", "tLjKLDWHhP"),
            Board("6x6 drawn paths", "WTWbWD8W9g"),
        ),
    ),
    Entry(
        key="fillomino",
        name="Fillomino",
        rule="Divide the grid into regions of connected cells. Every cell of a region of k cells holds k, and two regions of the same size never share an edge. Values go up to 29.",
        sizes="any",
        digits="1-29",
        timing=(
            Board("7x5", "JBH8djrBDm"),
            Board("12x12", "PnhBbQq6Lk"),
        ),
    ),
    Entry(
        key="isofill",
        name="ISOFILL",
        rule="Divide the grid into equal regions of connected cells, ten of ten on a 10x10. Every cell in a region holds the same digit, and every digit is used.",
        sizes="any the digits split evenly",
        digits="0-29",
        timing=(
            Board("9x9", "fbdKQ9tJMh"),
            Board("10x10", "LKwMLb7ncd"),
            Board("9x9 with skyscrapers", "DQrKBbqHkh"),
        ),
    ),
    Entry(
        key="squishdoku",
        name="Squishdoku",
        rule="A 7x7 grid with digits 1 to 9. Nine 3x3 boxes overlap on rows and columns 3 and 5, and each holds 1 to 9 once. The template tells the solver every extra house the rules force.",
        sizes="7x7, and 7x7 embedded in 9x9",
        digits="1-9",
        timing=(
            Board("7x7", "fndRnDFMhp"),
            Board("9x9 embedded", "jMhmfMJwGD"),
        ),
        templates=(Board("7x7", "bnP8HBncdQ"), Board("embedded", "DmqjQCTjLr")),
    ),
)
