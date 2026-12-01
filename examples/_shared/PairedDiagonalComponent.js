/* eslint-disable no-unused-vars -- getAffectedCells/setParams/update/validate are the component API SudokuMaker calls by name, not dead code */
//! One pair of paired diagonal clues (spec #1043): two clues with the same
//! value, one a little killer and the other a look-and-say clue, and neither
//! satisfying its other reading. Main code (`paired-diagonal-main.js`) builds
//! one per pair. It reads no houses, no grid size and no 1-9 range: the digit
//! range is `helpers.digits`, the cells are whatever the two groups hold.
//! Built with a `refusal` (main code's message for a value on other than two
//! clues), it is no pair: `update` stops the solve with that message and
//! `validate` rejects every full grid.
//!
//! Each clue has two roles:
//!   killer-only  its diagonal sums to the clue and is not a look-and-say match
//!   say-only     its diagonal is a look-and-say match and does not sum to it
//! The pair has two cases, A killer-only with B say-only, or the other way
//! round. For each clue on its own the component works out which candidates
//! some filling in each role uses (its support), so it never lists the joint
//! fillings of two diagonals. A case is alive when both clues have a filling
//! in their role; each cell keeps the union of its supports over the alive
//! cases. No case alive: the branch is dead.
//!
//! The two diagonals of the pair may share cells. Within a case a shared cell
//! keeps a value only if both clues' supports hold it: the first clue is
//! worked out again with its shared cells cut to the second's support, then
//! the second with its shared cells cut to the first's. Diagonals of
//! different pairs need nothing here: the solver links them through the cell.
//!
//! How a clue's supports are found, by its length:
//!   up to EXACT_LENGTH_CAP cells  exact: a sweep along the diagonal over the
//!     states (running sum, count of each digit the clue names), the sum
//!     capped one past the clue and each count one past its target, since
//!     only "equal or not" matters. The states reachable from the start
//!     meet the states that reach a final state of the role. Each clue's
//!     states and their transitions are tabulated once, in `setParams`.
//!     Two cells the solver says cannot repeat (`getCellsCanHaveRepeats`,
//!     a box on a sudoku) stay distinct (#1057): the sweep's state also
//!     carries the values of the earlier cells a later cell must differ
//!     from. On a 9x9 diagonal that is at most two values, a run of three
//!     cells inside one box. On a board with no houses the state carries no values.
//!   longer  bounds: the sum's reachable minimum and maximum, and each named
//!     digit's lowest and highest reachable count. Neither excludes the other
//!     reading, so this keeps more than the exact sweep; it never keeps less.
//! The cap is 6, set by `just time` on examples/paired-diagonals' board (its
//! README's Timing table): on diagonals of 7 to 9 cells the exact sweep's state
//! count costs the app more solve time than the pruning it buys, and caps 4 to 6
//! tie on the clean rows, so the cap that keeps the most exact pruning won.
//! Re-timed on #1055's cheaper sweep: caps 7 to 9 still fail the two-row rule.
//!
//! Cost (#1055): each clue keeps its supports per candidate state of its
//! cells, as Greatest Line's `lineSupport` does (#1018), since the search
//! backtracks to states it has seen and `instance` outlives every search
//! node. An `update` on the masks its last call left untouched, having
//! removed nothing, returns at once: it is a function of those masks alone.
//!
//! Sound: the true filling is a filling of each clue in its true role, so each
//! of its values is in that role's support, the true case is alive, and at a
//! shared cell both supports hold the true value. Two cells that cannot repeat
//! differ in the true filling, so keeping them distinct drops none of it.
//
// #include ../_shared/paired-diagonal.js

const EXACT_LENGTH_CAP = 6

// The most candidate states one clue keeps its supports for (`supports`). A
// full map is cleared. Greatest Line's cap, whose measurements are in
// examples/greatest-line/OPTIMIZATION_LOG.md; an entry here is two masks per
// cell, smaller than a line's.
const SUPPORT_CACHE_MAX = 1024

// The most entries a clue's transition table may hold; a clue past it takes
// the bounds. A 9-cell diagonal of 1-29 with a 2-digit clue tabulates
// 3 x 263 x 30 entries, far under it; only a clue naming four or more digits
// at high counts comes near.
const TABLE_MAX = 1 << 20

const KILLER = 0
const SAY = 1
const BOTH = (1 << KILLER) | (1 << SAY)

// DIGIT_COUNTS[v][d]: how many times decimal digit d is written in value v.
// A value is at most 31 (a bit of the 32-bit candidate mask).
const DIGIT_COUNTS = Array.from({ length: 32 }, (_, v) => {
  const counts = new Array(10).fill(0)
  for (const ch of String(v)) counts[ch.charCodeAt(0) - 48]++
  return counts
})

// The digits a clue names as look-and-say and the count it wants of each, or
// null when its look-and-say reading is false whatever the diagonal holds.
function namedCounts (clue) {
  if (!clueParses(clue) || clue.length % 2 !== 0) return null
  const named = []
  for (let i = 0; i < clue.length; i += 2) {
    const digit = clue.charCodeAt(i + 1) - 48
    if (named.some(n => n.digit === digit)) return null
    named.push({ digit, count: clue.charCodeAt(i) - 48 })
  }
  return named
}

function valuesOf (mask) {
  const { minDigit, maxDigit } = helpers.digits
  const out = []
  for (let v = minDigit; v <= maxDigit; v++) if (mask & (1 << v)) out.push(v)
  return out
}

// One clue's sweep, tabulated: `size` states, `next[state * width + v]` the
// state after a cell of value v, and `roles[state]` the roles a diagonal
// ending there fills. Null when the clue takes the bounds instead: it does
// not parse, its diagonal is over the cap, or its table is over TABLE_MAX.
// A state is one integer: the capped sum, then each capped count.
function buildSweep (clue, length) {
  if (!clueParses(clue) || length > EXACT_LENGTH_CAP) return null
  const { minDigit, maxDigit } = helpers.digits
  const target = Number(clue)
  const named = namedCounts(clue)
  const counts = named || []
  const radices = [Math.min(target, length * maxDigit) + 2, ...counts.map(n => n.count + 2)]
  const size = radices.reduce((a, b) => a * b, 1)
  const width = maxDigit + 1
  if (size * width > TABLE_MAX) return null
  const next = new Int32Array(size * width)
  const roles = new Uint8Array(size)
  const parts = new Array(radices.length)
  for (let s = 0; s < size; s++) {
    let rest = s
    for (let j = 0; j < radices.length; j++) {
      parts[j] = rest % radices[j]
      rest = Math.floor(rest / radices[j])
    }
    const isKiller = parts[0] === target
    const isSay = named !== null && counts.every((n, j) => parts[j + 1] === n.count)
    roles[s] = (isKiller && !isSay ? 1 << KILLER : 0) | (isSay && !isKiller ? 1 << SAY : 0)
    for (let v = minDigit; v <= maxDigit; v++) {
      let t = 0
      let scale = 1
      for (let j = 0; j < radices.length; j++) {
        const add = j === 0 ? v : DIGIT_COUNTS[v][counts[j - 1].digit]
        t += Math.min(parts[j] + add, radices[j] - 1) * scale
        scale *= radices[j]
      }
      next[s * width + v] = t
    }
  }
  return { size, width, next, roles }
}

// Which cells of a clue's diagonal cannot repeat, latched per side as
// `distinct` (null: none, or the sweep would outgrow its keys). Asked pairwise
// from `update`, where every house is registered, as Greatest Line's
// `seenMasks` does: it is geometry, fixed once `update` first runs, and a house
// the solver retires later can only make the latched answer weaker, never a
// removal unsound. Only a clue on the exact sweep asks.
//   sees[i]   a mask over the earlier positions cell i must differ from
//   from[i]   the positions whose values the state carries before cell i
//   check[i]  the indexes into from[i] of the positions cell i must differ from
//   pick[i]   for each position of from[i + 1], its index into from[i], or -1
//             for cell i itself
function distinctPlan (puzzle, side) {
  const { cells, sweep } = side
  if (sweep === null) return null
  const n = cells.length
  const sees = cells.map(() => 0)
  for (let i = 0; i < n; i++) {
    for (let j = 0; j < i; j++) if (!puzzle.getCellsCanHaveRepeats([cells[j], cells[i]])) sees[i] |= 1 << j
  }
  if (sees.every(m => m === 0)) return null
  const from = []
  for (let i = 0; i <= n; i++) {
    const later = sees.slice(i).reduce((a, b) => a | b, 0)
    from.push([...Array(i).keys()].filter(j => later & (1 << j)))
  }
  // A key is the table state plus each carried value in radix `width`; past
  // exact integers the clue is swept without distinctness, which is only weaker.
  const most = Math.max(...from.map(f => f.length))
  if (sweep.size * sweep.width ** most > Number.MAX_SAFE_INTEGER) return null
  const check = from.slice(0, n).map((f, i) => f.flatMap((j, t) => (sees[i] & (1 << j) ? [t] : [])))
  const pick = from.slice(0, n).map((f, i) => from[i + 1].map(j => (j === i ? -1 : f.indexOf(j))))
  return { check, pick, carried: from.map(f => f.length) }
}

// The supports of one side's clue over `masks`, the candidates of its cells
// in order from the arrow, for the roles in the bit set `wanted`: `[killer, say]`,
// each a mask per cell, or null where the role has no filling or is not
// wanted. Kept per candidate state (the file header's Cost).
function supports (instance, side, masks, wanted) {
  const { clue, sweep, cache, distinct } = instance.sides[side]
  const key = `${wanted}:${masks.join()}`
  let found = cache.get(key)
  if (found === undefined) {
    if (cache.size >= SUPPORT_CACHE_MAX) cache.clear()
    if (!clueParses(clue)) found = [null, null]
    else if (sweep !== null && distinct) found = sweepDistinct(sweep, distinct, masks, wanted)
    else if (sweep !== null) found = sweepSupports(sweep, masks, wanted)
    else {
      const both = boundsSupports(clue, masks)
      found = [KILLER, SAY].map(role => (wanted & (1 << role) ? both[role] : null))
    }
    cache.set(key, found)
  }
  return found
}

// The exact sweep over a clue's table. Forward: the states reachable before
// each cell. Backward: the wanted roles each reachable state can still end
// in, and the supports read off the transitions that keep a role.
function sweepSupports (sweep, masks, wanted) {
  const { size, width, next, roles } = sweep
  const n = masks.length
  const cells = masks.map(valuesOf)
  const seen = new Uint8Array(size * (n + 1))
  const layers = [[0]]
  seen[0] = 1
  for (let i = 0; i < n; i++) {
    const layer = []
    const at = (i + 1) * size
    for (const s of layers[i]) {
      for (const v of cells[i]) {
        const t = next[s * width + v]
        if (seen[at + t] === 0) { seen[at + t] = 1; layer.push(t) }
      }
    }
    layers.push(layer)
  }
  let ends = new Uint8Array(size)
  for (const s of layers[n]) ends[s] = roles[s] & wanted
  const out = [new Array(n).fill(0), new Array(n).fill(0)]
  for (let i = n - 1; i >= 0; i--) {
    const here = new Uint8Array(size)
    for (const s of layers[i]) {
      let r = 0
      for (const v of cells[i]) {
        const e = ends[next[s * width + v]]
        if (e & (1 << KILLER)) out[KILLER][i] |= 1 << v
        if (e & (1 << SAY)) out[SAY][i] |= 1 << v
        r |= e
      }
      here[s] = r
    }
    ends = here
  }
  return [KILLER, SAY].map(role => (ends[0] & (1 << role) ? out[role] : null))
}

// The exact sweep with cells kept distinct (`distinctPlan`). A state before
// cell i is a key: the table state plus the values of `from[i]`, packed in
// radix `width`. Layers are key lists, deduplicated per layer; the backward
// pass reads each key's roles from a map. Same result as `sweepSupports` when
// no two cells see each other.
function sweepDistinct (sweep, plan, masks, wanted) {
  const { size, width, next, roles } = sweep
  const { check, pick, carried } = plan
  const n = masks.length
  const cells = masks.map(valuesOf)
  const vals = new Array(Math.max(...carried)).fill(0)
  // Unpack `key` before cell i into `vals`; return its table state.
  const unpack = (key, i) => {
    const s = key % size
    let code = (key - s) / size
    for (let t = 0; t < carried[i]; t++) { vals[t] = code % width; code = (code - vals[t]) / width }
    return s
  }
  // The key after cell i takes v from table state s, or -1 when v repeats a
  // value cell i must differ from. Reads `vals` as `unpack` left it.
  const step = (i, s, v) => {
    for (const t of check[i]) if (vals[t] === v) return -1
    let code = 0
    const p = pick[i]
    for (let t = p.length - 1; t >= 0; t--) code = code * width + (p[t] < 0 ? v : vals[p[t]])
    return next[s * width + v] + size * code
  }
  const layers = [[0]]
  for (let i = 0; i < n; i++) {
    const seen = new Set()
    for (const key of layers[i]) {
      const s = unpack(key, i)
      for (const v of cells[i]) {
        const k = step(i, s, v)
        if (k >= 0) seen.add(k)
      }
    }
    layers.push([...seen])
  }
  let ends = new Map()
  for (const s of layers[n]) ends.set(s, roles[s] & wanted)
  const out = [new Array(n).fill(0), new Array(n).fill(0)]
  for (let i = n - 1; i >= 0; i--) {
    const here = new Map()
    for (const key of layers[i]) {
      const s = unpack(key, i)
      let r = 0
      for (const v of cells[i]) {
        const k = step(i, s, v)
        if (k < 0) continue
        const e = ends.get(k)
        if (e & (1 << KILLER)) out[KILLER][i] |= 1 << v
        if (e & (1 << SAY)) out[SAY][i] |= 1 << v
        r |= e
      }
      here.set(key, r)
    }
    ends = here
  }
  const start = ends.get(0) || 0
  return [KILLER, SAY].map(role => (start & (1 << role) ? out[role] : null))
}

// Keep at each cell the values v that leave the rest able to make up `need`:
// need - v within the other cells' lowest and highest totals. Null when a
// cell keeps nothing.
function boundsCut (cells, valueOf, need) {
  const lows = cells.map(vs => Math.min(...vs.map(valueOf)))
  const highs = cells.map(vs => Math.max(...vs.map(valueOf)))
  const low = lows.reduce((a, b) => a + b, 0)
  const high = highs.reduce((a, b) => a + b, 0)
  if (need < low || need > high) return null
  return cells.map((vs, i) => vs.filter(v => {
    const rest = need - valueOf(v)
    return rest >= low - lows[i] && rest <= high - highs[i]
  }))
}

function boundsSupports (clue, masks) {
  const cells = masks.map(valuesOf)
  if (cells.some(vs => vs.length === 0)) return [null, null]
  const toMasks = kept => (kept === null || kept.some(vs => vs.length === 0)
    ? null
    : kept.map(vs => vs.reduce((m, v) => m | (1 << v), 0)))
  const killer = toMasks(boundsCut(cells, v => v, Number(clue)))
  const named = namedCounts(clue)
  let say = named === null ? null : cells
  for (const { digit, count } of named || []) {
    if (say === null) break
    say = boundsCut(say, v => DIGIT_COUNTS[v][digit], count)
  }
  return [killer, toMasks(say)]
}

// One case's kept mask per cell, or null when the case is dead. At a
// crossing each re-sweep asks for the one role its case needs.
function caseKeeps (instance, masksA, masksB, roleA, roleB, baseA, baseB) {
  const { shared } = instance
  const cellsA = instance.sides[0].cells
  const cellsB = instance.sides[1].cells
  let suppA = baseA[roleA]
  let suppB = baseB[roleB]
  if (suppA === null || suppB === null) return null
  if (shared.length > 0) {
    const cutA = masksA.slice()
    for (const [i, j] of shared) cutA[i] &= suppB[j]
    suppA = supports(instance, 0, cutA, 1 << roleA)[roleA]
    if (suppA === null) return null
    const cutB = masksB.slice()
    for (const [i, j] of shared) cutB[j] &= suppA[i]
    suppB = supports(instance, 1, cutB, 1 << roleB)[roleB]
    if (suppB === null) return null
  }
  const keeps = new Map()
  cellsA.forEach((c, i) => keeps.set(c, suppA[i]))
  cellsB.forEach((c, j) => keeps.set(c, keeps.has(c) ? keeps.get(c) & suppB[j] : suppB[j]))
  for (const mask of keeps.values()) if (mask === 0) return null
  return keeps
}

function getAffectedCells (clueA, cellsA, clueB, cellsB) {
  return [...new Set([...cellsA, ...cellsB])]
}

function setParams (instance, clueA, cellsA, clueB, cellsB, refusal = null) {
  instance.clueA = clueA
  instance.cellsA = cellsA
  instance.clueB = clueB
  instance.cellsB = cellsB
  instance.refusal = refusal
  if (refusal !== null) return
  // Per clue, fixed for the solve: its sweep's table, and its supports cache.
  instance.sides = [[clueA, cellsA], [clueB, cellsB]].map(([clue, cells]) =>
    ({ clue, cells, sweep: buildSweep(clue, cells.length), cache: new Map() }))
  // Geometry, fixed for the solve: the (index in A, index in B) of each cell
  // the two diagonals share.
  instance.shared = []
  cellsA.forEach((c, i) => { const j = cellsB.indexOf(c); if (j >= 0) instance.shared.push([i, j]) })
}

function * update (instance, puzzle) {
  if (instance.refusal !== null) {
    yield puzzle.stop(instance.refusal)
    return
  }
  const { cellsA, cellsB } = instance
  if (!instance.latched) {
    for (const side of instance.sides) side.distinct = distinctPlan(puzzle, side)
    instance.latched = true
  }
  const masksA = cellsA.map(c => puzzle.getCandidatesBitMask(c))
  const masksB = cellsB.map(c => puzzle.getCandidatesBitMask(c))
  // The masks of the last call that removed nothing (the file header's Cost).
  const state = `${masksA.join()}|${masksB.join()}`
  if (state === instance.idle) return
  const baseA = supports(instance, 0, masksA, BOTH)
  const baseB = supports(instance, 1, masksB, BOTH)
  const keep = new Map()
  let alive = false
  for (const [roleA, roleB] of [[KILLER, SAY], [SAY, KILLER]]) {
    const keeps = caseKeeps(instance, masksA, masksB, roleA, roleB, baseA, baseB)
    if (keeps === null) continue
    alive = true
    for (const [c, mask] of keeps) keep.set(c, (keep.get(c) || 0) | mask)
  }
  if (!alive) {
    yield puzzle.stop(`neither clue of ${instance.name} can be the little killer with the other the look-and-say clue`)
    return
  }
  let removed = false
  for (const [c, mask] of keep) {
    const now = puzzle.getCandidatesBitMask(c)
    if ((now & mask) !== now) { removed = true; yield puzzle.filterCandidatesInCell(mask, c) }
  }
  if (!removed) instance.idle = state
}

function validate (instance, puzzle) {
  const { clueA, cellsA, clueB, cellsB } = instance
  if (instance.refusal !== null) return false
  if (!puzzle.getCellsAreFilled([...cellsA, ...cellsB])) return true
  const values = cells => cells.map(c => puzzle.getValue(c))
  return pairReading(clueA, values(cellsA), clueB, values(cellsB))
}
