# Paired diagonal clues — optimization log

`PairedDiagonalComponent.js` is a shared file (`examples/_shared/`), written for
spec #1043 (#1046). This example registers it once per pair of clues on a plain
9x9. The one tuning knob is `EXACT_LENGTH_CAP`, the diagonal length above which
the component drops from the exact sweep to bounds; the rows that set it are in
the README's `## Timing`.

| Variant | Kept / rejected | Numbers | Commit |
|---|---|---|---|
| `EXACT_LENGTH_CAP` 9 (every diagonal exact) | rejected | cold 2000 to 2400 ms, after-logical 1200 to 1500 ms | #1047 |
| `EXACT_LENGTH_CAP` 6 | kept | cold 500 ms (0.25x), after-logical 400 ms (0.33x) | #1047 |
| `EXACT_LENGTH_CAP` 5, 4 | rejected, tied with 6 | cold 600 ms, after-logical 400 ms (both) | #1047 |
| `EXACT_LENGTH_CAP` 3 | rejected | cold 900 ms, after-logical 800 ms | #1047 |
| `EXACT_LENGTH_CAP` 2, 0 | rejected | cold 700 / 800 ms, after-logical 600 / 700 ms | #1047 |
| Tabulated sweep, support cache, idle skip, one-role crossing re-sweep, at cap 6 | kept | cold 500 ms (1.00x), after-logical 300 ms (0.75x) | #1055 |
| `EXACT_LENGTH_CAP` 7, 8, 9 on the #1055 sweep | rejected | cold 1.00x / 1.20x / 1.80x, after-logical 1.00x / 1.25x / 1.25x | #1055 |
