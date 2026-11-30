# Paired diagonal clues — a 9x9 sudoku with arrows around the outside

One shareable link (`PUZZLE_LINK.txt`): a normal 9x9 sudoku with no clue ring and
nine pairs of diagonal clues drawn as arrows outside the grid. The first puzzle of
spec #1043; the component is the shared
`examples/_shared/PairedDiagonalComponent.js` (#1046), its readings
`examples/_shared/paired-diagonal.js` and its CP-SAT twin
`examples/_shared/paired_diagonal_model.py` (#1045).

## The rule

Each arrow points along a diagonal to the far edge of the grid, and each number
is on exactly two arrows. One of the two is a little killer and the other a
look-and-say clue; which is which is for the solver to work out. The link's
rules text states both readings, the digit-splitting rule and the repeat rule,
and opens "Normal sudoku rules apply." (`rules_prefix = "ringless"`).

## How the board is made

| File | Holds |
| --- | --- |
| `generate.py` | A random grid, pairs of diagonal clues placed on it, givens carved to CP-SAT minimality, then added back one at a time until the app's own search finishes within `--hi` branch points (the app cannot search the carved 2-given board at all) |
| `gen.json` | The board data: the solution, each pair's value and its two arrows (outside cell and direction), the given cells. No diagonal's cells are stored |
| `diagonal_model.py` | This folder's own diagonal geometry (`all_clue_slots`) and the CP-SAT board, posting one `paired_diagonal_model.add_pair` per value |
| `build_link.py` | `gen.json` to `PUZZLE_LINK.txt`: proves the board unique, walks each arrow's cells, writes one group per clue and a type-2002 symbols constraint with the value as text and an arrow per clue |
| `main.js` | `// #include ../_shared/paired-diagonal-main.js`: pairs the groups by value, one component per pair |

Regenerate the shipped board and rebuild the link:

```
uv run examples/paired-diagonals/generate.py --out examples/paired-diagonals/gen.json --seed 10 --seeds 10 --pairs 12 --hi 1500
uv run examples/paired-diagonals/build_link.py
```

The walk is this folder's, not the bundle's outer-clue helper, whose corner
clues are wrong on a non-square board. The arrow's document shape, read from the
live editor, is in `docs/patterns.md` (type 2002, `arrow`).

## Checks

- `build_link.test.py`: the committed link is byte for byte what `build_link.py`
  writes from `gen.json`; CP-SAT proves the board unique; the geometry, the
  drawing and the failure modes of the builder.
- `end-to-end.test.mjs`: the app's real solver, run in Node through the shared
  bundle-solve library on the code embedded in the link, finds `gen.json`'s one
  solution, and rejects relabelled grids that break a pair.
- `soundness-harness.mjs`: zero removed solution digits over random partial
  states of this board's own pairs. `update-strength.test.mjs`: never weaker
  than the floor in `.golden/`.

## Checked by hand in the app (2026-11-30, sudokumaker.app v2026.11.08-800383e)

The link opens; every arrow and its value draw outside the grid, one per clue
and pointing along its diagonal; "Find all solutions and valid candidates"
reports "This is a unique solution." (first solve 0.2 s, uniqueness 0.6 s).
The link was not minted as a short link: that waits for the spec's integration.

## Timing

`just time paired-diagonals`, 3 reps, non-deterministic solve off, logic steps
none, the recorded app v2026.10.05-a3aef4c, a quiet box. The baseline is the
committed link before the cap change (`EXACT_LENGTH_CAP = 9`, every diagonal of
this board exact); each candidate is the working-tree component with the cap
shown, on the same board. Ratios are candidate over baseline.

| Cap | Cold | After-logical | Two-row rule |
| --- | --- | --- | --- |
| 9 (baseline) | 3400ms | 1100ms | — |
| 6 | 1300ms (0.38) | 400ms (0.36) | SHIP |
| 5 | 1000ms (0.29) | 400ms (0.36) | SHIP |
| **4** | **800ms (0.24)** | **300ms (0.27)** | **SHIP** |
| 3 | 1000ms (0.29) | 300ms (0.27) | SHIP |
| 2 | 2200ms (0.65) | 800ms (0.73) | SHIP |
| 0 | 2300ms (0.66) | 800ms (0.73) | SHIP |

The cap is **4**. The exact walk's state count costs more than the pruning it
buys on diagonals of 5 to 9 cells; below 4 the bounds prune too little and the
search grows again. The component's header says so. The shipped link's own rows at cap 4, measured after the rebuild (the rows any
later change is compared against):

```
| 2026-11-30 | v2026.10.05-a3aef4c, logic steps: none | paired-diagonals | 800ms | — | — | BASELINE |
| 2026-11-30 | v2026.10.05-a3aef4c, logic steps: none | paired-diagonals after-logical | 300ms | — | — | BASELINE |
```
