// Runs the code embedded in the committed link, not the tree, through the real
// solver bundle, with the answers read from gen.json (the CP-SAT board data),
// never from the JS rule. build_link.test.py catches drift between the link and
// the tree, and proves the board unique with CP-SAT.
//
// The same board on the catalog's composition (catalog-backend.txt swapped in
// for the committed backend and component, as build_link.py --catalog builds
// it) finds the same one solution: the two backends state one rule.
//
// What a green run does not cover: the live app at sudokumaker.app (how the
// link loads and renders), and solve time (the README's timing rows).

import { join } from 'path'
import { readFileSync } from 'fs'
import assert from 'assert'
import { decodeLinkFile, logicalSolveDocument, solveDocument } from '../_shared/bundle-solve-lib.mjs'
import { indexLineHolds } from './fixture.mjs'

const HERE = import.meta.dirname
const N = 9

const doc = decodeLinkFile(join(HERE, 'PUZZLE_LINK.txt'))
const board = JSON.parse(readFileSync(join(HERE, 'gen.json'), 'utf8'))
const solution = board.grid.join('')
const digits = [...solution].map(Number)
const lines = board.lines.map(line => line.map(([r, c]) => r * N + c))
for (const line of lines) assert.ok(indexLineHolds(line.map(i => digits[i])), `gen.json breaks the rule on ${line}`)

{
  const mine = doc.puzzle.constraints.filter(c => c.definition?.name === 'Index Lines')
  assert.strictEqual(mine.length, 1, 'one Index Lines constraint')
  assert.deepStrictEqual(mine[0].input.groups.map(g => g.cells), lines, 'one group per gen.json line, from its start')
}

// The app's search finds exactly gen.json's grid.
const { solutions, ms } = await solveDocument(structuredClone(doc))
assert.deepStrictEqual(solutions, [solution], 'the shipped link')
console.log(`shipped link: one solution, ${ms.toFixed(0)} ms in Node`)

// Whatever the app's logical solver fills is gen.json's.
{
  const logic = await logicalSolveDocument(structuredClone(doc))
  assert.ok([...logic.grid].every((ch, i) => ch === '.' || ch === solution[i]), 'logic filled a wrong digit')
}

// The catalog composition on the same board agrees.
{
  const catalog = structuredClone(doc)
  const def = catalog.puzzle.constraints.find(c => c.definition?.name === 'Index Lines').definition
  def.backend.code = readFileSync(join(HERE, 'catalog-backend.txt'), 'utf8')
  def.components = []
  const { solutions } = await solveDocument(catalog)
  assert.deepStrictEqual(solutions, [solution], 'the catalog composition')
}

// A full grid entered: the true grid stands, and a relabelling of it (still a
// sudoku) that breaks some line is rejected.
const entered = grid => {
  const d = structuredClone(doc)
  d.puzzle.cells = grid.map(value => ({ value }))
  return d
}
const solutionsOf = d => solveDocument(d).then(
  r => r.solutions,
  err => (/rejected the initial grid/.test(err.message) ? [] : Promise.reject(err))
)
assert.deepStrictEqual(await solutionsOf(entered(digits)), [solution], 'the true grid, entered')
let broken = 0
for (let a = 1; a <= 9; a++) {
  for (let b = a + 1; b <= 9; b++) {
    const grid = digits.map(d => (d === a ? b : d === b ? a : d))
    if (lines.every(line => indexLineHolds(line.map(i => grid[i])))) continue
    assert.deepStrictEqual(await solutionsOf(entered(grid)), [], `swapping ${a} and ${b} passed`)
    broken++
  }
}
assert.ok(broken > 0, 'no relabelling breaks a line')
console.log(`PASS (${lines.length} lines, ${board.clues.length} givens, ${broken} rule-breaking relabellings rejected)`)
