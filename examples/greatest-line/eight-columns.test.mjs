// The board-level step (#1014) on Chris's eight-columns fixture, through the
// real solver bundle's logical steps (no search): the board has no solution,
// and the grouped count of digits 4 and up refutes it before any step runs.
// The same lines on a board with no houses (a "custom" board without its
// regions: no rows, columns or boxes) give the step no group, so it changes
// nothing there. The working-tree component and main.js are swapped into the
// committed fixture link, so the test reads the tree, not the code the link
// embeds.
// Run: node examples/greatest-line/eight-columns.test.mjs

import assert from 'assert'
import { join } from 'path'
import { readFileSync } from 'fs'
import { decodeLinkFile, logicalSolveDocument } from '../_shared/bundle-solve-lib.mjs'

const HERE = import.meta.dirname
const MAIN = readFileSync(join(HERE, 'main.js'), 'utf8')
const GROUPED = /^puzzle\.addConstraintComponent\(new GreatestLineComponent\('Greatest Line', input\.groups.*$/m
assert.match(MAIN, GROUPED, 'main.js registers the grouped count on its own line')

// The fixture with the tree's code, `backend` as its main code; `houses` false
// makes it a "custom" board without its regions constraint.
function fixture ({ backend = MAIN, houses = true } = {}) {
  const doc = decodeLinkFile(join(HERE, 'timing-fixture-eight-columns.txt'))
  const mine = doc.puzzle.constraints.find(c => c.definition?.name === 'Greatest Line')
  mine.definition.backend.code = backend
  const [component] = mine.definition.components
  assert.strictEqual(component.name, 'GreatestLineComponent')
  component.code = readFileSync(join(HERE, 'GreatestLineComponent.js'), 'utf8')
  if (!houses) {
    doc.puzzle.type = 'custom'
    doc.puzzle.constraints = doc.puzzle.constraints.filter(c => c.type !== 1)
  }
  return doc
}

await assert.rejects(
  logicalSolveDocument(fixture()),
  /rows 1-5 need 30 digits of 4 or more; the lines and free cells can hold at most 29/,
  'eight columns is refuted at setup by the grouped count'
)

// No houses: the logical solve ends on the same grid with and without the
// grouped count, and nothing refutes the board.
const withStep = await logicalSolveDocument(fixture({ houses: false }))
const without = await logicalSolveDocument(fixture({ houses: false, backend: MAIN.replace(GROUPED, '') }))
assert.deepStrictEqual(withStep, without, 'the grouped count changes nothing on a board with no houses')
console.log('PASS')
