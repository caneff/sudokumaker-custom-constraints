// A line's required digit (#1017) through the real solver bundle's logical
// steps (no search): the line tells the solver it must hold a 9, and the
// app's own pointing step, reading that record, removes the 9 from the rest
// of the row its 9 must sit in. The tree's component and main.js run in the
// eight-columns fixture link with its givens and lines replaced.
// Run: node examples/greatest-line/required-digits.test.mjs

import assert from 'assert'
import { join } from 'path'
import { readFileSync } from 'fs'
import { logicalSolveDocument } from '../_shared/bundle-solve-lib.mjs'
import { patchSource } from '../_shared/harness-lib.mjs'
import { treeFixture } from './fixture.mjs'

const HERE = import.meta.dirname
const cell = (r, c) => (r - 1) * 9 + (c - 1)

// The line r3c1, r3c2, r4c1. r4c1 is given 1 and shares column 1 with r3c1;
// r3c2 sees r3c1 but not r4c1, so the line's cells do not all see each
// other. The givens leave r3c1 and r3c2 only 6, 7 and 9: row 3
// holds 2, 3 and 4, column 1 holds 1, 5 and 8, column 2 holds 1, 5 and 8. G
// is r3c1 or r3c2 and beats the other plus 1, so the pair is 9 with 6 or 7:
// the line must hold a 9, and only its row-3 cells can. No house asks for a 9
// in those two cells alone, so no built-in step points it out of row 3.
const LINE = [cell(3, 1), cell(3, 2), cell(4, 1)]
const GIVENS = {
  [cell(3, 7)]: 2,
  [cell(3, 8)]: 3,
  [cell(3, 9)]: 4,
  [cell(4, 1)]: 1,
  [cell(6, 1)]: 5,
  [cell(8, 1)]: 8,
  [cell(5, 2)]: 8,
  [cell(7, 2)]: 1,
  [cell(9, 2)]: 5
}
// The open cells that see both r3c1 and r3c2: row 3's and box 1's, but r3c3,
// which a hidden 1-5-8 in column 3 empties of 9 first, record or not.
const POINTED = [cell(3, 4), cell(3, 5), cell(3, 6), cell(1, 1), cell(1, 2), cell(2, 1), cell(2, 2)]
const NINE = 1 << 9

// The same component with the record cut out: `recordRequired` yields nothing.
const SOURCE = readFileSync(join(HERE, 'GreatestLineComponent.js'), 'utf8')
const UNRECORDED = patchSource(SOURCE, 'function * recordRequired (instance, puzzle, required) {\n', 'function * recordRequired (instance, puzzle, required) {\n  return\n')

const run = component => logicalSolveDocument(treeFixture({ lines: [LINE], givens: GIVENS, component }), { trace: true })
const recorded = await run(null)
const unrecorded = await run(UNRECORDED)

// With the record, one pointing step from the line's two row-3 cells takes
// the 9 out of every cell that sees both, and no trial is needed.
const pointing = recorded.deductions.filter(d => d.type === 'PointingRequiredDigits')
assert.deepStrictEqual(pointing.map(d => d.parameters), [['the Greatest Line at R3C1', LINE.slice(0, 2)]], 'the line\'s 9 points from its row-3 cells')
for (const c of LINE.slice(0, 2)) assert.ok(recorded.candidates[c] & NINE, `line cell ${c} keeps its 9`)
for (const c of POINTED) assert.strictEqual(recorded.candidates[c] & NINE, 0, `cell ${c} loses 9`)
assert.ok(!recorded.deductions.some(d => d.type === 'ByContradiction'), 'no trial with the record')
// Without it, nothing points: the solver reaches the same 9s only by trial,
// placing a 9 in a box-1 cell and finding the line dead.
assert.ok(!unrecorded.deductions.some(d => d.type === 'PointingRequiredDigits'), 'nothing points without the record')
assert.ok(unrecorded.deductions.some(d => d.type === 'ByContradiction'), 'the trials stand in for it')
console.log('PASS')
