// Soundness fuzz for GreatestLineComponent: zero removed true candidates.
//
// Pools, per #1004: bare lines (no cell sees another, digits repeat), lines
// that cross boxes (random houses over part of the line, each declared only
// over cells whose true digits differ, so repeats sit across the houses),
// lines inside one house (all digits distinct), lengths from 3 to two past
// the enumeration threshold so the min/max fallback runs too, and digit
// ranges other than 1-9, 0-based and wider than 9 included.
//
// A second check holds the enumeration to its claim of exact support on small
// lines: every candidate it keeps is used by some legal filling, found by
// brute force over the candidates and the declared houses.

import assert from 'assert'
import { construct, installGlobals, makeIo, makeRng, makeSeeder, makePuzzle, fixpoint, fuzzSoundness, finishHarness, shuffle } from '../_shared/harness-lib.mjs'
import { greatestLineHolds, legalLine } from './fixture.mjs'

const HERE = import.meta.dirname
const { load, read } = makeIo(HERE)
const { rnd, pick } = makeRng(1004)
const mod = load('GreatestLineComponent.js')
const SRC = read('GreatestLineComponent.js')
const THRESHOLD_WIDE = +SRC.match(/^const ENUMERATE_MAX_CELLS = (\d+)$/m)[1]
const THRESHOLD_UP_TO_9 = +SRC.match(/^const ENUMERATE_MAX_CELLS_UP_TO_9_DIGITS = (\d+)$/m)[1]
// The enumeration cutoff the component uses for the range lo..hi.
const thresholdFor = (lo, hi) => (hi - lo + 1 <= 9 ? THRESHOLD_UP_TO_9 : THRESHOLD_WIDE)

const range = (lo, hi) => Array.from({ length: hi - lo + 1 }, (_, i) => lo + i)

// A legal line whose digits are all distinct, or null when lo..hi has none
// this long. The others start as the n - 1 smallest digits and take random
// steps that keep their top two summing below hi; G then sits above that sum.
function distinctLine (n, lo, hi) {
  const others = range(lo, lo + n - 2)
  const topTwo = xs => { const s = [...xs].sort((a, b) => b - a); return s[0] + s[1] }
  if (topTwo(others) >= hi) return null
  for (let step = 0; step < 3 * n; step++) {
    const i = (rnd() * others.length) | 0
    const x = lo + ((rnd() * (hi - lo + 1)) | 0)
    if (others.includes(x)) continue
    const next = others.slice()
    next[i] = x
    if (topTwo(next) < hi) others[i] = x
  }
  const low = topTwo(others) + 1
  const g = low + ((rnd() * (hi - low + 1)) | 0)
  return shuffle(rnd, [g, ...others])
}

// Houses over a line crossing boxes: each cell lands in one of 2-3 boxes, and
// a box is declared over its cells with distinct true digits (the first of
// each repeated digit), so the truth never breaks a declared house.
function crossingHouses (cells, digits) {
  const boxes = 2 + ((rnd() * 2) | 0)
  const houses = []
  for (let b = 0; b < boxes; b++) {
    const used = new Set()
    const house = []
    for (const c of cells) {
      if ((rnd() * boxes | 0) !== b || used.has(digits[c])) continue
      used.add(digits[c])
      house.push(c)
    }
    if (house.length >= 2) houses.push(house)
  }
  return houses
}

function draw (kind, n, lo, hi) {
  const digits = kind === 'house' ? distinctLine(n, lo, hi) : legalLine(rnd, n, lo, hi)
  if (!digits) return null
  const cells = shuffle(rnd, range(0, n - 1)) // any cell order
  const houses = kind === 'bare' ? [] : kind === 'house' ? [cells.slice()] : crossingHouses(cells, digits)
  return { digits, cells, houses }
}

const RANGES = [[1, 9], [1, 6], [0, 8], [1, 16], [1, 29]]
const maxLength = ([lo, hi]) => (hi >= 29 ? 6 : hi >= 16 ? THRESHOLD_WIDE : thresholdFor(lo, hi) + 2)
const iters = ([lo, hi]) => (hi >= 29 ? 400 : hi >= 16 ? 1000 : 2000)

let bad = 0
let pools = 0
for (const r of RANGES) {
  const [lo, hi] = r
  installGlobals(lo, hi)
  for (let n = 3; n <= maxLength(r); n++) {
    for (const kind of ['bare', 'crossing', 'house']) {
      if (!draw(kind, n, lo, hi)) continue // no distinct legal line this long
      const label = `${kind} ${n} cells, ${lo}-${hi}`
      const res = fuzzSoundness(label, {
        iters: iters(r),
        draw: () => {
          const { digits, cells, houses } = draw(kind, n, lo, hi)
          const truth = {}
          for (let i = 0; i < n; i++) truth[i] = digits[i]
          return {
            truth,
            seed: makeSeeder(rnd, range(lo, hi)),
            houses,
            parts: [{ mod, inst: construct(mod, 'greatest-line', cells) }],
            note: `line ${cells.map(c => digits[c]).join(',')} houses ${JSON.stringify(houses)}`
          }
        }
      })
      bad += res.failures
      pools++
      assert.ok(res.fired > 0, `${label}: the component never pruned, so the pool proves nothing`)
    }
  }
}

// The house high-digit step (#1007). A full house holds some of the line's
// cells, those whose true digits differ, plus cells off the line carrying the
// rest of the digit range, so the truth fills the house. The line is drawn at
// every length, both sides of the threshold. `housePruned` counts states where
// a cell off the line lost a candidate, which only the house step removes, so
// a pool that never reaches it fails rather than passing on the line step.
function drawFullHouse (n, lo, hi) {
  const digits = legalLine(rnd, n, lo, hi)
  if (!digits) return null
  const cells = shuffle(rnd, range(0, n - 1))
  const used = new Set()
  const inHouse = []
  for (const c of shuffle(rnd, range(0, n - 1))) {
    if (used.has(digits[c]) || rnd() < 0.3) continue
    used.add(digits[c])
    inHouse.push(c)
  }
  const restDigits = shuffle(rnd, range(lo, hi).filter(d => !used.has(d)))
  const rest = restDigits.map((_, i) => n + i)
  const truth = {}
  for (let i = 0; i < n; i++) truth[i] = digits[i]
  rest.forEach((c, i) => { truth[c] = restDigits[i] })
  return { truth, cells, house: [...inHouse, ...rest], rest, digits }
}
for (const r of [[1, 9], [1, 6], [0, 8], [1, 16]]) {
  const [lo, hi] = r
  installGlobals(lo, hi)
  for (let n = 3; n <= thresholdFor(lo, hi) + 2; n++) {
    const label = `full house ${n} cells, ${lo}-${hi}`
    let housePruned = 0
    let watched = null
    const settle = () => {
      if (watched && watched.rest.some(c => watched.p._cand.get(c).size < watched.start[c])) housePruned++
    }
    const res = fuzzSoundness(label, {
      iters: hi >= 16 ? 600 : 1500,
      draw: () => {
        settle()
        const { truth, cells, house, rest, digits } = drawFullHouse(n, lo, hi)
        const all = Object.keys(truth).map(Number)
        return {
          truth,
          // Mostly pinned: a house is forced only when few of its cells are open.
          seed: makeSeeder(rnd, range(lo, hi), ['pin', 'pin', 'subset']),
          houses: [house],
          parts: [{ mod, inst: construct(mod, 'greatest-line', cells, all) }],
          note: `line ${cells.map(c => digits[c]).join(',')} house ${JSON.stringify(house)}`,
          inspect: p => {
            const start = {}
            for (const c of rest) start[c] = p._cand.get(c).size
            watched = { p, rest, start }
          }
        }
      }
    })
    settle()
    bad += res.failures
    pools++
    assert.ok(housePruned > 0, `${label}: the house step never pruned a cell off the line, so the pool proves nothing`)
  }
}

// Exact support on short lines, below the threshold: brute force every
// assignment over the candidates, keep the legal ones that respect the
// houses, and compare the union per cell with what the component kept.
function bruteSupport (cand, houses) {
  const n = cand.length
  const keep = cand.map(() => new Set())
  const vals = new Array(n)
  const walk = i => {
    if (i === n) {
      if (!greatestLineHolds(vals)) return
      for (const h of houses) if (new Set(h.map(c => vals[c])).size !== h.length) return
      vals.forEach((v, c) => keep[c].add(v))
      return
    }
    for (const v of cand[i]) { vals[i] = v; walk(i + 1) }
  }
  walk(0)
  return keep
}

let inexact = 0
let exactRuns = 0
for (const [lo, hi] of [[1, 6], [0, 5], [1, 9]]) {
  installGlobals(lo, hi)
  for (let iter = 0; iter < 1500; iter++) {
    const n = 3 + ((rnd() * 3) | 0)
    const kind = pick(['bare', 'crossing', 'house'])
    const drawn = draw(kind, n, lo, hi)
    if (!drawn) continue
    const { digits, cells, houses } = drawn
    const truth = {}
    for (let i = 0; i < n; i++) truth[i] = digits[i]
    const seed = makeSeeder(rnd, range(lo, hi))
    const start = range(0, n - 1).map(c => seed(c, digits[c]))
    const p = makePuzzle(truth, c => start[c], { houses })
    const inst = construct(mod, 'greatest-line', cells)
    for (const _ of mod.update(inst, p)) p.applyChange(_)
    const want = bruteSupport(start, houses)
    exactRuns++
    for (let c = 0; c < n; c++) {
      const got = [...p._cand.get(c)].sort((a, b) => a - b).join()
      const exp = [...want[c]].sort((a, b) => a - b).join()
      if (got !== exp) {
        inexact++
        if (inexact <= 5) console.log('inexact at cell', c, { got, exp, digits, houses, start })
        break
      }
    }
  }
}
console.log('exact support on short lines:', exactRuns, 'states,', inexact, 'differ from brute force')

// Pinned to its digits, a line is a finished assignment. `validate` accepts it
// exactly when the rule holds, and `update` must then leave it whole; when the
// rule fails, `update` must empty a cell or stop, so the solver drops the
// branch rather than trusting `validate` alone. Lines are drawn at random,
// legal or not, both sides of the threshold.
let disagree = 0
let runs = 0
for (const [lo, hi] of [[1, 9], [0, 8], [1, 16]]) {
  installGlobals(lo, hi)
  for (let iter = 0; iter < 3000; iter++) {
    const n = 3 + ((rnd() * (thresholdFor(lo, hi) + 1)) | 0)
    const digits = rnd() < 0.5 ? legalLine(rnd, n, lo, hi) : range(1, n).map(() => lo + ((rnd() * (hi - lo + 1)) | 0))
    const cells = range(0, n - 1)
    const truth = {}
    for (let i = 0; i < n; i++) truth[i] = digits[i]
    const inst = construct(mod, 'greatest-line', cells)
    const accepted = mod.validate(inst, makePuzzle(truth, (c, v) => [v]))
    const p = makePuzzle(truth, (c, v) => [v])
    fixpoint(mod, inst, p)
    const holds = greatestLineHolds(digits)
    runs++
    if (accepted !== holds || p.isDead() === holds) {
      disagree++
      if (disagree <= 5) console.log('disagree on', digits.join(','), { accepted, killed: p.isDead(), holds })
    }
  }
}
console.log('update/validate agreement on filled lines:', runs, 'lines,', disagree, 'disagreements')

console.log('GreatestLineComponent:', pools, 'pools,', bad, 'violations')
finishHarness(bad === 0 && inexact === 0 && disagree === 0)
