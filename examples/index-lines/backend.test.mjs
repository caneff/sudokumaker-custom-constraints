// main.js under Node (backend-runner.mjs): what it registers per drawn group,
// and the line it refuses.
//
//   node examples/index-lines/backend.test.mjs

import assert from 'assert'
import { readFileSync } from 'fs'
import { join } from 'path'
import { mockRegistrar, runBackend } from '../_shared/backend-runner.mjs'

const SRC = readFileSync(join(import.meta.dirname, 'main.js'), 'utf8')
const helpers = digits => ({
  digits,
  naming: { getLineName: (label, cells) => `the ${label} from ${cells[0]} to ${cells.at(-1)}` }
})
// Run main.js on `groups` (cell lists) and return what it registered, as
// [constructor, ...args]. `puzzle` is the registrar, for a caller that reads
// it after a throw.
const run = (groups, digits = { minDigit: 1, maxDigit: 9 }, puzzle = mockRegistrar()) => {
  runBackend(SRC, { puzzle, helpers: helpers(digits), input: { groups: groups.map(cells => ({ cells, value: '' })) } })
  return puzzle.registered.map(c => [c.ctor, ...c.args])
}

// Each line: one exclusion group over its cells, the index-line component,
// then one rank component per cell, all named for the line and given its
// cells in line order.
assert.deepStrictEqual(run([[30, 31, 32], [9, 0]]), [
  ['DifferentDigitsComponent', 'the index line from 30 to 32', [30, 31, 32]],
  ['IndexLinesComponent', 'the index line from 30 to 32', [30, 31, 32]],
  ['IndexLineRankComponent', 'the index line from 30 to 32', [30, 31, 32], 30],
  ['IndexLineRankComponent', 'the index line from 30 to 32', [30, 31, 32], 31],
  ['IndexLineRankComponent', 'the index line from 30 to 32', [30, 31, 32], 32],
  ['DifferentDigitsComponent', 'the index line from 9 to 0', [9, 0]],
  ['IndexLinesComponent', 'the index line from 9 to 0', [9, 0]],
  ['IndexLineRankComponent', 'the index line from 9 to 0', [9, 0], 9],
  ['IndexLineRankComponent', 'the index line from 9 to 0', [9, 0], 0]
])

// A line of 9 cells fits 1-9; one of 10 does not, and the build throws,
// naming the line, before it registers anything.
assert.strictEqual(run([Array.from({ length: 9 }, (_, i) => i)]).length, 11)
const ten = Array.from({ length: 10 }, (_, i) => i)
const tooLong = /the index line from 0 to 9 has 10 cells, but the digits 1-10 are not all in the range 1-9/
{
  const puzzle = mockRegistrar()
  assert.throws(() => run([[20, 21], ten], undefined, puzzle), tooLong)
  assert.deepStrictEqual(puzzle.registered, [], 'a refused build registers nothing')
}
// The positions start at 1: a range of 0-8 holds lines of up to 8 cells, and
// one that starts at 2 holds none.
assert.strictEqual(run([ten.slice(0, 8)], { minDigit: 0, maxDigit: 8 }).length, 10)
assert.throws(() => run([ten.slice(0, 9)], { minDigit: 0, maxDigit: 8 }), /digits 1-9 are not all in the range 0-8/)
assert.throws(() => run([[0]], { minDigit: 2, maxDigit: 9 }), /digits 1-1 are not all in the range 2-9/)

console.log('PASS')
