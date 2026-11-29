// Soundness fuzz for GreatestLineComponent: zero removed true candidates.
//
// Pools, per #1004: bare lines (no cell sees another, digits repeat), lines
// that cross boxes (random houses over part of the line, each declared only
// over cells whose true digits differ, so repeats sit across the houses),
// lines inside one house (all digits distinct), lengths from 3 to two past
// the range's own enumeration cutoff so the min/max fallback runs too, and
// digit ranges other than 1-9, 0-based and wider than 9 included.
//
// A second check holds the enumeration to its claim of exact support on small
// lines: every candidate it keeps is used by some legal filling, found by
// brute force over the candidates and the declared houses, and the digits it
// records as required (#1017) are those every legal filling holds.
//
// fuzzSoundness counts a recorded required digit the true line lacks as a
// violation, like a lost candidate. Each kind of line pool must record some in
// one of its pools at or under the cutoff, the bare and crossing kinds
// included: their cells do not all see each other.

import assert from 'assert'
import { construct, installGlobals, makeIo, makeRng, makeSeeder, makePuzzle, fixpoint, fuzzSoundness, finishHarness, patchSource, shuffle } from '../_shared/harness-lib.mjs'
import { greatestLineHolds, legalLine } from './fixture.mjs'
import { readFileSync } from 'fs'
import { join } from 'path'
import { decodeLinkFile } from '../_shared/bundle-solve-lib.mjs'

const HERE = import.meta.dirname
const { load } = makeIo(HERE)
const { rnd, pick } = makeRng(1004)
const mod = load('GreatestLineComponent.js', ['enumerateMaxCells', 'lineHighSets', 'lineCaps'])
// The enumeration cutoff the component uses for the range lo..hi.
const thresholdFor = (lo, hi) => mod.enumerateMaxCells(hi - lo + 1)
// The enumeration's position masks are 32-bit (#1024): no cutoff may let a
// line of 32 cells or more into it, for any digit count the app supports.
for (let digits = 1; digits <= 30; digits++) assert.ok(mod.enumerateMaxCells(digits) <= 31, `the cutoff for ${digits} digits passes 31 cells`)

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
const maxLength = ([lo, hi]) => thresholdFor(lo, hi) + 2
const iters = ([lo, hi]) => (hi >= 29 ? 400 : hi >= 16 ? 1000 : 2000)

let bad = 0
let pools = 0
// The pools (by kind) that recorded a required digit in some state.
const recorded = { bare: 0, crossing: 0, house: 0 }
for (const r of RANGES) {
  const [lo, hi] = r
  installGlobals(lo, hi)
  for (let n = 3; n <= maxLength(r); n++) {
    for (const kind of ['bare', 'crossing', 'house']) {
      if (!draw(kind, n, lo, hi)) continue // no distinct legal line this long
      const label = `${kind} ${n} cells, ${lo}-${hi}`
      const seeded = []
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
            note: `line ${cells.map(c => digits[c]).join(',')} houses ${JSON.stringify(houses)}`,
            inspect: p => seeded.push(p)
          }
        }
      })
      if (n <= thresholdFor(lo, hi) && seeded.some(p => p.requiredRecords().length > 0)) recorded[kind]++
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
//
// `fold` draws a line of 33 cells or more whose house holds line positions i
// and i + 32, which a 32-bit position mask folds onto one bit (#1024); half
// those draws put the line's two largest digits there, where the fold
// undercounts the house's high cells.
function drawFullHouse (n, lo, hi, fold = false) {
  const digits = legalLine(rnd, n, lo, hi)
  assert.ok(digits, `no legal line of ${n} cells over ${lo}-${hi}`)
  const cells = shuffle(rnd, range(0, n - 1))
  const first = []
  if (fold) {
    const i = (rnd() * (n - 32)) | 0
    if (rnd() < 0.5) {
      const byValue = range(0, n - 1).sort((a, b) => digits[b] - digits[a])
      for (const [p, cell] of [[i, byValue[0]], [i + 32, byValue[1]]]) {
        const q = cells.indexOf(cell)
        ;[cells[p], cells[q]] = [cells[q], cells[p]]
      }
    }
    first.push(cells[i], cells[i + 32])
  }
  const used = new Set()
  const inHouse = []
  for (const c of [...first, ...shuffle(rnd, range(0, n - 1))]) {
    if (used.has(digits[c]) || (!first.includes(c) && rnd() < 0.3)) continue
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
function fullHousePool (label, iters, n, lo, hi, fold = false) {
  installGlobals(lo, hi)
  let housePruned = 0
  let watched = null
  const settle = () => {
    if (watched && watched.rest.some(c => watched.p._cand.get(c).size < watched.start[c])) housePruned++
  }
  const res = fuzzSoundness(label, {
    iters,
    draw: () => {
      settle()
      const { truth, cells, house, rest, digits } = drawFullHouse(n, lo, hi, fold)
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
for (const [lo, hi] of [[1, 9], [1, 6], [0, 8], [1, 16]]) {
  for (let n = 3; n <= thresholdFor(lo, hi) + 2; n++) {
    fullHousePool(`full house ${n} cells, ${lo}-${hi}`, hi >= 16 ? 600 : 1500, n, lo, hi)
  }
}
for (const [lo, hi] of [[1, 9], [1, 16]]) {
  for (const n of [33, 40, 64]) fullHousePool(`full house, ${n}-cell line, ${lo}-${hi}`, 400, n, lo, hi, true)
}

// Exact support on short lines, below the threshold: brute force every
// assignment over the candidates, keep the legal ones that respect the
// houses, and compare the union per cell with what the component kept.
function bruteSupport (cand, houses) {
  const n = cand.length
  const keep = cand.map(() => new Set())
  let required = null
  const vals = new Array(n)
  const walk = i => {
    if (i === n) {
      if (!greatestLineHolds(vals)) return
      for (const h of houses) if (new Set(h.map(c => vals[c])).size !== h.length) return
      vals.forEach((v, c) => keep[c].add(v))
      required = required === null ? new Set(vals) : new Set([...required].filter(d => vals.includes(d)))
      return
    }
    for (const v of cand[i]) { vals[i] = v; walk(i + 1) }
  }
  walk(0)
  return { keep, required: required ?? new Set() }
}

let inexact = 0
let exactRuns = 0
let inexactRequired = 0
let requiredRuns = 0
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
      const exp = [...want.keep[c]].sort((a, b) => a - b).join()
      if (got !== exp) {
        inexact++
        if (inexact <= 5) console.log('inexact at cell', c, { got, exp, digits, houses, start })
        break
      }
    }
    // The line records every required digit no line cell holds alone yet:
    // the mock reads a cell down to one candidate as placed.
    const placed = new Set(range(0, n - 1).filter(c => p.hasValue(c)).map(c => p.getValue(c)))
    const got = p.requiredRecords().flatMap(r => r.values).sort((a, b) => a - b).join()
    const exp = [...want.required].filter(d => !placed.has(d)).sort((a, b) => a - b).join()
    if (got !== exp) {
      inexactRequired++
      if (inexactRequired <= 5) console.log('required digits differ', { got, exp, digits, houses, start })
    }
    if (exp !== '') requiredRuns++
  }
}
console.log('exact support on short lines:', exactRuns, 'states,', inexact, 'differ from brute force')
console.log('required digits on short lines:', requiredRuns, 'states with some,', inexactRequired, 'differ from brute force')
console.log('line pools that recorded a required digit, by kind:', JSON.stringify(recorded))
for (const kind of Object.keys(recorded)) assert.ok(recorded[kind] > 0, `no ${kind} pool recorded a required digit`)
assert.ok(requiredRuns > 0, 'no short line had a required digit, so the exact check proves nothing')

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

// The grouped count's caps (#1014) against brute force: for a short line with
// random seen pairs and a random set of positions, the most of those
// positions that hold t or more at once over every legal filling, every cell
// open. A cap below the brute-force answer is unsound; one above is weaker
// than the exact search claims.
function bruteCaps (n, sees, pos, lo, hi) {
  const caps = new Array(hi + 1).fill(0)
  const vals = new Array(n)
  const walk = i => {
    if (i === n) {
      if (!greatestLineHolds(vals)) return
      for (let t = lo; t <= hi; t++) {
        let k = 0
        for (let j = 0; j < n; j++) if (((pos >> j) & 1) && vals[j] >= t) k++
        caps[t] = Math.max(caps[t], k)
      }
      return
    }
    for (let v = lo; v <= hi; v++) {
      let clash = false
      for (let j = 0; j < i; j++) if (((sees[i] >> j) & 1) && vals[j] === v) clash = true
      if (clash) continue
      vals[i] = v
      walk(i + 1)
    }
  }
  walk(0)
  return caps
}
let capsWrong = 0
let capsRuns = 0
for (const [lo, hi] of [[1, 9], [1, 6], [0, 8]]) {
  installGlobals(lo, hi)
  for (let iter = 0; iter < 300; iter++) {
    const n = 3 + ((rnd() * 3) | 0)
    const sees = new Array(n).fill(0)
    const density = rnd()
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) if (rnd() < density) { sees[i] |= 1 << j; sees[j] |= 1 << i }
    }
    const pos = 1 + ((rnd() * ((1 << n) - 1)) | 0)
    const got = mod.lineCaps(mod.lineHighSets(n, sees, lo, hi), pos, lo, hi).slice(lo).join()
    const want = bruteCaps(n, sees, pos, lo, hi).slice(lo).join()
    capsRuns++
    if (got !== want) {
      capsWrong++
      if (capsWrong <= 5) console.log('caps differ', { n, sees, pos, lo, hi, got, want })
    }
  }
}
console.log('grouped-count caps against brute force:', capsRuns, 'lines,', capsWrong, 'differ')

// The grouped count (#1014) on whole boards. A solved grid of h x w boxes
// (digits lo.. lo + hw - 1) is the truth: a pattern grid shuffled by digit,
// by rows within a band, by bands, by columns within a stack and by stacks.
function solvedGrid (h, w, lo) {
  const n = h * w
  const order = (groups, size) => shuffle(rnd, range(0, groups - 1)).flatMap(g => shuffle(rnd, range(0, size - 1)).map(i => g * size + i))
  const rows = order(w, h)
  const cols = order(h, w)
  const digit = shuffle(rnd, range(lo, lo + n - 1))
  return rows.flatMap(r => cols.map(c => digit[(w * (r % h) + Math.floor(r / h) + c) % n]))
}
// The board's houses. `layout` 'all' declares rows, columns and regions;
// 'regions' only the regions, an isofill-shaped board with no row or column
// house; 'none' nothing. Regions are the boxes, or with `irregular` the boxes
// after a few swaps of two cells holding one digit in different boxes, so
// every region still holds each digit once. `small` adds two houses smaller
// than the digit count: a few cells of one row, and of one column, all
// different in the truth, whose demand the grouped count cannot know.
function boardHouses (grid, h, w, { irregular, layout, small }) {
  const n = h * w
  const rows = range(0, n - 1).map(r => range(0, n - 1).map(c => r * n + c))
  const cols = range(0, n - 1).map(c => range(0, n - 1).map(r => r * n + c))
  const box = range(0, n * n - 1).map(c => Math.floor(Math.floor(c / n) / h) * h + Math.floor((c % n) / w))
  if (irregular) {
    for (let k = 0; k < 2 * n; k++) {
      const a = (rnd() * n * n) | 0
      const near = range(0, n * n - 1).filter(b => grid[b] === grid[a] && box[b] !== box[a])
      if (near.length === 0) continue
      const b = pick(near)
      ;[box[a], box[b]] = [box[b], box[a]]
    }
  }
  const regions = range(0, n - 1).map(k => range(0, n * n - 1).filter(c => box[c] === k))
  const extra = small ? [pick(rows), pick(cols)].map(house => shuffle(rnd, house.slice()).slice(0, n - 2)) : []
  if (layout === 'none') return extra
  return [...(layout === 'all' ? [...rows, ...cols] : []), ...regions, ...extra]
}
// Lines that hold the rule on the grid. 'columns': runs of 3 or 4 cells down
// a column, eight columns' geometry. 'paths': king-move paths of 3 to 6 cells.
// Lines share no cell.
function gridLines (grid, n, kind) {
  const used = new Set()
  const lines = []
  const tries = kind === 'columns' ? 4 * n : 30 * n
  for (let k = 0; k < tries && lines.length < n + 3; k++) {
    let line
    if (kind === 'columns') {
      const len = 3 + ((rnd() * 2) | 0)
      const c = (rnd() * n) | 0
      const r0 = (rnd() * (n - len + 1)) | 0
      line = range(r0, r0 + len - 1).map(r => r * n + c)
    } else {
      const len = 3 + ((rnd() * 4) | 0)
      line = [(rnd() * n * n) | 0]
      while (line.length < len) {
        const at = line[line.length - 1]
        const next = []
        for (let dr = -1; dr <= 1; dr++) {
          for (let dc = -1; dc <= 1; dc++) {
            const r = Math.floor(at / n) + dr
            const c = (at % n) + dc
            if (r >= 0 && r < n && c >= 0 && c < n && !line.includes(r * n + c)) next.push(r * n + c)
          }
        }
        if (next.length === 0) break
        line.push(pick(next))
      }
      if (line.length < 3) continue
    }
    if (line.some(c => used.has(c)) || !greatestLineHolds(line.map(c => grid[c]))) continue
    line.forEach(c => used.add(c))
    lines.push(line)
  }
  return lines
}
// The boards the pools draw from: generated ones, and the five boards with a
// known solution, the shipped one and the four LMD fixtures.
const SEEDS = ['pin', 'pin', 'subset', 'full']
// How many states the grouped count's pools ran, and in how many it pruned a
// cell on no line and a line cell: the coverage the last assertion asks for.
const pruned = { states: 0, off: 0, lines: 0 }
// `m` is the component module the pool runs: `mod`, or `longMod` below.
function groupedPool (label, iters, board, m = mod) {
  const seeded = []
  const res = fuzzSoundness(label, {
    iters,
    draw: () => {
      const { truthGrid, houses, lines, lo, hi, n, inst } = board()
      installGlobals(lo, hi)
      const truth = {}
      truthGrid.forEach((d, c) => { truth[c] = d })
      const onLine = new Set(lines.flat())
      const all = range(0, n * n - 1)
      return {
        truth,
        seed: makeSeeder(rnd, range(lo, hi), SEEDS),
        houses,
        parts: [{ mod: m, inst: inst ?? construct(m, 'Greatest Line', lines, all, n) }],
        note: `lines ${JSON.stringify(lines)}`,
        inspect: p => seeded.push({ p, onLine, start: all.map(c => p._cand.get(c).size) })
      }
    }
  })
  // fuzzSoundness has run each seeded puzzle to its fixpoint by now.
  for (const { p, onLine, start } of seeded) {
    const shrank = c => p._cand.get(c).size < start[c]
    pruned.states++
    if (start.some((_, c) => !onLine.has(c) && shrank(c))) pruned.off++
    if (start.some((_, c) => onLine.has(c) && shrank(c))) pruned.lines++
  }
  return res
}
// The component with its enumeration cutoff at 3 cells for every range, so
// the pools' lines of 4 to 6 cells take the long-line path: the cheap cap and
// no support filtering at equality.
const longMod = load('GreatestLineComponent.js', [], src => patchSource(src, /^const ENUMERATE_MAX_CELLS = .*$/m, 'const ENUMERATE_MAX_CELLS = [[Infinity, 3]]'))
// The component with live caps on (#1019), whatever its default: each line's
// cap in a house group also bounded by its current support.
const liveMod = load('GreatestLineComponent.js', [], src => patchSource(src, /^const LIVE_CAPS = \w+$/m, 'const LIVE_CAPS = true'))
const liveLongMod = load('GreatestLineComponent.js', [], src => patchSource(patchSource(src, /^const LIVE_CAPS = \w+$/m, 'const LIVE_CAPS = true'), /^const ENUMERATE_MAX_CELLS = .*$/m, 'const ENUMERATE_MAX_CELLS = [[Infinity, 3]]'))
// `fires` false marks a pool where the grouped count must prune nothing: a
// board with no full house gives it no group.
const GENERATED = [
  { h: 3, w: 3, lo: 1, kind: 'columns', iters: 300 },
  { h: 3, w: 3, lo: 1, kind: 'paths', iters: 300 },
  { h: 3, w: 3, lo: 1, kind: 'paths', irregular: true, iters: 200 },
  { h: 3, w: 3, lo: 0, kind: 'columns', irregular: true, iters: 200 },
  { h: 2, w: 3, lo: 1, kind: 'columns', iters: 300 },
  { h: 2, w: 3, lo: 1, kind: 'paths', irregular: true, iters: 300 },
  { h: 2, w: 2, lo: 1, kind: 'paths', iters: 300 },
  { h: 3, w: 3, lo: 1, kind: 'columns', layout: 'regions', iters: 300 },
  { h: 3, w: 3, lo: 1, kind: 'paths', layout: 'regions', irregular: true, iters: 200 },
  { h: 3, w: 3, lo: 1, kind: 'columns', small: true, iters: 300 },
  { h: 2, w: 3, lo: 1, kind: 'paths', layout: 'regions', small: true, iters: 300 },
  { h: 3, w: 3, lo: 1, kind: 'columns', layout: 'none', small: true, fires: false, iters: 100 },
  { h: 4, w: 4, lo: 1, kind: 'paths', iters: 60 },
  { h: 3, w: 3, lo: 1, kind: 'paths', long: true, iters: 300 },
  { h: 3, w: 3, lo: 1, kind: 'columns', long: true, iters: 300 },
  { h: 4, w: 4, lo: 1, kind: 'paths', long: true, iters: 60 },
  { h: 3, w: 3, lo: 1, kind: 'columns', live: true, iters: 300 },
  { h: 3, w: 3, lo: 1, kind: 'paths', live: true, iters: 300 },
  { h: 2, w: 3, lo: 1, kind: 'paths', irregular: true, live: true, iters: 300 },
  { h: 3, w: 3, lo: 1, kind: 'paths', long: true, live: true, iters: 200 }
]
for (const { h, w, lo, kind, irregular = false, layout = 'all', small = false, long = false, live = false, fires = true, iters } of GENERATED) {
  const n = h * w
  const label = `grouped count ${kind}, houses: ${layout}${irregular ? ', irregular regions' : ''}${small ? ', small houses' : ''}${long ? ', long-line path' : ''}${live ? ', live caps' : ''}, ${h}x${w} boxes, ${lo}-${lo + n - 1}`
  const res = groupedPool(label, iters, () => {
    const truthGrid = solvedGrid(h, w, lo)
    return { truthGrid, houses: boardHouses(truthGrid, h, w, { irregular, layout, small }), lines: gridLines(truthGrid, n, kind), lo, hi: lo + n - 1, n }
  }, live && long ? liveLongMod : live ? liveMod : long ? longMod : mod)
  bad += res.failures
  pools++
  if (fires) assert.ok(res.fired > 0, `${label}: never pruned, so the pool proves nothing`)
  else assert.strictEqual(res.fired, 0, `${label}: pruned with no full house`)
}
// The five boards with a known solution, as partial states of that solution.
// One component per board serves every draw: its groups and caps are geometry.
// A saved SudokuPad puzzle keeps the setter's solution in one of the two
// places convert_sudokupad.py reads it from.
const solutionOf = data => data.metadata?.solution ?? data.solution.join('')
// The wire type of the regions constraint (docs/gotchas.md #9).
const REGIONS = 1
const shipped = JSON.parse(readFileSync(join(HERE, 'gen.json'), 'utf8'))
const KNOWN = [
  { name: 'shipped board', link: 'PUZZLE_LINK.txt', solution: shipped.grid.join('') },
  ...['greatest-line', 'dorlirs-line', 'quartet', 'olive-garden'].map(f => ({
    name: f,
    link: `timing-fixture-${f}.txt`,
    solution: solutionOf(JSON.parse(readFileSync(join(HERE, 'sudokupad', `${f}.json`), 'utf8')))
  }))
]
for (const { name, link, solution } of KNOWN) {
  const doc = decodeLinkFile(join(HERE, link)).puzzle
  const lines = doc.constraints.find(c => c.definition?.name === 'Greatest Line').input.groups.map(g => g.cells)
  const regionOf = doc.constraints.find(c => c.type === REGIONS).regions
  const houses = [
    ...range(0, 8).map(r => range(0, 8).map(c => r * 9 + c)),
    ...range(0, 8).map(c => range(0, 8).map(r => r * 9 + c)),
    ...range(0, 8).map(k => range(0, 80).filter(c => regionOf[c] === k))
  ]
  const truthGrid = [...solution].map(Number)
  for (const line of lines) assert.ok(greatestLineHolds(line.map(c => truthGrid[c])), `${name}: the solution breaks a line`)
  installGlobals(1, 9)
  const inst = construct(mod, 'Greatest Line', lines, range(0, 80), 9)
  const res = groupedPool(`grouped count on ${name}`, 150, () => {
    return { truthGrid, houses, lines, lo: 1, hi: 9, n: 9, inst }
  })
  bad += res.failures
  pools++
  assert.ok(res.fired > 0, `grouped count on ${name}: never pruned, so the pool proves nothing`)
}
console.log('grouped count:', pruned.states, 'states,', pruned.off, 'pruned a cell on no line,', pruned.lines, 'pruned a line cell')
assert.ok(pruned.off > 0 && pruned.lines > 0, 'the grouped count never pruned a cell on no line, or never a line cell')

console.log('GreatestLineComponent:', pools, 'pools,', bad, 'violations')
finishHarness(bad === 0 && inexact === 0 && inexactRequired === 0 && disagree === 0 && capsWrong === 0)
