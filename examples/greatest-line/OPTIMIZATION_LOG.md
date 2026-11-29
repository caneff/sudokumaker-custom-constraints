# Greatest Line — optimization log

Every speed-up tried on `GreatestLineComponent`, kept or rejected, with the
numbers that decided it. Read this before trying a new one.

| Variant | Kept / rejected | Mock-probe numbers | Real-app timing | Board + caveat | Commit |
|---|---|---|---|---|---|
| Base: exact support by enumeration, memoized on (position, largest placed, each later cell's barred digits); min/max fallback above `ENUMERATE_MAX_CELLS = 8` | kept (first slice) | soundness: 87 pools, 0 violations; exact against brute force on 4,228 short-line states | — | no board yet; the LMD fixtures time it (#1002) | #1004 |

## The fallback threshold

`ENUMERATE_MAX_CELLS` is the longest line the component enumerates; a longer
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
call, so a wide-range board with long lines would want a lower threshold or a
threshold keyed on digits as well as cells. No such board is planned. #1002's
fixture-timing ticket confirms or moves the threshold on the LMD boards.

How it was measured: load the component through `harness-lib`'s `makeIo`
with `ENUMERATE_MAX_CELLS` patched to 99 (to 0 for the min/max check), build
an n-cell line on `makePuzzle` with every cell holding the full range and the
shape's houses declared, and time one `runUpdate` with `process.hrtime`. The
probe scripts were throwaway and are not committed.
