// The board-level step (#1014) on Chris's eight-columns fixture, through the
// real solver bundle's logical steps (no search): the board has no solution,
// and the grouped count of digits 4 and up refutes it before any step runs.
// On a board with no houses (a "custom" board without its regions: no rows,
// columns or boxes) the step has no house group, so it refutes nothing there,
// even where the grid's geometric rows would. The working-tree component and
// main.js are swapped into the committed fixture link, so the test reads the
// tree, not the code the link embeds.
// Run: node examples/greatest-line/eight-columns.test.mjs

import assert from 'assert'
import { join } from 'path'
import { readFileSync } from 'fs'
import { decodeLinkFile, logicalSolveDocument } from '../_shared/bundle-solve-lib.mjs'

const HERE = import.meta.dirname
const MAIN = readFileSync(join(HERE, 'main.js'), 'utf8')
// The wire type of the regions constraint (docs/gotchas.md #9).
const REGIONS = 1
const GROUPED = /^puzzle\.addConstraintComponent\(new GreatestLineComponent\('Greatest Line', input\.groups.*$/m
assert.match(MAIN, GROUPED, 'main.js registers the grouped count on its own line')

// The fixture with the tree's code, `backend` as its main code; `houses` false
// makes it a "custom" board without its regions constraint, and `lines`
// replaces its drawn groups.
function fixture ({ backend = MAIN, houses = true, lines = null } = {}) {
  const doc = decodeLinkFile(join(HERE, 'timing-fixture-eight-columns.txt'))
  const mine = doc.puzzle.constraints.find(c => c.definition?.name === 'Greatest Line')
  mine.definition.backend.code = backend
  const [component] = mine.definition.components
  assert.strictEqual(component.name, 'GreatestLineComponent')
  component.code = readFileSync(join(HERE, 'GreatestLineComponent.js'), 'utf8')
  if (!houses) {
    doc.puzzle.type = 'custom'
    doc.puzzle.constraints = doc.puzzle.constraints.filter(c => c.type !== REGIONS)
  }
  if (lines) mine.input.groups = lines.map(cells => ({ cells, value: '' }))
  return doc
}

await assert.rejects(
  logicalSolveDocument(fixture()),
  /^Error: solver rejected the initial grid: rows 1-5 need 30 digits of 4 or more; the lines and free cells can hold at most 29$/,
  'eight columns is refuted at setup by the grouped count'
)

// No houses: nine 4-cell lines fill rows 1-4, one down each column. With no
// house, no line cell sees another, yet two non-G cells of 5 or more still
// sum to 10, so a line holds at most 2 digits of 5 or more: 18 in rows 1-4,
// which as row houses would need 20. A step that read the grid's geometric
// rows would refuse this board; with no house group the logical solve runs,
// and ends where it ends without the grouped count.
const BARE = Array.from({ length: 9 }, (_, c) => [c, 9 + c, 18 + c, 27 + c])
const withStep = await logicalSolveDocument(fixture({ houses: false, lines: BARE }))
const without = await logicalSolveDocument(fixture({ houses: false, lines: BARE, backend: MAIN.replace(GROUPED, '') }))
assert.deepStrictEqual(withStep, without, 'the grouped count changes nothing on a board with no houses')
console.log('PASS')
