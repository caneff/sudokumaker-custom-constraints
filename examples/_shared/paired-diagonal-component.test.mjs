// The paired diagonal clue component and its main code (spec #1043, #1046):
// what `update` removes on a pair whose roles are forced, under the exact
// method and under the bounds fallback, and how main code pairs groups by
// value. Soundness on random states is soundness-harness.mjs. Run:
//   node examples/_shared/paired-diagonal-component.test.mjs

import assert from 'assert'
import { construct, installGlobals, makeIo, makePuzzle, patchSource, runUpdate } from './harness-lib.mjs'
import { mockRegistrar, runBackend } from './backend-runner.mjs'

const here = import.meta.dirname
const io = makeIo(here)
const exact = io.load('PairedDiagonalComponent.js')
// The cap at 1, so a two-cell diagonal is over it and takes the bounds.
const CAP = /^const EXACT_LENGTH_CAP = \d+$/m
const bounds = io.load('PairedDiagonalComponent.js', [], src => patchSource(src, CAP, 'const EXACT_LENGTH_CAP = 1'))

// One update of a pair on cells seeded with `cands` (cell -> candidate array).
// Returns each cell's candidates, sorted, or 'stop'.
function run (mod, cands, clueA, cellsA, clueB, cellsB) {
  const p = makePuzzle(Object.fromEntries(Object.keys(cands).map(c => [c, 0])), c => cands[c])
  const inst = construct(mod, 'pair', clueA, cellsA, clueB, cellsB)
  runUpdate(mod, inst, p)
  if (p.stopMessage() !== null) return 'stop'
  return Object.fromEntries([...p._cand].map(([c, s]) => [c, [...s].sort((a, b) => a - b)]))
}
const range = (lo, hi) => Array.from({ length: hi - lo + 1 }, (_, i) => lo + i)

installGlobals(1, 12)

// B holds 2: one 2 and no sum of 12, so B is the look-and-say clue and A the
// little killer. A's (2, 10) sums to 12 but also holds one 2, so it is both
// readings and out; (3, 9) is the only filling left.
const forced = { 0: [2, 3], 1: [9, 10], 5: [2] }
assert.deepStrictEqual(run(exact, forced, '12', [0, 1], '12', [5]), { 0: [3], 1: [9], 5: [2] })
// The bounds see only the sum: 2 + 10 and 3 + 9 both reach 12.
assert.deepStrictEqual(run(bounds, forced, '12', [0, 1], '12', [5]), forced)

// Under the bounds, two cells of 1-9 summing to 12 rule out 1 and 2.
installGlobals(1, 9)
assert.deepStrictEqual(run(bounds, { 0: range(1, 9), 1: range(1, 9), 5: [2] }, '12', [0, 1], '12', [5]),
  { 0: range(3, 9), 1: range(3, 9), 5: [2] })

// Either way round: the forced clue may be A.
assert.deepStrictEqual(run(exact, { 0: range(1, 9), 1: range(1, 9), 5: [2] }, '12', [5], '12', [0, 1]),
  { 0: range(3, 9), 1: range(3, 9), 5: [2] })

// Neither case alive: both diagonals hold one 2 and sum short of 12.
assert.strictEqual(run(exact, { 0: [2], 5: [2] }, '12', [0], '12', [5]), 'stop')

// The two diagonals of one pair cross at cell 4. A = [0, 4], B = [4, 8], 0 = 9.
// A the sum: 4 = 3. B look-and-say alone keeps 8 at 2 or 9 (4 = 2, 8 = 9 holds
// one 2 and sums to 11), but with 4 = 3 only 8 = 2 holds a 2. A look-and-say
// wants 4 = 2 and B the sum then wants 8 = 10: that case is dead. So the
// crossing leaves 4 = 3 and takes 9 from cell 8.
installGlobals(1, 9)
assert.deepStrictEqual(run(exact, { 0: [9], 4: range(1, 9), 8: [2, 9] }, '12', [0, 4], '12', [4, 8]),
  { 0: [9], 4: [3], 8: [2] })

// validate: judges only a filled pair, by the pair reading.
{
  const filled = (vals, inst) => exact.validate(inst, makePuzzle(vals, (c, v) => [v]))
  const inst = construct(exact, 'pair', '12', [0, 1], '12', [5])
  assert.strictEqual(filled({ 0: 3, 1: 9, 5: 2 }, inst), true)
  assert.strictEqual(filled({ 0: 2, 1: 10, 5: 2 }, inst), false)
  const open = makePuzzle({ 0: 2, 1: 10, 5: 2 }, (c, v) => (c === 1 ? [9, 10] : [v]))
  assert.strictEqual(exact.validate(inst, open), true, 'an open cell is not judged')
}

// Main code: one component per pair of groups sharing a value.
const MAIN = io.read('paired-diagonal-main.js')
{
  const puzzle = mockRegistrar()
  const groups = [
    { value: '12', cells: [0, 10, 20] },
    { value: '7', cells: [8, 16] },
    { value: '12', cells: [5] },
    { value: '7', cells: [72, 64, 56] }
  ]
  runBackend(MAIN, { puzzle, helpers: {}, input: { groups } })
  assert.deepStrictEqual(puzzle.registered.map(c => [c.ctor, ...c.args.slice(1)]), [
    ['PairedDiagonalComponent', '12', [0, 10, 20], '12', [5]],
    ['PairedDiagonalComponent', '7', [8, 16], '7', [72, 64, 56]]
  ])
}
// A value on one clue, or on three, is no pair.
for (const groups of [[{ value: '5', cells: [0] }], Array(3).fill({ value: '5', cells: [0] })]) {
  assert.throws(() => runBackend(MAIN, { puzzle: mockRegistrar(), helpers: {}, input: { groups } }), RangeError)
}

console.log('paired-diagonal-component.test.mjs: ok')
