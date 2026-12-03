# Can main code read the app's built-in rules? (#1075)

**Yes, as solver components; no, as drawn elements.** Read from
`examples/_shared/vendor/bundle.claude.js` and the recorded app
(`examples/_shared/sudokumaker.har`, v2026.10.05).

## What main code gets

`registerCustomConstraint` (bundle 10101) hands main code `puzzle`, `sudoku`,
its own `input`, `helpers`, `env` and the component constructors. It gets no
list of the document's constraints, so it cannot see a drawn element or
another constraint's input.

It does see the components registered so far:
`puzzle.getConstraintComponentsAt(cellId)` (bundle 9331), a live set. Their
parameters are plain fields:

| Class | Fields |
|---|---|
| `RequiredDigitsComponent` (3234) | `values`, `cellIds` |
| `CountDigitsComponent` (5092) | `digits`, `counterCell`, `targetCells` |
| `CountDigitComponent` (5167) | no digit field; `getComponents()` returns the `CountDigitsComponent` it will become |

"So far" is list order. `setupPuzzle` (9348) sorts constraints by handler
priority and keeps list order within one; custom constraints, quadruples and
look-and-say cages all have priority 0. The app appends a new element to the
end of the list.

## There is no drawable Count Digits or Required Digits element

`ConstraintType` (bundle 9395 onward) has neither, and the recorded app's four
scripts bundle no preset custom constraint by either name. Both are component
classes. What registers them at setup:

- `RequiredDigitsComponent`: the quadruple handler (10828), the look-and-say
  cage handler (10662), and other built-in components, some only during the
  solve.
- `CountDigitsComponent`: only `CountDigitComponent`'s replacement and custom
  code. No built-in handler builds either.

`examples/count-digits-gac/takeover.test.mjs` runs both facts through the
bundle: a quadruple and a custom registration are upgraded from a constraint
listed below them, and not from one listed above.
