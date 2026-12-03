// takeover/main-takeover.js, run by the app's own solver bundle: each board
// below carries the rule as the app registers it, with and without the
// takeover constraint, and the candidates after setup are compared.
//
// Part of `just test`; run alone with:
//
//   node examples/count-digits-gac/takeover.test.mjs

import assert from 'assert'
import { readFileSync } from 'fs'
import { fileURLToPath } from 'url'
import { loadBundle } from '../_shared/bundle-load.mjs'
import { decodeLinkFile, failOnLoggedError, solveDocument } from '../_shared/bundle-solve-lib.mjs'
import { assembleSource } from '../_shared/include.mjs'

const file = name => fileURLToPath(new URL(name, import.meta.url))
const source = name => assembleSource(file(name))

const custom = (name, backend, components = []) => ({
  type: 1000,
  definition: {
    name,
    input: [],
    backend: { type: 'code', code: backend },
    components: components.map(([component, code]) => ({ type: 'code', name: component, code }))
  },
  input: {},
  style: {}
})

const takeover = custom('Takeover', source('takeover/main-takeover.js'),
  ['CountDigitsGacComponent', 'RequiredDigitsGacComponent']
    .map(name => [name, source(`${name}.js`)]))

const DIGITS = 0b1111111110 // 1..9
const mask = (...digits) => digits.reduce((m, d) => m | (1 << d), 0)

// Sets up a bare 9x9 custom board holding `constraints`, narrows the cells in
// `filters` to their masks, and returns every cell's candidate mask once the
// solver has propagated. Any error the bundle logs fails the run.
async function candidates (constraints, filters = {}) {
  const { exposed } = loadBundle({ expose: ['buildSolverStateFromPuzzle', 'applyInitialGridToState'] })
  const spec = { size: { width: 9, height: 9 }, minDigit: 1, maxDigit: 9, digitCount: 9, type: 1 }
  const grid = []
  for (let cell = 0; cell < 81; cell++) grid.push(4294967295, filters[cell] ?? 0)
  return failOnLoggedError(() => {
    const state = exposed.buildSolverStateFromPuzzle({ spec, constraints: constraints.map(config => ({ config })) })
    const result = exposed.applyInitialGridToState(state, grid)
    assert.ok('changed' in result, `the board broke: ${result.message}`)
    return state.cells.map(cell => cell.candidates)
  })
}

// A quadruple wanting 1 and 2 over r1c1 r1c2 r2c1 r2c2, where only the first
// two can still hold either digit: they take 1 and 2 between them. The
// built-in waits until the group is nearly full, so it removes nothing.
const quadruple = { type: 303, clues: [{ corner: 11, digits: [1, 2] }] }
const rest = DIGITS & ~mask(1, 2)
const quadrupleFilters = { 9: rest, 10: rest }

// The same circle low on the right, on r8c8 r8c9 r9c8 r9c9.
const farQuadruple = { type: 303, clues: [{ corner: 88, digits: [1, 2] }] }
const farFilters = { 79: rest, 80: rest }

{
  const alone = await candidates([quadruple], quadrupleFilters)
  assert.strictEqual(alone[0], DIGITS, 'the built-in quadruple already prunes this: the case proves nothing')
  const upgraded = await candidates([quadruple, takeover], quadrupleFilters)
  assert.deepStrictEqual([upgraded[0], upgraded[1]], [mask(1, 2), mask(1, 2)])
  console.log('ok  a drawn quadruple is upgraded')
}

{
  // The app registers constraints in list order, so the takeover sees only the
  // rules listed above it (README.md).
  const both = await candidates([quadruple, takeover, farQuadruple], { ...quadrupleFilters, ...farFilters })
  assert.deepStrictEqual([both[0], both[70]], [mask(1, 2), DIGITS])
  console.log('ok  the quadruple above the takeover is upgraded, the one below is not')
}

// A count over r1c1..r1c3 of the digit 5, counted in r9c9, with two targets
// already unable to hold it: the counter can only be 1 (or 0, which no cell
// holds).
const noFive = DIGITS & ~mask(5)
const countFilters = { 1: noFive, 2: noFive }
for (const [label, construct] of [
  ['CountDigits', 'new CountDigitsComponent("a count", 1 << 5, 80, [0, 1, 2])'],
  ['CountDigit', 'new CountDigitComponent("a count", 5, 80, [0, 1, 2])']
]) {
  const rule = custom('Count', `puzzle.addConstraintComponent(${construct})`)
  const alone = await candidates([rule], countFilters)
  assert.strictEqual(alone[80], DIGITS, 'the built-in already prunes this: the case proves nothing')
  const upgraded = await candidates([rule, takeover], countFilters)
  assert.strictEqual(upgraded[80], mask(1))
  console.log(`ok  a built-in ${label} registration is upgraded`)
}

{
  // RequiredDigitsGacComponent refuses a group over 24 cells. That group keeps
  // its built-in component, and the others are still upgraded: the refused one
  // sits on r1..r3, which the scan reaches before the quadruple low down.
  const wide = custom('Wide', 'puzzle.addConstraintComponent(new RequiredDigitsComponent("a wide group", [3], Array.from({ length: 25 }, (_, i) => i)))')
  const realWarn = console.warn
  const warned = []
  console.warn = message => warned.push(String(message))
  try {
    const upgraded = await candidates([wide, farQuadruple, takeover], farFilters)
    assert.deepStrictEqual([upgraded[70], upgraded[71]], [mask(1, 2), mask(1, 2)])
  } finally {
    console.warn = realWarn
  }
  assert.ok(warned.some(line => line.includes('a wide group')), `no warning names the skipped group: ${warned}`)
  console.log('ok  a group the stronger component refuses is skipped, by name')
}

{
  // Any other failure is no refusal: it reaches the app's error log.
  const emptyBoxes = custom('Takeover', source('takeover/main-takeover.js'))
  await assert.rejects(candidates([quadruple, emptyBoxes]), /RequiredDigitsGacComponent is not defined/)
  console.log('ok  a takeover missing its components fails loud')
}

// A board with nothing to take over sets up clean.
assert.strictEqual((await candidates([takeover]))[0], DIGITS)
console.log('ok  an empty board')

// The committed boards, searched whole: the takeover removes no digit the
// solution needs, so each still has exactly the solution it was built from.
for (const [link, gen] of [
  ['takeover/PUZZLE_LINK.txt', 'sparse/gen.json'],
  ['takeover/quadruples/PUZZLE_LINK.txt', 'takeover/quadruples/gen.json']
]) {
  const { solutions } = await solveDocument(decodeLinkFile(file(link)))
  assert.deepStrictEqual(solutions, [JSON.parse(readFileSync(file(gen), 'utf8')).grid.flat().join('')])
  console.log(`ok  ${link} keeps its one solution`)
}
