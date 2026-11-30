// Tests for bundle-solve.mjs's message-building and the real-solver seam.
// Run: node examples/_shared/bundle-solve.test.mjs
//
// The two seams under test: `buildStartMessage`, a pure mapping from a
// decoded puzzle document to the worker's `start` message, and
// `solveDocument`, which loads the renamed solver bundle
// (examples/_shared/vendor/bundle.claude.js) and runs it for real.

import assert from 'assert'
import { spawnSync } from 'child_process'
import { mkdtempSync, symlinkSync } from 'fs'
import { tmpdir } from 'os'
import { buildStartMessage, solveDocument, decodeLinkFile, logicalSolveDocument } from './bundle-solve-lib.mjs'

// buildStartMessage: spec, grid, constraints, strategy
{
  const doc = {
    puzzle: {
      type: 'custom',
      width: 2,
      height: 2,
      cells: [{ given: true, value: 1 }, {}, {}, { given: true, value: 2 }],
      constraints: [{ type: 1, regions: [0, 0, 0, 0] }]
    }
  }
  const msg = buildStartMessage(doc)
  assert.strictEqual(msg.type, 'start')
  assert.deepStrictEqual(msg.spec, { size: { width: 2, height: 2 }, minDigit: 1, maxDigit: 9, digitCount: 9, type: 'custom' })
  // two words per cell: value then candidate mask; 4294967295 is "unset"
  assert.deepStrictEqual(msg.grid, [1, 0, 4294967295, 0, 4294967295, 0, 2, 0])
  assert.deepStrictEqual(msg.constraints, [{ config: { type: 1, regions: [0, 0, 0, 0] } }])
  assert.ok(Array.isArray(msg.strategy.stepTypes) && msg.strategy.stepTypes.length > 0)
  assert.strictEqual(msg.strategy.useRandomness, false)
  assert.strictEqual(msg.verbose, false)
}

// buildStartMessage: a constraint with `disabled: true` is not sent to the
// worker: the probe of a two-constraint link with one disabled must run
// the enabled one alone.
{
  const on = { type: 1, regions: [0, 0, 0, 0] }
  const off = { type: 1, regions: [0, 0, 1, 1], disabled: true }
  const mk = (constraints) => ({ puzzle: { type: 'custom', width: 2, height: 2, cells: [{}, {}, {}, {}], constraints } })
  const both = buildStartMessage(mk([on, off]))
  assert.deepStrictEqual(both.constraints, [{ config: on }])
  assert.deepStrictEqual(both.constraints, buildStartMessage(mk([on])).constraints)
  // `disabled: false` is an enabled constraint
  assert.strictEqual(buildStartMessage(mk([{ ...on, disabled: false }])).constraints.length, 1)
}
console.log('bundle-solve-lib: buildStartMessage skips disabled constraints ok')

// buildStartMessage: a constraint marked "Disable for solver" is not sent
// either. The app saves it as `solverIgnored: true` and hands the
// solver only `enabled && !solverIgnored` constraints (main-IgwNn95P.js
// `getConstraintsForSolver`).
{
  const on = { type: 1, regions: [0, 0, 0, 0] }
  const ignored = { type: 1, regions: [0, 0, 1, 1], solverIgnored: true }
  const mk = (constraints) => ({ puzzle: { type: 'custom', width: 2, height: 2, cells: [{}, {}, {}, {}], constraints } })
  assert.deepStrictEqual(buildStartMessage(mk([on, ignored])).constraints, [{ config: on }])
  assert.strictEqual(buildStartMessage(mk([{ ...on, solverIgnored: false }])).constraints.length, 1)
}
console.log('bundle-solve-lib: buildStartMessage skips solver-ignored constraints ok')

// buildStartMessage: an undeclared range is 1..9 whatever the width, and a
// declared minDigit alone keeps the 9 ceiling (the live app's default,
// probed in docs/research/2026-09-20-default-digit-range/). The rangeless half
// is probed (4,104 solutions); the minDigit-0 half is inferred from it, not
// probed.
{
  const mk = (extra) => ({ puzzle: { type: 'custom', width: 6, height: 6, cells: Array.from({ length: 36 }, () => ({})), constraints: [], ...extra } })
  const bare = buildStartMessage(mk({})).spec
  assert.deepStrictEqual([bare.minDigit, bare.maxDigit, bare.digitCount], [1, 9, 9])
  const zero = buildStartMessage(mk({ minDigit: 0 })).spec
  assert.deepStrictEqual([zero.minDigit, zero.maxDigit, zero.digitCount], [0, 9, 10])
}
console.log('bundle-solve-lib: buildStartMessage default range 1..9 ok')

// buildStartMessage: declared minDigit/maxDigit pass through unchanged
// minDigit 0 (the real examples/hit-counts value), not 1, and maxDigit 6, not
// 9 -- either default would pass whether or not the declared value is read.
{
  const doc = {
    puzzle: {
      type: 'custom',
      width: 11,
      height: 11,
      minDigit: 0,
      maxDigit: 6,
      cells: Array(121).fill({}),
      constraints: []
    }
  }
  const msg = buildStartMessage(doc)
  assert.strictEqual(msg.spec.minDigit, 0)
  assert.strictEqual(msg.spec.maxDigit, 6)
  assert.strictEqual(msg.spec.digitCount, 7)
}

// buildStartMessage: a two-digit maxDigit throws up front, before any
// solve runs -- not only once a solution is found to stringify. A shipped
// board already reaches this (examples/skyscraper/PUZZLE_LINK_10x10.txt
// declares maxDigit 10), so a zero-solution run on such a board must still
// fail loud rather than report a clean "0 solutions".
const wideDoc = {
  puzzle: {
    type: 'custom',
    width: 10,
    height: 10,
    maxDigit: 10,
    cells: Array(100).fill({}),
    constraints: []
  }
}
assert.throws(() => buildStartMessage(wideDoc), /maxDigit 10 is not a single digit/)
// `wide` opts out: the board's digits go past 9 and solutions come back as lists.
assert.strictEqual(buildStartMessage({ puzzle: { ...wideDoc.puzzle } }, { wide: true }).spec.maxDigit, 10)
// The guard holds at both solve entry points, which reach buildStartMessage
// through withStartedWorker: without `wide` a two-digit board is refused
// before it solves, and with it the solutions come back as value lists. A 2x1
// board of 9-10 with no rule has all four fillings.
{
  const twoCells = () => ({ puzzle: { type: 'custom', width: 2, height: 1, minDigit: 9, maxDigit: 10, cells: Array(2).fill({}), constraints: [] } })
  await assert.rejects(() => solveDocument(twoCells()), /maxDigit 10 is not a single digit/)
  await assert.rejects(() => logicalSolveDocument(twoCells()), /maxDigit 10 is not a single digit/)
  const { solutions } = await solveDocument(twoCells(), { wide: true })
  assert.deepStrictEqual(solutions, [[9, 9], [9, 10], [10, 9], [10, 10]])
}
console.log('bundle-solve-lib: buildStartMessage two-digit-maxDigit guard ok')

// buildStartMessage: a non-given value (an outside clue on a frame
// board) still populates the grid. The worker protocol makes no given/
// non-given distinction (bundle.claude.js:11479 applyInitialGridToState);
// only the document does, for the app's own display. See
// examples/numbered-rooms/build_clued.py's `fill_ring` and
// docs/real-app-timing.md's "Numbered Rooms, Skyscraper" note.
{
  const doc = {
    puzzle: {
      type: 'custom',
      width: 2,
      height: 1,
      cells: [{ value: 3 }, {}],
      constraints: []
    }
  }
  const msg = buildStartMessage(doc)
  assert.deepStrictEqual(msg.grid, [3, 0, 4294967295, 0])
}

console.log('bundle-solve-lib: buildStartMessage ok')

// solveDocument: the without-GAC link (house-gac/base) has exactly one
// solution, matching CP-SAT. The solve, the CP-SAT model and the derivation
// of this literal are docs/research/429-headless-solver-calibration.md's
// "CP-SAT cross-check" section, not re-run here.
{
  const CPSAT_SOLUTION = '265783149387149562941562783594627831726831495138495627413956278872314956659278314'
  const doc = decodeLinkFile(new URL('../house-gac/base/PUZZLE_LINK.txt', import.meta.url).pathname)
  const { solutions, ms } = await solveDocument(doc)
  assert.strictEqual(solutions.length, 1)
  assert.strictEqual(solutions[0], CPSAT_SOLUTION)
  assert.ok(Number.isFinite(ms) && ms > 0)
}
console.log('bundle-solve-lib: solveDocument unique-solution ok')

// solveDocument: a link whose clues are non-given entered values (a
// frame board's outside clues, not blank/interactive here) still solves as
// the puzzle it encodes, not as the unclued board. A grid built from
// `cell.given ? ... : EMPTY_VALUE` drops every non-given value, and this link
// then runs unconstrained and never terminates. Recorded verdict: unique
// (docs/frame-link-verdicts.md).
{
  const doc = decodeLinkFile(new URL('../../examples/numbered-rooms/PUZZLE_LINK_clued.txt', import.meta.url).pathname)
  const { solutions } = await solveDocument(doc)
  assert.strictEqual(solutions.length, 1)
}
console.log('bundle-solve-lib: solveDocument non-given-values ok')

// A plain 4x4 sudoku (2x2 boxes) whose rows and columns are declared by the
// same "Rows & Columns" backend the shipped boards use
// (docs/research/406-gac-demo/tools/rowcol9-main.js, DifferentDigitsComponent
// per row/column since a bare custom doc has no built-in ones).
const ROWCOL_BACKEND = `
function postprocessJSON (json, input, helpers) {
  function getRowsAndColumns () {
    return [
      ['row ', helpers.geometry.getAllRows()],
      ['column ', helpers.geometry.getAllColumns()]
    ].flatMap(([type, lines]) =>
      [...lines].map((line, i) => ({ name: \`\${type}\${i + 1}\`, cells: line.map(c => c | 0) }))
    )
  }
  const components = getRowsAndColumns().map(({ name, cells }) => new DifferentDigitsComponent(name, cells))
  for (const component of components) puzzle.addConstraintComponent(component)
}
postprocessJSON(undefined, undefined, helpers)
`

function rowsAndColumnsConstraint () {
  return {
    type: 1000,
    input: {},
    style: {},
    definition: { name: 'Rows & Columns', input: [], backend: { type: 'code', code: ROWCOL_BACKEND }, components: [] }
  }
}

function boxRegionsConstraint (boxSize, width, height) {
  const regions = []
  for (let r = 0; r < height; r++) {
    for (let c = 0; c < width; c++) {
      regions.push(Math.floor(r / boxSize) * (width / boxSize) + Math.floor(c / boxSize))
    }
  }
  return { type: 1, regions }
}

// solveDocument: exactly two solutions
// A solved 4x4 grid with four cells blanked so that swapping two digit pairs
// across the top two boxes both still satisfy every row, column and box --
// found by brute-force CP-SAT search over which pairs to blank (recorded in
// the commit body), not re-derived here.
{
  const solved = [
    [1, 2, 3, 4],
    [3, 4, 1, 2],
    [2, 1, 4, 3],
    [4, 3, 2, 1]
  ]
  const blanked = new Set(['0,0', '0,1', '2,0', '2,1'])
  const cells = []
  for (let r = 0; r < 4; r++) {
    for (let c = 0; c < 4; c++) {
      cells.push(blanked.has(`${r},${c}`) ? {} : { given: true, value: solved[r][c] })
    }
  }
  const doc = {
    puzzle: {
      type: 'custom',
      width: 4,
      height: 4,
      minDigit: 1,
      maxDigit: 4, // declared: an undeclared range is 1..9
      cells,
      constraints: [boxRegionsConstraint(2, 4, 4), rowsAndColumnsConstraint()]
    }
  }
  const { solutions } = await solveDocument(doc)
  assert.strictEqual(solutions.length, 2)
  assert.notStrictEqual(solutions[0], solutions[1])
  // Wrapped anti-diagonal regions clash with the givens, so the solver
  // rejects the grid when it sees them; marked "Disable for solver",
  // solveDocument must still find two.
  const diagonals = { type: 1, regions: cells.map((_, i) => (Math.floor(i / 4) + i % 4) % 4) }
  const withRule = extra => ({ puzzle: { ...doc.puzzle, constraints: [...doc.puzzle.constraints, extra] } })
  await assert.rejects(() => solveDocument(withRule(diagonals)), /rejected the initial grid/)
  assert.strictEqual((await solveDocument(withRule({ ...diagonals, solverIgnored: true }))).solutions.length, 2)
}
console.log('bundle-solve-lib: solveDocument two-solutions ok')

// solveDocument: a custom component's update runs, and its throw makes
// the run throw. The bundle itself only logs a component's thrown error
// (logConstraintError, bundle.claude.js:9911) and carries on -- wrong for a
// batch scorer, so solveDocument makes console.error throw for the run
// (see its comment).
{
  const THROWING_MAIN = `
puzzle.addConstraintComponent(new ThrowingComponent('boom', [0]))
`
  const THROWING_COMPONENT = `
function* update (instance, puzzle) {
  throw new Error('deliberate test failure')
}
`
  const doc = {
    puzzle: {
      type: 'custom',
      width: 2,
      height: 2,
      cells: [{}, {}, {}, {}],
      constraints: [
        {
          type: 1000,
          input: {},
          style: {},
          definition: {
            name: 'Throws',
            input: [],
            backend: { type: 'code', code: THROWING_MAIN },
            components: [{ name: 'ThrowingComponent', code: THROWING_COMPONENT }]
          }
        }
      ]
    }
  }
  await assert.rejects(() => solveDocument(doc), /deliberate test failure/)
}
console.log('bundle-solve-lib: solveDocument throwing-component ok')

// logicalSolveDocument: the app's logical solver (repeated single steps, the
// AutoStep button's loop) on a "sudoku" document. It finishes a board logic
// can finish, stops without guessing on one it cannot, refuses a board
// whose givens already break a rule, and throws when a step breaks the board.
{
  const SOLVED = '197523468526948713438716952319854627652397184784162539941235876275689341863471295'
  const sudokuDoc = blanks => ({
    puzzle: {
      type: 'sudoku',
      width: 9,
      height: 9,
      cells: [...SOLVED].map((d, i) => (blanks.includes(i) ? {} : { value: Number(d), given: true })),
      constraints: [{ type: 0 }]
    }
  })
  // Row 4 and column 6 emptied: singles fill them.
  const lines = [...Array(9).keys()].flatMap(k => [36 + k, k * 9 + 6])
  const easy = await logicalSolveDocument(sudokuDoc(lines))
  assert.deepStrictEqual(easy, { grid: SOLVED, solved: true })

  // A deadly pattern (r1c6, r1c9, r2c6, r2c9 hold 3 8 / 8 3): two solutions,
  // so logic must stop with those four cells open.
  const deadly = await logicalSolveDocument(sudokuDoc([5, 8, 14, 17]))
  assert.strictEqual(deadly.solved, false)
  assert.strictEqual(deadly.grid, [...SOLVED].map((d, i) => ([5, 8, 14, 17].includes(i) ? '.' : d)).join(''))

  // `trace` adds each cell's final candidates, as a digit mask, and every
  // step's deduction descriptions in order: the four deadly cells keep 3 and
  // 8, and the easy board's steps include a single.
  const traced = await logicalSolveDocument(sudokuDoc([5, 8, 14, 17]), { trace: true })
  assert.deepStrictEqual({ grid: traced.grid, solved: traced.solved }, deadly)
  for (const c of [5, 8, 14, 17]) assert.strictEqual(traced.candidates[c], (1 << 3) | (1 << 8), `cell ${c} keeps 3 and 8`)
  assert.deepStrictEqual(traced.deductions, [], 'no step changes the deadly board')
  const easyTrace = await logicalSolveDocument(sudokuDoc(lines), { trace: true })
  assert.ok(easyTrace.deductions.some(d => /Single$/.test(d.type)), `a single fills the easy board: ${JSON.stringify(easyTrace.deductions.slice(0, 3))}`)

  const broken = sudokuDoc([])
  broken.puzzle.cells[1] = { value: 1, given: true }
  await assert.rejects(() => logicalSolveDocument(broken), /rejected the initial grid/)

  // A board that starts valid and breaks only once a step has run: a custom
  // component stops the board as soon as cell 0 is solved. The starting grid
  // passes (cell 0 is open), the step that fills cell 0 wakes the component,
  // and the solve must throw rather than report the broken grid as an answer.
  const trapped = sudokuDoc([0, 1])
  trapped.puzzle.constraints.push({
    type: 1000,
    input: {},
    style: {},
    definition: {
      name: 'Trap',
      input: [],
      backend: { type: 'code', code: "puzzle.addConstraintComponent(new TrapComponent('trap', [0]))" },
      components: [{ name: 'TrapComponent', code: "function * update (instance, puzzle) {\n  if (puzzle.hasValue(0)) yield puzzle.stop('the trap closed')\n}" }]
    }
  })
  await assert.rejects(() => logicalSolveDocument(trapped), /a logic step broke the board: the trap closed/)
}
console.log('bundle-solve-lib: logicalSolveDocument ok')

// bundle-logic.mjs: one result line per document line, in order, and a
// rejected board answers with its error instead of ending the batch.
{
  const cells = Array.from({ length: 81 }, () => ({}))
  const open = { puzzle: { type: 'sudoku', width: 9, height: 9, cells, constraints: [{ type: 0 }] } }
  const clash = structuredClone(open)
  clash.puzzle.cells[0] = clash.puzzle.cells[1] = { value: 5, given: true }
  const run = spawnSync(process.execPath, [new URL('./bundle-logic.mjs', import.meta.url).pathname], {
    input: [open, clash].map(d => JSON.stringify(d)).join('\n') + '\n',
    encoding: 'utf8'
  })
  assert.strictEqual(run.status, 0, run.stderr)
  const [first, second, ...rest] = run.stdout.trim().split('\n').map(l => JSON.parse(l))
  assert.deepStrictEqual(first, { grid: '.'.repeat(81), solved: false })
  assert.match(second.error, /rejected the initial grid/)
  assert.deepStrictEqual(rest, [])
}
console.log('bundle-logic: batch ok')

// bundle-solve.mjs: the CLI module loads: its imports resolve, and
// loading it does not run the CLI (there is no argv here to run it on).
await import('./bundle-solve.mjs')
console.log('bundle-solve: module imports ok')

// bundle-solve.mjs: run directly, it runs the CLI: no argument is
// the usage error and a failing exit, not a silent success.
const cli = new URL('./bundle-solve.mjs', import.meta.url).pathname
const link = `${mkdtempSync(`${tmpdir()}/bundle solve `)}/cli.mjs` // a symlink, in a path with a space
symlinkSync(cli, link)
for (const path of [cli, link]) {
  const run = spawnSync(process.execPath, [path], { encoding: 'utf8' })
  assert.notStrictEqual(run.status, 0)
  assert.match(run.stderr, /usage: bundle-solve\.mjs <link_file>/)
}
console.log('bundle-solve: direct and symlinked runs ok')
