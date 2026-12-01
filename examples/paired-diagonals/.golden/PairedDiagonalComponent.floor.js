/* eslint-disable no-unused-vars -- getAffectedCells/setParams/update/validate are the component API SudokuMaker calls by name, not dead code */
//! One pair of paired diagonal clues (spec #1043): two clues with the same
//! value, one a little killer and the other a look-and-say clue, and neither
//! satisfying its other reading. Main code (`paired-diagonal-main.js`) builds
//! one per pair. It reads no houses, no grid size and no 1-9 range: the digit
//! range is `helpers.digits`, the cells are whatever the two groups hold.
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
//!   up to EXACT_LENGTH_CAP cells  exact: a walk along the diagonal over the
//!     states (running sum, count of each digit the clue names), the sum
//!     capped one past the clue and each count one past its target, since
//!     only "equal or not" matters. The states reachable from the start
//!     meet the states that reach a final state of the role.
//!   longer  bounds: the sum's reachable minimum and maximum, and each named
//!     digit's lowest and highest reachable count. Neither excludes the other
//!     reading, so this keeps more than the exact walk; it never keeps less.
//! The cap is 6, set by `just time` on examples/paired-diagonals' board (its
//! README's Timing table): on diagonals of 7 to 9 cells the exact walk's state
//! count costs the app more solve time than the pruning it buys, and caps 4 to 6
//! tie on the clean rows, so the cap that keeps the most exact pruning won.
//!
//! Sound: the true filling is a filling of each clue in its true role, so each
//! of its values is in that role's support, the true case is alive, and at a
//! shared cell both supports hold the true value.
//
/* eslint-disable no-unused-vars -- read by the components that include this file, not from here */
// The two readings of a paired diagonal clue (spec #1043), one copy, spliced
// in by `// #include ../_shared/paired-diagonal.js`. Not a module: the app
// runs the assembled component as a bare script. The CP-SAT model of the same
// readings is paired_diagonal_model.py; paired_diagonal_model.test.py holds the
// two to the same fillings.
//
// A clue is a string of decimal digits and `values` are the whole values of a
// diagonal's cells. A clue that is not all digits (or is empty) fails to
// parse and satisfies neither reading. Repeats are allowed under both.
//
//   littleKillerReading  the values add up to the clue read as a plain number,
//                        so `03` means 3.
//   lookAndSayReading    the clue is count-digit pairs, so `2315` is two 3s and
//                        one 5. Every decimal digit of every value is counted
//                        on its own, a value has no leading zeros and 0 counts
//                        like any digit. A count of 0 forbids the digit
//                        anywhere, inside a multi-digit value too. A digit the
//                        clue does not name is free. An odd-length clue, or one
//                        naming a digit twice, is false.
//   pairReading          one clue satisfies only the sum reading, the other
//                        only the look-and-say reading, either way round.

// No regex literal: the link builder's minifier cannot tell one from a division.
function clueParses (clue) {
  if (clue.length === 0) return false
  for (const ch of clue) if (ch < '0' || ch > '9') return false
  return true
}

function littleKillerReading (clue, values) {
  if (!clueParses(clue)) return false
  let total = 0
  for (const v of values) total += v
  return total === Number(clue)
}

function lookAndSayReading (clue, values) {
  if (!clueParses(clue) || clue.length % 2 !== 0) return false
  const counts = new Array(10).fill(0)
  for (const v of values) for (const ch of String(v)) counts[ch.charCodeAt(0) - 48]++
  const named = new Array(10).fill(false)
  for (let i = 0; i < clue.length; i += 2) {
    const digit = clue.charCodeAt(i + 1) - 48
    if (named[digit]) return false
    named[digit] = true
    if (counts[digit] !== clue.charCodeAt(i) - 48) return false
  }
  return true
}

function pairReading (clueA, valuesA, clueB, valuesB) {
  const killerOnly = (clue, values) => littleKillerReading(clue, values) && !lookAndSayReading(clue, values)
  const sayOnly = (clue, values) => lookAndSayReading(clue, values) && !littleKillerReading(clue, values)
  return (killerOnly(clueA, valuesA) && sayOnly(clueB, valuesB)) ||
    (killerOnly(clueB, valuesB) && sayOnly(clueA, valuesA))
}

const EXACT_LENGTH_CAP = 6

const KILLER = 0
const SAY = 1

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

// Both roles' supports of one clue over `masks`, the candidates of its cells
// in walking order: `[killer, say]`, each a mask per cell, or null where the
// role has no filling.
function supports (clue, masks) {
  if (!clueParses(clue)) return [null, null]
  return masks.length > EXACT_LENGTH_CAP ? boundsSupports(clue, masks) : exactSupports(clue, masks)
}

function exactSupports (clue, masks) {
  const target = Number(clue)
  const named = namedCounts(clue)
  const cells = masks.map(valuesOf)
  let most = 0
  for (const vs of cells) most += vs.length ? vs[vs.length - 1] : 0
  // A state is one integer: the capped sum, then each capped count.
  const sumCap = Math.min(target, most) + 1
  const radices = [sumCap + 1, ...(named || []).map(n => n.count + 2)]
  const step = (state, v) => {
    let rest = state
    let out = 0
    let scale = 1
    for (let j = 0; j < radices.length; j++) {
      const r = radices[j]
      const add = j === 0 ? v : DIGIT_COUNTS[v][named[j - 1].digit]
      out += Math.min(rest % r + add, r - 1) * scale
      rest = Math.floor(rest / r)
      scale *= r
    }
    return out
  }
  const roleOf = state => {
    const isKiller = state % radices[0] === target
    let isSay = named !== null
    let rest = Math.floor(state / radices[0])
    for (let j = 1; j < radices.length; j++) {
      if (rest % radices[j] !== named[j - 1].count) isSay = false
      rest = Math.floor(rest / radices[j])
    }
    return (isKiller && !isSay ? 1 << KILLER : 0) | (isSay && !isKiller ? 1 << SAY : 0)
  }
  // Forward: the states reachable before each cell.
  const reach = [new Set([0])]
  for (const vs of cells) {
    const next = new Set()
    for (const s of reach[reach.length - 1]) for (const v of vs) next.add(step(s, v))
    reach.push(next)
  }
  // Backward: the roles each reachable state can still end in, and the
  // supports read off the transitions that keep a role.
  let ends = new Map()
  for (const s of reach[cells.length]) ends.set(s, roleOf(s))
  const out = [masks.map(() => 0), masks.map(() => 0)]
  for (let i = cells.length - 1; i >= 0; i--) {
    const here = new Map()
    for (const s of reach[i]) {
      let roles = 0
      for (const v of cells[i]) {
        const r = ends.get(step(s, v))
        if (r & (1 << KILLER)) out[KILLER][i] |= 1 << v
        if (r & (1 << SAY)) out[SAY][i] |= 1 << v
        roles |= r
      }
      here.set(s, roles)
    }
    ends = here
  }
  const startRoles = ends.get(0)
  return [KILLER, SAY].map(role => (startRoles & (1 << role) ? out[role] : null))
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

// One case's kept mask per cell, or null when the case is dead.
function caseKeeps (instance, masksA, masksB, roleA, roleB, baseA, baseB) {
  const { clueA, cellsA, clueB, cellsB, shared } = instance
  let suppA = baseA[roleA]
  let suppB = baseB[roleB]
  if (suppA === null || suppB === null) return null
  if (shared.length > 0) {
    const cutA = masksA.slice()
    for (const [i, j] of shared) cutA[i] &= suppB[j]
    suppA = supports(clueA, cutA)[roleA]
    if (suppA === null) return null
    const cutB = masksB.slice()
    for (const [i, j] of shared) cutB[j] &= suppA[i]
    suppB = supports(clueB, cutB)[roleB]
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

function setParams (instance, clueA, cellsA, clueB, cellsB) {
  instance.clueA = clueA
  instance.cellsA = cellsA
  instance.clueB = clueB
  instance.cellsB = cellsB
  // Geometry, fixed for the solve: the (index in A, index in B) of each cell
  // the two diagonals share.
  instance.shared = []
  cellsA.forEach((c, i) => { const j = cellsB.indexOf(c); if (j >= 0) instance.shared.push([i, j]) })
}

function * update (instance, puzzle) {
  const { clueA, cellsA, clueB, cellsB } = instance
  const masksA = cellsA.map(c => puzzle.getCandidatesBitMask(c))
  const masksB = cellsB.map(c => puzzle.getCandidatesBitMask(c))
  const baseA = supports(clueA, masksA)
  const baseB = supports(clueB, masksB)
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
  for (const [c, mask] of keep) {
    const now = puzzle.getCandidatesBitMask(c)
    if ((now & mask) !== now) yield puzzle.filterCandidatesInCell(mask, c)
  }
}

function validate (instance, puzzle) {
  const { clueA, cellsA, clueB, cellsB } = instance
  if (!puzzle.getCellsAreFilled([...cellsA, ...cellsB])) return true
  const values = cells => cells.map(c => puzzle.getValue(c))
  return pairReading(clueA, values(cellsA), clueB, values(cellsB))
}
