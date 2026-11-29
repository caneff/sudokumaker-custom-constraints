// The board-level step (#1014) on Chris's eight-columns fixture, through the
// real solver bundle's logical steps (no search): the board has no solution,
// and the grouped count of digits 4 and up refutes it before any step runs.
// The working-tree component and main.js are swapped into the committed
// fixture link, so the test reads the tree, not the code the link embeds.
// Run: node examples/greatest-line/eight-columns.test.mjs

import assert from 'assert'
import { join } from 'path'
import { readFileSync } from 'fs'
import { decodeLinkFile, logicalSolveDocument } from '../_shared/bundle-solve-lib.mjs'

const HERE = import.meta.dirname
const doc = decodeLinkFile(join(HERE, 'timing-fixture-eight-columns.txt'))
const mine = doc.puzzle.constraints.find(c => c.definition?.name === 'Greatest Line')
mine.definition.backend.code = readFileSync(join(HERE, 'main.js'), 'utf8')
const [component] = mine.definition.components
assert.strictEqual(component.name, 'GreatestLineComponent')
component.code = readFileSync(join(HERE, 'GreatestLineComponent.js'), 'utf8')

await assert.rejects(
  logicalSolveDocument(doc),
  /rows 1-5 need 30 digits of 4 or more; the lines and free cells can hold at most 29/,
  'eight columns is refuted at setup by the grouped count'
)
console.log('PASS')
