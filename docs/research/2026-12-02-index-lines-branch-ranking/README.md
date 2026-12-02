# Index Lines: why stronger pruning branched on worse cells (#1063)

A fix was built, measured and not shipped (below, Verdict).

IndexLinesComponent alone, on the 30 zero-given boards of
`../2026-12-01-index-lines-zero-given-hunt/`, reached 1.28x the catalog
composition's branch points (geometric mean) while pruning more. The cause is
the app's branch-cell ranking, not the pruning.

## The cause

`BranchCellRanking.getCellWeight` (`docs/research/bundle-api-reference.md`,
`bundle.claude.js:2198`) is the candidate count, capped at 3, times 100000,
minus the number of components on the cell. Ties go to the first cell in scan
order. So among two-candidate cells the component count decides.

The catalog registers one `Index` per line cell, each over the whole line
(`bundle.claude.js:5877`: `cellIds` is the indexer plus the indexed cells), and
each removes itself once its indexer cell is placed. A line cell therefore
carries about one component per open cell of its line: the app guesses on the
line with the most open cells. The component alone put the same two components
on every line cell, whatever the line, so ties fell to scan order.

Adding components that remove no candidate changes only that count. On
candidate 8 it took the search from 28097 branch points to 7295 (catalog 8734),
which confirms the count is the lever.

## Variants

Each over the 30 boards, against the catalog composition; Node ms from the same
run as its catalog column, on a shared box (load 3-14), so read ms loosely. A
**rank component** removes no candidate and only adds to the count.

| variant | branch points, geo mean | fewer on | branch points, total | Node ms, geo mean | ms per branch point |
|-|-|-|-|-|-|
| catalog | 1 | - | 171645 | 1 | 1 |
| alone: the shipped component | 1.28 | 12 of 30 | 232562 | 0.95 | 0.74 |
| static: L rank components per line, no `update`, never dropped | 0.91 | 16 of 30 | 230869 | 0.78 | 0.86 |
| retire: one per cell, dropped once its cell is placed | 0.85 | 19 of 30 | 160786 | 0.84 | 0.98 |
| remove: as retire, dropped by the line's component through `puzzle.state` | 0.85 | 19 of 30 | 160786 | 0.82 | 0.96 |

## Verdict: no variant ships

The ticket asked for at most the catalog's branch points **while keeping the
component's per-state speed**. None does both.

- **retire** (built, tested and timed in the app,
  `examples/index-lines/README.md` § Timing) gets the branch points in
  aggregate, still above the catalog on 11 of the 30 boards (board 21 at 1.9x).
  It gives up the per-state lead (0.74 to 0.98 of the catalog's), and on
  `timing_board.json` it times 2.00x the shipped component cold, over the 1.1x
  bar for a change that adds no deduction (`docs/real-app-timing.md`).
- **static** keeps more of the per-state speed (0.86) but its total search is
  1.34x the catalog's: a long line stays preferred after it is nearly full
  (boards 6 and 21). Board 22 of the set reaches 3.0x the shipped component's
  branch points. Not timed in the app.
- **remove** is retire's search exactly and no measurably faster, so the rank
  component's `update` is not the cost. It also depends on an undocumented
  field.
- **Why the speed cannot be kept** (inferred, not profiled): the solver copies
  the component memberships at every search node, and the count that follows a
  line's open cells needs L rank components on each of L cells. The catalog
  pays the same with its `Index` components.

On `examples/index-lines/timing_board.json` (1 given) the branch points are:
catalog 5032, alone 2057, static 1893, retire 4022.

To take retire anyway: put `IndexLineRankComponent.js` from this folder beside
the component, and register one per cell in `main.js` after the line's
component, as `RETIRE` in `variants.py` writes it.

## Per board

`branch points / Node ms`.

| board | catalog | alone | static | retire |
|-|-|-|-|-|
| 0 | 255 / 283 | 219 / 176 | 2701 / 1733 | 347 / 306 |
| 1 | 2410 / 1766 | 17314 / 6958 | 12368 / 5756 | 2431 / 1640 |
| 2 | 2469 / 1459 | 2801 / 1251 | 1850 / 947 | 1560 / 902 |
| 3 | 4481 / 2643 | 7469 / 2735 | 1279 / 662 | 2732 / 1580 |
| 4 | 3159 / 1523 | 2675 / 989 | 2636 / 1082 | 2516 / 1278 |
| 5 | 5231 / 3454 | 8172 / 3416 | 8468 / 3905 | 7510 / 4746 |
| 6 | 7493 / 4901 | 21147 / 10128 | 65802 / 29105 | 4165 / 2273 |
| 7 | 1012 / 613 | 1646 / 778 | 1387 / 939 | 1144 / 778 |
| 8 | 8734 / 4971 | 28097 / 11892 | 4431 / 2956 | 7295 / 5153 |
| 9 | 244 / 260 | 337 / 267 | 93 / 104 | 147 / 205 |
| 10 | 4001 / 2501 | 3318 / 1534 | 3028 / 1782 | 3769 / 2919 |
| 11 | 28519 / 21902 | 8543 / 5679 | 6654 / 4139 | 24374 / 17815 |
| 12 | 842 / 624 | 922 / 498 | 308 / 218 | 655 / 477 |
| 13 | 123 / 148 | 701 / 707 | 197 / 182 | 72 / 87 |
| 14 | 8805 / 6052 | 6962 / 3520 | 10258 / 5138 | 7859 / 4154 |
| 15 | 7446 / 4612 | 1206 / 679 | 1556 / 997 | 8340 / 4316 |
| 16 | 212 / 191 | 4627 / 2138 | 1743 / 924 | 156 / 142 |
| 17 | 4065 / 2864 | 490 / 316 | 814 / 540 | 4302 / 3364 |
| 18 | 1850 / 1326 | 7455 / 3629 | 299 / 250 | 1099 / 868 |
| 19 | 7244 / 5132 | 3835 / 2164 | 2134 / 1468 | 5285 / 3770 |
| 20 | 20468 / 17042 | 5210 / 3736 | 12210 / 7346 | 22301 / 15534 |
| 21 | 10184 / 6144 | 28020 / 12854 | 42052 / 23045 | 19491 / 13953 |
| 22 | 2038 / 1658 | 1592 / 1032 | 4812 / 3285 | 2166 / 1823 |
| 23 | 2910 / 2244 | 1677 / 1002 | 478 / 458 | 2066 / 1611 |
| 24 | 3306 / 2585 | 21014 / 12673 | 12508 / 7934 | 3730 / 2857 |
| 25 | 1165 / 1180 | 1443 / 988 | 1214 / 906 | 822 / 679 |
| 26 | 17542 / 13184 | 24932 / 12539 | 17624 / 9580 | 9972 / 7113 |
| 27 | 3254 / 2867 | 2345 / 1655 | 2882 / 2333 | 1509 / 1024 |
| 28 | 5144 / 3238 | 5334 / 3101 | 8065 / 4214 | 4204 / 2480 |
| 29 | 7039 / 4563 | 13059 / 5658 | 1018 / 680 | 8767 / 5738 |

## Files and rerun

`IndexLineRankComponent.js` is the rejected fix's component. `boards.jsonl` is the 2026-12-01 hunt rerun with each board's grid and lines
recorded (all 30 boards' line lengths and branch points match that folder's
`progress.jsonl`). `variants.py` counts the variants over it; its header has
the command. The table was measured with the branch-count tool
`examples/_shared/bundle-search-count.mjs`.
