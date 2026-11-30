// Soundness fuzz for this example's board: the component the committed link
// registers (the shared PairedDiagonalComponent, assembled from main.js's own
// groups) never removes a digit of the board's solution, across random partial
// states built around it, and its `validate` accepts the solution. The
// component's own pools, with their crossing kinds and both sides of the
// length cap, are examples/_shared/soundness-harness.mjs; what this adds is
// the real board's pairs, as main code registers them, with the board's rows,
// columns and boxes declared, so the exact walk keeps a box's cells distinct.

import assert from 'assert'
import { join } from 'path'
import { construct, finishHarness, fuzzSoundness, installGlobals, makeIo, makeRng, makeSeeder, sudokuHouses } from '../_shared/harness-lib.mjs'
import { digitsOf, linkDocument, registeredPairs, solution } from './fixture.mjs'

const { load } = makeIo(join(import.meta.dirname, '..', '_shared'))
const { rnd } = makeRng(1047)

installGlobals(1, 9)
const mod = load('PairedDiagonalComponent.js')
const { mine } = linkDocument()
const registered = registeredPairs(mine.input.groups)
assert.ok(registered.length > 0, 'the link registers no pair')

// Each pair's roles on the true solution: the clues of a pair sum and read as
// look-and-say the way the board says, which the component's own validate
// checks on the filled board.
const truth = Object.fromEntries(solution.map((v, c) => [c, v]))
const parts = registered.map(([name, ...args]) => ({ mod, inst: construct(mod, name, ...args) }))
const seed = makeSeeder(rnd, [1, 2, 3, 4, 5, 6, 7, 8, 9])
for (const [, , cellsA, , cellsB] of registered) {
  assert.ok(cellsA.length >= 1 && cellsB.length >= 1, 'a clue with no cells')
  assert.ok([...cellsA, ...cellsB].every(c => digitsOf([c])[0] >= 1), 'a cell off the board')
}

const result = fuzzSoundness('board', {
  iters: 4000,
  draw: () => ({ truth, houses: sudokuHouses(), seed, parts: parts.map(p => ({ mod, inst: p.inst })), note: `${registered.length} pairs` })
})
assert.ok(result.fired > 1000, `only ${result.fired} of 4000 states pruned`)
finishHarness(result.ok)
