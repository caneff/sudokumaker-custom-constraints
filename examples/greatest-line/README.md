# Greatest Line

Rules text: "Normal sudoku rules apply. Along each line, exactly one cell is
greater than the sum of any two other cells on that line. Which cell this is
must be determined."

The rule, invented by Dorlir (Prof.Dori on Logic Masters Deutschland), reads
G > (largest other cell + second-largest other cell) for the line's greatest
cell G. On a line of 3 or more cells "exactly one" follows from that, so the
component checks nothing else. Spec: #1002.

The shipped board, a 9x9 classic sudoku with 14 lines and 10 givens, picked for a solve time of about 30 s (#1036, #1037):

https://sudokumaker.app/p/d8z8CCpNww

`PUZZLE_LINK.txt` holds the full link that short link was minted from. The
four LMD timing fixtures are under `## Timing`.

## The board

`generate.py` makes a board in three steps per seed:

1. A random solved grid (`carve.make_grid`), then up to `--lines` lines (12
   by default) grown on it: 3 to 6 cells, each step a king move, no cell on
   two lines, no line crossing another's diagonal step or touching itself out
   of order, and the grid's digits keeping the rule on each.
2. Givens carved to CP-SAT minimality (`line_model.py`): removed one at a
   time, in a random order, while the board stays unique.
3. A test that decides whether the board is kept, set by `--keep`:
   - `logic` (the default): the app's logical solver finishes it.
     `examples/_shared/bundle-logic.mjs` runs the solver bundle's single steps
     to a fixpoint in Node, every step type on and the worker verbose, as the
     app's own AutoStep does. The kept board with the fewest givens is written
     to `--out`.
   - `band`: the app's own search reaches LO to HI branch points on it
     (`examples/_shared/bundle-search-count.mjs`, the app's default solver
     settings). Every kept board is written to `--out`.

Seeds run until `--seeds` or the time budget (600 s by default) runs out.

**The shipped board** (#1037) is seed 3072 from band mode
(`--keep band --band 20000 80000 --lines 14`), picked for its solve time:
38 281 branch points, about 30 s cold on the recorded app. `gen.json`'s
`rebuild` key holds the command, and `generate.test.py` rebuilds the board
from it. The hunt, its counter and the choice are in
`docs/research/2026-11-29-greatest-line-30s-hunt/README.md`.

`build_link.py` encodes `gen.json` as a `"sudoku"` document (the app gives
rows, columns and boxes itself), with one drawn group per line for the
Greatest Line constraint and the same lines drawn as olive cosmetic lines
(thickness 0.3, the thermometer's; colour `#808000a0`), since a drawn group
shows nothing. It proves the board unique with CP-SAT before it writes.

**Proof and logic, recorded 2026-11-29.** `build_link.test.py`: unique under
CP-SAT, none of the 10 givens removable, and plain sudoku alone not unique.
`end-to-end.test.mjs`: the true grid entered stands, rule-breaking grids are
rejected, and whatever the app's logical solve fills is `gen.json`'s. Logic
does not finish this board: from the start it places no digit beyond the
givens, so the solve is the app's search. `just time greatest-line` on the
recorded app solves it in 31.2 s cold.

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
  on the candidates that ignores which cells see each other. The cutoff,
  `ENUMERATE_MAX_CELLS`, is keyed on the digit count: 13 cells up to 9
  digits, 8 up to 16, 6 up to 20, 5 up to 25 and 4 above. The measurements,
  and the fixture timing that set 13, are in `OPTIMIZATION_LOG.md`.
- **House high-digit step.** A digit is high when twice it reaches the top
  digit, so at most one non-G cell is high and a line holds at most two. In
  each full house the line enters, its cells there hold at most k high digits
  (2, or 1 when none of them can be a high G); when exactly the remaining
  number of the house's other cells can go high, each loses its low digits.
  Houses are read from the solver state in `update` and latched, so
  `main.js` has every component watch the whole board, and the line's
  support is cached on its candidates. Timing and why it shipped:
  `OPTIMIZATION_LOG.md` (#1007).
- **Grouped count (#1014).** One more component of the same segment,
  registered once by `main.js` after the lines with every line and the
  board's width, counts high digits across several houses at once. For a
  threshold t and a group of h full houses, the group needs h x (digits t and
  up) cells of t or more. Each line supplies at most its cap there, the most
  of its cells in the group that can hold t or more at once in a legal
  filling, counted once however many of the group's houses it crosses; each
  cell on no line supplies 1 while it can still reach t. Supply below demand
  stops the branch with a message naming the group, for example "rows 1-5
  need 30 digits of 4 or more; the lines and free cells can hold at most 29".
  Supply equal to demand makes every source deliver its most: a free cell
  loses its digits below t, and a line keeps only the fillings that put its
  cap there.
  - *Groups.* Full houses come from the solver's seen-cell queries: a set of
    as many cells as there are digits, every two of which see each other.
    Every run of consecutive row houses and of column houses is a group. Box
    bands and stacks are groups too, built from the box regions, and skipped
    where a run of rows or columns covers the same cells. A board with
    irregular regions checks single regions instead of bands and stacks
    (its row and column runs stay). A house smaller than the
    digit range never counts, and a board with no full house gives the step
    nothing to do.
  - *Scattered groups (#1019).* Every pair of rows, of columns and of
    regions is a group as well, consecutive or not (`SCATTER_MAX_HOUSES =
    2`), named for its houses: "rows 1, 9", "the region at R1C1 and the
    region at R4C1". On Quartet, rows 1 and 9 and pairs of its irregular
    regions reach equality, and logic alone solves the board.
  - *Caps.* Computed once from each line's geometry and the digit range:
    one search per line finds, for each t, the maximal sets of its cells that
    reach t together (with G at the top digit, which never lowers a count),
    and each group reads its cap off them. A line past the enumeration
    cutoff gets a cheap bound instead: every cell, or at most 2 when 2t
    reaches the top digit.
  - *Filtering at equality.* A line keeps only the fillings that put exactly
    its cap of t or more in the group. Those answers are cached per part in a
    map keyed on t, the count and the line's candidates, capped and cleared
    like the line's support cache.
  - *Skip.* The component hashes every cell's candidates and skips a call
    whose hash matches the last sweep that changed nothing.
  - Timing and why: `## Timing` below and `OPTIMIZATION_LOG.md`.
- **Required digits (#1017).** The exact support also returns the digits
  every legal filling of the line holds. A line records the new ones, not
  yet placed, with the solver's required-digit sets, whose hidden-single and
  pointing steps then use them: a line that must hold a 9 its row-3 cells
  alone can take points the 9 out of row 3. It records them by replacing
  itself with a copy that remembers what it recorded, plus a built-in
  `RequiredDigitsComponent` over the line; registering that component is the
  solver's own `markDigitsAsRequiredForComponent`. Both live on the search
  node, so a backtrack drops them. No `puzzle.state`: the app warns on any
  constraint that reads it. The long-line fallback records nothing. Timing:
  `## Timing` below; it shipped by Chris's ruling (2026-11-29).
- **`validate`.** A full line is valid when some cell beats the sum of the two
  largest other cells.
- A group of fewer than 3 cells is an authoring slip: the component logs a
  warning and prunes nothing. A cell with no candidates left means the board
  has already failed, and `update` returns without pruning.

## Files

| File | What it is |
|---|---|
| `GreatestLineComponent.js` | The component: the paste target. |
| `fixture.mjs` | The rule on a full line, written from the rules text, and a random legal line, for the harnesses; the tree's `main.js` and component source (`MAIN`, `COMPONENT`); and `treeFixture`, the eight-columns fixture link with the tree's code and, optionally, other givens, lines or component source, for the bundle tests. |
| `greatest-line.test.mjs` | One hand-worked case each: `validate`, the short-group warning, the empty cell, the enumeration witness (a 3-cell line in a box drops G's 3, which the min/max check keeps), the house witness (a line capped at one high digit forces four cells of its row high, or fails the branch with three), `main.js`'s registrations, and the grouped count: eight columns refuted on rows 1-5 and, transposed, on columns 1-5; a box band and a box stack refuting on a board of boxes alone; and at equality free cells and a line's cells forced to 4 or more; the required digits: a line that must hold a 9 records it once and prunes nothing, bare or not, one whose required digits are not G's records them, and an open line records nothing. |
| `scattered-groups.test.mjs` | Quartet through the solver bundle's logical steps with the tree's code: logic solves it to the setter's solution with scattered groups, and leaves all 81 cells open with them off. |
| `required-digits.test.mjs` | A line's required 9 through the solver bundle's logical steps with the tree's code: one `PointingRequiredDigits` step takes the 9 out of row 3 and box 1 with no trial, where the same board without the record needs by-contradiction trials. |
| `eight-columns.test.mjs` | Eight columns through the solver bundle's logical steps with the tree's code: the initial grid is rejected with the grouped count's message; and a board with no houses, whose geometric rows a row check would refute, is refuted by nothing and solves as it does without the grouped count. |
| `soundness-harness.mjs` | The soundness fuzz: bare lines, lines crossing boxes, lines inside one house, lines sharing a full house with cells off the line, lengths 3 to two past each range's cutoff, digit ranges 1-9, 1-6, 0-8, 1-16 and 1-29; a recorded required digit the true line lacks counts as a violation, and each kind of line pool must record some. Also exact support and the required digits against brute force on short lines, and `validate`/`update` agreement on filled lines. The grouped count: its caps against brute force, and whole boards (generated grids of 3x3, 2x3 and 2x2 boxes, regular and irregular, with column lines as on eight columns or king-move paths; boards with only regions, with no house, and with houses smaller than the digit range; a 1-16 board; the long-line path, with the enumeration cutoff patched to 3 cells; partial states of the shipped board and the four LMD fixtures). |
| `update-strength.test.mjs` | The never-weaker fuzz against `.golden/GreatestLineComponent.floor.js`, the first version frozen. |
| `OPTIMIZATION_LOG.md` | Every speed attempt, and the cutoff measurements. |
| `main.js` | Registers one component per drawn group, then the grouped count. |
| `line_model.py` | The rule as a CP-SAT model: the rule's one home on the Python side. |
| `line_model.test.py` | The model against hand-built legal and rule-breaking lines, and a random sweep against the rule stated from the rules text. |
| `generate.py` | The board generator (above): logic or band mode, kept boards to `--out`. |
| `gen.json` | The shipped board: seed, solution, lines, given cells. |
| `build_link.py` | Builds `PUZZLE_LINK.txt` from `gen.json`; `--component` swaps a candidate in for `just time`. |
| `build_link.test.py` | The layout, the uniqueness and minimality proof, and the link against the builder (code drift). |
| `end-to-end.test.mjs` | The committed link through the real bundle: the true grid stands, the logical solve fills nothing wrong, and rule-breaking grids are rejected. |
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
node examples/greatest-line/eight-columns.test.mjs
node examples/greatest-line/scattered-groups.test.mjs
uv run examples/greatest-line/line_model.test.py
uv run examples/greatest-line/build_link.test.py
uv run examples/greatest-line/generate.py --out FILE [--keep logic|band] [--band LO HI] [--seed N] [--seeds K] [--budget S] [--lines K]
uv run examples/greatest-line/generate.test.py
node examples/greatest-line/search-count.test.mjs
uv run examples/greatest-line/build_link.py
uv run examples/greatest-line/convert_sudokupad.test.py
uv run examples/greatest-line/build_fixtures.test.py
uv run examples/greatest-line/build_fixtures.py
uv run examples/greatest-line/convert_sudokupad.py <sudokupad id> > examples/greatest-line/sudokupad/<board>.json
```

## Timing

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

### Grouped count (#1014)

`just time greatest-line [--board timing-fixture-<board>.txt]`, run
2026-11-29 from a worktree of `main` with the candidate uncommitted (#1014
changes `main.js`, and the driver matches `main.js` at HEAD against the
committed link's backend), 3 reps, non-deterministic solve off, no busy-load
warning:

| date | app | board | baseline | candidate | ratio | verdict |
|-|-|-|-|-|-|-|
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line | 600ms | 1000ms | 1.67 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line after-logical | 0ms | 0ms | — | NO TIME |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) | 300ms | 400ms | 1.33 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-dorlirs-line.txt) | 100ms | 200ms | 2.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-dorlirs-line.txt) after-logical | 0ms | 100ms | ∞ | FAIL |

two-row rule: NO SHIP on each of the three (the shipped board, The Greatest
Line, Dorlir's Line). Quartet and Olive Garden were not run through `just
time --board`, as the ticket's acceptance asks: their baselines, the
committed code, are DNFs already on record (above), and `just time` raises on
a baseline DNF before it prints the candidate. Each candidate link was timed
alone with `just time-link` instead, as #1007 did; both refused:

```
time-link: app-solve.mjs: .scratch/links/A-timing-fixture-quartet.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
time-link: app-solve.mjs: .scratch/links/A-timing-fixture-olive-garden.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

Olive Garden's cold search still times out, but the app's own logical solver
now fills its grid (to the setter's solution; the committed code's logic
leaves it open), and its after-logical row, timed alone with `app-solve.mjs
<link> 3 ShowCandidates --after-logical`, reads:

```
examples/greatest-line/timing-fixture-olive-garden.txt  (ShowCandidates, after-logical, non-deterministic OFF, 3 reps)
  first 0ms  unique 0ms  sum 0ms  [unique]  load 8.56->8.49
  first 100ms  unique 0ms  sum 100ms  [unique]  load 8.49->8.27
  first 100ms  unique 0ms  sum 100ms  [unique]  load 8.27->8.74
  MEDIAN first 100ms  unique 0ms  sum 100ms  over 3/3 reps
```

So Olive Garden goes DNF → 100 ms after logic; its baseline never reached
the after-logical row.

Eight columns, rerun on the #1020 driver (`main` at 87919701): `just time`
refused on its baseline's cold DNF, verbatim:

```
RuntimeError: app-solve.mjs: /tmp/tmp6yquythq/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

The candidate link, timed against the same code without the house step,
reads refuted on both rows: the app rules the board out at setup and
prints no time.

| date | app | board | a | b | b/a | verdict |
|-|-|-|-|-|-|-|
| 2026-11-29 | v2026.10.05-a3aef4c | A-timing-fixture-eight-columns.txt (a) vs B-timing-fixture-eight-columns.txt (b) cold | refuted (no time) | refuted (no time) | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c | A-timing-fixture-eight-columns.txt (a) vs B-timing-fixture-eight-columns.txt (b) after-logical | refuted (no time) | refuted (no time) | — | — |

Eight columns goes DNF → refuted.

The grouped count ships anyway (Chris's ruling 2026-11-29): "those are minor slowdowns compared to enabling new power", the new
power being boards like eight columns refuted without search.

**With and without the #1007 house step** (#1014, decision 6). The candidate
(a) against the same code with the house step removed (b), `just time-link
<a> <b>`, interleaved, the same day:

| date | app | board | a | b | b/a | verdict |
|-|-|-|-|-|-|-|
| 2026-11-29 | v2026.10.05-a3aef4c | A-PUZZLE_LINK.txt (a) vs B-PUZZLE_LINK.txt (b) cold | 1000ms | 1000ms | 1.00 | — |
| 2026-11-29 | v2026.10.05-a3aef4c | A-PUZZLE_LINK.txt (a) vs B-PUZZLE_LINK.txt (b) after-logical | 0ms | 0ms | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c | A-timing-fixture-greatest-line.txt (a) vs B-timing-fixture-greatest-line.txt (b) cold | 500ms | 4500ms | 9.00 | — |
| 2026-11-29 | v2026.10.05-a3aef4c | A-timing-fixture-greatest-line.txt (a) vs B-timing-fixture-greatest-line.txt (b) after-logical | 100ms | 0ms | 0.00 | — |
| 2026-11-29 | v2026.10.05-a3aef4c | A-timing-fixture-dorlirs-line.txt (a) vs B-timing-fixture-dorlirs-line.txt (b) cold | 300ms | 300ms | 1.00 | — |
| 2026-11-29 | v2026.10.05-a3aef4c | A-timing-fixture-dorlirs-line.txt (a) vs B-timing-fixture-dorlirs-line.txt (b) after-logical | 100ms | 100ms | 1.00 | — |

Beside the grouped count, the house step still cuts The Greatest Line's cold
solve ninefold and costs nothing measurable on the other two, so it stays
(Chris's ruling 2026-11-29); Quartet, Olive
Garden and eight columns refused on both sides (the pair's first link, a,
refused first; the refusals are in `OPTIMIZATION_LOG.md`).

### Required digits (#1017)

`just time greatest-line [--board timing-fixture-<board>.txt]`, run
2026-11-29 with the candidate committed on the branch and the links not yet
rebuilt, 3 reps, non-deterministic solve off:

| date | app | board | baseline | candidate | ratio | verdict |
|-|-|-|-|-|-|-|
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line | 900ms | 200ms | 0.22 | PASS |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line after-logical | 0ms | 0ms | — | NO TIME |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) | 400ms | 100ms | 0.25 | PASS |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) after-logical | 100ms | 0ms | 0.00 | PASS |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-dorlirs-line.txt) | 200ms | 200ms | 1.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-dorlirs-line.txt) after-logical | 100ms | 100ms | 1.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-eight-columns.txt) | refuted (no time) | refuted (no time) | — | NO TIME |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-eight-columns.txt) after-logical | refuted (no time) | refuted (no time) | — | NO TIME |

Two-row rule: the shipped board and The Greatest Line SHIP, Dorlir's Line NO
SHIP, eight columns NO TIME. Quartet and Olive Garden refused on the baseline
side (all 3 reps hit the 300 s timeout; verbatim in `OPTIMIZATION_LOG.md`).
Olive Garden and eight columns first ran under the driver's busy-load warning
and were rerun once on a quiet machine; the rows above are the reruns.

### Live caps and scattered groups (#1019)

Chris's ruling (2026-11-29): scattered groups ship; live caps were deleted.
Each form timed alone against the committed links (#1014's grouped count,
with #1017 and #1018), on the shipped board, The Greatest Line, Dorlir's
Line and eight columns. `just time` could not time either form: live caps
change `main.js`, and the driver refused every run with

```
ValueError: greatest-line: no backend file (main.js, main-global.js, frame-rowcol.js, frame-corners.js, house-gac.js, grid-rowcol.js) matches the committed 'Greatest Line' backend; the likeliest cause is an uncommitted greatest-line/PUZZLE_LINK*.txt rebuilt against edited code -- the baseline it used to be no longer exists in this tree
```

So each candidate link was built with `build_link.py --component --backend
--board` (live caps: the tree's `main.js`, `SCATTER_MAX_HOUSES = 1`,
`LIVE_CAPS = true`; scattered groups: `main`'s `main.js`,
`SCATTER_MAX_HOUSES = 2`, `LIVE_CAPS = false`), both sides stripped with
`searchable_link.py strip`, and timed with `just time-link <committed>
<candidate>`, 2026-11-29, 3 reps, non-deterministic solve off, no busy-load
warning. `just time-link` prints no verdict; the two-row verdicts below are
the worker's, applied by hand. Quartet and Olive Garden were not run: their
cold baseline DNFs are on record three times today and the driver refuses on
them (controller's ruling).

Live caps:

| date | app | board | baseline | candidate | ratio | verdict |
|-|-|-|-|-|-|-|
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-PUZZLE_LINK.txt (a) vs form1-PUZZLE_LINK.txt (b) cold | 200ms | 300ms | 1.50 | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-PUZZLE_LINK.txt (a) vs form1-PUZZLE_LINK.txt (b) after-logical | 0ms | 100ms | ∞ | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-timing-fixture-greatest-line.txt (a) vs form1-timing-fixture-greatest-line.txt (b) cold | 100ms | 300ms | 3.00 | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-timing-fixture-greatest-line.txt (a) vs form1-timing-fixture-greatest-line.txt (b) after-logical | 0ms | 100ms | ∞ | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-timing-fixture-dorlirs-line.txt (a) vs form1-timing-fixture-dorlirs-line.txt (b) cold | 200ms | 200ms | 1.00 | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-timing-fixture-dorlirs-line.txt (a) vs form1-timing-fixture-dorlirs-line.txt (b) after-logical | 0ms | 100ms | ∞ | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-timing-fixture-eight-columns.txt (a) vs form1-timing-fixture-eight-columns.txt (b) cold | refuted (no time) | refuted (no time) | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-timing-fixture-eight-columns.txt (a) vs form1-timing-fixture-eight-columns.txt (b) after-logical | refuted (no time) | refuted (no time) | — | — |

Two-row rule: NO SHIP on the shipped board, The Greatest Line and Dorlir's
Line (each after-logical row goes from a 0 ms baseline to 100 ms); eight
columns has no time.

Scattered groups:

| date | app | board | baseline | candidate | ratio | verdict |
|-|-|-|-|-|-|-|
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-PUZZLE_LINK.txt (a) vs form2-PUZZLE_LINK.txt (b) cold | 100ms | 200ms | 2.00 | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-PUZZLE_LINK.txt (a) vs form2-PUZZLE_LINK.txt (b) after-logical | 0ms | 0ms | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-timing-fixture-greatest-line.txt (a) vs form2-timing-fixture-greatest-line.txt (b) cold | 100ms | 100ms | 1.00 | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-timing-fixture-greatest-line.txt (a) vs form2-timing-fixture-greatest-line.txt (b) after-logical | 0ms | 0ms | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-timing-fixture-dorlirs-line.txt (a) vs form2-timing-fixture-dorlirs-line.txt (b) cold | 100ms | 300ms | 3.00 | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-timing-fixture-dorlirs-line.txt (a) vs form2-timing-fixture-dorlirs-line.txt (b) after-logical | 0ms | 0ms | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-timing-fixture-eight-columns.txt (a) vs form2-timing-fixture-eight-columns.txt (b) cold | refuted (no time) | refuted (no time) | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | base-timing-fixture-eight-columns.txt (a) vs form2-timing-fixture-eight-columns.txt (b) after-logical | refuted (no time) | refuted (no time) | — | — |

Two-row rule: NO SHIP on the shipped board (2.00 cold), The Greatest Line
(1.00) and Dorlir's Line (3.00); the after-logical rows read 0 ms on both
sides and place no constraint. Eight columns has no time. The app reports in
100 ms steps, so these sub-second rows move by one or two steps. What
scattered groups add is power, not speed: logic alone solves Quartet
(`scattered-groups.test.mjs`). An earlier `just time` run of scattered groups
alone, before #1017 and #1018 were merged, read 1.25, 1.25 and 1.50 cold
(`OPTIMIZATION_LOG.md`).

As shipped (279c8f58, scattered groups and the filtered-support cache; plain
`just time`, 3 reps, non-deterministic solve off, no busy-load warning):

| date | app | board | baseline | candidate | ratio | verdict |
|-|-|-|-|-|-|-|
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line | 100ms | 200ms | 2.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line after-logical | 0ms | 0ms | — | NO TIME |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-greatest-line.txt) | 100ms | 100ms | 1.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-greatest-line.txt) after-logical | 0ms | 0ms | — | NO TIME |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-dorlirs-line.txt) | 200ms | 300ms | 1.50 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-dorlirs-line.txt) after-logical | 100ms | 0ms | 0.00 | PASS |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-eight-columns.txt) | refuted (no time) | refuted (no time) | — | NO TIME |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-eight-columns.txt) after-logical | refuted (no time) | refuted (no time) | — | NO TIME |

Two-row rule: NO SHIP on the shipped board, The Greatest Line and Dorlir's
Line; eight columns has no time. Scattered groups ship by Chris's ruling
(2026-11-29). The filtered-support cache alone reads 1.00 on every row
(`OPTIMIZATION_LOG.md`).

### The shipped board swap (#1037)

`just time greatest-line` on the new board (seed 3072), run 2026-11-29 from
`implement-1037` with no candidate, 3 reps, non-deterministic solve off. Rows
before this one were timed on the old board and are not comparable
(`OPTIMIZATION_LOG.md`).

| date | app | board | baseline | candidate | ratio | verdict |
|-|-|-|-|-|-|-|
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line | 31200ms | — | — | BASELINE |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line after-logical | 24400ms | — | — | BASELINE |
