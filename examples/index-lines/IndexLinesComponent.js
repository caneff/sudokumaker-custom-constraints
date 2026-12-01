/* eslint-disable no-unused-vars -- setParams/update/validate/getAffectedCells are the component API SudokuMaker calls by name, not dead code */
//! Index Lines. On an index line, the digit in the Nth cell from the start
//! is the position along the line where digit N sits: `3214` is a valid line,
//! since cell 1 holds 3 and cell 3 holds 1. One custom-constraint group per
//! line, its cells listed from the start.
//!
//! Write f(i) for the digit in cell i. The rule says f(f(i)) = i, so f is an
//! involution of 1..L: the line holds exactly the digits 1..L, and each cell
//! is a fixed point (f(i) = i) or one half of a swapped pair (f(i) = j and
//! f(j) = i).
//!
//! `update` lists every involution the candidates allow and keeps exactly
//! the candidates those involutions use. It walks the line's partial
//! involutions, each one the set of positions already assigned. The lowest
//! open position i is either fixed (cell i keeps digit i) or paired with an
//! open j > i (cell i keeps j and cell j keeps i). A partial involution that
//! can be completed lies on some full involution, since its own choices plus
//! a completion are one; so a choice is kept exactly when its rest can be
//! completed. Whether a set of open positions can be completed is memoised per
//! call, so the walk visits each set once. No involution: the line stops the
//! branch.
//!
//! A line longer than EXACT_MAX_CELLS gets the pair rule instead: cell i keeps
//! digit j only if cell j keeps digit i, every digit outside 1..L goes, and a
//! placed cell i = j places cell j = i. Every involution keeps those, so the
//! pass is sound, and the exact walk keeps a subset of what it keeps.
//!
//! The line's cells see each other: main.js makes the line a house with a
//! DifferentDigitsComponent beside this one, since a custom component cannot
//! say which cells see each other.

// The longest line the exact walk takes. It visits at most 2^L sets of
// assigned positions, and its memo is one byte per set, 64 KB at 16 cells.
// One call on an open line of 16 cells, digits 1-29, takes about 0.5 ms in
// Node (OPTIMIZATION_LOG.md); the cost about doubles per cell past that.
const EXACT_MAX_CELLS = 16

function getAffectedCells (line) {
  return line
}

// `memo` is the exact walk's scratch, one byte per set of assigned positions,
// allocated once here so `update` allocates none of it. It is cleared at the
// start of each walk and the walk ends before `update` yields, so the search
// nodes that share this instance never see each other's entries.
function setParams (instance, line) {
  instance.line = line
  instance.memo = line.length <= EXACT_MAX_CELLS ? new Uint8Array(1 << line.length) : null
}

// For each position, the digits some involution allowed by `cand` gives it
// (bit d = digit d), or null when no involution fits. `cand[i]` is cell i's
// candidate mask, already cut to 1..L; `memo` is the instance's scratch.
function involutionSupport (cand, memo) {
  const n = cand.length
  const full = (1 << n) - 1
  const keep = new Array(n).fill(0)
  // 0 unknown, 1 completable, 2 not, per set of assigned positions.
  memo.fill(0)
  const completes = used => {
    if (used === full) return true
    if (memo[used] !== 0) return memo[used] === 1
    let i = 0
    while (used & (1 << i)) i++
    let ok = false
    if (cand[i] & (1 << (i + 1)) && completes(used | (1 << i))) {
      keep[i] |= 1 << (i + 1)
      ok = true
    }
    for (let j = i + 1; j < n; j++) {
      if (used & (1 << j)) continue
      if (!(cand[i] & (1 << (j + 1))) || !(cand[j] & (1 << (i + 1)))) continue
      if (!completes(used | (1 << i) | (1 << j))) continue
      keep[i] |= 1 << (j + 1)
      keep[j] |= 1 << (i + 1)
      ok = true
    }
    memo[used] = ok ? 1 : 2
    return ok
  }
  return completes(0) ? keep : null
}

// The pair rule, for a line past EXACT_MAX_CELLS.
function pairSupport (cand) {
  const n = cand.length
  const keep = cand.slice()
  for (let i = 0; i < n; i++) {
    let mask = 0
    for (let j = 0; j < n; j++) if (cand[j] & (1 << (i + 1))) mask |= 1 << (j + 1)
    keep[i] &= mask
  }
  for (let i = 0; i < n; i++) {
    const v = keep[i]
    if (v !== 0 && (v & (v - 1)) === 0) {
      const j = 31 - Math.clz32(v) - 1
      keep[j] &= 1 << (i + 1)
    }
  }
  return keep.some(m => m === 0) ? null : keep
}

function * update (instance, puzzle) {
  const { line } = instance
  const n = line.length
  // Digits 1..n: bits 1..n.
  const range = ((1 << n) - 1) << 1
  const cand = line.map(c => puzzle.getCandidatesBitMask(c) & range)
  const keep = n <= EXACT_MAX_CELLS ? involutionSupport(cand, instance.memo) : pairSupport(cand)
  if (keep === null) {
    yield puzzle.stop(`no involution of 1..${n} fits ${instance.name}`, line)
    return
  }
  for (let i = 0; i < n; i++) {
    const gone = puzzle.getCandidatesBitMask(line[i]) & ~keep[i]
    if (gone !== 0) yield puzzle.removeCandidatesFromCell(gone, line[i])
  }
}

// A full line is valid when its digits are an involution of 1..L.
function validate (instance, puzzle) {
  const { line } = instance
  if (!puzzle.getCellsAreFilled(line)) return true
  const n = line.length
  return line.every((c, i) => {
    const j = puzzle.getValue(c)
    return j >= 1 && j <= n && puzzle.getValue(line[j - 1]) === i + 1
  })
}
