// The line's support cache (#1018). The app's search backtracks to candidate
// states it has seen, and `instance` outlives every search node, so a line
// keeps its support per candidate state. Two checks on one long-lived
// instance walked through a random sequence of states with revisits: each
// `update` yields exactly what a fresh instance yields on that state, and a
// revisited state is answered without enumerating again. A pool larger than
// the cache runs the same walk through evictions, and a state the full cache
// dropped is enumerated again.
// Run: node examples/greatest-line/support-cache.test.mjs

import assert from 'assert'
import { construct, installGlobals, makeIo, makePuzzle, makeRng, patchSource, randomCandidates, shuffle } from '../_shared/harness-lib.mjs'
import { legalLine } from './fixture.mjs'

const HERE = import.meta.dirname
const { load } = makeIo(HERE)

// The enumeration counted through a global, so the count reads every call the
// instance makes, cached or not.
const ENUM = 'function enumerateSupport (cand, sees, lo, need = null) {'
const counted = load('GreatestLineComponent.js', ['SUPPORT_CACHE_MAX'], src =>
  patchSource(src, ENUM, ENUM + '\n  globalThis.enumerateCalls++'))
const fresh = load('GreatestLineComponent.js')
const CAP = counted.SUPPORT_CACHE_MAX
assert.ok(Number.isInteger(CAP) && CAP >= 2, `the cache holds a whole number of states: ${CAP}`)

const { rnd } = makeRng(1018)
const N = 6
const HOUSES = [[0, 1, 2]]

// A pool of distinct states, each cell's candidates keeping a legal line's
// digit, so most states have a filling and the enumeration has work to do.
// The house may repeat a digit: a dead state is compared like a live one.
// Each state is a list of candidate lists, one per cell. Each draw has its own
// seed: one makeRng stream repeats after a few hundred states, too few to fill
// the cache (#1028).
function statePool (size, lo, hi) {
  const pool = new Map()
  for (let tries = 0; pool.size < size; tries++) {
    assert.ok(tries < 100 * size, `only ${pool.size} distinct states of ${size} drawn`)
    const draw = makeRng(1018 + 7919 * tries).rnd
    const state = legalLine(draw, N, lo, hi).map(d => randomCandidates(draw, lo, hi, d).sort((a, b) => a - b))
    pool.set(JSON.stringify(state), state)
  }
  return [...pool.values()]
}

const changesOn = (mod, inst, state) => {
  const p = makePuzzle(Object.fromEntries(state.map((s, c) => [c, s[0]])), c => state[c], { houses: HOUSES })
  return JSON.stringify([...mod.update(inst, p)])
}

// Walk `steps` states on one instance, every state of `pool` in order first
// and then drawn at random; return the number of enumerations it made.
function walk (label, pool, steps) {
  const line = shuffle(rnd, Array.from({ length: N }, (_, i) => i))
  const inst = construct(counted, 'greatest-line', line)
  globalThis.enumerateCalls = 0
  for (let s = 0; s < steps; s++) {
    const state = s < pool.length ? pool[s] : pool[(rnd() * pool.length) | 0]
    const want = changesOn(fresh, construct(fresh, 'greatest-line', line), state)
    assert.strictEqual(changesOn(counted, inst, state), want, `${label}, step ${s}: the cached answer differs from a fresh one on ${JSON.stringify(state)}`)
  }
  return globalThis.enumerateCalls
}

for (const [lo, hi] of [[1, 9], [0, 8]]) {
  installGlobals(lo, hi)
  // Fewer states than the cache holds: each is enumerated once at most.
  const small = statePool(Math.min(CAP, 12), lo, hi)
  const calls = walk(`${lo}-${hi} within the cap`, small, 300)
  assert.ok(calls <= small.length, `${lo}-${hi}: ${calls} enumerations over ${small.length} states revisited 300 times; each revisit should hit the cache`)
  // More states than it holds: evictions never return a wrong answer.
  const big = statePool(CAP + 5, lo, hi)
  walk(`${lo}-${hi} past the cap`, big, 3 * (CAP + 5))
  // And the cache is bounded: after every state once, in order, the first
  // has been dropped and costs an enumeration again.
  const inst = construct(counted, 'greatest-line', Array.from({ length: N }, (_, i) => i))
  for (const state of big) changesOn(counted, inst, state)
  const before = globalThis.enumerateCalls
  changesOn(counted, inst, big[0])
  assert.strictEqual(globalThis.enumerateCalls, before + 1, `${lo}-${hi}: after ${big.length} states the first is still cached; the cache never evicts`)
}
console.log('PASS')
