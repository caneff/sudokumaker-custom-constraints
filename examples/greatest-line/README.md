# Greatest Line

Rules text: "Normal sudoku rules apply. Along each line, exactly one cell is
greater than the sum of any two other cells on that line. Which cell this is
must be determined."

The rule, invented by Dorlir (Prof.Dori on Logic Masters Deutschland), reads
G > (largest other cell + second-largest other cell) for the line's greatest
cell G. On a line of 3 or more cells "exactly one" follows from that, so the
component checks nothing else. Spec: #1002.

This example has no board of its own yet (`boardless = true` in
`example.toml`, `docs/example-layout.md`): the shipped board and the LMD
timing fixtures are later tickets of #1002.

## The component

`GreatestLineComponent.js` takes one custom-constraint group per line, its
cells in any order. Lines are bare (`docs/line-contract.md`): digits repeat
wherever sudoku allows, and two line cells must differ only where the solver
says they see each other, asked pairwise from `update` and latched. The digit
range comes from `helpers.digits`.

- **Exact support.** For each G and value, the other cells are filled in line
  order, each capped at G - 1 - (the largest other value placed so far), with
  seen cells kept distinct. A candidate stays only if some legal filling uses
  it. The header holds the soundness argument.
- **Long-line fallback.** Above `ENUMERATE_MAX_CELLS` cells (8) the component
  uses a min/max check on the candidates that ignores which cells see each
  other. The threshold's measurement is in `OPTIMIZATION_LOG.md`.
- **`validate`.** A full line is valid when some cell beats the sum of the two
  largest other cells.
- A group of fewer than 3 cells is an authoring slip: the component logs a
  warning and prunes nothing. A cell with no candidates left means the board
  has already failed, and `update` returns without pruning.

## Files

| File | What it is |
|---|---|
| `GreatestLineComponent.js` | The component: the paste target. |
| `fixture.mjs` | The rule on a full line, written from the rules text, and a random legal line, for the harnesses. |
| `greatest-line.test.mjs` | One hand-worked case each: `validate`, the short-group warning, the empty cell, and the enumeration witness (a 3-cell line in a box drops G's 3, which the min/max check keeps). |
| `soundness-harness.mjs` | The soundness fuzz: bare lines, lines crossing boxes, lines inside one house, lengths 3 to past the threshold, digit ranges 1-9, 1-6, 0-8, 1-16 and 1-29. Also exact support against brute force on short lines, and `validate`/`update` agreement on filled lines. |
| `update-strength.test.mjs` | The never-weaker fuzz against `.golden/GreatestLineComponent.floor.js`, the first version frozen. |
| `OPTIMIZATION_LOG.md` | Every speed attempt, and the threshold measurement. |

## Run

```
node examples/greatest-line/greatest-line.test.mjs
node examples/greatest-line/soundness-harness.mjs
node examples/greatest-line/update-strength.test.mjs
```
