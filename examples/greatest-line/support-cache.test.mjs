// The line's support cache (#1018). The app's search backtracks to candidate
// states it has seen, and `instance` outlives every search node, so a line
// keeps its support per candidate state. Two checks on one long-lived
// instance walked through a random sequence of states with revisits: each
// `update` yields exactly what a fresh instance yields on that state, and a
// revisited state is answered without enumerating again. A pool larger than
// the cache runs the same walk through evictions, and a state the full cache
// dropped is enumerated again. The grouped count's filtered-support cache is
// checked on the threshold, and both caches on the 1-29 range, where a mask
// spans 30 bits and two states can differ only above digit 15.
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
// Each state is a list of candidate lists, one per cell.
function statePool (size, lo, hi) {
  const pool = new Map()
  for (let tries = 0; pool.size < size; tries++) {
    assert.ok(tries < 100 * size, `only ${pool.size} distinct states of ${size} drawn`)
    const state = legalLine(rnd, N, lo, hi).map(d => randomCandidates(rnd, lo, hi, d).sort((a, b) => a - b))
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

// The grouped count's filtered-support cache (#1019) keys on the threshold:
// one part, one candidate state, one count, two thresholds. A 4-cell line
// inside one house, every cell open: the fillings with exactly one cell of 4
// or more keep different digits from those with exactly one of 5 or more, so
// an answer reused across t would remove a digit the other threshold needs.
{
  installGlobals(1, 9)
  const filtering = load('GreatestLineComponent.js', ['filteredSupport', 'enumerateSupport'])
  const sees = [0b1110, 0b1101, 0b1011, 0b0111]
  const cand = sees.map(() => 0b1111111110)
  const part = { pos: 0b1111, sees }
  for (const t of [4, 5, 4]) {
    const got = filtering.filteredSupport(part, cand, 1, t, 1).keep
    const want = filtering.enumerateSupport(cand, sees, 1, { pos: 0b1111, t, count: 1 }).keep
    assert.deepStrictEqual(got, want, `t = ${t}: the cached filtered support equals a fresh one`)
  }
  assert.notDeepStrictEqual(filtering.filteredSupport(part, cand, 1, 4, 1).keep, filtering.filteredSupport(part, cand, 1, 5, 1).keep, 't = 4 and t = 5 filter differently here, so the check can tell them apart')
}
// 1-29 is the shipped range: a mask there spans 30 bits, and the cache key
// must tell two states apart that differ only in a digit above 15. A 6-cell
// line is past the enumeration cutoff at 29 digits, so only the answers are
// compared, through the same walk (the enumeration count does not apply).
installGlobals(1, 29)
walk('1-29 within the cap', statePool(40, 1, 29), 400)
walk('1-29 past the cap', statePool(CAP + 5, 1, 29), 3 * (CAP + 5))
// The filtered-support cache has its own key: the same pair, one part.
{
  const filtering = load('GreatestLineComponent.js', ['filteredSupport', 'enumerateSupport'])
  const low = (1 << 15) - 2
  const sees = [0b11110, 0b11101, 0b11011, 0b10111, 0b01111]
  const part = { pos: 0b11111, sees }
  const states = [[low, low, low, low, low], [low | (1 << 20), low, low, low, low]]
  // Fresh answers, taken before the cache sees either state.
  const want = states.map(cand => filtering.enumerateSupport(cand, sees, 1, { pos: part.pos, t: 20, count: 1 }).keep)
  for (const k of [0, 1, 0]) {
    assert.deepStrictEqual(filtering.filteredSupport(part, states[k], 1, 20, 1).keep, want[k], `state ${k}: the cached filtered support equals a fresh one`)
  }
  assert.notDeepStrictEqual(want[0], want[1], 'the two states differ in filtered support, so the check can tell them apart')
}
// The collision a random pool rarely draws: two states equal in every digit
// below 16 and different above. A key that dropped the high half would answer
// the second with the first's support.
{
  const bound = load('GreatestLineComponent.js', ['lineSupport', 'boundSupport'])
  const low = (1 << 15) - 2
  const base = [low, low, low, low, low]
  const wide = [low | (1 << 29), low, low, low, low]
  const inst = { line: [0, 1, 2, 3, 4] }
  for (const cand of [base, wide, base]) {
    assert.deepStrictEqual(bound.lineSupport(inst, null, cand, 1, 29), bound.boundSupport(cand), `states ${cand[0]}: the cached support equals a fresh one`)
  }
  assert.notDeepStrictEqual(bound.boundSupport(base), bound.boundSupport(wide), 'the two states differ in support, so the check can tell them apart')
}
console.log('PASS')
