# SudokuMaker's repeat signal on fillomino and ISOFILL boards (#1068)

**Verdict: line kind falls back to bare on these bases.** On the live app,
`getCellsCanHaveRepeats` answers `true` for every row, column and drawn line
asked on a fillomino board and an ISOFILL board, and no cell on either board
sees another. The combiner (spec #1067, fit matrix) may offer its "untested"
add-ons off a sudoku base on this ground.

No answer was wrong, so this probe makes no add-on unsafe off sudoku.

## Method

Live sudokumaker.app (not the recorded HAR, not the Node mock), app version
**v2026.11.08-800383e**, 2026-12-02. `build.py` takes a shipped board, appends
one instrumented custom constraint and writes a link. `probe.mjs` opens the
link, clicks "Find all solutions and valid candidates", and reads the line the
component logs on its first `update`, when every constraint is registered
(`docs/gotchas.md` #6).

| Board | Size, digits | From | Constraints besides the probe |
|---|---|---|---|
| fillomino | 12x12, 1-29 | `examples/fillomino/PUZZLE_LINK.txt` | given digits, Fillomino |
| ISOFILL | 10x10, 0-9 | `examples/isofill/PUZZLE_LINK.txt` | given digits, ISOFILL |
| sudoku (control) | 9x9, 1-9 | `examples/up-to-n/PUZZLE_LINK.txt` without its own rule | 3x3 regions, given digits, Grid Rows and Columns |

Lines asked, as (row, column) from 0:

- **row**: row 0, whole.
- **column**: column 0, whole.
- **bent line**: drawn group (0,0) (1,1) (2,2) (3,3) (4,3).
- **one-box diagonal**: drawn group (0,0) (1,1) (2,2).

## Answers

`getCellsCanHaveRepeats` per line; `true` = may repeat.

| Asked | fillomino | ISOFILL | sudoku |
|---|---|---|---|
| row | true | true | false |
| column | true | true | false |
| bent line | true | true | true |
| one-box diagonal | true | true | false |
| rows that can repeat | all 12 | all 10 | none of 9 |
| columns that can repeat | all 12 | all 10 | none of 9 |
| (cell, seen cell) pairs on the board | 0 | 0 | 1620 (81 x 20) |

The control shows the instrument answers both ways: on sudoku the same lines
read `false` where a house covers them, and the bent line, which no house
covers, reads `true`.

The shared line kind check (`examples/_shared/line-kind.js`) returns bare
whenever the call answers `true`. Zero seen pairs means the call also answers
`true` for any pair or other list of two or more distinct cells on the two
non-sudoku boards (it is the complement of "every pair sees each other",
`docs/research/bundle-api-reference.md` § `getCellsCanHaveRepeats`).

## What this does not show

- That any "untested" add-on is sound or fast off sudoku. This is only the
  answer their line kind check reads.
- A board the combiner builds with more on it. The answer comes from the
  exclusion groups of every registered component, so any add-on or backend that
  declares a house changes it for those cells.
- A ringed non-sudoku board, a non-square one, or the "no base rule" base.
  None was loaded.

## Rerun

```
uv run docs/research/2026-12-02-repeat-signal-probe/build.py .scratch/repeat-probe
node docs/research/2026-12-02-repeat-signal-probe/probe.mjs .scratch/repeat-probe
```

It needs the network and Chromium, so it runs in a local session and stays out
of the gate. `probe.mjs` exits 1 on any answer that differs from the table, or
a board that logs nothing.
