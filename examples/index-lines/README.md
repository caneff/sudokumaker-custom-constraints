# Index Lines

Rules text: "Normal sudoku rules apply. On an index line, the digit in the Nth
cell along the line (starting from the diamond) is the position along the
line where the digit N appears. E.g. 3214 is a valid line: the 1st digit, 3,
says the 3rd digit is a 1. Index lines by Marty Sears; this board by
ChinStrap."

The rule is Marty Sears's (logic-masters `000JFA`). Write f(i) for the digit
in cell i: the rule says f(f(i)) = i, so a line's digits are an involution of
1..L. Each cell is a fixed point or half of a swapped pair, and the line holds
exactly the digits 1..L. Spec: #1054; the prior art (the catalog's
composition, ISS) is in `docs/research/2026-11-30-index-lines-prior-art.md`.

## The board

ChinStrap's catalog example (`gen.json`'s `source`): a 9x9 classic sudoku
with 12 givens and 5 lines of 8, 5, 6, 6 and 4 cells.

https://sudokumaker.app/p/nqwDbwpMkj

`PUZZLE_LINK.txt` holds the full link that short link was minted from.

`build_link.py` encodes `gen.json` as a `"sudoku"` document (the app gives
rows, columns and boxes itself, and there is no ring), with one drawn group
per line, its cells from the line's start, and the same lines drawn as
cosmetic lines with a diamond on each first cell, in the catalog board's light
blue. It proves the board unique with CP-SAT (`index_model.py`) before it
writes. `build_link.test.py` checks that proof, that plain sudoku on the same
givens is not unique, and that `PUZZLE_LINK.txt` is exactly what the builder
writes.

The diamonds are drawn by the builder from each line's first cell. The
constraint does not draw them from its input.

## The component

`main.js` takes one custom-constraint group per line, its cells listed from
the start, and for each line registers:

- a built-in `DifferentDigitsComponent` over the line, which makes the line
  a house: a custom component cannot say which cells see each other. At a
  line as long as the digit count the built-in becomes a `HouseComponent`.
- one `IndexLineRankComponent` per cell of the line, which removes no
  candidate (below, "Branch ranking");
- one `IndexLinesComponent`. Its `update` lists every involution of 1..L the
  candidates allow and keeps exactly the candidates those involutions use;
  no involution stops the branch. It walks partial involutions (the lowest
  open position is fixed or paired with a later one), memoising which sets
  of assigned positions can be completed, so each set is visited once. That
  subsumes the pair rule (cell i keeps j only if cell j keeps i), the 1..L
  digit set and the parity rule (an odd line needs a fixed point), and it
  kills the 3-cycle state the catalog composition misses (`L = 3`,
  `c1 = {2,3}`, `c2 = {1,3}`, `c3 = {1,2}`; `index-lines.test.mjs`).
  Lines past `EXACT_MAX_CELLS` (16) get the pair rule alone, which needs a
  digit range of 17 or more.

**Branch ranking.** Where the app has to guess, it takes the cell with the
fewest candidates and, among equals, the one with the most components on it.
Each `IndexLineRankComponent` covers its whole line and drops itself once its
own cell is placed, so a line cell carries one component per open cell of its
line, as the catalog's `Index` components make it. Without that count the
component's stronger pruning left the app a larger search than the catalog's on
18 of 30 zero-given boards
(`docs/research/2026-12-02-index-lines-branch-ranking/`).

The build throws, naming the line, when a line's digits 1..L are not all in
the digit range (a line longer than the top digit, or a range that starts
above 1), before anything is registered.

The catalog's version (`catalog-backend.txt`, ChinStrap's backend verbatim)
registers L + 2 built-ins per line: a `ConsecutiveDigitsSetComponent`, a
`PredefinedCandidatesComponent` of 1..L and one `IndexComponent` per cell.
`build_link.py --catalog --out FILE` builds the shipped board on it, the
baseline of the timing rows below; `end-to-end.test.mjs` checks that both
backends find the board's one solution in the solver bundle.

## Tests

- `soundness-harness.mjs`: zero removed true candidates, lengths 1 to the
  top digit over the ranges 1-9, 0-8, 1-16 and 1-29; and the exact walk
  against every involution on random states up to 7 cells.
- `update-strength.test.mjs`: never weaker than `.golden/IndexLinesComponent.floor.js`.
- `index-lines.test.mjs`: hand-worked states and `validate`. On the witness
  the component stops the branch, while the catalog's built-ins, run by the
  solver bundle itself, neither prune it nor fail.
- `backend.test.mjs`: what `main.js` registers, and the lines it refuses.
- `branch-count.test.mjs`: on a zero-given board (`zero_given/k8.json`), the
  app's search counted in Node branches no more on the tree's backend than on
  the catalog's.
- `index_model.test.py`: the CP-SAT model against the rule as stated.
- `build_link.test.py`, `end-to-end.test.mjs`: the board, the link and the
  solver bundle; `build_link.test.py` also builds the hunted timing board on
  both backends.

## Timing

**The catalog composition against this component, on the shipped board.**
`just time` cannot run this comparison: its baseline is the committed link
with the same component swapped, and the catalog backend registers no
component of ours. So both links were built with `build_link.py` (`--catalog
--out` for the baseline, the plain build for the candidate; the board,
givens, drawings and rules text are the same, only the constraint's code
differs) and timed with `just time-link <catalog> <candidate>`, 2026-11-30,
3 reps, non-deterministic solve off. `just time-link` prints no verdict.

| date | app | board | baseline | candidate | ratio | verdict |
|-|-|-|-|-|-|-|
| 2026-11-30 | v2026.10.05-a3aef4c, logic steps: none | catalog_link.txt (a) vs index_lines_link.txt (b) cold | 0ms | 0ms | — | — |
| 2026-11-30 | v2026.10.05-a3aef4c, logic steps: none | catalog_link.txt (a) vs index_lines_link.txt (b) after-logical | 0ms | 0ms | — | — (BUSY load 16.7 > 16) |

Both rows read 0 ms on both sides, so the two-row rule has no row to
decide on: the app solves this board under the driver's 100 ms resolution
with either backend. The after-logical row ran under the driver's busy-load
warning; a busy machine can only add time, and neither side shows any.
The app's search, counted in Node (`examples/_shared/bundle-search-count.mjs`,
the app's default solver settings), reaches 1 branch point and 1 solution on
either link.

**The catalog composition against this component, on the hunted timing
board.** ChinStrap's board gives the rule nothing to decide, so Chris ruled
(2026-12-01) to hunt a pure Index Lines 9x9 the app does search:
`timing_board.json` (1 given, 6 lines of 9, 7, 9, 4, 7 and 9 cells, proved
unique by the builder; not shipped). The hunt and its rerun command are in
`docs/research/2026-12-01-index-lines-timing-hunt/`. Both links were built with
`build_link.py --gen examples/index-lines/timing_board.json` (`--catalog` for
the baseline) and timed with `just time-link`, 2026-12-01, 3 reps,
non-deterministic solve off, no busy-load warning.

| date | app | board | baseline | candidate | ratio | verdict |
|-|-|-|-|-|-|-|
| 2026-12-01 | v2026.10.05-a3aef4c, logic steps: none | hunted_catalog.txt (a) vs hunted_component.txt (b) cold | 2100ms | 800ms | 0.38 | pass |
| 2026-12-01 | v2026.10.05-a3aef4c, logic steps: none | hunted_catalog.txt (a) vs hunted_component.txt (b) after-logical | 1600ms | 100ms | 0.06 | pass |

`just time-link` prints the ratio and no verdict. The verdict column is the
two-row rule applied to the ratios: both rows are at or under 0.9. The app's
search, counted in Node, reaches 5032 branch points on the catalog link and
2057 on the component's, one solution each.
