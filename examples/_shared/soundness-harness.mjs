// Soundness of the shared paired diagonal clue component (spec #1043, #1046):
// across random partial states, `PairedDiagonalComponent.js` never removes a
// true value, and its `validate` accepts the true solution. It lives here, not
// in an example, because the component is shared and no example ships it yet.
//
// Each state is a board of several pairs. A pair's truth is built, not drawn
// and filtered: fill the look-and-say diagonal, name one or two digits with
// their counts there as the clue, then fill the little killer diagonal to sum
// to that clue, and keep the pair only when the pair reading holds. Cells an
// earlier pair already set keep their values, so diagonals cross, within a
// pair and across pairs. The pools cover a 1-9 range and a 1-29 range, each
// with the real length cap and with the cap patched to 3, so long diagonals
// take the bounds; the run fails when a pool misses one of the crossing kinds
// or the over-cap and under-cap lengths. One more pool (#1057) is a solved
// 9x9 sudoku with its rows, columns and boxes declared as houses, so the
// exact walk keeps cells of one box distinct; it fails when no diagonal on
// the exact walk has two cells in one box.
//
//   node examples/_shared/soundness-harness.mjs

import assert from 'assert'
import {
  construct, finishHarness, fuzzSoundness, installGlobals, makeIo, makeRng, makeSeeder, patchSource, sudokuHouses
} from './harness-lib.mjs'

const io = makeIo(import.meta.dirname)
const { pairReading } = io.load('paired-diagonal.js', ['pairReading'])
const CAP = /^const EXACT_LENGTH_CAP = (\d+)$/m
const REAL_CAP = Number(io.read('PairedDiagonalComponent.js').match(CAP)[1])
const loadWithCap = cap => io.load('PairedDiagonalComponent.js', [],
  src => patchSource(src, CAP, `const EXACT_LENGTH_CAP = ${cap}`))

const { rnd } = makeRng(1046)
const randInt = (lo, hi) => lo + ((rnd() * (hi - lo + 1)) | 0)

// A diagonal: from a random border cell, a direction that points inward,
// walking until it leaves the board. Cell id = col + row * width.
function randomDiagonal (width, height) {
  const side = randInt(0, 3)
  const col = side === 0 ? 0 : side === 1 ? width - 1 : randInt(0, width - 1)
  const row = side === 2 ? 0 : side === 3 ? height - 1 : randInt(0, height - 1)
  const dc = col === 0 ? 1 : col === width - 1 ? -1 : (rnd() < 0.5 ? 1 : -1)
  const dr = row === 0 ? 1 : row === height - 1 ? -1 : (rnd() < 0.5 ? 1 : -1)
  const cells = []
  for (let c = col, r = row; c >= 0 && c < width && r >= 0 && r < height; c += dc, r += dr) cells.push(c + r * width)
  return cells
}

const digitCounts = values => {
  const counts = new Array(10).fill(0)
  for (const v of values) for (const ch of String(v)) counts[ch.charCodeAt(0) - 48]++
  return counts
}

// A look-and-say clue the values match: one or two digits, each with its
// count there (a digit absent from them names a 0 count). Null when a count
// passes 9, which one character cannot write.
function sayClue (values) {
  const counts = digitCounts(values)
  const digits = [...Array(10).keys()].sort(() => rnd() - 0.5).slice(0, randInt(1, 2))
  if (digits.some(d => counts[d] > 9)) return null
  return digits.map(d => `${counts[d]}${d}`).join('')
}

// Fill the unset cells of `cells` so the diagonal sums to `need`; false when
// the range cannot reach it.
function fillToSum (truth, cells, need, lo, hi) {
  const open = cells.filter(c => truth[c] === undefined)
  let rest = need - cells.reduce((s, c) => s + (truth[c] ?? 0), 0)
  if (rest < open.length * lo || rest > open.length * hi) return false
  open.forEach((c, i) => {
    const left = open.length - i - 1
    const v = randInt(Math.max(lo, rest - left * hi), Math.min(hi, rest - left * lo))
    truth[c] = v
    rest -= v
  })
  return true
}

// One board: up to `pairs` pairs whose truth holds, with each diagonal's role.
// A pair that fails its tries is left out, its cells unset.
function drawBoard (width, height, pairs, lo, hi) {
  const truth = {}
  const built = []
  for (let k = 0; k < pairs; k++) {
    for (let attempt = 0; attempt < 40; attempt++) {
      const say = randomDiagonal(width, height)
      const killer = randomDiagonal(width, height)
      const set = [...new Set([...say, ...killer])].filter(c => truth[c] === undefined)
      for (const c of say) if (truth[c] === undefined) truth[c] = randInt(lo, hi)
      const clue = sayClue(say.map(c => truth[c]))
      const ok = clue !== null && fillToSum(truth, killer, Number(clue), lo, hi) &&
        pairReading(clue, killer.map(c => truth[c]), clue, say.map(c => truth[c]))
      if (ok) {
        // Either clue may be A.
        built.push(rnd() < 0.5
          ? { clue, cellsA: killer, cellsB: say, roleA: 'killer', roleB: 'say' }
          : { clue, cellsA: say, cellsB: killer, roleA: 'say', roleB: 'killer' })
        break
      }
      for (const c of set) delete truth[c]
    }
  }
  return { truth, built }
}

// What a board covers: crossings by kind, and diagonal lengths against `cap`.
function coverage (built, cap, tally) {
  const diags = built.flatMap((p, k) => [{ k, role: p.roleA, cells: p.cellsA }, { k, role: p.roleB, cells: p.cellsB }])
  for (const d of diags) tally[d.cells.length > cap ? 'overCap' : 'underCap']++
  for (let i = 0; i < diags.length; i++) {
    for (let j = i + 1; j < diags.length; j++) {
      if (!diags[i].cells.some(c => diags[j].cells.includes(c))) continue
      const kind = diags[i].k === diags[j].k ? 'samePair' : diags[i].role === diags[j].role ? 'otherPairSameRole' : 'otherPairOtherRole'
      tally[kind]++
    }
  }
}

// A solved 9x9 sudoku, shuffled from the base pattern by bands, rows within
// bands, stacks, columns within stacks and a relabelling, as a cell -> value
// map, and its 27 houses.
function sudokuTruth () {
  const order = () => [0, 1, 2].sort(() => rnd() - 0.5).flatMap(b => [0, 1, 2].sort(() => rnd() - 0.5).map(r => b * 3 + r))
  const rows = order()
  const cols = order()
  const label = [1, 2, 3, 4, 5, 6, 7, 8, 9].sort(() => rnd() - 0.5)
  const truth = {}
  for (let r = 0; r < 9; r++) {
    for (let c = 0; c < 9; c++) truth[r * 9 + c] = label[(rows[r] * 3 + Math.floor(rows[r] / 3) + cols[c]) % 9]
  }
  return { truth, houses: sudokuHouses() }
}

// Up to `pairs` pairs on a solved sudoku: a look-and-say clue read off one
// diagonal, kept when some other diagonal sums to it and the pair reading
// holds. The grid is fixed, so the killer diagonal is searched for, not filled.
function drawSudokuBoard (pairs) {
  const { truth, houses } = sudokuTruth()
  const built = []
  for (let k = 0; k < pairs; k++) {
    for (let attempt = 0; attempt < 40; attempt++) {
      const say = randomDiagonal(9, 9)
      const clue = sayClue(say.map(c => truth[c]))
      if (clue === null) continue
      const killer = Array.from({ length: 30 }, () => randomDiagonal(9, 9)).find(d =>
        d.reduce((sum, c) => sum + truth[c], 0) === Number(clue) &&
        pairReading(clue, d.map(c => truth[c]), clue, say.map(c => truth[c])))
      if (killer === undefined) continue
      built.push(rnd() < 0.5
        ? { clue, cellsA: killer, cellsB: say, roleA: 'killer', roleB: 'say' }
        : { clue, cellsA: say, cellsB: killer, roleA: 'say', roleB: 'killer' })
      break
    }
  }
  return { truth, houses, built }
}

// How many exact-walk diagonals have two cells in one house.
const boxed = (built, houses, cap) => built.flatMap(p => [p.cellsA, p.cellsB])
  .filter(d => d.length <= cap && houses.some(h => d.filter(c => h.includes(c)).length > 1)).length

function sudokuPool (label, { iters }) {
  installGlobals(1, 9)
  const mod = loadWithCap(REAL_CAP)
  const seed = makeSeeder(rnd, [1, 2, 3, 4, 5, 6, 7, 8, 9])
  let inBox = 0
  const result = fuzzSoundness(label, {
    iters,
    draw: () => {
      let board
      do board = drawSudokuBoard(3); while (board.built.length === 0)
      inBox += boxed(board.built, board.houses, REAL_CAP)
      const parts = board.built.map(p => ({ mod, inst: construct(mod, `pair ${p.clue}`, p.clue, p.cellsA, p.clue, p.cellsB) }))
      const note = board.built.map(p => `${p.clue}: ${p.cellsA.map(c => board.truth[c])} / ${p.cellsB.map(c => board.truth[c])}`).join('; ')
      return { truth: board.truth, houses: board.houses, seed, parts, note }
    }
  })
  console.log(`${label}: ${inBox} exact-walk diagonals with two cells in one house`)
  assert.ok(inBox > 0, `${label}: no exact-walk diagonal crosses a house`)
  assert.ok(result.fired > iters / 4, `${label}: only ${result.fired} of ${iters} states pruned`)
  return result
}

function pool (label, { lo, hi, width, height, cap, iters }) {
  installGlobals(lo, hi)
  const mod = loadWithCap(cap)
  const seed = makeSeeder(rnd, Array.from({ length: hi - lo + 1 }, (_, i) => lo + i))
  const tally = { underCap: 0, overCap: 0, samePair: 0, otherPairSameRole: 0, otherPairOtherRole: 0 }
  const result = fuzzSoundness(label, {
    iters,
    draw: () => {
      let board
      do board = drawBoard(width, height, 3, lo, hi); while (board.built.length === 0)
      coverage(board.built, cap, tally)
      const parts = board.built.map(p => ({ mod, inst: construct(mod, `pair ${p.clue}`, p.clue, p.cellsA, p.clue, p.cellsB) }))
      const note = board.built.map(p => `${p.clue}: ${p.cellsA.map(c => board.truth[c])} / ${p.cellsB.map(c => board.truth[c])}`).join('; ')
      return { truth: board.truth, seed, parts, note }
    }
  })
  console.log(`${label}: coverage`, JSON.stringify(tally))
  assert.ok(result.fired > iters / 4, `${label}: only ${result.fired} of ${iters} states pruned`)
  return { ...result, tally }
}

// Each digit range's pools together must meet every crossing kind and both
// sides of the cap.
function covered (range, pools) {
  for (const kind of Object.keys(pools[0].tally)) {
    assert.ok(pools.some(r => r.tally[kind] > 0), `${range}: no ${kind} diagonal in any pool`)
  }
  return pools
}

const results = [
  ...covered('1-9', [
    pool('1-9, 9x9, real cap ', { lo: 1, hi: 9, width: 9, height: 9, cap: REAL_CAP, iters: 5000 }),
    pool('1-9, 9x9, cap 3    ', { lo: 1, hi: 9, width: 9, height: 9, cap: 3, iters: 5000 })
  ]),
  sudokuPool('1-9, 9x9 sudoku   ', { iters: 3000 }),
  ...covered('1-29', [
    pool('1-29, 12x11, real  ', { lo: 1, hi: 29, width: 12, height: 11, cap: REAL_CAP, iters: 2000 }),
    pool('1-29, 7x6, cap 3   ', { lo: 1, hi: 29, width: 7, height: 6, cap: 3, iters: 5000 })
  ])
]
finishHarness(results.every(r => r.ok))
