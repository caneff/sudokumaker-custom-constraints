# Index Lines: zero-given boards, and what they say about the component

Chris (2026-12-01): find a harder Index Lines board than
`examples/index-lines/timing_board.json` (1 given, from
`2026-12-01-index-lines-timing-hunt/`), with no givens. Lines may step
diagonally but may not cross.

The best board is `best_board.json` (component link
https://sudokumaker.app/p/wrb8z99Hfw): 0 givens, 6 lines of 6, 7, 8, 9, 9, 9
cells (48), unique (proved by `build_link.py` before it builds).

## Rerun

```
uv run docs/research/2026-12-01-index-lines-zero-given-hunt/hunt_zero_givens.py \
  --seed 11 --king --candidates 30 --progress .scratch/hunt0g.jsonl --best .scratch/hunt0g-best.json
```

One core, 549 s for 30 candidates. `progress.jsonl` is that run. The script
now records each board's grid and lines too, and it counts "component" on the
tree's backend, which since #1063 ranks branch cells, so a rerun's component
numbers differ from this run's
(`../2026-12-02-index-lines-branch-ranking/` holds the 30 boards).
`best_board.json` is `--best` with an `author` field added, which
`build_link.py --gen` requires.

## What did not work, and why

- **Orthogonal lines only.** A grid has 25-107 valid index-line paths
  (median 44, 30 grids). 200 grids gave no zero-given layout.
- **Random line picks, diagonals allowed.** About 5000 valid paths per grid,
  but lines picked one at a time use up the board: on the traced grid, by the
  sixth line the remaining alternative differed from the grid in 4 cells that
  none of the 3 remaining free paths covered.
- **Fewest line cells (cover model, minimise).** The optimum stayed at 1 line
  of 5-6 cells for 67 rounds: each round's alternatives are near-identical, so
  the bound rises about one cell per 30 rounds. Never converges.
- **What worked:** the same cover model with a floor of 45 line cells (the
  1-given board used 45) and randomized search. About 15 rounds per grid,
  20-30 s per candidate, every candidate unique. Greedy line removal after
  that rarely removed anything.
- Also: CP-SAT with `randomize_search` and one worker returns the same
  sudoku grid for every seed. The hunt shuffles one grid by sudoku
  symmetries instead (digits, bands, stacks, rows, columns, transpose).

## Results

Branch points are the app's own search in Node
(`examples/_shared/bundle-search-count.mjs`, find-all, default settings).
Across all 30 boards, component over catalog composition:

| measure | geometric mean | component better on |
|-|-|-|
| branch points | 1.28 | 12 of 30 |
| Node ms | 0.90 | 16 of 30 |
| ms per branch point | 0.70 | - |

The component is cheaper per search state but its search tree is larger on
most boards. Its stronger pruning changes the candidate counts the solver
ranks branch cells on, and on these boards that ranking often gets worse.
The two roughly cancel.

The best board was chosen as the hardest **for the component** (28097 branch
points vs 8734 for the catalog), so it is the component's bad case. Its
`just time-link` rows (3 reps, no busy warning):

| 2026-12-01 | v2026.10.05-a3aef4c, logic steps: none | zg_catalog.txt (a) vs zg_component.txt (b) cold | 4600ms | 10700ms | 2.33 | — |
| 2026-12-01 | v2026.10.05-a3aef4c, logic steps: none | zg_catalog.txt (a) vs zg_component.txt (b) after-logical | 4600ms | 10600ms | 2.30 | — |

On this board the component fails the solve-time invariant. Candidate 11 is
the opposite case (8543 component vs 28519 catalog branch points). One board
picked by either ranking decides nothing; the 30-board spread is the result.
