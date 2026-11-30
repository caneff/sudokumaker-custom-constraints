# Greatest Line — optimization log

Every speed-up tried on `GreatestLineComponent`, kept or rejected, with the
numbers that decided it. Read this before trying a new one.

| Variant | Kept / rejected | Mock-probe numbers | Real-app timing | Board + caveat | Commit |
|---|---|---|---|---|---|
| Base: exact support by enumeration, memoized on (position, largest placed, each later cell's barred digits); min/max fallback above `ENUMERATE_MAX_CELLS = 8` | kept (first slice) | soundness: 87 pools, 0 violations; exact against brute force on 4,228 short-line states | — | no board yet; the LMD fixtures time it (#1002) | #1004 |
| House high-digit step: in a full house the line enters, the line's cells hold at most k high digits (2d ≥ top digit), so when exactly the needed number of the house's other cells can go high, each must; components watch the whole board, line support cached on the line's candidates | kept (SHIP, Chris's ruling 2026-11-28) | soundness: 164 pools incl. a full-house pool, 0 violations; never-weaker fuzz passes | The Greatest Line 0.42× cold, 0.31× after-logical; the other four DNF → DNF (below) | LMD fixtures + eight-columns, 1-9 | #1007 |
| Cutoff keyed on digits: enumerate up to `ENUMERATE_MAX_CELLS_UP_TO_9_DIGITS = 13` cells when the range has at most 9 digits; wider ranges keep 8 | kept (#1007) | 1-9, one call, every cell open: 13 cells at most 2.8 ms in contiguous house shapes, 15.3 ms with every third cell in one house (below) | The Greatest Line 0.75× cold, 400 → 0 ms after-logical; Dorlir's Line DNF → 100 ms cold, 0 ms after-logical; Olive Garden DNF → DNF | The Greatest Line, Dorlir's Line, Olive Garden (the fixtures with lines over 8 cells), 1-9 | #1007 |
| Cutoff for wider ranges keyed on the digit count: `ENUMERATE_MAX_CELLS` becomes a table, 8 cells up to 16 digits, 6 up to 20, 5 up to 25, 4 above (it was 8 for every range over 9 digits) | kept (#1002 fix round) | one call, every cell open, the line inside one house: 1-16 8 cells 5.4 ms, 1-20 6 cells 5.8 ms, 1-25 5 cells 6.0 ms, 1-29 4 cells 1.7 ms (was 386.8 ms at 8 cells) (below) | none: no fixture has more than 9 digits | mock probe only; weaker than the frozen floor on lines of 5-8 cells above 16 digits, a range the never-weaker sweep does not draw | #1002 |
| Grouped count: for each threshold t and each run of row or column houses (or box band, stack, or irregular region), refute when the lines' geometric caps plus the free cells that can reach t fall short of the group's demand, and at equality force the free cells and filter the lines' support; one board-level component in the same segment, houses found by seen-cell queries | kept (Chris's ruling 2026-11-29: "those are minor slowdowns compared to enabling new power", the new power being boards like eight columns refuted) | soundness: 186 pools, 0 violations; caps exact against brute force on 900 short lines; mock setup 7-36 ms (groups and caps), first sweep up to 100 ms on Dorlir's Line's two 13-cell lines, later sweeps under 0.25 ms | NO SHIP on all three boards that finish: shipped 1.67× cold, The Greatest Line 1.33× cold, Dorlir's Line 2.00× cold and 0 → 100 ms after-logical; Quartet and Olive Garden DNF → DNF; eight columns DNF → refuted (below) | LMD fixtures + eight-columns + shipped board, 1-9 | #1014 |
| Support cache across search states: each line keeps a map from its candidate key to its support, capped at `SUPPORT_CACHE_MAX = 1024` states and cleared when full (it kept the last state only) | pending: Chris decides from the timing | soundness: 190 pools, 0 violations; cached answer equals a fresh one over 300-step walks with revisits and past-cap walks of 3,087 steps; hit rate at 1024 91.6-98.8% against 63.6-91.6% for the last state only (below) | shipped 1.00× cold, 0 → 0 ms after-logical (NO SHIP); The Greatest Line 0.75× cold (SHIP); Dorlir's Line 1.00× cold, 100 → 0 ms after-logical (SHIP); eight columns refuted → refuted; Quartet and Olive Garden DNF (the driver refused on an all-timeout cold baseline) (below) | shipped board + LMD fixtures + eight-columns, 1-9 | #1018 |
| Required digits: the enumeration also returns the digits every legal filling holds; the line records the new ones by replacing itself with a copy that remembers them plus a built-in `RequiredDigitsComponent` over the line, so the app's hidden-single and pointing steps read them (no `puzzle.state`); the long-line fallback records none | kept (SHIP, Chris's ruling 2026-11-29) | soundness: 190 pools, 0 violations, a recorded digit the truth lacks counted as one; required digits exact against brute force on 494 short-line states | shipped board 0.22× cold, 0 → 0 ms after-logical; The Greatest Line 0.25× cold, 100 → 0 ms after-logical; Dorlir's Line 1.00× on both rows; Quartet and Olive Garden DNF (driver refusal); eight columns refuted → refuted (below) | LMD fixtures + eight-columns + shipped board, 1-9 | #1017 |
| Scattered house groups: every pair of rows, of columns and of regions (`SCATTER_MAX_HOUSES = 2`) is a grouped-count group beside the runs, bands and stacks | kept (Chris's ruling 2026-11-29: scattered groups ship) | soundness: 196 pools, 0 violations; Node logical solve: Quartet goes from 81 cells open to solved (k = 2; k = 3, 4 and 9 solve nothing more, and on the current tree each costs more on every board), the other boards unchanged (below) | `just time-link`, verdicts by hand: shipped 2.00× cold, 0 → 0 ms after-logical (NO SHIP); The Greatest Line 1.00× (NO SHIP); Dorlir's Line 3.00× (NO SHIP); eight columns refuted → refuted; Quartet and Olive Garden not run (baseline DNF on record); as shipped, plain `just time`: shipped 2.00×, The Greatest Line 1.00×, Dorlir's Line 1.50× cold and 100 → 0 ms after-logical (NO SHIP each); the filtered cache alone 1.00× on every row (below) | shipped board + LMD fixtures + eight-columns, 1-9; `just time` refused (`main.js` changed) | #1019 |
| Live line caps: a line's cap in a house group also bounded by its cells whose current support reaches t, read from the line component's own support cache (`main.js` passed the line components) | rejected, code deleted (Chris's ruling 2026-11-29) | soundness: 196 pools, 0 violations; Node logical solve: no board gains, 1.5-2× slower (filtered enumerations on the shipped board 452 → 8,604) (below) | `just time-link`, verdicts by hand: shipped 1.50× cold, 0 → 100 ms after-logical (NO SHIP); The Greatest Line 3.00×, 0 → 100 ms (NO SHIP); Dorlir's Line 1.00×, 0 → 100 ms (NO SHIP); eight columns refuted → refuted; Quartet and Olive Garden not run (below) | same | #1019 |

**Board swap (#1037, 2026-11-29).** The shipped board is now seed 3072 (14 lines, 10 givens, 38 281 branch points). Every row above this line was timed on the old board (seed 173, 12 lines, 14 givens) or on the LMD fixtures, and is not comparable with a shipped-board row after it. First row on the new board: cold 31200 ms, after-logical 24400 ms (`just time greatest-line`, v2026.10.05-a3aef4c, logic steps none, 3 reps, a BASELINE row with no candidate).

## The fallback threshold

`ENUMERATE_MAX_CELLS` is the longest line the component enumerates on a range
of more than 9 digits (a range of at most 9 has its own cutoff, below); a longer
line gets the min/max check, which ignores which cells see each other. The
default, 8, comes from the worst-case cost of one `update` call in Node: every
cell open (the full digit range), measured on the harness mock, best of 3-5
runs, 2026-11-28. Bare means no cell sees another; the seen shapes declare
houses over the line: one house, two halves, three thirds, a chain of
neighbouring pairs, disjoint pairs. The table gives the slowest shape.

| Cells | 1-9 bare | 1-9 slowest seen | 1-16 bare | 1-16 slowest seen | 1-29 bare | 1-29 slowest seen |
|-|-|-|-|-|-|-|
| 3 | 0.07 ms | 0.1 ms | 0.04 ms | 0.0 ms | 0.18 ms | 0.2 ms |
| 5 | 0.16 ms | 0.2 ms | 0.44 ms | 0.8 ms (chain) | 2.80 ms | 11.2 ms (house) |
| 6 | 0.19 ms | 0.4 ms (chain) | 0.82 ms | 2.0 ms (chain) | 5.14 ms | 45.9 ms (house) |
| 7 | 0.29 ms | 0.3 ms (chain) | 1.38 ms | 3.4 ms (house) | 8.81 ms | 171.5 ms (house) |
| 8 | 0.42 ms | 0.5 ms (chain) | 2.42 ms | 5.5 ms (house, chain) | 15.46 ms | 401.5 ms (house) |
| 9 | 0.58 ms | 0.8 ms (chain) | 3.85 ms | 8.8 ms (chain) | 23.85 ms | 817.8 ms (house) |
| 10 | 0.82 ms | 1.2 ms (chain) | 5.54 ms | 13.1 ms (chain) | 38.05 ms | 1,496.8 ms (house) |
| 12 | 1.60 ms | 2.0 ms (chain) | 10.40 ms | 25.1 ms (chain) | 65.35 ms | 2,902.7 ms (house) |

The min/max check costs at most 0.08 ms at any of these sizes.

8 is the longest line whose worst case stays near 5 ms at digits 1-16; at
1-9, the classic board the spec ships and every LMD fixture, an 8-cell line
costs under 0.5 ms. The cost grows with the digit count much faster than
with the cell count: at 1-29 an 8-cell line inside one house costs 400 ms per
call, so a wide-range board with long lines wants a lower cutoff. #1007 gave
a range of at most 9 digits its own cutoff (below); the fix round of #1002
keyed the wider ranges on the digit count too (below).

### The cutoff above 9 digits (#1002 fix round)

Chris's ruling of 2026-11-28 asks for a cutoff keyed on the digit count. Each
range above 9 digits now takes the longest line whose worst case stays near
5 ms per call, the bar 8 was chosen by at 1-16. One `update` call, every cell
open, the line inside one house (the slowest shape above), enumeration forced
on, best of 3, harness mock, 2026-11-29, one-minute load 5:

| Range | 3 | 4 | 5 | 6 | 7 | 8 | 9 | cutoff |
|-|-|-|-|-|-|-|-|-|
| 1-12 | 0.2 ms | 0.3 ms | 0.5 ms | 0.6 ms | 1.1 ms | 1.3 ms | 1.5 ms | 8 |
| 1-16 | 0.1 ms | 0.2 ms | 1.0 ms | 2.0 ms | 3.4 ms | 5.4 ms | 7.2 ms | 8 |
| 1-20 | 0.1 ms | 0.5 ms | 2.1 ms | 5.8 ms | 11.9 ms | 21.4 ms | 34.1 ms | 6 |
| 1-25 | 0.1 ms | 1.1 ms | 6.0 ms | 20.0 ms | 51.5 ms | 119.2 ms | 196.9 ms | 5 |
| 1-29 | 0.2 ms | 1.7 ms | 10.3 ms | 45.0 ms | 145.4 ms | 386.8 ms | — | 4 |

The steps are 8 up to 16 digits, 6 up to 20, 5 up to 25 and 4 above. 1-12
could go higher, but one step for 10-16 keeps the table short; no board has
been timed above 9 digits, so these are mock numbers only. A line past its
cutoff loses the seen-cell distinctness the enumeration reads, so above 16
digits the component prunes less than its frozen floor on lines of 5-8 cells.
The never-weaker sweep draws 1-9, 0-8 and 1-16, where nothing changed.

### The 1-9 cutoff (#1007)

Chris ruled on 2026-11-28 that the solver is tuned for digits 1-9 first, and
that a wider range gets its own cutoff. The 8 above came from the 1-16 worst
case. At 1-9 the cost of one `update` call, every cell open, best of 3,
2026-11-28 (same probe; "interleaved" puts every third cell in one house, the
costliest shape found; "rows" is runs of 3 neighbouring cells, as a line
crossing a box does):

| Cells | bare | halves | interleaved thirds | chain | rows of 3 |
|-|-|-|-|-|-|
| 8 | 1.13 ms | 0.61 ms | 1.93 ms | 0.82 ms | 0.52 ms |
| 10 | 1.01 ms | 0.42 ms | 5.68 ms | 1.22 ms | 1.38 ms |
| 12 | 1.79 ms | 0.52 ms | 10.55 ms | 2.96 ms | 1.49 ms |
| 13 | 2.47 ms | 0.65 ms | 15.26 ms | 2.83 ms | 1.40 ms |
| 14 | 3.29 ms | 0.74 ms | 18.61 ms | 3.86 ms | 1.79 ms |
| 16 | 6.03 ms | 1.00 ms | 26.97 ms | 5.68 ms | 2.93 ms |

13 is the longest line on any fixture (Dorlir's Line has two), and at 13 the
contiguous shapes stay under 3 ms. The fixtures decided it. Against the house
step at cutoff 8, `just time greatest-line --board <fixture>`, 3 reps,
non-deterministic solve off:

| Fixture | Cold | After-logical | Verdict |
|-|-|-|-|
| The Greatest Line (an 11-cell line) | 400 ms → 300 ms (0.75) | 400 ms → 0 ms | SHIP (driver's two-row line) |
| Dorlir's Line (two 13-cell lines) | DNF → 100 ms | DNF (not reached) → 0 ms | baseline DNF, candidate solves |
| Olive Garden (one 9-cell line) | DNF → DNF | not reached | no ratio |

Dorlir's baseline refusal, verbatim (load 16.6 to 17.3, the driver warned):

```
RuntimeError: app-solve.mjs: /tmp/tmptexk6tru/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

Its candidate link timed alone, `just time-link`, no load warning: 100 ms
cold, 0 ms after-logical.

Olive Garden has one 9-cell line, so the cutoff changes it too. Its baseline
here is the house step's, already a DNF above; its candidate link, timed
alone with `just time-link`, refused the same way:

```
time-link: app-solve.mjs: .../timing-fixture-olive-garden.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

Quartet and eight columns have no line over 4 cells, so the cutoff does not
change them.

How it was measured: load the component through `harness-lib`'s `makeIo`
with `ENUMERATE_MAX_CELLS` patched to 99 (to 0 for the min/max check), build
an n-cell line on `makePuzzle` with every cell holding the full range and the
shape's houses declared, and time one `runUpdate` with `process.hrtime`. The
probe scripts were throwaway and are not committed.

## The house high-digit step (#1007)

`just time greatest-line --board timing-fixture-<board>.txt`, 2026-11-28,
3 reps, non-deterministic solve off, recorded app v2026.10.05-a3aef4c. The
baseline is the component embedded in each committed fixture link (#1006's
base enumeration); the candidate adds the house step, with
`ENUMERATE_MAX_CELLS = 8` unchanged.

| Fixture | Cold: baseline → candidate | After-logical: baseline → candidate | Verdict |
|-|-|-|-|
| The Greatest Line | 1200 ms → 500 ms (0.42) | 1300 ms → 400 ms (0.31) | SHIP (driver's two-row line) |
| Eight columns | DNF → DNF | not reached | no ratio |
| Dorlir's Line | DNF → DNF | not reached | no ratio |
| Quartet | DNF → DNF | not reached | no ratio |
| Olive Garden | DNF → DNF | not reached | no ratio |

The baseline DNFs are `just time`'s refusals, verbatim:

```
eight-columns: RuntimeError: app-solve.mjs: /tmp/tmpmmvp8ec5/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
dorlirs-line:  RuntimeError: app-solve.mjs: /tmp/tmp2l3z1cdw/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
quartet:       RuntimeError: app-solve.mjs: /tmp/tmpjao83xht/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
olive-garden:  RuntimeError: app-solve.mjs: /tmp/tmpj5gxuli3/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

`just time` raises on the baseline and prints nothing about the candidate,
so each candidate link was timed alone with `just time-link`. Each refused
the same way after 3 min 18 s:

```
time-link: app-solve.mjs: .../timing-fixture-eight-columns.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
time-link: app-solve.mjs: .../timing-fixture-dorlirs-line.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
time-link: app-solve.mjs: .../timing-fixture-quartet.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
time-link: app-solve.mjs: .../timing-fixture-olive-garden.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

Olive Garden's `just time` and Quartet's `time-link` ran while the one-minute
load average was 16 to 19, above the driver's quiet line of 16 (half of 32
cores); the driver warned. A DNF is a DNF under any load, so neither result
changes.

**Why it ships.** The step clears the two-row rule on the one fixture whose
baseline finishes. On the other four both sides fail to finish, which shows
no harm the driver can measure (Chris, 2026-11-28).

**Why eight columns does not move.** Chris added that board as the step's
target. Each of its lines lies in one column, so a line puts at most one
cell in any row: k is at most 1 in every row, the weakest bound the step
has, and it forces a row only once no more than 4 of the row's other 8 cells
can still go high. The step that board needs works across
lines: rows 2-4 (1-based) each cross all 8 lines, and every line needs one
high greatest cell. A per-line component cannot see that. The board also has
no solution: CP-SAT finds it infeasible (`build_fixtures.test.py`), so the
app has to rule out every filling. #1014 builds that step across lines: the grouped
count below.

## The grouped count (#1014)

Kept (Chris's ruling 2026-11-29): "those are minor slowdowns compared to enabling new power". The new power is refuting
boards like eight columns without search. The `just time` rows it ships
against, verbatim:

```
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line | 600ms | 1000ms | 1.67 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: NO SHIP
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) | 300ms | 400ms | 1.33 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: NO SHIP
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-dorlirs-line.txt) | 100ms | 200ms | 2.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-dorlirs-line.txt) after-logical | 0ms | 100ms | ∞ | FAIL |
two-row rule: NO SHIP
```

The README's `### Grouped count (#1014)` holds them as a table.

**What it does to the boards.** In Node, through the solver bundle's
logical steps (a throwaway probe, 2026-11-29): eight columns is refused at
setup with "rows 1-5 need 30 digits of 4 or more; the lines and free cells
can hold at most 29", and Olive Garden, which the committed code's logic
leaves fully open, now finishes by logic alone. The Node run decoded the
committed fixture, its black dot (the ratio-dot constraint) included.

The recorded app agrees (2026-11-29, v2026.10.05-a3aef4c, the committed
fixture link with #1014's final code): its own logical solver (AutoStep)
fills all 81 cells of Olive Garden in 4.0 s wall clock, readout "✨ Solved"
"took 2.6s", no console error, to the setter's recorded solution; the
screenshot shows the full grid and the black dot between R5C3 (6) and R5C4
(3). Its after-logical row, timed alone with `app-solve.mjs <link> 3
ShowCandidates --after-logical`:

```
examples/greatest-line/timing-fixture-olive-garden.txt  (ShowCandidates, after-logical, non-deterministic OFF, 3 reps)
  first 0ms  unique 0ms  sum 0ms  [unique]  load 8.56->8.49
  first 100ms  unique 0ms  sum 100ms  [unique]  load 8.49->8.27
  first 100ms  unique 0ms  sum 100ms  [unique]  load 8.27->8.74
  MEDIAN first 100ms  unique 0ms  sum 100ms  over 3/3 reps
```

From cold, under the "Find all solutions" search that `just time` reads,
Olive Garden's candidate still times out (below), and eight columns' refusal
prints "This puzzle is broken: <the message>" 57 ms after the click, a text
the driver did not read as a verdict until #1020.

**Why it costs time where it does.** On the mock, one-off setup (finding the
houses, building the groups and each line's caps) takes 7-36 ms per board;
the first sweep on Dorlir's Line takes about 100 ms more, from the support
filtering on its two 13-cell lines at equality. Later sweeps take under
0.25 ms, and the board signature skips unchanged states. The boards that
finish solve in 100-600 ms, so that fixed cost is most of the measured
slowdown.

**Caps.** A first version searched each line once per group mask (142 masks
on Dorlir's Line, 260 ms); one search per line for the maximal sets of cells
that reach each t together, with G fixed at the top digit, brought that to
36 ms. A cut that stopped a filtered branch once its remaining group cells
could not reach the count gained nothing on Dorlir's Line (108 → 114 ms) and
was taken out.

**Eight columns.** The first candidate run, on the driver before #1020,
refused:

```
time-link: app-solve.mjs: .scratch/links/A-timing-fixture-eight-columns.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

On the #1020 driver (`main` at 87919701), `just time` refused on its
baseline's cold DNF:

```
RuntimeError: app-solve.mjs: /tmp/tmp6yquythq/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

and the candidate, in its pair with the house step removed, read refuted on
both rows:

```
| 2026-11-29 | v2026.10.05-a3aef4c | A-timing-fixture-eight-columns.txt (a) vs B-timing-fixture-eight-columns.txt (b) cold | refuted (no time) | refuted (no time) | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c | A-timing-fixture-eight-columns.txt (a) vs B-timing-fixture-eight-columns.txt (b) after-logical | refuted (no time) | refuted (no time) | — | — |
```

So eight columns goes DNF → refuted: the board the grouped count was built
for.

**The house step beside it** (decision 6; kept, Chris's ruling
2026-11-29). Removing the #1007 step from the
candidate: The Greatest Line 500 → 4500 ms cold (b/a 9.00) and 100 → 0 ms
after-logical, the shipped board and Dorlir's Line 1.00. Quartet, Olive
Garden and eight columns refused, the candidate side first:

```
time-link: app-solve.mjs: .scratch/links/A-timing-fixture-eight-columns.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
time-link: app-solve.mjs: .scratch/links/A-timing-fixture-quartet.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
time-link: app-solve.mjs: .scratch/links/A-timing-fixture-olive-garden.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

The first eight-columns run carried the driver's busy-load warning (load
19.3) and the pair's run did too (16.2 to 28.6); a refusal is a refusal
under any load. No row with a time carried one.

## House positions as a list (#1024)

`lineHouses` held a line's positions in a full house as a 32-bit mask, so on a
line of 32 cells or more position 32 folded onto position 0 and the house step
could undercount the house's high cells: an unsound removal. The positions are
now a list. No deduction is added or removed, so the cost is the whole
question. `just time greatest-line`, main's committed link (`--board`) against
the tree's component:

```
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (../../.scratch/main-PUZZLE_LINK.txt) | 1100ms | 1100ms | 1.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (../../.scratch/main-PUZZLE_LINK.txt) after-logical | 0ms | 0ms | — | NO TIME |
```

The driver's FAIL and NO SHIP apply its rule for a new deduction, which must
gain 10%; this change costs nothing on either row (1.00 cold, 0 ms both after
the logical pass). The enumeration's own masks stay 32-bit: they are built
only for lines within the cutoff, at most 13 cells, and the soundness harness
asserts every cutoff is 31 or fewer.

## The support cache size (#1018)

The line's support depends only on its candidates (`sees` is latched geometry,
the digit range fixed for the solve), and the app's search revisits states it
has seen. The cap was chosen from the hit rate a map of each size would get on
the fixtures. A scratch probe ran each fixture's search through the real
solver bundle in Node (`solveDocument`, every logic step type on, so not the
app's own cold search), with the tree component patched to replay every
line's sequence of candidate keys through simulated maps of each size,
cleared when full; cap 1 is the old last-state cache. The search does not
depend on the cache, so one run gives every size. Quartet did not finish in
90 s and is the partial run at that point; eight columns is refuted at setup
by the grouped count, so no line search runs. 2026-11-29.

| Fixture | Line calls | Distinct states (most on one line) | 1 | 16 | 64 | 256 | 1024 | 4096 | unbounded |
|-|-|-|-|-|-|-|-|-|-|
| The Greatest Line | 2,205 | 186 (33) | 85.4% | 91.1% | 91.6% | 91.6% | 91.6% | 91.6% | 91.6% |
| Dorlir's Line | 1,530 | 114 (18) | 91.6% | 92.4% | 92.5% | 92.5% | 92.5% | 92.5% | 92.5% |
| Olive Garden | 193,856 | 3,147 (545) | 63.6% | 74.0% | 90.9% | 98.3% | 98.4% | 98.4% | 98.4% |
| Quartet (90 s, partial) | 7,774,000 | 54,226 (13,083) | 75.5% | 86.8% | 94.2% | 98.1% | 98.8% | 99.2% | 99.3% |
| Eight columns | 0 | refuted at setup | — | — | — | — | — | — | — |

An entry costs 200-340 bytes on the heap (Node, `--expose-gc`, 4-cell lines
about 195 B, 13-cell lines about 335 B), so a full map of 1024 holds at most
0.35 MB per line and a 4096 map 1.4 MB. 1024 is within half a point of the
unbounded map on every fixture; 4096 gains 0.4 points on Quartet for four
times the memory.

`just time greatest-line`, then `--board` on each fixture, one at a time,
2026-11-29, against the boards as committed with #1024's component. Verbatim:

```
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line | 800ms | 800ms | 1.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: NO SHIP
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) | 400ms | 300ms | 0.75 | PASS |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: SHIP
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-dorlirs-line.txt) | 200ms | 200ms | 1.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-dorlirs-line.txt) after-logical | 100ms | 0ms | 0.00 | PASS |
two-row rule: SHIP
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-eight-columns.txt) | refuted (no time) | refuted (no time) | — | NO TIME |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-eight-columns.txt) after-logical | refuted (no time) | refuted (no time) | — | NO TIME |
two-row rule: NO TIME
timing-fixture-quartet.txt:
RuntimeError: app-solve.mjs: /tmp/tmp5beyqkvd/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
timing-fixture-olive-garden.txt:
RuntimeError: app-solve.mjs: /tmp/tmpz6adfch1/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

The app reports whole 100 ms steps, so the sub-second rows move by one step
at most: The Greatest Line 400 → 300 ms cold, Dorlir's Line 100 → 0 ms after
the logical pass. The two DNF boards are the ones the cache helps most in the
probe above (Olive Garden 63.6% → 98.4% hits, Quartet 75.5% → 98.8%), and
neither finishes in 300 s on the baseline, so the driver gives them no ratio.

## The required digits (#1017)

`just time greatest-line`, then `--board timing-fixture-<board>.txt` for each
fixture, 2026-11-29, rows verbatim:

```
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line | 900ms | 200ms | 0.22 | PASS |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: SHIP
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) | 400ms | 100ms | 0.25 | PASS |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) after-logical | 100ms | 0ms | 0.00 | PASS |
two-row rule: SHIP
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-dorlirs-line.txt) | 200ms | 200ms | 1.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-dorlirs-line.txt) after-logical | 100ms | 100ms | 1.00 | FAIL |
two-row rule: NO SHIP
```

Quartet and Olive Garden: the driver refused, the baseline side first.
Quartet (`--board timing-fixture-quartet.txt`):

```
RuntimeError: app-solve.mjs: /tmp/tmpoyc3apyt/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

Olive Garden (`--board timing-fixture-olive-garden.txt`, the quiet rerun):

```
RuntimeError: app-solve.mjs: /tmp/tmpltrtfd8o/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
```

Eight columns, refuted by both versions:

```
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-eight-columns.txt) | refuted (no time) | refuted (no time) | — | NO TIME |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-eight-columns.txt) after-logical | refuted (no time) | refuted (no time) | — | NO TIME |
two-row rule: NO TIME
```

Olive Garden and eight columns first ran with the driver's busy-load warning
(load 16-31) and were rerun once on a quiet machine (load 15.5 and 5.6); the
rows above are the reruns. Every other row ran with no warning.

Verdicts by the two-row rule: the shipped board and The Greatest Line SHIP;
Dorlir's Line NO SHIP (1.00× on both rows: no gain, no loss); Quartet, Olive
Garden and eight columns have no ratio. On the board
`required-digits.test.mjs` builds, the app's logical solver replaces four
by-contradiction trials with one pointing step; the fixtures were not traced
step by step.

## Live caps and scattered groups (#1019)

Two stronger forms of #1014's grouped count, deferred there, each timed
alone against the committed links (which carry #1014, #1017 and #1018).
Chris's ruling (2026-11-29): scattered groups ship, and live caps were
deleted, code and tests, leaving these numbers as their record.
The README's `### Live caps and scattered groups (#1019)` holds every timing
row verbatim.

**Scattered groups.** Any set of rows (or columns, or regions) holds every
digit once per house, consecutive or not. Checking every subset is about
12,000 checks per call, so the subset rule was measured: groups of up to k
houses of one kind. Node logical solve through the solver bundle (all logic
steps on), the tree component with `SCATTER_MAX_HOUSES` patched, 2026-11-29,
before #1017 and #1018 were merged:

| Board | k = 1 (off) | k = 2 | k = 3 | k = 9 (all) |
|-|-|-|-|-|
| shipped | 2,229 ms, solved | 2,359 ms, solved | 2,927 ms, solved | 5,642 ms, solved |
| The Greatest Line | 314 ms, solved | 371 ms, solved | 312 ms, solved | 412 ms, solved |
| Dorlir's Line | 209 ms, solved | 301 ms, solved | 379 ms, solved | 486 ms, solved |
| Quartet | 2,087 ms, 81 open | 4,603 ms, solved | 5,857 ms, solved | 12,768 ms, solved |
| Olive Garden | 8,820 ms, solved | 8,263 ms, solved | 8,868 ms, solved | 12,922 ms, solved |
| eight columns | refuted at setup | refuted | refuted | refuted |

k = 4 on the shipped board: 3,713 ms, solved. In this first table The
Greatest Line reads 312 ms at k = 3 against 371 ms at k = 2, one run each.
Rerun after #1017 and #1018 were merged, on the tree as it ships, two runs
each, 2026-11-29:

| Board | k = 1 (off) | k = 2 | k = 3 | k = 9 (all) |
|-|-|-|-|-|
| shipped | 2,023 / 2,048 ms, solved | 2,428 / 2,395 ms, solved | 3,269 / 3,194 ms, solved | 9,511 / 10,239 ms, solved |
| The Greatest Line | 289 / 284 ms, solved | 303 / 378 ms, solved | 403 / 394 ms, solved | 694 / 792 ms, solved |
| Dorlir's Line | 275 / 229 ms, solved | 351 / 325 ms, solved | 456 / 430 ms, solved | 620 / 614 ms, solved |
| Quartet | 1,157 / 1,128 ms, 81 open | 3,796 / 3,718 ms, solved | 5,414 / 5,224 ms, solved | 14,563 / 14,706 ms, solved |
| Olive Garden | 360 / 379 ms, solved | 327 / 323 ms, solved | 391 / 367 ms, solved | 780 / 824 ms, solved |
| eight columns | refuted at setup | refuted | refuted | refuted |

k = 2 is the smallest rule that solves Quartet, nothing larger solves more,
and on this tree every larger k costs more on every board, so k = 2. On Quartet the
groups that reach equality are rows 1 and 9 and three pairs of its
irregular regions. The other rule the ticket names, the houses a set of lines
crosses, was not built: pairs already gain all there is to gain on these
boards.

The first `just time` run of scattered groups alone, against the committed
links before #1017 and #1018 were merged, verbatim:

```
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line | 800ms | 1000ms | 1.25 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: NO SHIP
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) | 400ms | 500ms | 1.25 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-greatest-line.txt) after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: NO SHIP
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-dorlirs-line.txt) | 200ms | 300ms | 1.50 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-dorlirs-line.txt) after-logical | 0ms | 100ms | ∞ | FAIL |
two-row rule: NO SHIP
timing-fixture-quartet.txt:
RuntimeError: app-solve.mjs: /tmp/tmp1nkrdcod/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
timing-fixture-olive-garden.txt:
RuntimeError: app-solve.mjs: /tmp/tmptawma3ak/baseline_searchable.txt: all 3 reps hit the 300s per-rep timeout (3 timed out)
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-eight-columns.txt) | refuted (no time) | refuted (no time) | — | NO TIME |
| 2026-11-29 | v2026.10.05-a3aef4c | greatest-line (timing-fixture-eight-columns.txt) after-logical | refuted (no time) | refuted (no time) | — | NO TIME |
two-row rule: NO TIME
```

**Live caps.** The ticket asked for the cap to be read from the line's own
enumeration, not a second one. The grouped count read each line's support
through `lineSupport` on the line's component, which `main.js` passed it, so
the line component and the grouped count shared one cache. A cap was the
smaller of the geometric cap and the number of the line's cells in the group
whose support still reached t. That bound counts cells one at a time, so it
is weaker than recomputing the cap exactly: two cells that can each reach t,
but never together, count as 2. The exact cap needs a second enumeration per
line state, which the ticket ruled out. Node logical solve, live caps on
against off, scattered groups off, 2026-11-29, after #1018 was merged, two
runs each:

| Board | off | on |
|-|-|-|
| shipped | 2,623 / 2,635 ms | 5,547 / 5,110 ms |
| The Greatest Line | 303 / 312 ms | 490 / 431 ms |
| Dorlir's Line | 236 / 242 ms | 453 / 405 ms |
| Olive Garden | 7,753 / 4,823 ms | 5,669 / 5,317 ms |

Every board ends where it did without live caps (Quartet stays at 81 cells
open). The cost is in the filtering at equality: on the shipped board the
grouped count ran 9,653 sweeps and 452 filtered enumerations with live caps
off, and 16,002 sweeps and 8,604 filtered enumerations with them on. Tighter
caps reach equality far more often, and each equality filters every line
in the group.

**The filtered-support cache** (#1018 review, S3). `filteredSupport` kept
only its last answer per t. It now keeps a map per part keyed on t, the
count and the line's candidates, capped at `SUPPORT_CACHE_MAX` and cleared
when full, like `lineSupport`. Hit rates measured as #1018 measured the
line cache: each fixture's search through the solver bundle
(`solveDocument`, every logic step type on), every part's key sequence
replayed through simulated caches. "Last per t" is the old cache. Quartet
with live caps gives no reading: its search did not end, and it blocks the
event loop, so the probe's 90 s report never ran before its 150 s timeout.
With scattered groups its search ends. 2026-11-29.

| Fixture | Form | Calls | Distinct | last per t | 16 | 64 | 256 | 1024 | unbounded |
|-|-|-|-|-|-|-|-|-|-|
| shipped | live caps | 698,433 | 10,010 | 81.1% | 92.3% | 98.1% | 98.5% | 98.6% | 98.6% |
| The Greatest Line | live caps | 113,008 | 8,465 | 87.0% | 90.2% | 92.4% | 92.5% | 92.5% | 92.5% |
| Dorlir's Line | live caps | 97,591 | 7,462 | 91.5% | 92.0% | 92.4% | 92.4% | 92.4% | 92.4% |
| Olive Garden | live caps | 75,533 | 6,335 | 91.0% | 91.2% | 91.6% | 91.6% | 91.6% | 91.6% |
| shipped | scattered groups | 35,582 | 886 | 83.4% | 97.4% | 97.5% | 97.5% | 97.5% | 97.5% |
| The Greatest Line | scattered groups | 10,501 | 862 | 81.7% | 85.4% | 90.0% | 91.8% | 91.8% | 91.8% |
| Dorlir's Line | scattered groups | 20,449 | 2,414 | 88.0% | 87.8% | 88.2% | 88.2% | 88.2% | 88.2% |
| Olive Garden | scattered groups | 38,094 | 2,021 | 58.1% | 75.5% | 87.4% | 94.7% | 94.7% | 94.7% |
| Quartet | scattered groups | 825,214 | 5,925 | 83.3% | 91.4% | 97.3% | 99.2% | 99.3% | 99.3% |

At 1024 the map equals the unbounded one on every fixture, and it gains
0.2-36.6 points over the last-per-t cache. An entry holds the same `{ keep, asG }`
support as a line-cache entry (200-340 bytes, #1018's measure) plus a key a
few characters longer. The map's own timing is under **As shipped** below.

**As shipped** (Chris's ruling applied, 279c8f58: scattered groups and the
filtered-support cache; `main.js` back to `main`'s, so plain `just time`
runs). `just time greatest-line`, then `--board` on three fixtures,
2026-11-29, 3 reps, non-deterministic solve off, no busy-load warning;
Quartet and Olive Garden not run (cold baseline DNF on record). Verbatim:

```
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line | 100ms | 200ms | 2.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: NO SHIP
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-greatest-line.txt) | 100ms | 100ms | 1.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-greatest-line.txt) after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: NO SHIP
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-dorlirs-line.txt) | 200ms | 300ms | 1.50 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-dorlirs-line.txt) after-logical | 100ms | 0ms | 0.00 | PASS |
two-row rule: NO SHIP
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-eight-columns.txt) | refuted (no time) | refuted (no time) | — | NO TIME |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-eight-columns.txt) after-logical | refuted (no time) | refuted (no time) | — | NO TIME |
two-row rule: NO TIME
```

The driver's NO SHIP stands on all three; scattered groups ship by Chris's
ruling for the power they add on Quartet. The filtered-support cache alone
(the same tree with `SCATTER_MAX_HOUSES = 1` in the working tree), the
#1018 review's ask to time it, verbatim:

```
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line | 100ms | 100ms | 1.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: NO SHIP
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-greatest-line.txt) | 100ms | 100ms | 1.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-greatest-line.txt) after-logical | 0ms | 0ms | — | NO TIME |
two-row rule: NO SHIP
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-dorlirs-line.txt) | 200ms | 200ms | 1.00 | FAIL |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-dorlirs-line.txt) after-logical | 100ms | 100ms | 1.00 | FAIL |
two-row rule: NO SHIP
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-eight-columns.txt) | refuted (no time) | refuted (no time) | — | NO TIME |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | greatest-line (timing-fixture-eight-columns.txt) after-logical | refuted (no time) | refuted (no time) | — | NO TIME |
two-row rule: NO TIME
```

1.00× on every row with a time: the cache costs nothing measurable, the
≤ 1.1× bar for a change that adds no deduction.

## The deduction ceiling on the shipped board (2026-11-30)

How much more could any local deduction remove on the shipped board (seed
3072)? Measured before proposing a new one.

**The stall.** `logicalSolveDocument` (every logic step type on, the tree as
of eece2120) stops on the shipped board with no digit placed beyond the 10
givens: 434 candidates left, 19 deductions applied. In the same run Quartet
and Olive Garden solve by logic alone.

**The probe.** From the stall's candidates, a CP-SAT model per candidate
asked whether the candidate fits a scope solved exactly: the scope's cells,
all-different wherever two of them share a row, column or box, and every
line touching the scope posted whole. A candidate that fits nowhere in its
scope was removed, and rounds repeated to a fixpoint. Every removal was
checked against the solution; none was unsound. A git-ignored script, not
kept: a component cannot run CP-SAT, so it measures a ceiling only.

| Scope, for each cell | Candidates left | Digits placed |
|-|-|-|
| none (the app's logic) | 434 | 0 |
| each single row, column or box through the cell, with its lines | 434 | 0 |
| the cell's row, column and box together, with their lines | 427 | 0 |
| the cell's band, and separately its stack, with their lines | 424 | 0 |

The house-scope row reads 434: the line support, the house high-digit step
and the grouped count already find everything one house and its lines
allow. A whole band or stack solved exactly removes 10 more candidates,
all in the middle band where five lines meet around the centre box, and
places no digit. The other 343 candidates outside the solution need
reasoning across more than a band: the board was picked for its search
count (#1036's band mode), and its solve time is search, not missing local
logic.

So a new deduction, however strong within a band, buys at most these 10
candidates here. Wider reasoning does more: the follow-up below corrects
this section's first conclusion that the board's time is search, not
missing logic.

### Follow-up: wider scopes, the greatest cell, chains and node cost

Same stall, same day. The scope probe now iterates all scopes of a level to
one joint fixpoint and posts lines with `line_model._post_line`; on band or
stack it leaves 420 candidates where the per-cell run above left 424 (the
4-candidate gap is not explained). Every removal was checked against the
solution; none was unsound.

| Scope level, all scopes jointly | Candidates left | Cells fixed |
|-|-|-|
| one house with its lines | 434 | 10 (the givens) |
| band or stack | 420 | 10 |
| a band plus a stack | 365 | 10 |
| two bands, or two stacks | 81 | 81 (solved) |

**Which cell is G.** For each line, the cells that can still be its greatest
cell, judged exactly in each scope; summed over the 14 lines:

| Scope | G cells still possible | Lines with G known |
|-|-|-|
| the line alone | 41 | 2 |
| one house, or a band or stack | 41 | 2 |
| a band plus a stack | 38 | 2 |
| two bands, or two stacks | 23 | 7 |

With every line's true G given (an oracle), one house and its lines solves
the whole board, as does every wider level. Knowing which cell is G is what
the board turns on, and the app's logic and every scope up to a band plus a
stack leave it open.

**Contradiction chains.** Each stall candidate assumed in turn, the app's own
logical steps run from there (the start message's per-cell filter mask
carries the current candidates), the candidate removed when the board
breaks, to a fixpoint: 14 candidates removed in 3 rounds, chains of 18 to 85
steps, no digit placed. One assumption plus the app's logic does not crack
the board.

**Search node cost.** `countSearch` (the app's default solver settings) under
`node --cpu-prof`: 38,281 branch points, one solution, 35.5 s. The
component's `update` holds 62% of the time inclusive; the bundle's own
search the rest. Self time: `groupCount` 27.5%, most of it on the per-group
scan of free cells that builds `reach` (each call rescans every group: row
and column runs, bands, stacks and the scattered pairs, though every group
is a union of the 27 houses); `houseHighDigits` 13.5% (its `rest.filter`
reads each house's other cells through `getCandidatesBitMask`, per line per
call); `lineSupport` 5.8% (the cache key `cand.join()`); garbage collection
4.5%.

**The arguments that pin G.** For each cell a two-band or two-stack exact
scope rules out as its line's G, the reason was shrunk by deletion to a
minimal set of facts: house all-differents cut to the scope, whole lines,
and the stall's candidate sets per cell. Dropping any one fact from a
minimal set lets the cell be G again. 27 cells were tested. 10 need only 1
to 3 cells' stall candidates and no house or line: the line alone already
rules them out. The other 17 need 10 to 20 houses, 5 to 12 of the 14 lines
and 9 to 36 cells' candidates each; the smallest uses 10 houses, 8 lines and
9 cells. Deletion gives a minimal set, not the smallest one, but none of the
17 comes near a compact pattern: the board's G facts come from arguments
over most of the board at once, which no local rule reproduces. The
arguments themselves are solve-path material and stay out of the repo.
