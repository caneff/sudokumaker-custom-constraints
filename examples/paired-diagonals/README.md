# Paired diagonal clues — a 9x9 sudoku with arrows around the outside

The shipped board, a 9x9 sudoku with no clue ring, 7 pairs of diagonal clues
and 6 givens (`PUZZLE_LINK.txt` holds the full link). It is the first puzzle of
spec #1043 (#1047); the component is the shared
`examples/_shared/PairedDiagonalComponent.js` (#1046), its readings
`examples/_shared/paired-diagonal.js` and its CP-SAT twin
`examples/_shared/paired_diagonal_model.py` (#1045):

https://sudokumaker.app/p/NFhGCqMCCF

## The rule

Each arrow points along a diagonal to the far edge of the grid, and each number
is on exactly two arrows. One of the two is a little killer and the other a
look-and-say clue; which is which is for the solver to work out. The link's
rules text states both readings, the digit-splitting rule and the repeat rule,
and opens "Normal sudoku rules apply." (`rules_prefix = "ringless"`).

## How the board is made

| File | Holds |
| --- | --- |
| `generate.py` | A random grid, pairs of diagonal clues placed on it, givens carved down. The givens are minimal for CP-SAT: every removal the carve tried within its 10 s limit leaves several solutions, and a given whose removal proof timed out is kept (the run prints how many). `--hi N` is a keep test: a board the app's own search cannot finish within N branch points on those givens is dropped, never given extra givens |
| `gen.json` | The board data: the solution, each pair's value and its two arrows (outside cell and direction), the given cells. No diagonal's cells are stored |
| `diagonal_model.py` | The CP-SAT board, posting one `paired_diagonal_model.add_pair` per value; the diagonals are the shared `examples/_shared/paired_diagonal_board.py`'s (`all_clue_slots`), as are the groups and the drawing. Placement, carving and the seed loop are `examples/_shared/paired_diagonal_gen.py`'s |
| `build_link.py` | `gen.json` to `PUZZLE_LINK.txt`: proves the board unique, walks each arrow's cells, writes one group per clue and a type-2002 symbols constraint with the value as text and an arrow per clue |
| `main.js` | `// #include ../_shared/paired-diagonal-main.js`: pairs the groups by value, one component per pair |

Regenerate the shipped board and rebuild the link (seed 522 is the one the hunt
below kept; `--seeds 1` runs just it, and the output is byte for byte `gen.json`):

```
uv run examples/paired-diagonals/generate.py --seed 522 --seeds 1 --pairs 14 --hi 3000 --out examples/paired-diagonals/gen.json
uv run examples/paired-diagonals/build_link.py
```

### How the shipped board was picked

The CP-SAT-minimal board is often one the app cannot search (a minimal 2-given
board timed out at 400 s cold), so the keep test is the app's own search, counted
in Node (`bundle-search-count.mjs`, default solver settings) on the minimal
givens, within 3000 branch points. The hunt: 252 seeds in six parallel ranges
(seeds 100 to 699, 900 s each, `--pairs` 12 for the first three and 14 for the
rest), 44 kept, 208 dropped, none padded. Of the kept boards, seed 522 has the
fewest givens: 6, 7 pairs, 997 branch points at the shipped cap.

The walk is the shared `paired_diagonal_board.py`'s, not the bundle's outer-clue helper, whose corner
clues are wrong on a non-square board. The arrow's document shape, read from the
live editor, is in `docs/patterns.md` (type 2002, `arrow`).

## Checks

- `build_link.test.py`: the committed link is byte for byte what `build_link.py`
  writes from `gen.json`; CP-SAT proves the board unique and every given needed
  (each removal proves in under 0.3 s); the geometry, the
  drawing and the failure modes of the builder.
- `end-to-end.test.mjs`: the app's real solver, run in Node through the shared
  bundle-solve library on the code embedded in the link, finds `gen.json`'s one
  solution, and rejects relabelled grids that break a pair.
- `soundness-harness.mjs`: zero removed solution digits over random partial
  states of this board's own pairs. `update-strength.test.mjs`: never weaker
  than the floor in `.golden/`.

## Checked by hand in the app (2026-11-30, sudokumaker.app v2026.11.08-800383e)

The short link, minted with the `sm-link` skill from the committed
`PUZZLE_LINK.txt` as it stands after the spec #1043 review fixes, opens at
1366x768; the 6 givens show and the 14 arrows and their values (7 pairs: 11, 13,
15, 18, 22, 35, 36) draw outside the grid, each pointing along its diagonal.
"Find all solutions and valid candidates" reports unique (first solution 0.1 s,
uniqueness 0.3 s, logic steps none), read by `app-session.mjs`'s `solveOpen`.

## Timing

`just time paired-diagonals`, 3 reps, non-deterministic solve off, logic steps
none, the recorded app v2026.10.05-a3aef4c. The baseline is the committed link
at `EXACT_LENGTH_CAP = 9` (every diagonal of this board exact); each candidate is
the working-tree component with the cap shown, on the same 6-given board. Ratios
are candidate over baseline, in milliseconds. A row the driver flags BUSY (box
load above 16) is not a measurement; caps 4, 5 and 6 were first taken under that
flag and are the rerun rows below.

| Cap | Cold | After-logical | Two-row rule |
| --- | --- | --- | --- |
| 9 (baseline) | 2000 to 2400 | 1200 to 1500 | — |
| **6** | **500 (0.25)** | **400 (0.33)** | **SHIP** |
| 5 | 600 (0.27) | 400 (0.33) | SHIP |
| 4 | 600 (0.27) | 400 (0.33) | SHIP |
| 3 | 900 (0.38) | 800 (0.53) | SHIP |
| 2 | 700 (0.30) | 600 (0.46) | SHIP |
| 0 | 800 (0.33) | 700 (0.50) | SHIP |

The baseline moved between runs (2000 to 2400 cold, 1200 to 1500 after-logical)
because each row is measured against its own interleaved baseline. The cap is
**6**: caps 4 to 6 tie within noise and every cap below 4 is slower, so the cap
that keeps the most exact pruning won. Above 6 the exact walk's state count
costs the app more than the pruning buys. The component's header says so. The
shipped link's own rows at cap 6, taken after the rebuild:

```
| 2026-11-30 | v2026.10.05-a3aef4c, logic steps: none | paired-diagonals | 500ms | — | — | BASELINE |
| 2026-11-30 | v2026.10.05-a3aef4c, logic steps: none | paired-diagonals after-logical | 400ms | — | — | BASELINE |
```

### The cheaper walk (#1055)

#1055 cut the component's per-call cost without changing a deduction: each
clue's walk is tabulated once in `setParams` and runs over typed arrays, each
clue caches its supports per candidate state, an `update` on the masks of its
last call that removed nothing returns at once, and a crossing re-walk asks
for one role. On this board's pairs it prunes exactly what the cap-6 floor
copy prunes. Then the cap was timed again, same protocol, baseline the
committed link built before #1055 (cap 6, the old walk); each candidate is the
new code at the cap shown. No row was flagged BUSY.

| Cap | Baseline cold | Cold | Baseline after-logical | After-logical | Two-row rule |
| --- | --- | --- | --- | --- | --- |
| **6** | 500 | **500 (1.00)** | 400 | **300 (0.75)** | **SHIP** |
| 7 | 700 | 700 (1.00) | 400 | 400 (1.00) | NO SHIP |
| 8 | 500 | 600 (1.20) | 400 | 500 (1.25) | NO SHIP |
| 9 | 500 | 900 (1.80) | 400 | 500 (1.25) | NO SHIP |

The cap stays **6**. The cheaper walk took cap 9 from 2000 to 2400 ms cold to
900 ms, but the extra exact pruning on 7- to 9-cell diagonals still costs more
than it saves. The rebuilt link's own rows:

```
| 2026-11-30 | v2026.10.05-a3aef4c, logic steps: none | paired-diagonals | 500ms | — | — | BASELINE |
| 2026-11-30 | v2026.10.05-a3aef4c, logic steps: none | paired-diagonals after-logical | 400ms | — | — | BASELINE |
```

### Distinct cells in the walk (#1057)

The exact walk now keeps two diagonal cells distinct when the solver says they
cannot repeat (`getCellsCanHaveRepeats`, a box on this board), so a sum or a
count that needs a value twice inside one box is ruled out. The app's search on
the shipped board (`examples/_shared/bundle-search-count.mjs`, default solver
settings, the rebuilt link against the link before it):

| Link | Branch points | Solutions |
| --- | --- | --- |
| before #1057 | 997 | 1 |
| **after #1057** | **930 (0.93×)** | 1 |

`just time paired-diagonals`, same protocol, run in a worktree at the base
branch with the new component swapped in, so the baseline is the link built
before #1057. No row was flagged BUSY.

```
| 2026-11-30 | v2026.10.05-a3aef4c, logic steps: none | paired-diagonals | 700ms | 600ms | 0.86 | PASS |
| 2026-11-30 | v2026.10.05-a3aef4c, logic steps: none | paired-diagonals after-logical | 400ms | 400ms | 1.00 | FAIL |
two-row rule: SHIP
```
