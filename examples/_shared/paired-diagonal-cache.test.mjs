// The paired diagonal component's support cache and its idle skip (#1055).
// The app's search backtracks to candidate states it has seen, and `instance`
// outlives every search node, so each clue keeps its supports per candidate
// state, as Greatest Line's `lineSupport` does (#1018). Checks on one
// long-lived instance of a crossing pair, stepped through a random sequence of
// states with revisits:
//   - each `update` yields exactly what a fresh instance yields on that state;
//   - a revisited state is answered without sweeping a diagonal again;
//   - past the cache's cap the answers stay right, and a dropped state is
//     swept again, so the cache is bounded;
//   - an `update` on the masks its last call left untouched, having removed
//     nothing, looks up no support at all.
// Run: node examples/_shared/paired-diagonal-cache.test.mjs

import assert from 'assert'
import { construct, fixpoint, installGlobals, makeIo, makePuzzle, makeRng, patchSource, randomCandidates } from './harness-lib.mjs'

const { load } = makeIo(import.meta.dirname)

// Sweeps and support lookups counted through globals, so the counts read every
// call the instance makes, cached or not.
const SWEEP = 'function sweepSupports (sweep, masks, wanted) {'
const LOOKUP = 'function supports (instance, side, masks, wanted) {'
const counting = () => load('PairedDiagonalComponent.js', ['SUPPORT_CACHE_MAX'], src =>
  patchSource(patchSource(src, SWEEP, SWEEP + '\n  globalThis.sweeps++'), LOOKUP, LOOKUP + '\n  globalThis.lookups++'))

// A pair crossing at cell 2. Truth: A = 3, 3, 3, 4 sums to 13 and holds three
// 3s, so it is the little killer only; B = 5, 3, 6 holds one 3 and sums to 14,
// so it is the look-and-say clue only.
const CLUE = '13'
const CELLS_A = [0, 1, 2, 3]
const CELLS_B = [4, 2, 5]
const TRUTH = { 0: 3, 1: 3, 2: 3, 3: 4, 4: 5, 5: 6 }
const { rnd } = makeRng(1055)

const newPair = mod => construct(mod, 'pair', CLUE, CELLS_A, CLUE, CELLS_B)

// One update on `state` (cell -> candidates); its changes, as JSON.
function changesOn (mod, inst, state) {
  const p = makePuzzle(TRUTH, c => state[c])
  return JSON.stringify([...mod.update(inst, p)])
}

function statePool (size, lo, hi) {
  const pool = new Map()
  for (let tries = 0; pool.size < size; tries++) {
    assert.ok(tries < 100 * size, `only ${pool.size} distinct states of ${size} drawn`)
    const state = Object.fromEntries(Object.entries(TRUTH).map(([c, v]) => [c, randomCandidates(rnd, lo, hi, v).sort((a, b) => a - b)]))
    pool.set(JSON.stringify(state), state)
  }
  return [...pool.values()]
}

for (const [lo, hi] of [[1, 9], [1, 16]]) {
  installGlobals(lo, hi)
  const counted = counting()
  const fresh = load('PairedDiagonalComponent.js')
  const CAP = counted.SUPPORT_CACHE_MAX
  assert.ok(Number.isInteger(CAP) && CAP >= 2, `the cache holds a whole number of states: ${CAP}`)

  // Step through `steps` states on one instance, every state of `pool` in order first
  // and then drawn at random; return the sweeps it made.
  const sweepPool = (label, pool, steps) => {
    const inst = newPair(counted)
    globalThis.sweeps = 0
    globalThis.lookups = 0
    for (let s = 0; s < steps; s++) {
      const state = s < pool.length ? pool[s] : pool[(rnd() * pool.length) | 0]
      const want = changesOn(fresh, newPair(fresh), state)
      assert.strictEqual(changesOn(counted, inst, state), want, `${label}, step ${s}: the cached answer differs from a fresh one on ${JSON.stringify(state)}`)
    }
    return globalThis.sweeps
  }

  // Fewer states than the cache holds: after the first pass over the pool,
  // revisits sweep nothing.
  const small = statePool(12, lo, hi)
  const firstPass = sweepPool(`${lo}-${hi} first pass`, small, small.length)
  assert.ok(firstPass > 0, `${lo}-${hi}: the first pass swept nothing, so the count reads no sweep`)
  const inst = newPair(counted)
  for (const state of small) changesOn(counted, inst, state)
  globalThis.sweeps = 0
  for (let s = 0; s < 300; s++) changesOn(counted, inst, small[(rnd() * small.length) | 0])
  assert.strictEqual(globalThis.sweeps, 0, `${lo}-${hi}: 300 revisits of ${small.length} seen states swept ${globalThis.sweeps} diagonals`)

  // More states than it holds: evictions never return a wrong answer.
  const big = statePool(CAP + 5, lo, hi)
  sweepPool(`${lo}-${hi} past the cap`, big, 2 * (CAP + 5))
  // And the cache is bounded: after every state once, in order, the first has
  // been dropped and is swept again.
  const bounded = newPair(counted)
  for (const state of big) changesOn(counted, bounded, state)
  globalThis.sweeps = 0
  changesOn(counted, bounded, big[0])
  assert.ok(globalThis.sweeps > 0, `${lo}-${hi}: after ${big.length} states the first is still cached; the cache never evicts`)

  // The idle skip: once an update removed nothing, another on the same masks
  // returns before looking up a support.
  for (const state of small) {
    const p = makePuzzle(TRUTH, c => state[c])
    const pair = newPair(counted)
    fixpoint(counted, pair, p)
    if (p.stopMessage() !== null || [...p._cand.values()].some(s => s.size === 0)) continue
    globalThis.lookups = 0
    assert.strictEqual(JSON.stringify([...counted.update(pair, p)]), '[]', `${lo}-${hi}: an update at its fixpoint removed something`)
    assert.strictEqual(globalThis.lookups, 0, `${lo}-${hi}: an update on unchanged masks looked up ${globalThis.lookups} supports`)
  }
}
console.log('paired-diagonal-cache.test.mjs: ok')
