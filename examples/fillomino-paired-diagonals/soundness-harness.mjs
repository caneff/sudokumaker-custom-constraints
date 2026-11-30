// Soundness fuzz for this example's board: the component the committed link
// registers (the shared PairedDiagonalComponent, assembled from main.js's own
// groups) never removes a digit of the board's solution, across random partial
// states built around it, and its `validate` accepts the solution. The
// component's own pools, with their crossing kinds and both sides of the
// length cap, are examples/_shared/soundness-harness.mjs; what this adds is
// the real board's pairs, as main code registers them, on a digit range that
// reaches 29.

import assert from 'assert'
import { join } from 'path'
import { construct, finishHarness, fuzzSoundness, installGlobals, makeIo, makeRng, makeSeeder } from '../_shared/harness-lib.mjs'
import { cap, linkDocument, registeredPairs, solution } from './fixture.mjs'

const { load } = makeIo(join(import.meta.dirname, '..', '_shared'))
const { rnd } = makeRng(1048)

installGlobals(1, cap)
const mod = load('PairedDiagonalComponent.js')
const { mine } = linkDocument()
const registered = registeredPairs(mine.input.groups)
assert.ok(registered.length > 0, 'the link registers no pair')

const truth = Object.fromEntries(solution.map((v, c) => [c, v]))
const parts = registered.map(([name, ...args]) => ({ mod, inst: construct(mod, name, ...args) }))
const seed = makeSeeder(rnd, Array.from({ length: cap }, (_, i) => i + 1))
for (const [, , cellsA, , cellsB] of registered) {
  assert.ok(cellsA.length >= 1 && cellsB.length >= 1, 'a clue with no cells')
  assert.ok([...cellsA, ...cellsB].every(c => solution[c] >= 1), 'a cell off the board')
}

const result = fuzzSoundness('board', {
  iters: 4000,
  draw: () => ({ truth, seed, parts: parts.map(p => ({ mod, inst: p.inst })), note: `${registered.length} pairs` })
})
assert.ok(result.fired > 1000, `only ${result.fired} of 4000 states pruned`)
finishHarness(result.ok)
