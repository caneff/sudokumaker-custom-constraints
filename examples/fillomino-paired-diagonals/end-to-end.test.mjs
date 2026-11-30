// Runs the code embedded in the committed link, not the tree, through the real
// solver bundle (the shared bundle-solve library), with the answer read from
// gen.json (the CP-SAT board data), never from the JS rules. The app's own
// search runs to the end here: it must find the one solution, a grid that
// breaks the fillomino rule must be rejected, and so must the true grid under
// a pair whose clue is changed, which the fillomino rule alone accepts.
//
// What a green run does not cover: the live app at sudokumaker.app (how the
// link loads, draws and solves; the README records that check by hand), and
// solve time (`just time fillomino-paired-diagonals`).

import assert from 'assert'
import { join } from 'path'
import { decodeLinkFile, solveDocument } from '../_shared/bundle-solve-lib.mjs'
import { makeIo } from '../_shared/harness-lib.mjs'
import { LINK, cap, gen, height, linkDocument, solution, width } from './fixture.mjs'

// The app's own default: wide digits, and no logic steps between branch points.
const APP = { wide: true, stepTypes: [] }
const { pairReading } = makeIo(join(import.meta.dirname, '..', '_shared')).load('paired-diagonal.js', ['pairReading'])
const { doc, mine } = linkDocument()
{
  const { type, width: w, height: h, minDigit, maxDigit, comment } = doc.puzzle
  assert.deepStrictEqual({ type, w, h, minDigit, maxDigit }, { type: 'custom', w: width, h: height, minDigit: 1, maxDigit: cap })
  assert.ok(width !== height, 'the board is not square')
  assert.ok(comment.startsWith('Fillomino: '), 'rules text opens on the fillomino rule')
  assert.deepStrictEqual(mine.definition.components.map(c => c.name), ['FillominoComponent', 'PairedDiagonalComponent'])
  const values = mine.input.groups.map(g => g.value)
  assert.ok(values.every(v => values.filter(w => w === v).length === 2), 'every value is on exactly two clues')
  const shown = doc.puzzle.cells.flatMap((c, i) => (c.given ? [[i, c.value]] : []))
  assert.deepStrictEqual(shown, gen.givens.map(([r, c]) => [r * width + c, solution[r * width + c]]), 'givens')
}

// The app's own search, to the end: one solution, gen.json's.
const found = await solveDocument(structuredClone(decodeLinkFile(LINK)), APP)
assert.deepStrictEqual(found.solutions, [solution], 'the app finds gen.json\'s one solution')

// The solution entered as a whole grid is accepted, and a grid that breaks
// either rule is rejected: the solver enforces both components on a full grid.
const entered = grid => {
  const d = structuredClone(doc)
  d.puzzle.cells = grid.map(value => ({ value }))
  return d
}
const solutionsOf = d => solveDocument(d, APP).then(
  r => r.solutions,
  err => (/rejected the initial grid/.test(err.message) ? [] : Promise.reject(err))
)
assert.strictEqual((await solutionsOf(entered(solution))).length, 1, 'the true grid, entered')
// A cell raised by one stays a legal digit but breaks its region's size, so
// this witnesses the fillomino rule only.
let rejected = 0
for (let i = 0; i < solution.length; i += 7) {
  const grid = solution.slice()
  grid[i] = grid[i] % cap + 1
  if ((await solutionsOf(entered(grid))).length === 0) rejected++
}
assert.ok(rejected > 0, 'no changed grid is rejected')
// The true grid keeps the fillomino rule whatever the clues say, so under a
// pair whose clue moves to a value no clue holds, which the grid does not
// meet, a rejection can only come from the pair component.
const values = new Set(mine.input.groups.map(g => g.value))
const fresh = v => { let w = Number(v); do w++; while (values.has(String(w))); return String(w) }
let pairsRejected = 0
for (const value of values) {
  const d = entered(solution)
  const groups = d.puzzle.constraints.find(c => c.definition?.name === mine.definition.name).input.groups
  const changed = groups.filter(g => g.value === value)
  const now = fresh(value)
  for (const g of changed) g.value = now
  assert.ok(!pairReading(now, changed[0].cells.map(c => solution[c]), now, changed[1].cells.map(c => solution[c])),
    `the true grid meets clue ${now} on the cells of ${value}`)
  if ((await solutionsOf(d)).length === 0) pairsRejected++
}
assert.strictEqual(pairsRejected, values.size, 'a changed clue the true grid breaks is accepted')
console.log(`PASS (${mine.input.groups.length} clues, ${gen.givens.length} givens, ${rejected} changed grids and ${pairsRejected} changed clues rejected)`)
