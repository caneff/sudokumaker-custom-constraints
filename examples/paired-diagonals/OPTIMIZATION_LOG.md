# Paired diagonal clues — optimization log

`PairedDiagonalComponent.js` is a shared file (`examples/_shared/`), written for
spec #1043 (#1046). This example registers it once per pair of clues on a plain
9x9. The one tuning knob is `EXACT_LENGTH_CAP`, the diagonal length above which
the component drops from the exact walk to bounds; the rows that set it are in
the README's `## Timing`.

| Variant | Kept / rejected | Numbers | Commit |
|---|---|---|---|
| `EXACT_LENGTH_CAP` 9 (every diagonal exact) | rejected | cold 3400 ms, after-logical 1100 ms | #1047 |
| `EXACT_LENGTH_CAP` 6, 5 | rejected | cold 1300 / 1000 ms, after-logical 400 / 400 ms | #1047 |
| `EXACT_LENGTH_CAP` 4 | kept | cold 800 ms (0.24x), after-logical 300 ms (0.27x) | #1047 |
| `EXACT_LENGTH_CAP` 3 | rejected | cold 1000 ms, after-logical 300 ms | #1047 |
| `EXACT_LENGTH_CAP` 2, 0 | rejected | cold 2200 / 2300 ms, after-logical 800 / 800 ms | #1047 |
