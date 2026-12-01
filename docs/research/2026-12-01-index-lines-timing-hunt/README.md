# Index Lines: a board the app searches, for timing (#1054)

ChinStrap's catalog board (`examples/index-lines/gen.json`) solves in 0 ms
under `just time-link` on both backends, with 1 branch point in the app's
search, so the solve-time invariant had no row to decide on. Chris ruled
(2026-12-01): hunt a pure Index Lines 9x9 (givens and index lines, no other
rule) that the app does search, and time the catalog composition against
`IndexLinesComponent` on it. ChinStrap's archive has no pure Index Lines 9x9
with fixed start diamonds; 000JIX "Look It Up" adds white Kropki and was the
fallback, not built.

The hunted board is `examples/index-lines/timing_board.json`. It is a timing
board and is not shipped.

## Rerun

```
uv run docs/research/2026-12-01-index-lines-timing-hunt/hunt_index_lines.py \
  --seed 1054 --candidates 3000 --target-branch 1000 --target-ms 500 \
  --progress .scratch/hunt.jsonl --best .scratch/hunt-best.json
```

One core: CP-SAT runs at one worker, and one Node process counts the
search. The run stopped at candidate 2 after about 1.5 s. `progress.jsonl`
is its progress file. `timing_board.json` is `--best` with `author` added and
`source` pointing here.

## Method

Per candidate:

1. Draw 4-6 disjoint lines, each an orthogonal self-avoiding path of 4-9
   cells. Redraw until CP-SAT finds a solution under the repo model
   (`index_model.build_model`, randomized search, seeded). Most layouts are
   infeasible: the pilot drew 13 to find 4 feasible ones, and the hunt drew
   12 for 3. Each infeasibility proof takes milliseconds.
2. Start from the full grid and remove givens greedily in random order,
   keeping a removal when `has_second_solution` says the board stays unique.
3. Build the minimal board on both backends (`build_link.board_doc`) and
   count the app's own search, "find all solutions" under the default solver
   settings (`examples/_shared/bundle-search-count.mjs`, capped at 20000
   branch points). The catalog backend's count ranks the candidates.

The target was at least 1000 catalog branch points and at least 500 ms for
the catalog search in Node. It is well past the 50 branch points first
suggested, because the timing driver resolves 100 ms.

## What drives branching

With no logical steps, the app branches wherever propagation stalls. The
expectation going in was that few givens drive branching, and that line
cells let a board drop givens. A pilot of 4 candidates (seed 1) bore out the
first part only loosely. Boards with 6-7 givens reached 111 and 139 catalog
branch points, and boards with 11-12 givens reached 2-5. Line cells did not
predict givens: the 28-cell layout kept 11 and the 29-cell one kept 6. The
hunt below agrees: 1 given gave the most branching (45 line cells, 6
lines). With 4 samples nothing about line length is shown, so the sampled
space was left at 4-6 lines of 4-9 cells, and the hunt met its target on its
third candidate.

## Result

| candidate | line lengths | givens | catalog branch points / Node ms | component branch points / Node ms |
|-|-|-|-|-|
| 0 | 8, 5, 7, 7 | 8 | 104 / 130 | 126 / 127 |
| 1 | 9, 9, 8, 5 | 5 | 919 / 652 | 1046 / 709 |
| 2 | 9, 7, 9, 4, 7, 9 | 1 | 5032 / 2946 | 2057 / 904 |

Both backends find exactly one solution on every candidate. Node ms
includes loading the bundle for each count. Candidates 0 and 1 show the
component taking more branch points than the catalog. Its stronger pruning
changes the state the solver ranks branch cells on, so it does not always
shrink the tree.

This is a sample of 3 boards from a seeded random space, not a bound on
anything.
