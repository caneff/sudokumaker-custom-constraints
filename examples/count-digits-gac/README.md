# count-digits-gac

Two pruning replacements for built-in rules, and the harness that holds them
sound. Both ship inside shared puzzle links, so they live here, where the
linter and `just soundness` look, and not under `docs/research/`.

This example has no board of its own (`boardless = true` in `example.toml`,
`docs/example-layout.md`): the links that ship the components are built by
the `build_*.py` files here into the board directories below, and the
measurements sit in `docs/research/count-digits-gac/` and
`docs/research/required-digits-gac/`. The boards' gen files, backends and links
live here, not in research, because the builders and their tests load them
(#659).

## Files

| File | What it is |
|---|---|
| `CountDigitsGacComponent.js` | `CountDigitsComponent(name, digits, counterCell, targetCells)` with the pruning the built-in lacks. The header holds the rule and the soundness argument. |
| `RequiredDigitsGacComponent.js` | `RequiredDigitsComponent(name, values, cells)` at full strength (Hall's condition on the digit side). |
| `BuiltinCountDigitsComponent.js` | The built-in CountDigits rule, ported from the bundle body, for the strength comparison. Not for use in a puzzle. |
| `board_kit.py` | The steps every board builder shares: the solution-grid draw, the carve loop (carve order, and the carve-on-timeout policy), search, the givens a gen implies and the document skeleton. A builder keeps only its rule. |
| `count_board.py` | What the count-digits boards share beyond the kit: the rule's CP-SAT model, the demo backend, and the drawn-group helpers. |
| `build_count_digits_demo.py`, `build_count_digits_selfcount.py`, `build_sparse_count_digits.py`, `build_sparse_required_digits.py` | One board builder each. None imports another (`board_kit.test.py` checks it). Each writes its links into its own board directory. |
| `demo/`, `demo-counter-outside/`, `self-count/`, `sparse/`, `required-digits/`, `required-digits/sparse/` | One board directory each: its gen JSON, its backend and its committed links, which the builder's test rebuilds byte for byte and `check_layout` gates like any example link. `PUZZLE_LINK.txt` carries the candidate component, `PUZZLE_LINK_original.txt` the baseline it is timed against (the built-in rule; on `self-count/`, the pre-#578 component, kept in its `original/`). |
| `takeover/main-takeover.js` | The main code of the custom constraint a setter adds to their own board (below). |
| `build_takeover.py` | Builds the takeover's boards: `takeover/PUZZLE_LINK.txt` (`sparse/`'s board with the built-in rules plus the takeover) and `takeover/quadruples/` (gen and both links). |
| `takeover.test.mjs` | The takeover run by the app's own solver bundle: what it upgrades, what it leaves, and each committed board's one solution. |
| `build_required_digits.py` | Not a board of its own: takes the core outside-sudoku link and swaps in the required-digits wrapper, for timing. |
| `build_link.py` | The command every example answers: `--refresh` rebuilds `required-digits/`'s two links, the only ones that embed a shared backend (outside-sudoku's frame backends), through `build_required_digits.py`; `--component` swaps a candidate into `required-digits/PUZZLE_LINK.txt` or `--board`. |
| `count-digits.test.mjs` | One hand-worked case per CountDigits deduction, both stop paths and `validate`. |
| `soundness-harness.mjs` | The entry `just soundness` runs: both components below, one verdict. |
| `count-digits-soundness.mjs` | CountDigits: soundness, the built-in's `validate` against the pruning, and completeness against a brute-force oracle. |
| `required-digits-soundness.mjs` | RequiredDigits: soundness, strength against the built-in's `update`, and no more than a brute-force oracle removes. |

`RequiredDigitsGacComponent.js` takes its single-bit helpers from
`examples/_shared/bit-helpers.js` by `// #include`, the file
`HouseGacComponent.js` shares with it.

## Stronger count and required digits (the takeover)

A custom constraint that draws nothing. Its main code
(`takeover/main-takeover.js`) finds the app's own CountDigits and
RequiredDigits rules already on the board and registers the components above
over the same cells. Its component boxes hold `CountDigitsGacComponent` and
`RequiredDigitsGacComponent`. To use it, open `takeover/quadruples/PUZZLE_LINK.txt`
and copy the "Stronger count and required digits" constraint to your puzzle.
The combiner (`tools/combiner/`) ends every board it builds with it.

| On the board | Upgraded |
|---|---|
| quadruples, look-and-say cages (their required digits) | yes |
| a custom constraint building `RequiredDigitsComponent`, `CountDigitsComponent` or `CountDigitComponent` | yes |
| a rule listed **below** the takeover in the Elements panel | no |
| a rule another component builds during the solve (a counting circle's required digits) | no |
| a group the stronger component refuses (over 24 cells, say) | no; the console names it |

**Keep it last in the Elements list.** Main code runs once, in list order. An
element added afterwards lands below it.

The app has no Count Digits or Required Digits element to draw: both are
solver components.
`docs/research/2026-12-03-main-code-reads-built-in-rules.md` has what main code
can and cannot read.

### Timing

Link vs link (`just time-link <without> <with>`, `docs/real-app-timing.md`),
since no component changed: the same board without and with the takeover.
2026-12-03, v2026.10.05-a3aef4c, logic steps: none, 3 reps, non-deterministic
solve off.

| board | mode | without | with | ratio |
|---|---|---|---|---|
| `sparse/` (count digits) | cold | 6000ms | 300ms | 0.05 |
| `sparse/` (count digits) | after-logical | 2900ms | 300ms | 0.10 |
| `takeover/quadruples/` | cold | 1400ms | 900ms | 0.64 |
| `takeover/quadruples/` | after-logical | 0ms | 0ms | — |

## Run

```
node examples/count-digits-gac/soundness-harness.mjs
node examples/count-digits-gac/count-digits.test.mjs
node examples/count-digits-gac/takeover.test.mjs
```

These fail the run: a removed true value, a `validate` that rejects the true
solution, a RequiredDigits candidate the built-in removes and the component
keeps, a RequiredDigits removal the oracle does not make, a CountDigits
removal the oracle does not make, and a CountDigits candidate the oracle
removes that an `exact` shape keeps. The CountDigits comparison with the
built-in's `validate` only reports a count.

## Timing

`just time` needs a shipped board and this example has none; the timing rows
for both components are in `docs/research/count-digits-gac/README.md` and
`docs/research/required-digits-gac/README.md`.
