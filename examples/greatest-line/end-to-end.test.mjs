// Runs the code embedded in the committed link, not the tree, through the real
// solver bundle, with the answers read from gen.json (the CP-SAT board data),
// never from the JS rule. build_link.test.py catches drift between the link and
// the tree.
//
// What a green run does not cover: the live app at sudokumaker.app (how the
// link loads and renders; the README records the app's own logical solve), and
// whether a deduction pays for itself in solve time (`just time greatest-line`).

import { join } from 'path'
import { readFileSync } from 'fs'
import assert from 'assert'
import { decodeLinkFile, logicalSolveDocument, solveDocument } from '../_shared/bundle-solve-lib.mjs'
import { greatestLineHolds } from './fixture.mjs'

const HERE = import.meta.dirname
const N = 9

const doc = decodeLinkFile(join(HERE, 'PUZZLE_LINK.txt'))
const board = JSON.parse(readFileSync(join(HERE, 'gen.json'), 'utf8'))
const solution = board.grid.join('')
const digits = [...solution].map(Number)
const lines = board.lines.map(line => line.map(([r, c]) => r * N + c))

{
  const { type, width, height, comment } = doc.puzzle
  assert.deepStrictEqual({ type, width, height }, { type: 'sudoku', width: N, height: N })
  assert.strictEqual(comment, 'Normal sudoku rules apply. Along each line, exactly one cell is greater than the sum of any two other cells on that line. Which cell this is must be determined.')
  const mine = doc.puzzle.constraints.filter(c => c.definition?.name === 'Greatest Line')
  assert.strictEqual(mine.length, 1, 'one Greatest Line constraint')
  assert.deepStrictEqual(mine[0].input.groups.map(g => g.cells), lines, 'one group per gen.json line')
  const shown = doc.puzzle.cells.flatMap((c, i) => (c.given ? [[i, c.value]] : []))
  assert.deepStrictEqual(shown, board.clues.map(([r, c]) => [r * N + c, digits[r * N + c]]), 'givens')
  for (const line of lines) assert.ok(greatestLineHolds(line.map(i => digits[i])), `gen.json breaks the rule on ${line}`)
}

// The link's one solution is gen.json's.
assert.deepStrictEqual((await solveDocument(structuredClone(doc))).solutions, [solution], 'the link\'s solutions')

// The board is slow on purpose (#1037): the app's logical solver does not
// finish it, so the solve falls to search. What logic does fill is gen.json's.
{
  const logic = await logicalSolveDocument(structuredClone(doc))
  assert.strictEqual(logic.solved, false, 'logic alone finishes the shipped board')
  const filled = [...logic.grid].filter(ch => ch !== '.')
  assert.ok(filled.length > board.clues.length, 'logic fills nothing beyond the givens')
  assert.ok([...logic.grid].every((ch, i) => ch === '.' || ch === solution[i]), 'logic filled a wrong digit')
}

// Without the lines, plain sudoku logic stalls on the givens: the rule does the
// work. (build_link.test.py proves the givens alone are not unique.)
{
  const plain = structuredClone(doc)
  plain.puzzle.constraints = plain.puzzle.constraints.filter(c => c.definition?.name !== 'Greatest Line')
  assert.strictEqual((await logicalSolveDocument(plain)).solved, false, 'plain sudoku logic finishes the givens')
}

// A full grid entered: the true grid stands, and a relabelling of it (still a
// sudoku) that breaks some line is rejected. Every cell goes in as a plain
// value, since a relabelled grid differs from the givens.
const entered = grid => {
  const d = structuredClone(doc)
  d.puzzle.cells = grid.map(value => ({ value }))
  return d
}
const solutionsOf = d => solveDocument(d).then(
  r => r.solutions,
  err => (/rejected the initial grid/.test(err.message) ? [] : Promise.reject(err))
)
const relabel = (a, b) => digits.map(d => (d === a ? b : d === b ? a : d))
assert.deepStrictEqual(await solutionsOf(entered(digits)), [solution], 'the true grid, entered')
let broken = 0
for (let a = 1; a <= 9; a++) {
  for (let b = a + 1; b <= 9; b++) {
    const grid = relabel(a, b)
    if (lines.every(line => greatestLineHolds(line.map(i => grid[i])))) continue
    assert.deepStrictEqual(await solutionsOf(entered(grid)), [], `swapping ${a} and ${b} passed`)
    broken++
  }
}
assert.ok(broken > 0, 'no relabelling breaks a line')
console.log(`PASS (${lines.length} lines, ${board.clues.length} givens, ${broken} rule-breaking relabellings rejected)`)
