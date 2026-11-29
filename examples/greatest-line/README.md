# Greatest Line

Rules text: "Normal sudoku rules apply. Along each line, exactly one cell is
greater than the sum of any two other cells on that line. Which cell this is
must be determined."

The rule, invented by Dorlir (Prof.Dori on Logic Masters Deutschland), reads
G > (largest other cell + second-largest other cell) for the line's greatest
cell G. On a line of 3 or more cells "exactly one" follows from that, so the
component checks nothing else. Spec: #1002.

The shipped board, a 9x9 classic sudoku with 12 lines and 14 givens:

https://sudokumaker.app/p/DCfzDJJC9J

`PUZZLE_LINK.txt` holds the full link that short link was minted from. The
four LMD timing fixtures are under `## Timing fixtures`.

## The board

`generate.py` makes it, in three steps per seed:

1. A random solved grid (`carve.make_grid`), then up to 12 lines grown on it:
   3 to 6 cells, each step a king move, no cell on two lines, no line crossing
   another's diagonal step or touching itself out of order, and the grid's
   digits keeping the rule on each.
2. Givens carved to CP-SAT minimality (`line_model.py`): removed one at a
   time, in a random order, while the board stays unique.
3. The board counts only if the app's logical solver finishes it:
   `examples/_shared/bundle-logic.mjs` runs the solver bundle's single steps to
   a fixpoint in Node, every step type on and the worker verbose, as the app's
   own AutoStep does.

Seeds run until the time budget (600 s by default) ends, and the board with the
fewest givens is written to `gen.json`. The shipped run tried seeds 1 to 354:
23 boards passed step 3, and seed 173 had the fewest givens, 14. At 16 lines no
board of 34 passed: denser lines carve to fewer givens, which logic cannot
finish.

`build_link.py` encodes `gen.json` as a `"sudoku"` document (the app gives
rows, columns and boxes itself), with one drawn group per line for the
Greatest Line constraint and the same lines drawn as olive cosmetic lines
(thickness 0.3, the thermometer's; colour `#808000a0`), since a drawn group
shows nothing. It proves the board unique with CP-SAT before it writes.

**Proof and logic, recorded 2026-11-28.** `build_link.test.py`: unique under
CP-SAT, none of the 14 givens removable, and plain sudoku alone not unique.
`end-to-end.test.mjs`: the link's one solution is `gen.json`'s, and the
solver bundle's logical solve finishes it. The app itself, the recorded
sudokumaker.app (HAR replay, v2026.10.05), opened the link showing 14 givens;
its logical solver (AutoStep, default settings) filled all 81 cells, matching
`gen.json`.

## The component

`GreatestLineComponent.js` takes one custom-constraint group per line, its
cells in any order. Lines are bare (`docs/line-contract.md`): digits repeat
wherever sudoku allows, and two line cells must differ only where the solver
says they see each other, asked pairwise from `update` and latched. The digit
range comes from `helpers.digits`.

- **Exact support.** For each G and value, the other cells are filled in line
  order, each capped at G - 1 - (the largest other value placed so far), with
  seen cells kept distinct. A candidate stays only if some legal filling uses
  it. The header holds the soundness argument.
- **Long-line fallback.** Above a cutoff the component uses a min/max check
  on the candidates that ignores which cells see each other. The cutoff is
  `ENUMERATE_MAX_CELLS_UP_TO_9_DIGITS` (13) when the range has at most 9
  digits and `ENUMERATE_MAX_CELLS` (8) otherwise. Both measurements, and the
  fixture timing that set 13, are in `OPTIMIZATION_LOG.md`.
- **House high-digit step.** A digit is high when twice it reaches the top
  digit, so at most one non-G cell is high and a line holds at most two. In
  each full house the line enters, its cells there hold at most k high digits
  (2, or 1 when none of them can be a high G); when exactly the remaining
  number of the house's other cells can go high, each loses its low digits.
  Houses are read from the solver state in `update` and latched, so
  `main.js` has every component watch the whole board, and the line's
  support is cached on its candidates. Timing and why it shipped:
  `OPTIMIZATION_LOG.md` (#1007).
- **`validate`.** A full line is valid when some cell beats the sum of the two
  largest other cells.
- A group of fewer than 3 cells is an authoring slip: the component logs a
  warning and prunes nothing. A cell with no candidates left means the board
  has already failed, and `update` returns without pruning.

## Files

| File | What it is |
|---|---|
| `GreatestLineComponent.js` | The component: the paste target. |
| `fixture.mjs` | The rule on a full line, written from the rules text, and a random legal line, for the harnesses. |
| `greatest-line.test.mjs` | One hand-worked case each: `validate`, the short-group warning, the empty cell, the enumeration witness (a 3-cell line in a box drops G's 3, which the min/max check keeps), and the house witness (a line capped at one high digit forces four cells of its row high, or fails the branch with three). |
| `soundness-harness.mjs` | The soundness fuzz: bare lines, lines crossing boxes, lines inside one house, lines sharing a full house with cells off the line, lengths 3 to past the threshold, digit ranges 1-9, 1-6, 0-8, 1-16 and 1-29. Also exact support against brute force on short lines, and `validate`/`update` agreement on filled lines. |
| `update-strength.test.mjs` | The never-weaker fuzz against `.golden/GreatestLineComponent.floor.js`, the first version frozen. |
| `OPTIMIZATION_LOG.md` | Every speed attempt, and the threshold measurement. |
| `main.js` | Registers one component per drawn group. |
| `line_model.py` | The rule as a CP-SAT model: the rule's one home on the Python side. |
| `line_model.test.py` | The model against hand-built legal and rule-breaking lines, and a random sweep against the rule stated from the rules text. |
| `generate.py` | The board generator (above); writes `gen.json`. |
| `gen.json` | The shipped board: seed, solution, lines, given cells. |
| `build_link.py` | Builds `PUZZLE_LINK.txt` from `gen.json`; `--component` swaps a candidate in for `just time`. |
| `build_link.test.py` | The layout, the uniqueness and minimality proof, and the link against the builder (code drift). |
| `end-to-end.test.mjs` | The committed link through the real bundle: its one solution, the logical solve, and rule-breaking grids rejected. |
| `PUZZLE_LINK.txt` | The shipped board's full link. |
| `convert_sudokupad.py` | The one-off SudokuPad reader: a saved puzzle's JSON in, givens, regions, rule lines and black dots out. Run with a SudokuPad id, it fetches and prints a puzzle's decoded JSON. |
| `convert_sudokupad.test.py` | The converter on the four saved puzzles, plus edited copies carrying givens and irregular regions. |
| `sudokupad/*.json` | The four LMD puzzles as SudokuPad serves them, decoded. |
| `build_fixtures.py` | Converts each saved puzzle, proves it unique under `line_model.py` with the setter's solution, and writes `timing-fixture-<board>.txt`; also builds the eight-columns fixture from its geometry. |
| `build_fixtures.test.py` | That proof per fixture, Olive Garden's dot read by the model and placed on the app's edge, eight columns' lines and its infeasibility, and each committed fixture against the builder. |
| `timing-fixture-*.txt` | The five fixtures' full links: timing data only. |

## Run

```
node examples/greatest-line/greatest-line.test.mjs
node examples/greatest-line/soundness-harness.mjs
node examples/greatest-line/update-strength.test.mjs
node examples/greatest-line/end-to-end.test.mjs
uv run examples/greatest-line/line_model.test.py
uv run examples/greatest-line/build_link.test.py
uv run examples/greatest-line/generate.py [--seed N] [--budget S] [--lines K]
uv run examples/greatest-line/build_link.py
uv run examples/greatest-line/convert_sudokupad.test.py
uv run examples/greatest-line/build_fixtures.test.py
uv run examples/greatest-line/build_fixtures.py
uv run examples/greatest-line/convert_sudokupad.py <sudokupad id> > examples/greatest-line/sudokupad/<board>.json
```

## Timing fixtures

Four published Greatest Line puzzles from Logic Masters Deutschland, converted
from SudokuPad so `just time greatest-line --board timing-fixture-<board>.txt`
times the component on real boards (#1006). They are timing data only: never
shared as puzzles, and never minted as short links. Each one's rules text opens
"Normal sudoku rules apply." and credits its setter and LMD id.

| Fixture | Puzzle | Setter | LMD id | SudokuPad | Board |
|-|-|-|-|-|-|
| `timing-fixture-greatest-line.txt` | The Greatest Line | Prof.Dori | 000R9F | 8ui7lv2d7j | 9 lines, one of 11 cells; no givens |
| `timing-fixture-dorlirs-line.txt` | Dorlir's Line | marty_sears | 000RCY | d7bws7kqmr | 9 lines, two of 13 cells; no givens |
| `timing-fixture-quartet.txt` | Quartet | Qodec | 000VFR | rf7exik4cu | 14 lines of 3 or 4 cells; no givens |
| `timing-fixture-olive-garden.txt` | Olive Garden | marty_sears | 000V80 | 1afw48xndd | 12 lines, four of them closed loops; one black dot; no givens |
| `timing-fixture-eight-columns.txt` | Eight columns | Chris | — | — | 8 vertical lines of 4 cells; no givens; no solution |

The fifth fixture is Chris's own board (#1007), built in `build_fixtures.py`
from its geometry: lines in columns 1, 3, 5, 7 on rows 1-4 and columns 2, 4,
6, 8 on rows 2-5 (1-based). The app is slow to settle it, and CP-SAT finds
it infeasible, so timing it times the app ruling out every filling.

None of the four has a given: the lines alone make each unique. Quartet's
SudokuPad puzzle has the standard 3x3 boxes, not irregular regions as the
research note first listed; with them it is unique and solves to Qodec's
recorded grid. The converter keeps only the lines drawn in each board's rule
colour: Dorlir's Line draws a light frame and Olive Garden a garden of
decoration lines, and both are left out. Olive Garden's black dot becomes the
app's ratio dot (type 201, ratio 2) between R5C3 and R5C4.

`build_fixtures.test.py` proves each board unique under the CP-SAT model with
the setter's grid as its one solution, which a dropped line, a misread cell or
a lost dot would break. The solver bundle in Node did not finish Olive
Garden's full search within 300 s (2026-11-28), so no gate test runs the
fixtures through the bundle.

### Baseline timings

Baseline-only rows (the committed component, embedded in each fixture link),
3 reps, non-deterministic solve off, on the recorded app. These are the first
baseline for every timing verdict of spec #1002, which is optimized for
digits 1-9 first (Chris, 2026-11-28).

`just time greatest-line --board timing-fixture-<board>.txt`, run
2026-11-28 on the committed tree (`3bb026da`):

| date | app | board | baseline | candidate | ratio | verdict |
|-|-|-|-|-|-|-|
| 2026-11-28 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) | 1400ms | — | — | BASELINE |
| 2026-11-28 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) after-logical | 1600ms | — | — | BASELINE |

The other three ended in the driver's refusal on the cold row, so they have
no row (a DNF). Each refusal, verbatim:

```
dorlirs-line: RuntimeError: app-solve.mjs: /tmp/tmpfd_punny/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
quartet:      RuntimeError: app-solve.mjs: /tmp/tmprlx1_pi0/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
olive-garden: RuntimeError: app-solve.mjs: /tmp/tmpqidqv7dy/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

Each refusal came 3 min 18 s after its run began (wall clock).

### House high-digit step (#1007)

`just time greatest-line --board timing-fixture-<board>.txt`, run 2026-11-28,
against the base enumeration embedded in each committed fixture link:

| date | app | board | baseline | candidate | ratio | verdict |
|-|-|-|-|-|-|-|
| 2026-11-28 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) | 1200ms | 500ms | 0.42 | PASS |
| 2026-11-28 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) after-logical | 1300ms | 400ms | 0.31 | PASS |

two-row rule: SHIP. Eight columns, Dorlir's Line, Quartet and Olive Garden
go DNF → DNF: the baseline refused under `just time`, and the candidate
link refused alone under `just time-link`, every rep at the timeout. The
refusals verbatim, the load warning on two of the runs, and why eight
columns does not move are in `OPTIMIZATION_LOG.md`.

### The 1-9 cutoff (#1007)

`just time greatest-line --board timing-fixture-<board>.txt`, run 2026-11-28,
the cutoff at 13 against the house step at cutoff 8:

| date | app | board | baseline | candidate | ratio | verdict |
|-|-|-|-|-|-|-|
| 2026-11-28 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) | 400ms | 300ms | 0.75 | PASS |
| 2026-11-28 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) after-logical | 400ms | 0ms | 0.00 | PASS |

two-row rule: SHIP. Dorlir's Line's baseline refused (all 3 reps at the
timeout); its candidate link, timed alone with `just time-link`, solved:

| date | app | board | baseline | candidate | ratio | verdict |
|-|-|-|-|-|-|-|
| 2026-11-28 | v2026.10.05-a3aef4c | timing-fixture-dorlirs-line.txt cold | 100ms | — | — | — |
| 2026-11-28 | v2026.10.05-a3aef4c | timing-fixture-dorlirs-line.txt after-logical | 0ms | — | — | — |

Olive Garden, whose 9-cell line the cutoff also changes, stays DNF → DNF:
its candidate link refused alone under `just time-link`. Details in
`OPTIMIZATION_LOG.md`.
