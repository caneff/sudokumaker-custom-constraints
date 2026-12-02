// The app's search on a zero-given board where the rule decides everything:
// the tree's backend and components must not branch more than the catalog's
// composition does (README ## Timing, the board set). Branch points are the
// app's own, counted in Node (bundle-search-count.mjs).
//
//   node examples/index-lines/branch-count.test.mjs
//
// A green run does not cover solve time, or any other board.

import assert from 'assert'
import { readFileSync, readdirSync } from 'fs'
import { join } from 'path'
import { countSearch } from '../_shared/bundle-search-count.mjs'
import { decodeLinkFile } from '../_shared/bundle-solve-lib.mjs'

const HERE = import.meta.dirname
const read = name => readFileSync(join(HERE, name), 'utf8')
const N = 9

// Candidate 8: the board of the set where the component branched worst
// against the catalog before it ranked cells.
const board = JSON.parse(read('zero_given/k8.json'))

// The shipped link's document with this board's lines, no givens, and the
// given backend and components.
function doc (backend, components) {
  const d = decodeLinkFile(join(HERE, 'PUZZLE_LINK.txt'))
  d.puzzle.cells = d.puzzle.cells.map(() => ({}))
  const mine = d.puzzle.constraints.find(c => c.definition?.name === 'Index Lines')
  mine.input.groups = board.lines.map(line => ({ cells: line.map(([r, c]) => r * N + c), value: '' }))
  mine.definition.backend.code = backend
  mine.definition.components = components
  return d
}

const ours = readdirSync(HERE).filter(f => f.endsWith('Component.js'))
  .map(f => ({ type: 'code', name: f.slice(0, -'.js'.length), code: read(f) }))
const mine = await countSearch(doc(read('main.js'), ours))
const catalog = await countSearch(doc(read('catalog-backend.txt'), []))

assert.deepStrictEqual([mine.solutions, catalog.solutions], [1, 1], 'one solution on either backend')
assert.ok(mine.branchPoints <= catalog.branchPoints,
  `the tree's backend reaches ${mine.branchPoints} branch points, the catalog's ${catalog.branchPoints}`)
console.log(`PASS (${mine.branchPoints} branch points against the catalog's ${catalog.branchPoints})`)
