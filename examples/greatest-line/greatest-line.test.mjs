// One hand-worked case per behaviour: `validate` on a full line, the
// short-group warning, the empty-cell return, the enumeration witness the
// min/max check misses, the house witness, and main.js's whole-board watch.
// Run: node examples/greatest-line/greatest-line.test.mjs

import assert from 'assert'
import { join } from 'path'
import { construct, installGlobals, makeIo, makePuzzle, fixpoint, fixpointAll, patchSource } from '../_shared/harness-lib.mjs'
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

// The required digits (#1017). Cells 0 and 1 see each other and hold 6, 7 or
// 9; cell 2 sees neither and holds 1. G is cell 0 or 1 and must beat the
// other plus 1, so the pair is 9 with 6 or 7: every filling holds a 9 and a
// 1. The 1 is placed, so the line records only the 9, over its cells, by
// replacing itself with a copy that remembers it, and the copy records
// nothing more.
function required (cand, houses) {
  const truth = { 0: 9, 1: 6, 2: 1 }
  const p = makePuzzle(truth, c => cand[c], { houses })
  const part = { mod, inst: construct(mod, 'greatest-line', [0, 1, 2]) }
  fixpointAll([part], p)
  return { p, part }
}
{
  const { p, part } = required({ 0: [6, 7, 9], 1: [6, 7, 9], 2: [1] }, [[0, 1]])
  assert.deepStrictEqual(p.requiredRecords(), [{ values: [9], cells: [0, 1, 2] }], 'the line must hold a 9')
  assert.deepStrictEqual([0, 1].map(c => [...p._cand.get(c)].sort((a, b) => a - b)), [[6, 7, 9], [6, 7, 9]], 'and prunes nothing')
  assert.strictEqual(part.inst.name, 'greatest-line', 'the copy keeps the line\'s name')
  // Bare, the pair may repeat, but a repeated 6, 7 or 9 leaves no cell above
  // the other two, so every filling still holds a 9.
  const bare = required({ 0: [6, 7, 9], 1: [6, 7, 9], 2: [1] }, [])
  assert.deepStrictEqual(bare.p.requiredRecords(), [{ values: [9], cells: [0, 1, 2] }], 'a bare line must hold a 9 too')
  // Cell 2 open at 1 or 2: 9 > 7 + 1 and 9 > 6 + 2 both hold, so the 1 is
  // not needed, and the 9 still is.
  const open = required({ 0: [6, 7, 9], 1: [6, 7, 9], 2: [1, 2] }, [[0, 1]])
  assert.deepStrictEqual(open.p.requiredRecords(), [{ values: [9], cells: [0, 1, 2] }], 'only the 9 when cell 2 is open')
}
// The required digits need not be G's. In one house, cells 1 and 2 hold 1 or
// 2 and cell 0 holds 8 or 9: cell 0 is G either way, and the line must hold a
// 1 and a 2, neither placed yet.
{
  const truth = { 0: 9, 1: 1, 2: 2 }
  const cand = { 0: [8, 9], 1: [1, 2], 2: [1, 2] }
  const p = makePuzzle(truth, c => cand[c], { houses: [[0, 1, 2]] })
  fixpointAll([{ mod, inst: construct(mod, 'greatest-line', [0, 1, 2]) }], p)
  assert.deepStrictEqual(p.requiredRecords(), [{ values: [1, 2], cells: [0, 1, 2] }], 'the line must hold a 1 and a 2')
}
// Every cell open: no digit is in every filling, so nothing is recorded.
{
  const all = [1, 2, 3, 4, 5, 6, 7, 8, 9]
  const { p } = required({ 0: all, 1: all, 2: all }, [[0, 1]])
  assert.deepStrictEqual(p.requiredRecords(), [], 'an open line records nothing')
}

// main.js hands every component the whole board to watch, so the house step
// reruns when a cell off the line changes: the line is the component's cells,
// and its affected cells are every cell of the board. After the lines comes
// one board-level component, the grouped count, with every line and the
// board's width.
{
  const registered = []
  const puzzle = { width: 9, height: 9, addConstraintComponent: c => registered.push(c) }
  const groups = [{ cells: [0, 1, 2] }, { cells: [40, 41, 49, 50] }]
  const helpers = { naming: { getCageName: (kind, cells) => `${kind} ${cells[0]}` } }
  runBackend(assembleSource(join(HERE, 'main.js')), { puzzle, helpers, input: { groups } })
  assert.strictEqual(registered.length, 3, 'one component per group, then the grouped count')
  const board = Array.from({ length: 81 }, (_, i) => i)
  registered.slice(0, 2).forEach(({ args: [, line, watch] }, i) => {
    assert.deepStrictEqual(line, groups[i].cells, `group ${i}: its cells are the line`)
    assert.deepStrictEqual([...mod.getAffectedCells(line, watch)].sort((a, b) => a - b), board, `group ${i}: watches the whole board`)
  })
  const { args: [name, lines, watch, width, lineComponents] } = registered[2]
  assert.ok(lineComponents.length === 2 && lineComponents.every((c, i) => c === registered[i]), 'the grouped count gets the very line components main.js registered')
  assert.strictEqual(name, 'Greatest Line', 'the grouped count carries the constraint\'s name')
  assert.deepStrictEqual(lines, groups.map(g => g.cells), 'the grouped count gets every line')
  assert.deepStrictEqual([...mod.getAffectedCells(lines, watch)].sort((a, b) => a - b), board, 'the grouped count watches the whole board')
  assert.strictEqual(width, 9, 'the grouped count gets the board width')
}

// The grouped count (#1014) on a 9x9 mock with rows, columns and boxes.
const ROWS = Array.from({ length: 9 }, (_, r) => Array.from({ length: 9 }, (_, c) => r * 9 + c))
const COLS = Array.from({ length: 9 }, (_, c) => Array.from({ length: 9 }, (_, r) => r * 9 + c))
const BOXES = Array.from({ length: 9 }, (_, b) => Array.from({ length: 9 }, (_, i) => (Math.floor(b / 3) * 3 + Math.floor(i / 3)) * 9 + (b % 3) * 3 + (i % 3)))
const BOARD = Array.from({ length: 81 }, (_, i) => i)
function grouped (m, lines, cand = {}, houses = [...ROWS, ...COLS, ...BOXES]) {
  const t = {}
  for (const c of BOARD) t[c] = 1
  const p = makePuzzle(t, c => cand[c] ?? [1, 2, 3, 4, 5, 6, 7, 8, 9], { houses })
  const inst = construct(m, 'Greatest Line', lines, BOARD, 9)
  fixpoint(m, inst, p)
  return p
}
// Eight columns: four-cell lines in columns 1, 3, 5, 7 on rows 1-4 and columns
// 2, 4, 6, 8 on rows 2-5 (1-based). A line's cells in a column differ, so two
// non-G cells of 4 or more sum to 9 at least and G cannot beat them: each line
// holds at most 2 digits of 4 or more. Rows 1-5 need 30 such digits, and the
// 8 lines (16) plus the 13 cells on no line hold 29.
const EIGHT = Array.from({ length: 8 }, (_, c) => Array.from({ length: 4 }, (_, i) => (i + (c % 2)) * 9 + c))
{
  const p = grouped(mod, EIGHT)
  assert.strictEqual(p.stopMessage(), 'rows 1-5 need 30 digits of 4 or more; the lines and free cells can hold at most 29', 'eight columns is refuted')
}
// The same board transposed, its lines along rows: the column runs refute it.
const transpose = c => (c % 9) * 9 + Math.floor(c / 9)
{
  const p = grouped(mod, EIGHT.map(line => line.map(transpose)))
  assert.strictEqual(p.stopMessage(), 'columns 1-5 need 30 digits of 4 or more; the lines and free cells can hold at most 29', 'eight rows is refuted by its columns')
}
// Box bands and stacks, on a board whose only houses are its boxes: nine
// 3-cell lines fill the top band, one down each column inside its box. Two
// distinct non-G cells of 4 or more sum to 9 at least, so each line holds at
// most 2 digits of 4 or more, and the band needs 18 of them from its 9 lines:
// every line must deliver 2. With two cells of the first line held to 1-3 it
// cannot, and the band refutes. Transposed, the left stack does the same.
// With geometric caps alone (LIVE_CAPS off) the band is at equality and the
// first line's filtered support is empty; live caps (#1019) count that line
// at 1, so supply falls short first.
const capsMode = on => load('GreatestLineComponent.js', [], src => patchSource(src, /^const LIVE_CAPS = \w+$/m, `const LIVE_CAPS = ${on}`))
const geometric = capsMode(false)
const live = capsMode(true)
{
  const band = Array.from({ length: 9 }, (_, c) => [c, 9 + c, 18 + c])
  const pinBand = { 9: [1, 2, 3], 18: [1, 2, 3] }
  const pinStack = { 1: [1, 2, 3], 2: [1, 2, 3] }
  const stack = band.map(line => line.map(transpose))
  assert.strictEqual(grouped(geometric, band, pinBand, BOXES).stopMessage(), 'boxes in rows 1-3 need 18 digits of 4 or more, and the Greatest Line at R1C1 cannot put its 2 there', 'the top band refutes')
  assert.strictEqual(grouped(geometric, stack, pinStack, BOXES).stopMessage(), 'boxes in columns 1-3 need 18 digits of 4 or more, and the Greatest Line at R1C1 cannot put its 2 there', 'the left stack refutes')
  assert.strictEqual(grouped(live, band, pinBand, BOXES).stopMessage(), 'boxes in rows 1-3 need 18 digits of 4 or more; the lines and free cells can hold at most 17', 'live caps: the top band refutes on supply')
  assert.strictEqual(grouped(live, stack, pinStack, BOXES).stopMessage(), 'boxes in columns 1-3 need 18 digits of 4 or more; the lines and free cells can hold at most 17', 'live caps: the left stack refutes on supply')
}
// The equality case. The same lines with column 8's moved to rows 6-9: rows
// 1-4 still need 24 digits of 4 or more, and the 7 lines left there supply 14
// (7 x 2) and their 11 free cells 11, 25 in all, one spare. Pin one free cell
// of row 1 to 1-3 and the spare is gone: every other free cell of rows 1-4
// must hold 4 or more, and each line must put 2 digits of 4 or more there.
{
  const lines = [...EIGHT.slice(0, 7), [45, 54, 63, 72].map(c => c + 7)]
  const p = grouped(mod, lines, { 8: [1, 2, 3] })
  assert.strictEqual(p.stopMessage(), null, 'the board stands')
  for (const c of [7, 17, 26, 35]) {
    assert.deepStrictEqual([...p._cand.get(c)].sort((a, b) => a - b), [4, 5, 6, 7, 8, 9], `free cell ${c} must hold 4 or more`)
  }
  // Column 1's line (rows 1-4, cells 0, 9, 18, 27) must hold 2 digits of 4
  // or more. With cells 0 and 9 at 1-3, cells 18 and 27 are those two.
  const q = grouped(mod, lines, { 8: [1, 2, 3], 0: [1, 2, 3], 9: [1, 2, 3] })
  for (const c of [18, 27]) {
    assert.deepStrictEqual([...q._cand.get(c)].sort((a, b) => a - b), [4, 5, 6, 7, 8, 9], `line cell ${c} must hold 4 or more`)
  }
}
// Live caps (#1019). The same lines on a board of rows and columns only, free
// cell 8 left open, and three cells of column 1's line (0, 9, 18) held to
// 1-3. Only cell 27 can still hold 4 or more, so the line supplies 1, not its
// geometric 2: rows 1-4 have 24 sources for 24 digits, the spare gone, and
// every free cell of rows 1-4 that can reach 4 must, cell 8 among them. With
// geometric caps alone the spare stands and cell 8 keeps 1-9. (With the boxes
// declared, boxes 1 and 4 need 12 such digits and refute the state.)
{
  const lines = [...EIGHT.slice(0, 7), [45, 54, 63, 72].map(c => c + 7)]
  const p = grouped(live, lines, { 0: [1, 2, 3], 9: [1, 2, 3], 18: [1, 2, 3] }, [...ROWS, ...COLS])
  assert.strictEqual(p.stopMessage(), null, 'the board stands')
  assert.deepStrictEqual([...p._cand.get(8)].sort((a, b) => a - b), [4, 5, 6, 7, 8, 9], 'live caps: free cell 8 must hold 4 or more')
  const q = grouped(geometric, lines, { 0: [1, 2, 3], 9: [1, 2, 3], 18: [1, 2, 3] }, [...ROWS, ...COLS])
  assert.strictEqual(q._cand.get(8).size, 9, 'geometric caps: free cell 8 keeps every digit')
}

console.log('PASS')
