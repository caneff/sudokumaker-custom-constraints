// One hand-worked case per behaviour: `validate` on a full line, the
// short-group warning, the empty-cell return, the enumeration witness the
// min/max check misses, the house witness, and main.js's whole-board watch.
// Run: node examples/greatest-line/greatest-line.test.mjs

import assert from 'assert'
import { join } from 'path'
import { construct, installGlobals, makeIo, makePuzzle, fixpoint, patchSource } from '../_shared/harness-lib.mjs'
import { runBackend } from '../_shared/backend-runner.mjs'
import { assembleSource } from '../_shared/include.mjs'

const HERE = import.meta.dirname
const { load } = makeIo(HERE)
const mod = load('GreatestLineComponent.js')
installGlobals(1, 9)

const filled = (digits, opts) => {
  const truth = {}
  digits.forEach((d, i) => { truth[i] = d })
  return makePuzzle(truth, (c, v) => [v], opts)
}
const lineOf = n => Array.from({ length: n }, (_, i) => i)
const accepts = digits => mod.validate(construct(mod, 'greatest-line', lineOf(digits.length)), filled(digits))

// validate: 9 > 4 + 3 holds; 9 > 5 + 4 does not (equal is not greater), and no
// other cell is larger. Repeats are legal on a bare line: 7 > 3 + 3.
assert.strictEqual(accepts([3, 9, 4]), true, '9 beats 4 + 3')
assert.strictEqual(accepts([5, 9, 4]), false, '9 does not beat 5 + 4')
assert.strictEqual(accepts([3, 7, 3, 1]), true, '7 beats 3 + 3, repeats allowed')
assert.strictEqual(accepts([2, 2, 2]), false, 'no cell beats the other two')
assert.strictEqual(accepts([1, 2, 3, 8, 4]), true, '8 beats 4 + 3, G anywhere on the line')

// validate on a line with an open cell is not a verdict yet.
{
  const inst = construct(mod, 'greatest-line', [0, 1, 2])
  const p = makePuzzle({ 0: 5, 1: 9, 2: 4 }, (c, v) => (c === 0 ? [5, 6] : [v]))
  assert.strictEqual(mod.validate(inst, p), true, 'an unfilled line is not rejected')
}

// A 2-cell group is an authoring slip: it warns and prunes nothing.
{
  const warned = []
  const warn = console.warn
  console.warn = (...args) => warned.push(args.join(' '))
  try {
    const inst = construct(mod, 'greatest-line', [0, 1])
    const p = makePuzzle({ 0: 1, 1: 1 }, () => [1, 2, 3])
    fixpoint(mod, inst, p)
    assert.deepStrictEqual([...p._cand.get(0)], [1, 2, 3], 'a 2-cell group prunes nothing')
    assert.deepStrictEqual([...p._cand.get(1)], [1, 2, 3], 'a 2-cell group prunes nothing')
    assert.ok(warned.some(w => /3 cells/.test(w)), `a 2-cell group warns: ${JSON.stringify(warned)}`)
    assert.strictEqual(mod.validate(inst, filled([1, 1])), true, 'a 2-cell group has no rule to break')
  } finally {
    console.warn = warn
  }
}

// An empty cell means the board has already failed: return without pruning.
{
  const inst = construct(mod, 'greatest-line', [0, 1, 2])
  const p = makePuzzle({ 0: 1, 1: 1, 2: 1 }, c => (c === 2 ? [1] : [1, 2, 3, 4, 5, 6, 7, 8, 9]))
  p._cand.get(2).clear()
  const changes = [...mod.update(inst, p)]
  assert.strictEqual(changes.length, 0, 'no change on a line with an empty cell')
}

// The enumeration witness. A 3-cell line inside one box: cells 1 and 2 hold
// 1 or 2, so cell 0 is G. The min/max check ignores that the two cells see
// each other and lets them both be 1, so G could be 3. They must differ, so
// they sum to 3 and G is at least 4.
function witness (m) {
  const inst = construct(m, 'greatest-line', [0, 1, 2])
  const p = makePuzzle({ 0: 9, 1: 1, 2: 2 }, c => (c === 0 ? [1, 2, 3, 4, 5, 6, 7, 8, 9] : [1, 2]), { houses: [[0, 1, 2]] })
  fixpoint(m, inst, p)
  return [...p._cand.get(0)].sort((a, b) => a - b)
}
assert.deepStrictEqual(witness(mod), [4, 5, 6, 7, 8, 9], 'G loses every digit below 4 in a box')
// The fallback alone (cutoff 0) keeps 3: the case the enumeration exists for.
const fallback = load('GreatestLineComponent.js', [], src => patchSource(src, /^const ENUMERATE_MAX_CELLS = .*$/m, 'const ENUMERATE_MAX_CELLS = [[Infinity, 0]]'))
assert.deepStrictEqual(witness(fallback), [3, 4, 5, 6, 7, 8, 9], 'the min/max check keeps 3')

// The same line bare (cells 1 and 2 see nothing): 1 + 1 < 3 is legal, so 3 stays.
{
  const inst = construct(mod, 'greatest-line', [0, 1, 2])
  const p = makePuzzle({ 0: 9, 1: 1, 2: 2 }, c => (c === 0 ? [1, 2, 3, 4, 5, 6, 7, 8, 9] : [1, 2]))
  fixpoint(mod, inst, p)
  assert.deepStrictEqual([...p._cand.get(0)].sort((a, b) => a - b), [3, 4, 5, 6, 7, 8, 9], 'a bare line may repeat 1')
}

// The house witness (#1007). Row 0..8 is a full house; the line 0,1,2 sits in
// it. Cells 1 and 2 hold 1-4, so cell 0 is the line's one high digit (5-9).
// The row needs all five high digits, so cells 3..8 hold the other four.
// Cells 7 and 8 hold only 3 or 4, which leaves exactly cells 3..6 to take
// them: each loses 1-4.
function houseWitness (m, cand) {
  const row = [0, 1, 2, 3, 4, 5, 6, 7, 8]
  const truth = { 0: 9, 1: 1, 2: 2, 3: 5, 4: 6, 5: 7, 6: 8, 7: 3, 8: 4 }
  const p = makePuzzle(truth, c => cand[c] ?? [1, 2, 3, 4, 5, 6, 7, 8, 9], { houses: [row] })
  const inst = construct(m, 'greatest-line', [0, 1, 2], row)
  fixpoint(m, inst, p)
  return p
}
{
  const cand = { 1: [1, 2, 3, 4], 2: [1, 2, 3, 4], 7: [3, 4], 8: [3, 4] }
  const p = houseWitness(mod, cand)
  for (const c of [3, 4, 5, 6]) {
    assert.deepStrictEqual([...p._cand.get(c)].sort((a, b) => a - b), [5, 6, 7, 8, 9], `cell ${c} must be high`)
  }
  assert.ok(!p.isDead(), 'the witness board is live')
  // One fewer cell able to go high: the row cannot hold its five high digits.
  const dead = houseWitness(mod, { ...cand, 6: [1, 2, 3, 4] })
  assert.ok(dead.isDead(), 'three free cells for four high digits fails the branch')
}

// main.js hands every component the whole board to watch, so the house step
// reruns when a cell off the line changes: the line is the component's cells,
// and its affected cells are every cell of the board.
{
  const registered = []
  const puzzle = { width: 9, height: 9, addConstraintComponent: c => registered.push(c) }
  const groups = [{ cells: [0, 1, 2] }, { cells: [40, 41, 49, 50] }]
  const helpers = { naming: { getCageName: (kind, cells) => `${kind} ${cells[0]}` } }
  runBackend(assembleSource(join(HERE, 'main.js')), { puzzle, helpers, input: { groups } })
  assert.strictEqual(registered.length, 2, 'one component per group')
  const board = Array.from({ length: 81 }, (_, i) => i)
  registered.forEach(({ args: [, line, watch] }, i) => {
    assert.deepStrictEqual(line, groups[i].cells, `group ${i}: its cells are the line`)
    assert.deepStrictEqual([...mod.getAffectedCells(line, watch)].sort((a, b) => a - b), board, `group ${i}: watches the whole board`)
  })
}

console.log('PASS')
