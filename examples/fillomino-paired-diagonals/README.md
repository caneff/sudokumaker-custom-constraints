# Paired diagonal fillomino — values above 9 on a 9x7 board

The second puzzle of spec #1043 (#1048): a fillomino on a 9-wide, 7-high board
with 4 pairs of diagonal clues (8 arrows) and 11 givens, digits 1 to 29
(`PUZZLE_LINK.txt` holds the full link):

https://sudokumaker.app/p/FN9g8fLPhW

It exercises what the 9x9 board (`examples/paired-diagonals/`) cannot:

- **Digit-splitting.** Values above 9 sit in the solution, and 3 of the 4
  look-and-say clues count a digit inside a value of 10 or more, so reading
  them by whole cells gives a different count.
- **A board that is not square.** Diagonals leave a 9x7 grid by its short side
  and by its long side.
- **The long-diagonal fallback.** The longest diagonal has 7 cells, past the
  component's exact walk (`EXACT_LENGTH_CAP = 6`).

## The rule

Fillomino: orthogonally connected cells with the same digit form a region whose
size equals its digit, and two regions of one size may not touch. On top of it,
each arrow points along a diagonal to the far edge of the grid and each number
is on exactly two arrows: one a little killer, the other a look-and-say clue.
A cell of 10 or more counts each of its digits on its own. The link's rules
text states all of it and carries no sudoku sentence (`rules_prefix = "none"`).

## How the board is made

| File | Holds |
| --- | --- |
| `generate.py` | A random fillomino grid (`fillomino/generate.py`'s sampler), pairs of diagonal clues placed on it, givens carved down. A board is kept only if it has a look-and-say clue that counts a digit inside a value of 10 or more and a diagonal past the exact-walk cap; `--hi N` also drops a board the app's own search cannot finish within N branch points |
| `gen.json` | The board data: the solution, each pair's value and its two arrows (outside cell and direction), the given cells. No diagonal's cells are stored |
| `board_model.py` | The CP-SAT board: `fillomino/generate.py`'s model plus one `paired_diagonal_model.add_pair` per value |
| `build_link.py` | `gen.json` to `PUZZLE_LINK.txt`: proves the board unique, walks each arrow's cells with the shared geometry, writes one group per clue and the shared type-2002 arrows and labels |
| `main.js` | Includes the fillomino main code and the shared paired-diagonal main code |

The geometry, the groups and the drawing are `examples/_shared/paired_diagonal_board.py`,
and the placement, the carve and the seed loop `examples/_shared/paired_diagonal_gen.py`,
shared with the 9x9 example.

The carve is minimal for CP-SAT up to a time limit: every removal it tried
within 20 s leaves several solutions, and a given whose removal proof timed out
is kept, which the run prints (a count of givens kept on a proof timeout). This
board's 11 givens were each checked needed by the controller's 600 s CP-SAT
check.

The shipped board came from
`uv run examples/fillomino-paired-diagonals/generate.py --seed 1 --seeds 1 --pairs 6 --hi 20000 --out gen.json`
(9x7, cap 29). The grid sampler is not reproducible (CP-SAT's randomised
portfolio), so a rerun of that command draws a different board: `gen.json` is
the record, and the link is rebuilt from it byte for byte. The generator placed
4 pairs, not the 6 asked for, and the carve left 11 givens; the app's own search
finishes in 2259 branch points (`bundle-search-count.mjs`, default settings).

## Checks

- `build_link.test.py`: `gen.json` is a legal layout (two clues per value, no
  shared outside cell), each pair is one little killer and one look-and-say clue
  on the solution, at least one look-and-say clue depends on digit-splitting,
  one diagonal is past the exact-walk cap, CP-SAT proves the board unique with
  `gen.json`'s grid its one solution, and `PUZZLE_LINK.txt` is exactly what
  `build_link.py` writes from `gen.json`.
- `end-to-end.test.mjs`: the app's real solver, run in Node through the shared
  bundle-solve library (`wide`, the app's default search) on the code embedded in
  the link, finds `gen.json`'s one solution, and rejects changed grids.
- `soundness-harness.mjs`: zero removed solution digits over random partial
  states of this board's own pairs, on digits 1 to 29. `update-strength.test.mjs`:
  never weaker than the floor in `.golden/`.

## Checked by hand in the app (2026-11-30)

The short link opens in sudokumaker.app (v2026.11.08-800383e): a 9x7 board, the
11 givens, and 8 arrows with their values (13, 31, 41, 42) drawn outside the
grid, each pointing along its diagonal. "Find all solutions and valid
candidates" on that live app reports "unique" (first solution 4.6 s, uniqueness
1.1 s, logic steps none, non-deterministic solve off, read by `app-session.mjs`'s
`solveOpen`). On the recorded app (v2026.10.05-a3aef4c, `app-solve.mjs`) reports
`[unique]`: first solution 3.0 s, uniqueness 0.7 s. Minted 2026-11-30 from the
committed `PUZZLE_LINK.txt` with the `sm-link` skill, after the link was rebuilt
on the component of #1057 (an earlier mint of the pre-#1057 link is superseded).

## Timing

`just time fillomino-paired-diagonals`, 3 reps, non-deterministic solve off,
logic steps none, the recorded app v2026.10.05-a3aef4c, the committed link
against itself (no candidate, so the rows are the baseline), re-taken after
the component changed in #1057:

| Date | App | Example | Median | | | |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-11-30 | v2026.10.05-a3aef4c, logic steps: none | fillomino-paired-diagonals | 3700 ms | — | — | BASELINE |
| 2026-11-30 | v2026.10.05-a3aef4c, logic steps: none | fillomino-paired-diagonals after-logical | 3800 ms | — | — | BASELINE |
