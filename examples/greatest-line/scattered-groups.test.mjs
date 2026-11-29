// Scattered house groups (#1019) on the Quartet fixture, through the real
// solver bundle's logical steps (no search). With the grouped count's runs,
// bands and single regions alone, logic leaves every cell open; with pairs of
// rows, of columns and of regions checked beside them (rows 1 and 9, and pairs
// of Quartet's irregular regions, reach equality), logic solves the board to
// the setter's solution. The working-tree component and main.js are swapped
// into the committed fixture link, so the test reads the tree.
// Run: node examples/greatest-line/scattered-groups.test.mjs

import assert from 'assert'
import { join } from 'path'
import { readFileSync } from 'fs'
import { decodeLinkFile, logicalSolveDocument } from '../_shared/bundle-solve-lib.mjs'

const HERE = import.meta.dirname
const COMPONENT = readFileSync(join(HERE, 'GreatestLineComponent.js'), 'utf8')
const SCATTER = /^const SCATTER_MAX_HOUSES = \d+$/m
assert.match(COMPONENT, SCATTER, 'the component sets SCATTER_MAX_HOUSES on its own line')

// The Quartet fixture with the tree's code, scattered groups capped at
// `scatter` houses (1 turns them off).
function quartet (scatter) {
  const doc = decodeLinkFile(join(HERE, 'timing-fixture-quartet.txt'))
  const mine = doc.puzzle.constraints.find(c => c.definition?.name === 'Greatest Line')
  mine.definition.backend.code = readFileSync(join(HERE, 'main.js'), 'utf8')
  const [component] = mine.definition.components
  assert.strictEqual(component.name, 'GreatestLineComponent')
  component.code = scatter === undefined ? COMPONENT : COMPONENT.replace(SCATTER, `const SCATTER_MAX_HOUSES = ${scatter}`)
  return doc
}

const saved = JSON.parse(readFileSync(join(HERE, 'sudokupad', 'quartet.json'), 'utf8'))
const solution = saved.metadata?.solution ?? saved.solution.join('')

const withScatter = await logicalSolveDocument(quartet())
assert.strictEqual(withScatter.grid, solution, 'scattered groups: logic solves Quartet to the setter\'s solution')

const without = await logicalSolveDocument(quartet(1))
assert.strictEqual([...without.grid].filter(c => c === '.').length, 81, 'without scattered groups: logic leaves every cell of Quartet open')
console.log('PASS')
