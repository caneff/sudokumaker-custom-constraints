// The whole-grid mains (isofill, fillomino) hand their component a plain
// integer for every cell id, on a bare board and inside a ring of clue cells.
//
//   node examples/_shared/whole-grid-backends.test.mjs
//
// `getIdFromCoordsSafe` yields ids that are not plain integers, and the app's
// solver reads them 1.2-1.3x slower until each is coerced with `| 0`
// (docs/gotchas.md #10). Node cannot show that cost, so the mock hands back a
// boxed `new Number(id)` and this checks the coercion itself. The timing rows
// in each example's README are the evidence for the cost.

import { join } from 'path'
import assert from 'assert'
import { mockBoard, runBackend } from './backend-runner.mjs'
import { assembleSource } from './include.mjs'

const EXAMPLES = join(import.meta.dirname, '..')

for (const [name, ctor] of [['isofill', 'IsofillComponent'], ['fillomino', 'FillominoComponent']]) {
  for (const side of [4, 9]) {
    const puzzle = mockBoard({ width: side })
    runBackend(assembleSource(join(EXAMPLES, name, 'main.js')), {
      puzzle,
      helpers: {
        cellIds: {
          getIdFromCoordsSafe: ({ x, y }) => new Number(x + y * side) // eslint-disable-line no-new-wrappers -- the point of the test
        }
      }
    })
    const { registered } = puzzle
    const where = `${name} ${side}x${side}`
    assert.strictEqual(registered.length, 1, `${where}: expected one component`)
    assert.strictEqual(registered[0].ctor, ctor, `${where}: wrong component`)
    const cells = registered[0].args.find(a => Array.isArray(a))
    const boxed = cells.filter(c => typeof c !== 'number')
    assert.deepStrictEqual(boxed, [],
      `${where}: ${boxed.length} uncoerced ids; \`| 0\` is load-bearing (docs/gotchas.md #10, #450)`)
    assert.deepStrictEqual(cells, Array.from({ length: side * side }, (_, i) => i),
      `${where}: cells are not the row-major ids`)
  }
}

// main-ringed.js: the same component over the grid inside a ring of clue cells,
// on a board that is not square. ISOFILL's also names the grid's lowest digit.
for (const [name, ctor, ...rest] of [['isofill', 'IsofillComponent', 0], ['fillomino', 'FillominoComponent']]) {
  const [W, H] = [8, 6]
  const board = mockBoard({ width: W, height: H })
  const puzzle = {
    ...board,
    getCellAt: (col, row) => new Number(board.getCellAt(col, row)) // eslint-disable-line no-new-wrappers -- as above
  }
  runBackend(assembleSource(join(EXAMPLES, name, 'main-ringed.js')), { puzzle, helpers: { digits: { minDigit: 0, maxDigit: 9 } } })
  const grid = Array.from({ length: 24 }, (_, i) => (Math.floor(i / 6) + 1) * W + (i % 6) + 1)
  assert.deepStrictEqual(puzzle.registered.map(c => [c.ctor, ...c.args.slice(1)]), [[ctor, grid, 6, 4, ...rest]],
    `${name}: main-ringed.js must hand its one component the 6x4 grid inside the ring, row by row, as plain ids`)
}
console.log('whole-grid backends: ok')
