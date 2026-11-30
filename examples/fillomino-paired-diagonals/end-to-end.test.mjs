// Runs the code embedded in the committed link, not the tree, through the real
// solver bundle (the shared bundle-solve library), with the answer read from
// gen.json (the CP-SAT board data), never from the JS rules. The app's own
// search runs to the end here: it must find the one solution, and a grid that
// breaks a pair or the fillomino rule must be rejected.
//
// What a green run does not cover: the live app at sudokumaker.app (how the
// link loads, draws and solves; the README records that check by hand), and
// solve time (`just time fillomino-paired-diagonals`).

import assert from 'assert'
import { decodeLinkFile, solveDocument } from '../_shared/bundle-solve-lib.mjs'
import { LINK, cap, gen, height, linkDocument, solution, width } from './fixture.mjs'

// The app's own default: wide digits, and no logic steps between branch points.
const APP = { wide: true, stepTypes: [] }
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

// The solution entered as a whole grid is accepted, and a grid that breaks the
// rules is rejected: the solver enforces both components on a full grid.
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
// A cell raised by one stays a legal digit but breaks a region or a pair.
let rejected = 0
for (let i = 0; i < solution.length; i += 7) {
  const grid = solution.slice()
  grid[i] = grid[i] % cap + 1
  if ((await solutionsOf(entered(grid))).length === 0) rejected++
}
assert.ok(rejected > 0, 'no changed grid is rejected')
console.log(`PASS (${mine.input.groups.length} clues, ${gen.givens.length} givens, ${rejected} changed grids rejected)`)
