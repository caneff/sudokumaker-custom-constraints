// IndexLinesComponent on hand-built states, each with a known answer worked
// out from the rule, never from the component: the digit in cell i is the
// position of digit i, so a line's digits form an involution of 1..L.
//
//   node examples/index-lines/index-lines.test.mjs

import assert from 'assert'
import { loadBundle } from '../_shared/bundle-load.mjs'
import { construct, fixpoint, installGlobals, makeIo, makePuzzle } from '../_shared/harness-lib.mjs'

const { load } = makeIo(import.meta.dirname)
const mod = load('IndexLinesComponent.js')

// Run the component to a fixpoint on `cands` (one candidate list per line
// cell, the line's cells being 0..L-1 in line order) and return the puzzle.
function run (cands, digits = [1, 9]) {
  installGlobals(...digits)
  const line = cands.map((_, i) => i)
  const truth = Object.fromEntries(line.map(c => [c, 0]))
  const p = makePuzzle(truth, c => cands[c])
  fixpoint(mod, construct(mod, 'index line', line), p)
  return p
}
const after = p => [...p._cand.keys()].map(c => [...p._cand.get(c)].sort((a, b) => a - b))
const digitsOf = mask => Array.from({ length: 30 }, (_, d) => d).filter(d => mask & (1 << d))

// The catalog's composition (catalog-backend.txt) on `cands`, run by the
// solver bundle itself: per line a ConsecutiveDigitsSet, a
// PredefinedCandidates of 1..L and one Index per cell, each initialized and
// then propagated to the solver's own fixpoint, on a 9x9 board with no other
// rule. Returns whether a step failed and each cell's candidates after.
const { exposed: bundle } = loadBundle({ expose: ['SolverState', 'setPuzzleSpec', 'SudokuDigitSet', 'ConsecutiveDigitsSetComponent', 'PredefinedCandidatesComponent', 'IndexComponent'] })
function runCatalog (cands) {
  bundle.setPuzzleSpec({ size: { width: 9, height: 9 }, minDigit: 1, maxDigit: 9, type: 'sudoku' })
  const state = bundle.SolverState.create()
  const line = cands.map((_, i) => i)
  cands.forEach((ds, c) => state.filterCandidatesAtCell(ds.reduce((m, d) => m | (1 << d), 0), c))
  const parts = [
    new bundle.ConsecutiveDigitsSetComponent('index line', line),
    new bundle.PredefinedCandidatesComponent('index line', bundle.SudokuDigitSet.from(line.map(i => i + 1)), line),
    ...line.map(i => new bundle.IndexComponent('index line', i + 1, i, line))
  ]
  for (const part of parts) state.addConstraintComponent(part)
  const results = parts.flatMap(part => [...state.initializeComponent(part)])
  results.push(state.updateConstraintsAndValidate())
  return { failed: results.some(r => r.type === 'failed'), after: line.map(c => digitsOf(state.cells[c].candidates)) }
}

// The witness from the prior-art note: every pair is symmetric, no digit has
// one position left and no cell is placed. The candidates describe the two
// 3-cycles, and no involution of 1..3 fits: an odd line needs a fixed point
// and every cell has lost its own position. The component kills it; the
// catalog's composition, in the solver bundle, neither prunes it nor fails.
{
  const witness = [[2, 3], [1, 3], [1, 2]]
  const p = run(witness)
  assert.ok(p.isDead(), `the 3-cycle witness lives: ${JSON.stringify(after(p))}`)
  assert.deepStrictEqual(runCatalog(witness), { failed: false, after: witness }, 'the catalog composition on the witness')
}

// The catalog composition is live on the same harness: with c1 = 3, the
// Index components with indexers c2 and c4 each drop position 1, since c1
// holds neither 2 nor 4. The component goes further on this state (below).
assert.deepStrictEqual(runCatalog([[3], [1, 2, 3, 4], [1, 2, 3, 4], [1, 2, 3, 4]]),
  { failed: false, after: [[3], [2, 3, 4], [1, 2, 3, 4], [2, 3, 4]] }, 'the catalog composition prunes a control state')

// The involutions of 1..4 with c1 = 3 are 3214 and 3412, so c2 and c4 keep
// {2, 4} each and c3 is 1. Digits outside 1..L go from every cell.
{
  const p = run([[3], [1, 2, 3, 4, 5, 9], [1, 2, 3, 4, 7], [1, 2, 3, 4, 8]])
  assert.ok(!p.isDead())
  assert.deepStrictEqual(after(p), [[3], [2, 4], [1], [2, 4]])
}

// An open line of 5 keeps every digit of 1..5 in every cell: each pair (i, j)
// is the swap in some involution, and each cell is a fixed point in another.
{
  const open = Array.from({ length: 5 }, () => [1, 2, 3, 4, 5, 6, 7, 8, 9])
  assert.deepStrictEqual(after(run(open)), Array.from({ length: 5 }, () => [1, 2, 3, 4, 5]))
}

// One digit range that starts at 0: 0 is no position, so it goes.
assert.deepStrictEqual(after(run([[0, 1, 2], [0, 1, 2]], [0, 8])), [[1, 2], [1, 2]])

// validate judges a full line only: an involution passes, a permutation that
// is not one fails, and an open line passes.
{
  installGlobals(1, 9)
  const line = [0, 1, 2, 3]
  const inst = construct(mod, 'index line', line)
  const filled = digits => makePuzzle(Object.fromEntries(digits.map((d, c) => [c, d])), (c, v) => [v])
  assert.strictEqual(mod.validate(inst, filled([3, 2, 1, 4])), true, '3214')
  assert.strictEqual(mod.validate(inst, filled([2, 1, 4, 3])), true, '2143')
  assert.strictEqual(mod.validate(inst, filled([2, 3, 4, 1])), false, '2341 is a 4-cycle')
  assert.strictEqual(mod.validate(inst, filled([1, 2, 3, 5])), false, '5 is past the line')
  const open = makePuzzle({ 0: 2, 1: 1, 2: 3, 3: 4 }, (c, v) => (c === 0 ? [2, 3] : [v]))
  assert.strictEqual(mod.validate(inst, open), true, 'an open line')
}

// The rank component removes no candidate. It stays while its cell is open
// and drops itself once the cell is placed, so a line's cells carry one
// component fewer per placed cell.
{
  installGlobals(1, 9)
  const rank = load('IndexLineRankComponent.js')
  const line = [0, 1, 2]
  const inst = construct(rank, 'index line', line, 1)
  const changes = placed => {
    const puzzle = { getValue: c => (placed.includes(c) ? 2 : undefined), removeComponent: () => 'remove itself' }
    return [...rank.update(inst, puzzle)]
  }
  assert.deepStrictEqual(rank.getAffectedCells(line, 1), line, 'it counts on every cell of the line')
  assert.deepStrictEqual(changes([0, 2]), [], 'its own cell is open')
  assert.deepStrictEqual(changes([1]), ['remove itself'], 'its own cell is placed')
}

console.log('PASS')
