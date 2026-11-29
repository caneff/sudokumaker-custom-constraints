/* eslint-disable no-unused-vars -- setParams/update/validate/getAffectedCells are the component API SudokuMaker calls by name, not dead code */
//! Greatest Line. Along each line, exactly one cell is greater than the sum of
//! any two other cells on that line. One custom-constraint group per line, its
//! cells in any order.
//!
//! The rule reads G > (largest other cell + second-largest other cell). On a
//! line of 3 or more cells "exactly one" follows: any other cell X is below G,
//! so it cannot beat G plus a third cell. Nothing checks uniqueness apart.
//!
//! The line is bare (docs/line-contract.md): digits may repeat wherever sudoku
//! allows. Two line cells hold different digits only when the solver says they
//! see each other. The digit range comes from `helpers.digits`.

// The longest line the component enumerates, keyed on the range's digit
// count as [most digits, most cells]; a longer line gets the min/max check.
// The cost grows with the digit count far faster than with the cell count.
// Above 9 digits each cutoff is the longest line whose worst case (every cell
// open, the line inside one house) stays near 5 ms per call; at most 9 digits
// the LMD fixtures set it (Chris, 2026-11-28: optimize for 1-9 first). The
// measurements are in OPTIMIZATION_LOG.md.
const ENUMERATE_MAX_CELLS = [[9, 13], [16, 8], [20, 6], [25, 5], [Infinity, 4]]

function enumerateMaxCells (digitCount) {
  return ENUMERATE_MAX_CELLS.find(([digits]) => digitCount <= digits)[1]
}

// `watch` is every cell whose change should rerun `update`, the line included:
// main.js passes the whole board, since the houses the line enters are read
// only at solve time (gotcha 6) and `cellIds` is fixed when the component is
// built.
function getAffectedCells (line, watch = line) {
  return watch
}

function setParams (instance, line) {
  instance.line = line
  if (line.length < 3) {
    console.warn(`Greatest Line: a line needs at least 3 cells; the group of ${line.length} is left unchecked`)
  }
}

function lowBit (mask) {
  return mask === 0 ? -1 : 31 - Math.clz32(mask & -mask)
}

function highBit (mask) {
  return mask === 0 ? -1 : 31 - Math.clz32(mask)
}

// The Change that removes the digits of `mask` from `cell`, or null when the
// mask is empty.
function removal (puzzle, mask, cell) {
  if (mask === 0) return null
  const drop = []
  for (let m = mask; m !== 0; m &= m - 1) drop.push(lowBit(m))
  return puzzle.removeCandidatesFromCell(SudokuDigitSet.from(drop), cell)
}

// Which line cells see each other, as `sees[i]`, a bitmask over line
// positions. Asked pairwise from `update`, where every house is registered
// (gotcha 6), and latched: it is geometry, fixed once `update` first runs. The
// solver can retire a filled house for the rest of a branch, which can only
// weaken a latched answer, never make a removal unsound.
function seenMasks (instance, puzzle) {
  if (instance.sees) return instance.sees
  const { line } = instance
  const sees = line.map(() => 0)
  for (let i = 0; i < line.length; i++) {
    for (let j = i + 1; j < line.length; j++) {
      if (!puzzle.getCellsCanHaveRepeats([line[i], line[j]])) {
        sees[i] |= 1 << j
        sees[j] |= 1 << i
      }
    }
  }
  instance.sees = sees
  return sees
}

// Exact support: `keep[i]` gets every digit some legal filling puts in cell i,
// and `asG[i]` every digit some legal filling puts there as the greatest cell.
// For each G and its value v, the other cells are filled in line order. A new
// value x keeps the top two of the others below v exactly when
// x <= v - 1 - (the largest other value placed so far): if x is the new
// largest, x plus the old largest is the new top pair; if not, the old largest
// plus max(x, old second) is, and the old second already met the bound. So
// only the largest placed value is carried. G itself needs no distinctness
// check: every other cell is below v.
//
// A state is the position reached, the largest value placed, and each later
// cell's digits barred by placed cells that see it. Two visits to one state
// have the same completions and add the same support, so the second is
// answered from `memo` without descending.
//
// Sound: the true filling is legal, so the search reaches it with the true G
// and v, every step admits the true value, and each cell's true digit is kept.
function enumerateSupport (instance, cand, sees, lo) {
  const n = cand.length
  const keep = cand.map(() => 0)
  const asG = cand.map(() => 0)
  for (let g = 0; g < n; g++) {
    const others = []
    for (let i = 0; i < n; i++) if (i !== g) others.push(i)
    for (let mg = cand[g]; mg !== 0; mg &= mg - 1) {
      const v = lowBit(mg)
      const placed = others.map(() => -1)
      const memo = new Map()
      const descend = (k, top) => {
        if (k === others.length) return true
        let key = k + ':' + top
        for (let j = k; j < others.length; j++) {
          let barred = 0
          for (let i = 0; i < k; i++) if ((sees[others[i]] >> others[j]) & 1) barred |= 1 << placed[i]
          key += ',' + barred
        }
        const known = memo.get(key)
        if (known !== undefined) return known
        const c = others[k]
        let barred = 0
        for (let i = 0; i < k; i++) if ((sees[others[i]] >> c) & 1) barred |= 1 << placed[i]
        const cap = v - 1 - (top < 0 ? lo : top)
        const capMask = cap < 0 ? 0 : (cap >= 30 ? -1 : (1 << (cap + 1)) - 1)
        let ok = false
        for (let m = cand[c] & ~barred & capMask; m !== 0; m &= m - 1) {
          const x = lowBit(m)
          placed[k] = x
          if (descend(k + 1, Math.max(top, x))) {
            ok = true
            keep[c] |= 1 << x
          }
        }
        placed[k] = -1
        memo.set(key, ok)
        return ok
      }
      if (descend(0, -1)) {
        keep[g] |= 1 << v
        asG[g] |= 1 << v
      }
    }
  }
  return { keep, asG }
}

// The two largest of a list of numbers, summed; the list has at least two.
function topTwoSum (values) {
  let a = -Infinity
  let b = -Infinity
  for (const x of values) {
    if (x > a) { b = a; a = x } else if (x > b) b = x
  }
  return a + b
}

// The long-line fallback: exact on the candidates, blind to which cells see
// each other. Digit d in cell i is kept when
//   - i is G: the two largest of the other cells' lowest candidates sum below d;
//   - i is not G: some other cell g's highest candidate beats the top two of
//     {d} and the lowest candidates of the remaining cells.
// Sound: either case is the best the other cells can do for d, so a filling
// that uses d passes one of them.
function boundSupport (cand) {
  const n = cand.length
  const low = cand.map(lowBit)
  const high = cand.map(highBit)
  const keep = cand.map(() => 0)
  for (let i = 0; i < n; i++) {
    for (let m = cand[i]; m !== 0; m &= m - 1) {
      const d = lowBit(m)
      let ok = topTwoSum(low.filter((_, j) => j !== i)) < d
      for (let g = 0; g < n && !ok; g++) {
        if (g === i) continue
        const rest = [d]
        for (let j = 0; j < n; j++) if (j !== i && j !== g) rest.push(low[j])
        ok = high[g] > topTwoSum(rest)
      }
      if (ok) keep[i] |= 1 << d
    }
  }
  // Any kept digit may be G's: an over-count the house step can only weaken on.
  return { keep, asG: keep }
}

// The full houses the line enters, as { pos, rest }: the line positions inside
// the house and the house's cells off the line. Found through the solver's
// public seen-cell queries: for a line cell c and a cell x it sees, the
// candidate is c, x and every cell both see. It is kept when it holds exactly
// as many cells as there are digits and every two of its cells see each other:
// such cells hold every digit exactly once, a full house, whatever constraint
// keeps them apart. A row, a column or a region is found from any two of its
// cells that share no other house. A house this misses only weakens the step.
// Read from `update`, where every house is registered (gotcha 6), and latched
// like `seenMasks`.
function lineHouses (instance, puzzle, digitCount) {
  if (instance.houses) return instance.houses
  const at = new Map(instance.line.map((cell, i) => [cell, i]))
  const seen = new Map()
  const seenBy = cell => {
    if (!seen.has(cell)) seen.set(cell, puzzle.getCellsSeenByCell(cell))
    return seen.get(cell)
  }
  const houses = new Map()
  for (const c of instance.line) {
    const sc = seenBy(c)
    for (const x of sc) {
      const cells = [c, x]
      for (const y of seenBy(x)) if (y !== c && sc.has(y)) cells.push(y)
      if (cells.length !== digitCount) continue
      const key = [...cells].sort((a, b) => a - b).join()
      if (houses.has(key) || !puzzle.getCellsSeeEachOther(cells)) continue
      let pos = 0
      const rest = []
      for (const cell of cells) {
        if (at.has(cell)) pos |= 1 << at.get(cell)
        else rest.push(cell)
      }
      houses.set(key, { pos, rest })
    }
  }
  instance.houses = [...houses.values()]
  return instance.houses
}

function bitCount (mask) {
  let n = 0
  for (; mask !== 0; mask &= mask - 1) n++
  return n
}

// The house high-digit step. A digit is high when twice it reaches the top
// digit. Two non-G cells sum below G, at most the top digit, so at most one
// non-G cell is high, and the line holds at most two high digits: G and one
// other. In a full house the line's cells there hold at most
//   k = min(the cells there that can be high, 1 + (some cell there can be a
//       high G)),
// read off the line's support. The house holds every high digit once, so its
// cells off the line hold at least (high digits) - k of them; when exactly
// that many can, each must be high. Sound: the true filling is legal, so its
// line cells in the house hold at most k high digits, and the true high
// digits off the line sit in cells that can take them.
function * houseHighDigits (houses, line, keep, asG, puzzle, lo, hi) {
  let high = 0
  for (let d = lo; d <= hi; d++) if (2 * d >= hi) high |= 1 << d
  const need = bitCount(high)
  for (const { pos, rest } of houses) {
    let canHigh = 0
    let gHigh = false
    for (let m = pos; m !== 0; m &= m - 1) {
      const i = lowBit(m)
      if (keep[i] & high) canHigh++
      if (asG[i] & high) gHigh = true
    }
    const k = Math.min(canHigh, gHigh ? 2 : 1)
    const free = rest.filter(cell => puzzle.getCandidatesBitMask(cell) & high)
    if (free.length < need - k) {
      yield puzzle.stop(`${helpers.naming.getCageName('Greatest Line', line)} leaves a house short of high digits`)
      return
    }
    if (free.length > need - k) continue
    for (const cell of free) {
      const change = removal(puzzle, puzzle.getCandidatesBitMask(cell) & ~high, cell)
      if (change) yield change
    }
  }
}

function * update (instance, puzzle) {
  const { line } = instance
  if (line.length < 3) return
  const cand = line.map(cell => puzzle.getCandidatesBitMask(cell))
  // A cell with no candidates means the board has already failed.
  if (cand.some(mask => mask === 0)) return
  const { minDigit: lo, maxDigit: hi } = helpers.digits
  // The support depends only on the line's candidates, and `update` wakes on
  // every cell it watches: reuse the last answer while the line's stand.
  const key = cand.join()
  if (instance.supportKey !== key) {
    instance.support = line.length > enumerateMaxCells(hi - lo + 1)
      ? boundSupport(cand)
      : enumerateSupport(instance, cand, seenMasks(instance, puzzle), lo)
    instance.supportKey = key
  }
  const { keep, asG } = instance.support
  if (keep.every(mask => mask === 0)) {
    yield puzzle.stop(`${helpers.naming.getCageName('Greatest Line', line)} has no legal filling`)
    return
  }
  for (let i = 0; i < line.length; i++) {
    const change = removal(puzzle, cand[i] & ~keep[i], line[i])
    if (change) yield change
  }
  yield * houseHighDigits(lineHouses(instance, puzzle, hi - lo + 1), line, keep, asG, puzzle, lo, hi)
}

function validate (instance, puzzle) {
  const { line } = instance
  if (line.length < 3) return true
  const digits = []
  for (const cell of line) {
    if (!puzzle.hasValue(cell)) return true
    digits.push(puzzle.getValue(cell))
  }
  return digits.some((g, i) => g > topTwoSum(digits.filter((_, j) => j !== i)))
}
