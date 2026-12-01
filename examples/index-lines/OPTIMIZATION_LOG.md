# Index Lines — optimization log

Every speed-up tried on `IndexLinesComponent`, kept or rejected, with the
numbers that decided it. Read this before trying a new one.

| Variant | Kept / rejected | Mock-probe numbers | Real-app timing | Board + caveat | Commit |
|---|---|---|---|---|---|
| Base: exact support over the line's involutions, a walk memoised on the set of assigned positions; the pair rule above `EXACT_MAX_CELLS = 16`; one `DifferentDigitsComponent` per line beside it, in place of the catalog's L + 2 built-ins | kept (first slice) | soundness: 62 pools, 0 violations; exact against every involution on 14,000 states up to 7 cells | `just time-link` against the catalog composition: 0 ms vs 0 ms on both rows; 1 branch point on either side (README `## Timing`); on the hunted `timing_board.json`, 2100 vs 800 ms cold (0.38), 1600 vs 100 ms after-logical (0.06), 5032 vs 2057 branch points | ChinStrap's catalog board and the hunted timing board, 1-9 | #1054 |

## The exact-walk cutoff

`EXACT_MAX_CELLS` is the longest line the exact walk takes; a longer line
gets the pair rule. One `update` call on an open line (every cell holding
1-29), on the harness mock in Node, best of 3 runs, 2026-11-30:

| Cells | 4 | 8 | 9 | 12 | 13 | 14 | 16 | 18 | 20 |
|-|-|-|-|-|-|-|-|-|-|
| ms per call | 0.022 | 0.034 | 0.027 | 0.048 | 0.096 | 0.202 | 0.490 | 0.944 | 5.032 |

The cost about doubles per cell past 12, and the memo is 2^L bytes (64 KB at
16). 16 keeps the worst case near half a millisecond. A line past it needs a
digit range of 17 or more; no board here has one.
