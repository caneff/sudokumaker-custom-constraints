# A Greatest Line board that takes about 30 s (#1036, spec #1035)

**Answer.** Seed **3072**, 14 lines, 10 givens, 38 281 branch points, solves in
**29.0 s cold** and 24.2 s after-logical on the recorded app. Its board is `chosen-3072.json`; `candidates.json` holds it and eight other
in-band boards. Both files record the hunt's count, taken before #1019 (38 255
for seed 3072); the count on the shipped component is in the hunt table below. It is not swapped in for the shipped board (#1037 does that).

Read on 2026-11-29. App: recorded sudokumaker.app v2026.10.05-a3aef4c, "Find
all", logical steps none (the app default), 3 reps, `just time-link`.

## The counter

`examples/_shared/bundle-search-count.mjs` runs the app's own `findSolutions`
in Node under those settings and counts branch points: steps that change
nothing on a valid, unsolved state, where the search builds a
`BranchCellRanking` (the `find-all-default` probe of
`../2026-11-29-app-search-vs-autostep/`). It is the same count on every run.
`generate.py --keep band --band LO HI` keeps boards with LO to HI branch
points, and stops each count at HI.

## Calibration

Controller's ruling of 2026-11-29: the three timed boards all sit at 100-400
ms, so the fit is loose near 30 s; it only has to rank candidates, and
`just time-link` on the top few is the check. This overrides #1035's "if the
fit is poor, report and stop".

Board `Olive Garden` here is the committed fixture. #1022's link was the same
board (cells and drawn groups identical, checked on 2026-11-29); its 222 202
branch points were counted with the #1014 component. That component on this
board today hits a 60 000 cap (84 s, capped); the 2026-11-29 main component
needs 4 139. The component caused the drop, not the board.

| Board | Branch points before #1019 | Branch points after #1019 | App cold | App after-logical |
|---|---|---|---|---|
| Shipped board | 55 | 55 | 100 ms (pre) | 0 ms (pre) |
| The Greatest Line | 6 | 6 | 100 ms (pre) | 0 ms (pre) |
| Dorlir's Line | 8 | 6 | 200 ms (pre) | 0 ms (pre) |
| Olive Garden | 4 139 | 3 830 | 3 100 ms (pre) | 0 ms (pre) |
| Quartet | > 3 000 (capped) | 3 220 | DNF over 300 s (pre) | 4 100 ms cold, 0 ms after-logical (post, from the controller) |

"pre" rows were timed before #1019 landed on the shipped board and fixtures;
Quartet's post row is the only app time after it. Olive Garden's #1022 Node
time (293 s) is not an app time and is not used.

Fit: cold seconds = 0.1 s + k x branch points. The boards give k = 0.8 ms
(Olive Garden, pre) to 1.2 ms (Quartet, post), so 30 s is about 24 000 to
38 000 branch points, 15 s about 12 000 to 19 000 and 60 s about 48 000 to
77 000. The fit rests on two boards above 1 s, extrapolated about 7 times,
which is why the candidates were timed.

The hunt's band, 20 000 to 80 000, was set before Quartet's post-#1019 point
existed, from a first fit on the four pre-#1019 boards alone: k = 0.7 ms (Olive
Garden's 3.1 s, less the 0.1 s, over 4 139), which put 15 s at about 20 600 and
60 s at about 82 600. The wider k above came later and would have allowed a
lower edge near 12 000; no board between 12 000 and 20 000 was kept or timed.

**Check against the three timed candidates** (after #1019): k = 0.70 ms
(3306), 0.76 ms (3072), 0.96 ms (3112). All lie below the fit's range, so the
fit over-predicts time by up to 1.4 times; the refit range is 0.7 to 1.0 ms
per branch point, and 30 s is about 30 000 to 43 000.

## The dial

Line count did not move the median to the target. Median branch points over
8-10 seeds per requested count (the placer runs out of room, so counts above
14 place 12 to 17 lines):

| Requested lines | Seeds | Median branch points | Largest |
|---|---|---|---|
| 6 | 10 | 4.5 | 67 |
| 8 | 10 | 21.5 | 143 |
| 10 | 10 | 49.5 | 1 092 |
| 12 | 10 | 130.5 | 1 525 |
| 14 | 10 | 585 | > 5 000 (capped) |
| 16 | 8 | 558 | 2 493 |
| 18 | 8 | 370 | 1 470 |
| 20 | 8 | 480 | 2 062 |

Controller's ruling, same date: sample the heavy tail at 14 lines instead of
tuning the count.

## The hunt

`generate.py --keep band --band 20000 80000 --seed 3000 --seeds 800 --lines 14 --budget 2400 --out <file>`,
one core, under `job-run`, 2026-11-29 20:51-21:27 UTC (36 min). Every
candidate's line is in `hunt-progress.txt`: 800 seeds, 9 in band, 1 above it.
Givens are carved to minimality and never added.

Branch points on the old component (the hunt) and on the merged component
after #1019 (re-counted, one core):

| Seed | Old | New |
|---|---|---|
| 3072 | 38 255 | 38 281 |
| 3112 | 56 855 | 56 855 |
| 3306 | 32 892 | 32 888 |
| 3317 | 33 514 | 33 501 |
| 3466 | 71 624 | 69 735 |
| 3481 | 21 815 | 21 815 |
| 3551 | 56 824 | 56 148 |
| 3571 | 20 443 | 20 393 |
| 3641 | 65 586 | 65 427 |

## The pick

`just time-link` on the merged tree, one board at a time (3317 skipped: within
2 % of 3306's count):

| Seed | Branch points | Cold | After-logical |
|---|---|---|---|
| 3306 | 32 888 | 23 000 ms | 19 200 ms |
| 3072 | 38 281 | 29 000 ms | 24 200 ms |
| 3112 | 56 855 | 54 500 ms | 23 400 ms |

Rows verbatim:

```
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | cand-3306.txt cold | 23000ms | — | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | cand-3306.txt after-logical | 19200ms | — | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | cand-3072.txt cold | 29000ms | — | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | cand-3072.txt after-logical | 24200ms | — | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | cand-3112.txt cold | 54500ms | — | — | — |
| 2026-11-29 | v2026.10.05-a3aef4c, logic steps: none | cand-3112.txt after-logical | 23400ms | — | — | — |
```

Rule: cold closest to 30 s, then after-logical above 0 ms, then tightest rep
spread. Seed 3072 wins on the first. The driver prints medians only, and the
other two criteria did not need a tie-break.

## Rebuild

```
uv run examples/greatest-line/build_link.py --puzzle docs/research/2026-11-29-greatest-line-30s-hunt/chosen-3072.json --out <file>
```
