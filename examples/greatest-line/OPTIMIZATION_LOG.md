# Greatest Line — optimization log

Every speed-up tried on `GreatestLineComponent`, kept or rejected, with the
numbers that decided it. Read this before trying a new one.

| Variant | Kept / rejected | Mock-probe numbers | Real-app timing | Board + caveat | Commit |
|---|---|---|---|---|---|
| Base: exact support by enumeration, memoized on (position, largest placed, each later cell's barred digits); min/max fallback above `ENUMERATE_MAX_CELLS = 8` | kept (first slice) | soundness: 87 pools, 0 violations; exact against brute force on 4,228 short-line states | — | no board yet; the LMD fixtures time it (#1002) | #1004 |
| House high-digit step: in a full house the line enters, the line's cells hold at most k high digits (2d ≥ top digit), so when exactly the needed number of the house's other cells can go high, each must; components watch the whole board, line support cached on the line's candidates | kept (SHIP, controller's ruling 2026-11-28) | soundness: 164 pools incl. a full-house pool, 0 violations; never-weaker fuzz passes | The Greatest Line 0.42× cold, 0.31× after-logical; the other four DNF → DNF (below) | LMD fixtures + eight-columns, 1-9 | #1007 |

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
no harm the driver can measure (the spec run's controller, 2026-11-28).

**Why eight columns does not move.** Chris added that board as the step's
target. Each of its lines lies in one column, so a line puts at most one
cell in any row: k is at most 1 in every row, the weakest bound the step
has, and it forces a row only once no more than 4 of the row's other 8 cells
can still go high. The step that board needs works across
lines: rows 2-4 (1-based) each cross all 8 lines, and every line needs one
high greatest cell. A per-line component cannot see that. The board also has
no solution: CP-SAT finds it infeasible (`build_fixtures.test.py`), so the
app has to rule out every filling.
