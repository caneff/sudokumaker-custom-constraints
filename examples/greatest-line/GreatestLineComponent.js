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
//!
//! The same segment has a second role, the board-level grouped count (#1014):
//! main.js registers one more component with every line and the board's width,
//! and that one counts high digits across house groups, runs of rows and
//! columns among them (see `groupCount`). It is one segment so that `just time` swaps both roles.

// The longest line the component enumerates, keyed on the range's digit
// count as [most digits, most cells]; a longer line gets the min/max check.
// The cost grows with the digit count far faster than with the cell count.
// Above 9 digits each cutoff is the longest line whose worst case (every cell
// open, the line inside one house) stays near 5 ms per call; at most 9 digits
// the LMD fixtures set it (Chris, 2026-11-28: optimize for 1-9 first). The
// measurements are in OPTIMIZATION_LOG.md. The enumeration's position masks
// (`seenMasks`, `lineHighSets`, a part's `pos`) are 32-bit, so every cutoff
// stays at 31 cells or fewer (#1024); the soundness harness asserts it.
const ENUMERATE_MAX_CELLS = [[9, 13], [16, 8], [20, 6], [25, 5], [Infinity, 4]]

// The most houses in a scattered house group (#1019): every set of 2 to this
// many rows, of columns, or of regions is checked beside the runs, bands and
// stacks. 1 turns scattered groups off. The measurements that set it are in
// OPTIMIZATION_LOG.md.
const SCATTER_MAX_HOUSES = 2

// Live caps (#1019): the grouped count reads each line's cap from its current
// support, not only from geometry. false keeps the geometric caps alone. Off:
// it solves nothing new on the shipped board or the LMD fixtures and costs
// time there (OPTIMIZATION_LOG.md).
const LIVE_CAPS = false

// The most candidate states a line keeps its support for (`lineSupport`). At
// 1024 the LMD fixtures' hit rate is within half a point of an unbounded map,
// and an entry costs 200-340 bytes, so a full map holds at most 0.35 MB per
// line. The measurements are in OPTIMIZATION_LOG.md.
const SUPPORT_CACHE_MAX = 1024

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

// A line component gets (line, watch). The board-level component gets
// (lines, board, width, lineComponents): every drawn group's cells, the
// board's row length, and the line components main.js built for them, in the
// same order; the width is what marks that role, and `instance.lines` is what
// `update` and `validate` read it from. The grouped count reads each line's
// support through its component (`lineSupport`), so the two share one cache.
function setParams (instance, cells, watch, width, lineComponents) {
  if (width !== undefined) {
    instance.lines = cells
    instance.width = width
    instance.lineComponents = lineComponents
    return
  }
  const line = cells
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
// weaken a latched answer, never make a removal unsound. The masks are
// 32-bit, so a caller builds them only for a line within the enumeration
// cutoff (`enumerateMaxCells`), never for one of 32 cells or more (#1024).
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
// `asG[i]` every digit some legal filling puts there as the greatest cell, and
// `required` every digit that every legal filling puts somewhere on the line.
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
// answered from `memo` without descending. A state answers with the digits
// every one of its completions places, or null when it has none; `required`
// is G's value joined to that answer, met over every G and value.
//
// Sound: the true filling is legal, so the search reaches it with the true G
// and v, every step admits the true value, and each cell's true digit is kept.
//
// `need`, when given as { pos, t, count }, keeps only the fillings that put
// exactly `count` digits of t or more in the line positions of the mask
// `pos`; the count placed so far joins the memo key. The grouped count passes
// it when a line must deliver its most (`groupCount`).
function enumerateSupport (cand, sees, lo, need = null) {
  const n = cand.length
  const keep = cand.map(() => 0)
  const asG = cand.map(() => 0)
  let required = null
  for (let g = 0; g < n; g++) {
    const others = []
    for (let i = 0; i < n; i++) if (i !== g) others.push(i)
    for (let mg = cand[g]; mg !== 0; mg &= mg - 1) {
      const v = lowBit(mg)
      const placed = others.map(() => -1)
      const memo = new Map()
      const counts = (i, x) => (need !== null && ((need.pos >> i) & 1) === 1 && x >= need.t ? 1 : 0)
      const descend = (k, top, cnt) => {
        if (k === others.length) return (need === null || cnt === need.count) ? 0 : null
        const key = stateKey(sees, others, placed, k, top) + ':' + cnt
        const known = memo.get(key)
        if (known !== undefined) return known
        const c = others[k]
        const barred = barredAt(sees, others, placed, k, k)
        const cap = mostOther(v, top, lo)
        const capMask = cap < 0 ? 0 : (cap >= 30 ? -1 : (1 << (cap + 1)) - 1)
        let used = null
        for (let m = cand[c] & ~barred & capMask; m !== 0; m &= m - 1) {
          const x = lowBit(m)
          placed[k] = x
          const rest = descend(k + 1, Math.max(top, x), cnt + counts(c, x))
          if (rest !== null) {
            used = (used ?? -1) & (rest | (1 << x))
            keep[c] |= 1 << x
          }
        }
        placed[k] = -1
        memo.set(key, used)
        return used
      }
      const used = descend(0, -1, counts(g, v))
      if (used !== null) {
        keep[g] |= 1 << v
        asG[g] |= 1 << v
        required = (required ?? -1) & (used | (1 << v))
      }
    }
  }
  return { keep, asG, required: required ?? 0 }
}

// The two searches below (`enumerateSupport`, `lineHighSets`) fill a line's
// non-G cells `others` in order, `placed[i]` the value of others[i]. These
// are the steps they share.
//
// The digits barred from others[j] by the cells placed before position k
// that see it.
function barredAt (sees, others, placed, k, j) {
  let barred = 0
  for (let i = 0; i < k; i++) if ((sees[others[i]] >> others[j]) & 1) barred |= 1 << placed[i]
  return barred
}

// The memo key of a search state: position k, the largest value placed, and
// each later cell's barred digits.
function stateKey (sees, others, placed, k, top) {
  let key = k + ':' + top
  for (let j = k; j < others.length; j++) key += ',' + barredAt(sees, others, placed, k, j)
  return key
}

// The largest value the next non-G cell may take under G's value v: it and
// the largest placed so far (or, before any, a second cell at the lowest
// digit) must sum below v.
function mostOther (v, top, lo) {
  return v - 1 - (top < 0 ? lo : top)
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
  // It proves no digit required.
  return { keep, asG: keep, required: 0 }
}

// The full houses through the cells of `starts`, each a list of cell ids.
// Found through the solver's public seen-cell queries: for a cell c and a cell
// x it sees, the candidate is c, x and every cell both see. It is kept when it
// holds exactly as many cells as there are digits and every two of its cells
// see each other: such cells hold every digit exactly once, a full house,
// whatever constraint keeps them apart. A row, a column or a region is found
// from any two of its cells that share no other house. A house this misses
// only weakens the steps that read it. Called from `update`, where every
// house is registered (gotcha 6), and latched by its callers.
function fullHousesThrough (puzzle, starts, digitCount) {
  const seen = new Map()
  const seenBy = cell => {
    if (!seen.has(cell)) seen.set(cell, puzzle.getCellsSeenByCell(cell))
    return seen.get(cell)
  }
  const houses = new Map()
  for (const c of starts) {
    const sc = seenBy(c)
    for (const x of sc) {
      const cells = [c, x]
      for (const y of seenBy(x)) if (y !== c && sc.has(y)) cells.push(y)
      if (cells.length !== digitCount) continue
      cells.sort((a, b) => a - b)
      const key = cells.join()
      if (houses.has(key) || !puzzle.getCellsSeeEachOther(cells)) continue
      houses.set(key, cells)
    }
  }
  return [...houses.values()]
}

// The full houses the line enters, as { pos, rest }: the line positions inside
// the house, as a list, and the house's cells off the line. A list, not a
// mask: this runs on lines of any length, and a 32-bit mask folds position 32
// onto position 0 (#1024). Latched like `seenMasks`.
function lineHouses (instance, puzzle, digitCount) {
  if (instance.houses) return instance.houses
  const at = new Map(instance.line.map((cell, i) => [cell, i]))
  instance.houses = fullHousesThrough(puzzle, instance.line, digitCount).map(cells => {
    const pos = []
    const rest = []
    for (const cell of cells) {
      if (at.has(cell)) pos.push(at.get(cell))
      else rest.push(cell)
    }
    return { pos, rest }
  })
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
    for (const i of pos) {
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

// The cells of a line that can reach a threshold together (#1014): for each
// t, `high[t]` lists the maximal sets, as bitmasks over line positions, of
// cells that all hold t or more in one legal filling, every cell open and
// seen cells kept distinct. Geometry and the digit range alone fix them, so
// they are found once per line. The search is enumerateSupport's, by G,
// memoized on the same state; each state returns, per t, the maximal sets of
// its further cells. G is searched at the top digit only: raising G keeps a
// legal filling legal (every other cell stays below it) and adds no cell
// below any t. Sound: the true filling, with G raised to the top digit, is one
// of those searched, so its cells of t or more lie inside some listed set.
function lineHighSets (n, sees, lo, hi) {
  const v = hi
  const high = []
  for (let t = 0; t <= hi; t++) high.push([])
  for (let g = 0; g < n; g++) {
    const others = []
    for (let i = 0; i < n; i++) if (i !== g) others.push(i)
    const placed = others.map(() => -1)
    const memo = new Map()
    const descend = (k, top) => {
      if (k === others.length) return high.map(() => [0])
      const key = stateKey(sees, others, placed, k, top)
      if (memo.has(key)) return memo.get(key)
      const c = others[k]
      const barred = barredAt(sees, others, placed, k, k)
      const most = Math.min(hi, mostOther(v, top, lo))
      let sets = null
      for (let x = lo; x <= most; x++) {
        if ((barred >> x) & 1) continue
        placed[k] = x
        const rest = descend(k + 1, Math.max(top, x))
        if (rest === null) continue
        sets ??= high.map(() => [])
        for (let t = lo; t <= hi; t++) {
          for (const m of rest[t]) sets[t].push(x >= t ? m | (1 << c) : m)
        }
      }
      placed[k] = -1
      if (sets !== null) for (let t = lo; t <= hi; t++) sets[t] = maximalSets(sets[t])
      memo.set(key, sets)
      return sets
    }
    const rest = descend(0, -1)
    if (rest === null) continue
    for (let t = lo; t <= hi; t++) high[t].push(...rest[t].map(m => m | (1 << g)))
  }
  for (let t = lo; t <= hi; t++) high[t] = maximalSets(high[t])
  return high
}

// The masks of `masks` that no other mask of it contains, each once.
function maximalSets (masks) {
  const unique = [...new Set(masks)].sort((a, b) => bitCount(b) - bitCount(a))
  const out = []
  for (const m of unique) if (!out.some(o => (o & m) === m)) out.push(m)
  return out
}

// The grouped count's caps for the line positions `pos` of one line: for each
// t, the most cells of `pos` that hold t or more at once, read off the line's
// maximal sets.
function lineCaps (high, pos, lo, hi) {
  const caps = new Array(hi + 1).fill(0)
  for (let t = lo; t <= hi; t++) {
    for (const m of high[t]) caps[t] = Math.max(caps[t], bitCount(m & pos))
  }
  return caps
}

// A line past the enumeration cutoff gets a cheap cap instead, from `size`,
// its number of cells in the house group: every one of them, except that when
// 2t reaches the top digit two non-G cells of t or more would sum to at least
// the top digit, so G and at most one other reach t. Sound: an upper bound on
// every legal filling. Counted, not masked, since such a line can be longer
// than a 32-bit mask.
function boundCaps (size, lo, hi) {
  const caps = new Array(hi + 1).fill(0)
  for (let t = lo; t <= hi; t++) caps[t] = 2 * t >= hi ? Math.min(size, 2) : size
  return caps
}

// The house groups the grouped count checks, latched on the first `update`,
// where every house is registered (gotcha 6). A house group is a set of full
// houses checked together. They are built from full houses found through the
// solver's seen-cell queries (`fullHousesThrough`), never from the grid's
// geometry: a set of as many cells as there are digits, every two of which see
// each other, holds every digit once whatever keeps them apart. A house is a
// row or a column when its cells share one; every run of consecutive row
// houses, and of column houses, is a house group. Regions are the other
// houses. When every region is a box, the boxes sharing a set of rows make a
// band and those sharing a set of columns a stack, each one house group (a
// band whose cells a run of rows already covers is the same check, and is
// skipped); otherwise each region is a house group alone, named after its
// first cell. A board with no full house has none.
//
// Each is { label, houses, off, parts }: its name in a message, how many
// houses it is made of, its cells on no line, and its parts.
// A part is { at, inside, pos, caps, sees }, one per line with cells in it:
// `at` indexes `instance.groupLines` and `instance.groupOwners`, `inside`
// lists its positions inside the house group, `caps[t]` is the line's
// geometric cap there, and for a line the enumeration covers, `pos` masks
// `inside` and `sees` holds its seen masks; past the cutoff both are null and
// the line is never filtered. A line's owner
// is its line component, whose support cache the grouped count shares, or a
// bare { line } when main.js passed none (a test's direct construction).
function houseGroups (instance, puzzle, lo, hi) {
  if (instance.houseGroups) return instance.houseGroups
  const digitCount = hi - lo + 1
  const { width } = instance
  const rowsOf = cells => [...new Set(cells.map(c => Math.floor(c / width)))].sort((a, b) => a - b)
  const colsOf = cells => [...new Set(cells.map(c => c % width))].sort((a, b) => a - b)
  const rowHouses = []
  const colHouses = []
  const regions = []
  for (const cells of fullHousesThrough(puzzle, instance.cells, digitCount)) {
    if (rowsOf(cells).length === 1) rowHouses[rowsOf(cells)[0]] = cells
    else if (colsOf(cells).length === 1) colHouses[colsOf(cells)[0]] = cells
    else regions.push(cells)
  }

  const sets = []
  const seen = new Set()
  const add = (label, houses, cells) => {
    const key = [...cells].sort((a, b) => a - b).join()
    if (seen.has(key)) return
    seen.add(key)
    sets.push({ label, houses, cells })
  }
  const runs = (houses, one, many) => {
    for (let a = 0; a < houses.length; a++) {
      for (let b = a; b < houses.length && houses[b]; b++) {
        add(a === b ? `${one} ${a + 1}` : `${many} ${a + 1}-${b + 1}`, b - a + 1, houses.slice(a, b + 1).flat())
      }
    }
  }
  runs(rowHouses, 'row', 'rows')
  runs(colHouses, 'column', 'columns')
  const isBox = cells => rowsOf(cells).length * colsOf(cells).length === cells.length
  if (regions.every(isBox)) {
    for (const [span, kind] of [[rowsOf, 'rows'], [colsOf, 'columns']]) {
      const bySpan = new Map()
      for (const cells of regions) {
        const at = span(cells)
        const key = `${at[0] + 1}-${at[at.length - 1] + 1}`
        if (!bySpan.has(key)) bySpan.set(key, [])
        bySpan.get(key).push(cells)
      }
      for (const [key, boxes] of bySpan) if (boxes.length > 1) add(`boxes in ${kind} ${key}`, boxes.length, boxes.flat())
    }
  } else {
    for (const cells of regions) add(helpers.naming.getCageName('region', cells), 1, cells)
  }
  // Scattered groups (#1019): any set of rows, of columns or of regions holds
  // every digit once per house, consecutive or not. A set already added as a
  // run, a band or a stack covers the same cells and is skipped by `add`.
  const rowList = rowHouses.flatMap((cells, r) => cells ? [{ name: r + 1, cells }] : [])
  const colList = colHouses.flatMap((cells, c) => cells ? [{ name: c + 1, cells }] : [])
  const regionList = regions.map(cells => ({ name: helpers.naming.getCageName('region', cells), cells }))
  for (const [list, label] of [
    [rowList, names => `rows ${names.join(', ')}`],
    [colList, names => `columns ${names.join(', ')}`],
    [regionList, names => names.join(' and ')]
  ]) {
    for (const subset of subsets(list, 2, SCATTER_MAX_HOUSES)) {
      add(label(subset.map(h => h.name)), subset.length, subset.flatMap(h => h.cells))
    }
  }

  const kept = instance.lines.flatMap((line, i) => line.length >= 3 ? [i] : [])
  const lines = kept.map(i => instance.lines[i])
  const owners = kept.map(i => instance.lineComponents?.[i] ?? { line: instance.lines[i] })
  const onLine = new Set(lines.flat())
  const sees = lines.map((line, at) => line.length <= enumerateMaxCells(digitCount) ? seenMasks(owners[at], puzzle) : null)
  const highSets = lines.map((line, at) => sees[at] && lineHighSets(line.length, sees[at], lo, hi))
  instance.houseGroups = sets.map(({ label, houses, cells }) => {
    const inGroup = new Set(cells)
    const parts = []
    lines.forEach((line, at) => {
      const inside = line.flatMap((cell, i) => inGroup.has(cell) ? [i] : [])
      if (inside.length === 0) return
      let pos = null
      let caps
      if (sees[at]) {
        pos = 0
        for (const i of inside) pos |= 1 << i
        caps = lineCaps(highSets[at], pos, lo, hi)
      } else {
        caps = boundCaps(inside.length, lo, hi)
      }
      parts.push({ at, inside, pos, caps, sees: sees[at] })
    })
    return { label, houses, off: cells.filter(c => !onLine.has(c)), parts }
  })
  instance.groupLines = lines
  instance.groupOwners = owners
  return instance.houseGroups
}

// Every subset of `list` with `least` to `most` members, in list order.
function subsets (list, least, most) {
  const out = []
  const pick = (from, chosen) => {
    if (chosen.length >= least) out.push(chosen)
    if (chosen.length === most) return
    for (let i = from; i < list.length; i++) pick(i + 1, [...chosen, list[i]])
  }
  pick(0, [])
  return out
}

// A line's support kept to the fillings that put exactly `count` digits of t
// or more in the house group: enumerateSupport with `need`. The answer depends
// only on t, the count and the line's candidates (`pos` and `sees` are
// geometry), so each part keeps it per such state in a map capped and cleared
// like `lineSupport`'s, for the same reason: the search revisits states.
function filteredSupport (part, cand, lo, t, count) {
  const key = t + ':' + count + ':' + cand.join()
  part.filtered ??= new Map()
  let support = part.filtered.get(key)
  if (support === undefined) {
    if (part.filtered.size >= SUPPORT_CACHE_MAX) part.filtered.clear()
    support = enumerateSupport(cand, part.sees, lo, { pos: part.pos, t, count })
    part.filtered.set(key, support)
  }
  return support
}

// For each line of the grouped count, the highest digit each of its cells
// can hold in some legal filling, read off the line's current support (shared
// with its line component through `lineSupport`). Null when LIVE_CAPS is off.
function liveTops (instance, puzzle, masks, lo, hi) {
  if (!LIVE_CAPS) return null
  return instance.groupLines.map((line, at) => {
    const cand = line.map(cell => masks[cell])
    return lineSupport(instance.groupOwners[at], puzzle, cand, lo, hi).keep.map(highBit)
  })
}

// A part's cap for each t: its geometric cap, and with live tops no more than
// the cells of `inside` whose support still reaches t. Sound: the true
// filling's digit in each cell is in its support, so its cells of t or more
// all reach t.
function partCaps (part, tops, lo, hi) {
  if (tops === null) return part.caps
  const reach = new Array(hi + 2).fill(0)
  for (const i of part.inside) if (tops[part.at][i] >= lo) reach[tops[part.at][i]]++
  for (let t = hi - 1; t >= lo; t--) reach[t] += reach[t + 1]
  return part.caps.map((cap, t) => Math.min(cap, reach[t]))
}

// A 32-bit hash of the board's candidate masks, the state the grouped count
// reads. A collision skips one sweep: a lost deduction, never an unsound one.
function boardSignature (masks) {
  let h = 0
  for (const m of masks) h = (Math.imul(h, 31) + m) | 0
  return h
}

// The grouped count (#1014). A house group of h full houses holds every digit
// h times, so it needs h x (digits t and up) cells of t or more. A line
// supplies at most its cap there (`lineCaps`), counted once however many of
// the group's houses it crosses, and a cell on no line supplies 1 while it can
// still hold t or more. Supply below demand refutes the state. Supply equal
// to demand means every source delivers its most: a free cell that can reach
// t loses its digits below t, and a line keeps only the fillings that put its
// cap of t or more in the house group (lines past the enumeration cutoff are
// left alone). Sound: the true filling meets the demand exactly, and no
// source supplies more than its bound, so at equality each meets its bound.
// Thresholds run from one above the lowest digit, which every cell reaches.
function * groupCount (instance, puzzle) {
  const { minDigit: lo, maxDigit: hi } = helpers.digits
  // main.js numbers the board 0 to width x height - 1, so a cell id indexes
  // `masks` and `top` directly.
  const board = instance.cells
  const masks = board.map(cell => puzzle.getCandidatesBitMask(cell))
  // A cell with no candidates means the board has already failed.
  if (masks.some(mask => mask === 0)) return
  const groups = houseGroups(instance, puzzle, lo, hi)
  if (groups.length === 0) return
  const sig = boardSignature(masks)
  if (sig === instance.sig) return
  const top = masks.map(highBit)
  const tops = liveTops(instance, puzzle, masks, lo, hi)
  let changed = false
  for (const { label, houses, off, parts } of groups) {
    const needs = `${label} ${houses > 1 ? 'need' : 'needs'}`
    const capsOf = parts.map(part => partCaps(part, tops, lo, hi))
    const supply = new Array(hi + 1).fill(0)
    for (const caps of capsOf) for (let t = lo; t <= hi; t++) supply[t] += caps[t]
    const reach = new Array(hi + 2).fill(0)
    for (const cell of off) reach[top[cell]]++
    for (let t = hi - 1; t >= lo; t--) reach[t] += reach[t + 1]
    for (let t = lo + 1; t <= hi; t++) {
      const demand = houses * (hi - t + 1)
      const most = supply[t] + reach[t]
      if (most < demand) {
        yield puzzle.stop(`${needs} ${demand} digits of ${t} or more; the lines and free cells can hold at most ${most}`)
        return
      }
      if (most > demand) continue
      const below = (1 << t) - 1
      for (const cell of off) {
        if (top[cell] < t) continue
        const change = removal(puzzle, masks[cell] & below, cell)
        if (change) { changed = true; yield change }
      }
      for (const [k, part] of parts.entries()) {
        const { at, sees } = part
        const caps = capsOf[k]
        if (sees === null || caps[t] === 0) continue
        const line = instance.groupLines[at]
        const cand = line.map(cell => masks[cell])
        const { keep } = filteredSupport(part, cand, lo, t, caps[t])
        if (keep.every(mask => mask === 0)) {
          yield puzzle.stop(`${needs} ${demand} digits of ${t} or more, and ${helpers.naming.getCageName('Greatest Line', line)} cannot put its ${caps[t]} there`)
          return
        }
        for (let i = 0; i < line.length; i++) {
          const change = removal(puzzle, cand[i] & ~keep[i], line[i])
          if (change) { changed = true; yield change }
        }
      }
    }
  }
  // Only a sweep that changed nothing is memoized: one that pruned may find
  // more on the state it left, and one that stopped returned above.
  if (!changed) instance.sig = sig
}

// The line's support, kept per candidate state. It depends only on the line's
// candidates: `sees` is latched geometry and the digit range is fixed for the
// solve. The search backtracks to states it has seen, and `instance` outlives
// every search node (docs/component-contract.md), so a revisit is answered
// from the map. A full map is cleared.
function lineSupport (instance, puzzle, cand, lo, hi) {
  const key = cand.join()
  instance.supports ??= new Map()
  let support = instance.supports.get(key)
  if (support === undefined) {
    if (instance.supports.size >= SUPPORT_CACHE_MAX) instance.supports.clear()
    support = instance.line.length > enumerateMaxCells(hi - lo + 1)
      ? boundSupport(cand)
      : enumerateSupport(cand, seenMasks(instance, puzzle), lo)
    instance.supports.set(key, support)
  }
  return support
}

function * update (instance, puzzle) {
  if (instance.lines) {
    yield * groupCount(instance, puzzle)
    return
  }
  const { line } = instance
  if (line.length < 3) return
  const cand = line.map(cell => puzzle.getCandidatesBitMask(cell))
  // A cell with no candidates means the board has already failed.
  if (cand.some(mask => mask === 0)) return
  const { minDigit: lo, maxDigit: hi } = helpers.digits
  const { keep, asG, required } = lineSupport(instance, puzzle, cand, lo, hi)
  if (keep.every(mask => mask === 0)) {
    yield puzzle.stop(`${helpers.naming.getCageName('Greatest Line', line)} has no legal filling`)
    return
  }
  for (let i = 0; i < line.length; i++) {
    const change = removal(puzzle, cand[i] & ~keep[i], line[i])
    if (change) yield change
  }
  yield * houseHighDigits(lineHouses(instance, puzzle, hi - lo + 1), line, keep, asG, puzzle, lo, hi)
  yield * recordRequired(instance, puzzle, required)
}

// The required digits (#1017): a digit every legal filling of the line holds
// goes to the solver's required-digit sets, which its hidden-single and
// pointing steps read (docs/research/bundle-api-reference.md,
// `markDigitsAsRequiredForCells`, `getSetsForCandidate`), so a line that must
// hold a 9 that only its row-3 cells can take points the 9 out of row 3. The
// record is made the public way: the line replaces itself with a copy that
// remembers the digits recorded, plus a RequiredDigitsComponent of the new
// ones over the line, which the solver registers with
// `markDigitsAsRequiredForComponent`. Both live on the search node's state,
// so a backtrack drops them, and the copy keeps the line from recording a
// digit twice. A digit already placed on the line adds nothing and is left
// out. The replacement is terminal, so it comes last. Its digits are distinct,
// so the component asks one cell each, never a repeat
// (`markDigitsAsRequiredForCells` with repeat count 0: at least once). Sound: the true filling is
// legal, so it holds every digit all legal fillings hold.
function * recordRequired (instance, puzzle, required) {
  let placed = 0
  for (const cell of instance.line) if (puzzle.hasValue(cell)) placed |= 1 << puzzle.getValue(cell)
  const fresh = required & ~placed & ~(instance.required ?? 0)
  if (fresh === 0) return
  const copy = Object.assign(Object.create(Object.getPrototypeOf(instance)), instance)
  copy.required = (instance.required ?? 0) | fresh
  const digits = []
  for (let m = fresh; m !== 0; m &= m - 1) digits.push(lowBit(m))
  yield puzzle.replaceComponent(instance, [copy, new RequiredDigitsComponent(instance.name, digits, instance.line)])
}

function validate (instance, puzzle) {
  const { line } = instance
  // The board-level component checks nothing a full grid can break: each line
  // validates itself.
  if (instance.lines || line.length < 3) return true
  const digits = []
  for (const cell of line) {
    if (!puzzle.hasValue(cell)) return true
    digits.push(puzzle.getValue(cell))
  }
  return digits.some((g, i) => g > topTwoSum(digits.filter((_, j) => j !== i)))
}
