// IndexLinesComponent on hand-built states, each with a known answer worked
// out from the rule, never from the component: the digit in cell i is the
// position of digit i, so a line's digits form an involution of 1..L.
//
//   node examples/index-lines/index-lines.test.mjs

import assert from 'assert'
import { construct, fixpoint, installGlobals, makeIo, makePuzzle, patchSource } from '../_shared/harness-lib.mjs'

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

// The witness from the prior-art note: every pair is symmetric, no digit has
// one position left and no cell is placed, so the catalog's IndexComponents
// fire nowhere. The candidates describe the two 3-cycles, and no involution
// of 1..3 fits: an odd line needs a fixed point and every cell has lost its
// own position.
{
  const p = run([[2, 3], [1, 3], [1, 2]])
  assert.ok(p.isDead(), `the 3-cycle witness lives: ${JSON.stringify(after(p))}`)
  // The pair rule, the long-line pass and the catalog composition's strength,
  // leaves the witness as it was.
  const pairOnly = load('IndexLinesComponent.js', [], src => patchSource(src, 'const EXACT_MAX_CELLS = 16', 'const EXACT_MAX_CELLS = 0'))
  installGlobals(1, 9)
  const q = makePuzzle({ 0: 0, 1: 0, 2: 0 }, c => [[2, 3], [1, 3], [1, 2]][c])
  fixpoint(pairOnly, construct(pairOnly, 'index line', [0, 1, 2]), q)
  assert.ok(!q.isDead())
  assert.deepStrictEqual(after(q), [[2, 3], [1, 3], [1, 2]])
}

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

console.log('PASS')
