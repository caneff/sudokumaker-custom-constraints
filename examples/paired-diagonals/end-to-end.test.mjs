// Runs the code embedded in the committed link, not the tree, through the real
// solver bundle (the shared bundle-solve library), with the answer read from
// gen.json (the CP-SAT board data), never from the JS rule. The app's own
// search runs to the end here: it must find the one solution, and a relabelled
// grid that breaks a pair must be rejected.
//
// What a green run does not cover: the live app at sudokumaker.app (how the
// link loads, draws and solves; the README records that check by hand), and
// whether the component's length cap pays for itself in solve time
// (`just time paired-diagonals`).

import assert from 'assert'
import { decodeLinkFile, solveDocument } from '../_shared/bundle-solve-lib.mjs'
import { LINK, N, gen, linkDocument, solution } from './fixture.mjs'

const { doc, mine } = linkDocument()
{
  const { type, width, height, comment } = doc.puzzle
  assert.deepStrictEqual({ type, width, height }, { type: 'sudoku', width: N, height: N })
  assert.ok(comment.startsWith('Normal sudoku rules apply. '), 'rules text opens on the ringless sentence')
  assert.deepStrictEqual(mine.definition.components.map(c => c.name), ['PairedDiagonalComponent'])
  const values = mine.input.groups.map(g => g.value)
  assert.ok(values.every(v => values.filter(w => w === v).length === 2), 'every value is on exactly two clues')
  const shown = doc.puzzle.cells.flatMap((c, i) => (c.given ? [[i, c.value]] : []))
  assert.deepStrictEqual(shown, gen.givens.map(([r, c]) => [r * N + c, solution[r * N + c]]), 'givens')
}

// The app's own search, to the end: one solution, gen.json's.
const found = await solveDocument(structuredClone(decodeLinkFile(LINK)))
assert.deepStrictEqual(found.solutions, [gen.grid.join('')], 'the app finds gen.json\'s one solution')

// A relabelling of the solution is still a sudoku. Entered as a whole grid it
// must be rejected once it breaks some pair, so the solver does enforce the
// pairs on a full grid.
const entered = grid => {
  const d = structuredClone(doc)
  d.puzzle.cells = grid.map(value => ({ value }))
  return d
}
const solutionsOf = d => solveDocument(d).then(
  r => r.solutions,
  err => (/rejected the initial grid/.test(err.message) ? [] : Promise.reject(err))
)
assert.deepStrictEqual(await solutionsOf(entered(solution)), [gen.grid.join('')], 'the true grid, entered')
let rejected = 0
for (let a = 1; a <= 9; a++) {
  for (let b = a + 1; b <= 9; b++) {
    const grid = solution.map(d => (d === a ? b : d === b ? a : d))
    if ((await solutionsOf(entered(grid))).length === 0) rejected++
  }
}
assert.ok(rejected > 0, 'no relabelling breaks a pair')
console.log(`PASS (${mine.input.groups.length} clues, ${gen.givens.length} givens, ${rejected} relabellings rejected)`)
