# What the app's full search runs, compared with AutoStep (#1022)

**Answer.** The two buttons hand the same `Solver` different logic. AutoStep
runs every logic step type, verbose. "Find all solutions and valid
candidates" runs with **no logic step types at all** by default, so between
branch points it has only naked singles, hidden singles and the components'
own `update` fixpoint. Olive Garden needs by-contradiction to finish without
guessing. The search therefore branches 222 202 times where AutoStep branches
none. The search does count a quiet step's progress as progress; the
reference entry that said otherwise was wrong and is corrected.

Read on 2026-11-29 from the recorded app v2026.10.05: the worker bundle
(`examples/_shared/vendor/bundle.claude.js`) and the main-thread bundle
(`assets/main-IgwNn95P.js` inside `examples/_shared/sudokumaker.har`).

## What each button sends

The main thread builds one worker per button. The `start` message carries
`strategy` and `verbose` from the solver object (`main-IgwNn95P.js`,
`Tx.initialize`).

| | AutoStep (`Mp`, `getLogicalSolver`) | Find all (`s6`, `getSolutionFinder`) |
|---|---|---|
| `verbose` | `true` (`super(e,t,!0)`) | `false` (`super(e,t,!1)`) |
| strategy store | `logicalSolverSettings` | `solverSettings` |
| default `stepTypes` | all 14: naked/hidden sets, pointing, X-wings, fishes, Y-wings, skyscrapers, by-contradiction, unorthodox sets, simple sums, consecutive sets, Kropki, unorthodox fishes, counting circles | `[]` |
| default `useRandomness` | `true` | `true` (the timing driver turns it off) |
| worker messages | `step`, repeated until no change | `findNext`, then `findAll` on the same iterator |

The two stores are separate settings in the UI. The finder's list is
Solver settings → Solutions finder → Advanced settings → "Logical steps to
try before brute-forcing". `makeDeterministic` (`examples/_shared/app-dom.mjs`)
opens that same panel but touches only the "Non-deterministic solve" toggle,
so every `just time` cold row has run with the list empty.

In the worker, `handleStartMessage` (`bundle.claude.js:11511`) hands the
list to `StandardLogicStepsGenerator` for a `"sudoku"` puzzle, Olive Garden
included, and to `CustomLogicStepsGenerator` (4841) for a `"custom"` one,
which first filters it to the nine types a custom puzzle allows.
`StandardLogicStepsGenerator.getLogicSteps` (4780) always puts
`NakedSingleLogicStep` and `HiddenSingleLogicStep` in front. An empty list
leaves exactly those two.

## What `findSolutions` does at each node

`Solver.findSolutions` (8364) runs `updateConstraintsAndValidate`, then loops
on `step()`. It returns on an invalid step, yields on a solved grid,
`continue`s while `stepResult.deductionResults` is truthy, and otherwise
branches on `BranchCellRanking.getBestCell()`.

`step()` (8398) sets `deductionResults` on every changed or failed result. It
takes the value from `getDeductionResultsForTransport`, which returns `[]` for
a quiet `ChangeApplier`. An empty array is truthy in JavaScript, so a quiet
step that changed something keeps the loop going exactly as a verbose one
does. Only `{ changed: false, valid: true }`, with no `deductionResults` key,
reaches the branch. The probe confirms it: the quiet all-steps run returned
146 empty-array results and branched zero times.

The verbose flag still changes what the built-in components check.
`HouseComponent.validate` looks for naked subsets among a house's cells only
when verbose is on (3118-3128). `DifferentDigitsComponent.validateDuringSolve`
returns the flag (3171). `setValueAtCell` stops at the first failure only when
verbose is off (8882, 8892). Olive Garden has house components, so the two
modes do not run identical logic on it. By-contradiction itself is not the
difference: its trial check applies the same naked singles either way
(`verboseNakedSingleCheck` 2348, `optimizedNakedSingleCheck` 2338). Custom
components can read the flag through `getSolverEnvironment()`;
`GreatestLineComponent.js` does not.

## Confirmed in Node

`probe.mjs` loads the bundle with `loadBundle` and sends the `start`,
`findNext` and `findAll` messages the app sends, varying only `stepTypes` and
`verbose`. `useRandomness` is off, as in `just time`. Board: #1014's Olive
Garden candidate link (grouped count). One run each, one core, 2026-11-29:

| config | step types | verbose | time | branch points | search nodes¹ | result |
|---|---|---|---|---|---|---|
| `autostep` | 14 | yes | 12.1 s | 0 | 9 246 | logic solves it |
| `find-all-all-steps-verbose` | 14 | yes | 12.3 s | 0 | 9 246 | 1 solution, finished |
| `find-all-all-steps` | 14 | no | 7.6 s | 0 | 6 772 | 1 solution, finished |
| `find-all-no-contradiction` | 13 | no | > 120 s | 15 152 by the cap | 32 443 | capped; first solution at 92.9 s |
| `find-all-default` (the app's) | 0 | no | 292.9 s | 222 202 | 481 936 | 1 solution, finished; first at 26.6 s |

¹ `SolverState.clone` calls (`loadBundle`'s `countNodes`). By-contradiction
clones a state per trial, so the logic-only rows count trials, not branches.

The default row is the app's cold search. Its 293 s in Node sits at the
driver's 300 s wait, which the browser misses on every rep. The all-steps
quiet row finishes in 7.6 s without one branch. By-contradiction carries the
difference: without it, the other thirteen step types still branch.

```
node docs/research/2026-11-29-app-search-vs-autostep/probe.mjs <link_file> <config> [cap_seconds]
```

## What this means for cold-search times

- The cold row (`just time`, "Find all") measures a search whose only logic
  is singles plus each component's `update`. A component deduction is the
  only logic that search has beyond singles, so it pays off there directly.
  An app logic step (sets, fishes, by-contradiction) cannot help the cold row
  under the app's default settings.
- A board that AutoStep finishes can still need a large search, because
  AutoStep's lead comes from by-contradiction, which the search never runs by
  default. A fast after-logical row says nothing about the cold row.
- The timing driver should state the setting it runs under: "Logical steps
  to try before brute-forcing" = none (the app default). A player who turns
  those steps on gets a different, here 38× faster, search.
- The Node search harness does not run the app's search.
  `bundle-solve-lib.mjs` `solveDocument` sends every step type, so a Node solve
  time can be far below the app's cold time for the same board.
