/* eslint-disable no-unused-vars -- setParams/update/validate/getAffectedCells are the component API SudokuMaker calls by name, not dead code */
//! ISOFILL. Divide the grid into one orthogonally connected region per digit;
//! every cell in a region holds the same digit; all the digits appear. So each
//! digit fills exactly N cells, N = cells / digit count. The board is any
//! width x height whose cells split evenly (a 10x10 with digits 0-9, a 9x9
//! with digits 1-9, a 6x4 with digits 1-4); an uneven split stops the branch.
//! The digits are the board's, from `lowestDigit` up when the main code names
//! one: a clue ring may need a lower digit that another rule keeps out of here.
//!
//! One whole-grid component, six deductions per digit and two across digits:
//!   Cap:   a digit already in N cells leaves every other cell.
//!   Force: a digit with exactly N cells still open takes all of them.
//!   Seed walk: a 0-1 BFS from the digit's lowest-index placed cell. A cell
//!          already holding the digit costs nothing to enter, an open cell
//!          that still allows it costs one step, and the budget is the open
//!          cells the region has left, (N - placed). Cells outside the walk
//!          lose the digit. A placed cell the walk never meets, or a walk
//!          under N cells, is a dead branch: a placed cell is emptied so
//!          the solver sees it.
//!   Tour:  with two or more placed cells, a cell whose round trip through it
//!          and the placed cells needs more than N cells loses the digit.
//!   Cut:   an open cell in that walk whose removal starves it below N,
//!          or strands a placed cell, must hold the digit. Two dominator
//!          passes clear most open cells before the per-cell walks that
//!          answer this exactly (see cutFilter).
//!   Silent: a digit with no placed cell has no walk to start. Its region
//!          still sits inside one connected component of the cells that allow
//!          it, so every component under N cells loses the digit; if none
//!          reaches N the branch is dead.
//!   Perimeter: two disjoint connected regions cannot interleave round the
//!          border, so four border cells never read a,b,a,b in cyclic order.
//!          A digit whose placed border cells fall in two arcs separated by
//!          one other digit both ways is that interleave: a dead branch. An
//!          open border cell flanked by digit a both ways loses every digit
//!          placed elsewhere on the border.
//!   Budget: every open cell needs a digit, and each digit can take at most
//!          (N - placed) more cells, only inside its walk. If no assignment
//!          covers every open cell (max flow falls short) the branch is dead.
//!          Then the matching prune: a (cell, digit) pair that no perfect
//!          matching uses loses that candidate (Régin). This rule weighs
//!          every digit at once: a wrong region for one digit starves the
//!          others' budgets.

function getAffectedCells (cells) {
  return cells
}

function setParams (instance, cells, width, height, lowestDigit) {
  instance.cells = cells
  instance.lowestDigit = lowestDigit
  instance.nbrs = cells.map((_, i) => neighbours(i, width, height))
  instance.mask = newVisitMarks(Uint32Array, cells.length)
  instance.targets = newVisitMarks(Uint32Array, cells.length)
  instance.visit = 0
  instance.targetVisit = 0
  instance.holds = new Uint8Array(cells.length)
  instance.budget = null // sized on first update, once the digit range is known
  // Per-call scratch, reused so update allocates almost nothing: GC was 12%
  // of a call.
  instance.allowed = []
  instance.near = []
  instance.frontier = [new Int16Array(cells.length), new Int16Array(cells.length)]
  instance.dist = []
  instance.others = []
  instance.allMask = 0
  instance.distStarve = new Int16Array(cells.length)
  instance.distStrand = new Int16Array(cells.length)
  instance.order = new Int16Array(cells.length)
  instance.bottleneck = new Int16Array(cells.length)
  instance.bottleneckDepth = new Int16Array(cells.length)
  instance.behind = new Int16Array(cells.length)
  instance.notNeeded = new Uint8Array(cells.length)
  instance.border = perimeter(width, height)
  instance.value = new Int8Array(cells.length)
  instance.at = new Int16Array(instance.border.length)
  instance.dig = new Int8Array(instance.border.length)
}

function perimeter (width, height) {
  const out = []
  for (let x = 0; x < width; x++) out.push(x)
  for (let y = 1; y < height; y++) out.push(y * width + width - 1)
  for (let x = width - 2; x >= 0; x--) out.push((height - 1) * width + x)
  for (let y = height - 2; y >= 1; y--) out.push(y * width)
  return out
}

// #include ../_shared/dominator.js

// #include ../_shared/stamp.js

// The visit marks: `instance.mask` holds them for every walk, and
// `instance.visit` is the current walk's visit number; `instance.targets` and
// `instance.targetVisit` are a second set that marks a walk's target cells.
function nextWalkVisit (instance) {
  return (instance.visit = nextVisit(instance.mask, instance.visit))
}

// A stale target visit number reads as "no targets" and reports a cut that is
// not there.
function nextTargetVisit (instance) {
  return (instance.targetVisit = nextVisit(instance.targets, instance.targetVisit))
}

// The cells reachable from `starts` in at most `depth` steps through
// `allowed`, stopping once it holds `limit` cells. Returns { size, visit }:
// `instance.mask[i] === visit` is the visit mark of a cell this walk reached,
// until the next walk.
function reachSize (instance, starts, depth, allowed, limit = Infinity) {
  const { nbrs, mask } = instance
  const visit = nextWalkVisit(instance)
  let size = 0
  let [frontier, next] = instance.frontier
  let len = 0
  for (const i of starts) {
    if (mask[i] === visit) continue
    mask[i] = visit; size++; frontier[len++] = i
  }
  for (let step = 0; step < depth && len && size < limit; step++) {
    let nextLen = 0
    for (let f = 0; f < len; f++) {
      for (const n of nbrs[frontier[f]]) {
        if (allowed[n] && mask[n] !== visit) {
          mask[n] = visit; size++; next[nextLen++] = n
          if (size >= limit) return { size, visit }
        }
      }
    }
    [frontier, next, len] = [next, frontier, nextLen]
  }
  return { size, visit }
}

// Does a walk from `start`, at most `depth` steps through `allowed`, reach all
// `want` cells marked in the target set `instance.targets`?
function reachesAll (instance, start, depth, allowed, want) {
  const { nbrs, mask, targets, targetVisit } = instance
  const visit = nextWalkVisit(instance)
  let [frontier, next] = instance.frontier
  mask[start] = visit
  frontier[0] = start
  let len = 1
  if (targets[start] === targetVisit && --want <= 0) return true
  for (let step = 0; step < depth && len; step++) {
    let nextLen = 0
    for (let f = 0; f < len; f++) {
      for (const n of nbrs[frontier[f]]) {
        if (allowed[n] && mask[n] !== visit) {
          mask[n] = visit; next[nextLen++] = n
          if (targets[n] === targetVisit && --want === 0) return true
        }
      }
    }
    [frontier, next, len] = [next, frontier, nextLen]
  }
  return false
}

// The seed walk from `start`, one placed cell of digit `d`, with `budget`
// open cells to spend. Every cell of the region is inside the walk: the region
// is connected and holds `start`, so a path inside it from `start` to any
// region cell crosses at most `budget` open cells. Returns { size, visit }
// as reachSize does.
function seedWalk (instance, start, budget, allowed, value, d) {
  const { nbrs, mask } = instance
  const visit = nextWalkVisit(instance)
  let size = 1
  let [frontier, next] = instance.frontier
  let len = 1
  mask[start] = visit
  frontier[0] = start
  for (let step = 0; len; step++) {
    // Free closure: placed cells of this digit cost nothing, so they join the
    // current step. The loop reads cells it appends, which is the point.
    for (let f = 0; f < len; f++) {
      for (const n of nbrs[frontier[f]]) {
        if (value[n] === d && mask[n] !== visit) { mask[n] = visit; size++; frontier[len++] = n }
      }
    }
    if (step >= budget) break
    let nextLen = 0
    for (let f = 0; f < len; f++) {
      for (const n of nbrs[frontier[f]]) {
        if (allowed[n] && value[n] < 0 && mask[n] !== visit) { mask[n] = visit; size++; next[nextLen++] = n }
      }
    }
    [frontier, next, len] = [next, frontier, nextLen]
  }
  return { size, visit }
}

// Unreachable cells read as 999, so any bound they enter fails.
function distances (instance, start, allowed, dist) {
  const { nbrs } = instance
  dist.fill(999)
  dist[start] = 0
  let [frontier, next] = instance.frontier
  let len = 1
  frontier[0] = start
  for (let step = 1; len; step++) {
    let nextLen = 0
    for (let f = 0; f < len; f++) {
      for (const n of nbrs[frontier[f]]) if (allowed[n] && dist[n] === 999) { dist[n] = step; next[nextLen++] = n }
    }
    [frontier, next, len] = [next, frontier, nextLen]
  }
  return dist
}

// BFS from `starts` through `allowed`, no further than `maxDist` steps, and
// the dominator tree of the shortest-path DAG it builds. Fills `dist` (-1
// where unreached), `order` (the cells in BFS order), `bottleneck` (the
// nearest cell every shortest route to the cell passes through, -1 for none)
// and `bottleneckDepth` (its depth in that tree); returns how many cells the
// walk reached.
function domTree (instance, starts, maxDist, allowed, dist) {
  const { nbrs, order } = instance
  dist.fill(-1)
  let len = 0
  for (const s of starts) if (dist[s] < 0) { dist[s] = 0; order[len++] = s }
  for (let head = 0; head < len; head++) {
    const u = order[head]
    if (dist[u] >= maxDist) continue
    for (const n of nbrs[u]) if (allowed[n] && dist[n] < 0) { dist[n] = dist[u] + 1; order[len++] = n }
  }
  findBottlenecks(instance, len, dist)
  return len
}

// The cut filter: answer both of cut's tests for every open cell at
// once, so the cells it clears need no walk of their own.
//
// Cut asks, of each open cell x in the digit's walk, whether removing x leaves
// fewer than `size` cells within `depth` steps of the placed cells (starve) or
// puts some placed cell out of reach of the seed within `size - 1` steps
// (strand). Both are reachability questions on the same two walks, so one BFS
// each plus its dominator tree bounds them for every x together: a cell y stays
// reachable at its own distance without x whenever x does not dominate y. So
// the starve walk keeps at least (cells reached) - (cells x dominates), and no
// placed cell is stranded when x dominates none of them.
//
// The bound is a lower bound, not the test: a cell y that x dominates may still
// be reachable by a longer path inside the budget. So the filter only ever
// clears a cell, and every cell it does not clear falls through to the exact
// re-walks. Returns the per-cell verdict, 1 where cut is proved false.
function cutFilter (instance, placed, open, allowed, size, depth) {
  const { notNeeded, behind, distStrand, distStarve } = instance
  // Read the starve verdict before the strand walk below overwrites the tree.
  const reached = domTree(instance, placed, depth, allowed, distStarve)
  markCellsNotNeeded(instance, reached, distStarve, open, size)
  if (placed.length < 2) return notNeeded
  // A placed cell the seed does not reach inside the budget already fails the
  // strand test with nothing removed, so the filter clears no cell there.
  const seen = domTree(instance, [placed[0]], size - 1, allowed, distStrand)
  behind.fill(0)
  for (const i of placed) {
    if (distStrand[i] < 0) { notNeeded.fill(0); return notNeeded }
    behind[i] = 1
  }
  countCellsBehind(instance, seen)
  for (const x of open) if (behind[x] > 0) notNeeded[x] = 0
  return notNeeded
}

// Every digit sees this snapshot, not the removals earlier digits yield in the
// same call.
function scanBoard (instance, puzzle, lo, hi) {
  const { cells } = instance
  instance.allMask = 0
  for (let e = lo; e <= hi; e++) instance.allMask |= 1 << e
  const state = []
  state.digits = []
  for (let d = lo; d <= hi; d++) {
    const allowed = instance.allowed[d] || (instance.allowed[d] = new Uint8Array(cells.length))
    allowed.fill(0)
    state[d] = { placed: [], open: [], allowed }
    if (instance.others[d] === undefined) instance.others[d] = instance.allMask & ~(1 << d)
    state.digits.push(d)
  }
  const value = instance.value
  value.fill(-1)
  for (let i = 0; i < cells.length; i++) {
    const c = cells[i]
    if (puzzle.hasValue(c)) {
      const d = puzzle.getValue(c)
      value[i] = d
      const s = state[d] // a value outside lo..hi throws: fail loud
      s.placed.push(i)
      s.allowed[i] = 1
    } else {
      for (let m = puzzle.getCandidatesBitMask(c) & instance.allMask; m; m &= m - 1) {
        const d = 31 - Math.clz32(m & -m)
        state[d].open.push(i)
        state[d].allowed[i] = 1
      }
    }
  }
  return state
}

function seedIsDead (instance, placed, walk, size) {
  if (walk.size < size) return true
  for (const i of placed) if (instance.mask[i] !== walk.visit) return true
  return false
}

// Tour bound: the region is a connected set holding every placed cell and x, so
// walking round a spanning tree of it is a closed tour through them all; its
// cells number at least 1 + half the perimeter of any three of those points
// (BFS distances through `allowed`). Tighter than the depth bound when the
// placed cells are spread out. Clears the cells the bound rules out of `near`,
// and returns true when it rules out the digit itself.
function tourBoundIsDead (instance, placed, open, allowed, near, size) {
  const dist = placed.map((p, k) => distances(instance, p, allowed, instance.dist[k] || (instance.dist[k] = new Int16Array(instance.cells.length))))
  let base = 0
  for (let i = 0; i < placed.length; i++) {
    for (let j = i + 1; j < placed.length; j++) {
      for (let k = j + 1; k < placed.length; k++) {
        base = Math.max(base, dist[i][placed[j]] + dist[i][placed[k]] + dist[j][placed[k]])
      }
    }
  }
  if (1 + Math.ceil(base / 2) > size) return true
  for (const x of open) {
    if (!near.mask[x]) continue
    let per = base
    for (let i = 0; i < placed.length; i++) {
      for (let j = i + 1; j < placed.length; j++) {
        per = Math.max(per, dist[i][x] + dist[j][x] + dist[i][placed[j]])
      }
    }
    if (1 + Math.ceil(per / 2) > size) { near.mask[x] = 0; near.size-- }
  }
  return near.size < size
}

function cutsRegion (instance, x, placed, allowed, near, size, depth, notNeeded) {
  let ways = 0
  for (const n of instance.nbrs[x]) if (allowed[n]) ways++
  // A dead end: removing it removes only itself.
  if (ways <= 1) return near.size - 1 < size
  if (notNeeded[x]) return false // the filter cleared this cell: no cut
  allowed[x] = 0
  let cut = reachSize(instance, placed, depth, allowed, size).size < size
  if (!cut && placed.length > 1) cut = !reachesAll(instance, placed[0], size - 1, allowed, placed.length)
  allowed[x] = 1
  return cut
}

function * cutRule (instance, puzzle, state, d, size, near) {
  const { cells } = instance
  const { placed, open, allowed } = state[d]
  const others = instance.others[d]
  const depth = size - placed.length
  const targetVisit = nextTargetVisit(instance)
  for (const i of placed) instance.targets[i] = targetVisit
  const notNeeded = cutFilter(instance, placed, open, allowed, size, depth)
  const held = []
  for (const x of open) {
    if (!near.mask[x]) continue
    if (cutsRegion(instance, x, placed, allowed, near, size, depth, notNeeded)) held.push(cells[x])
  }
  if (held.length) yield puzzle.removeCandidatesFromCells(others, held)
}

function * seededRule (instance, puzzle, state, d, size, walk) {
  const { cells } = instance
  const { placed, open, allowed } = state[d]
  // Own copy: later walks reuse instance.mask.
  const near = { size: walk.size, mask: instance.near[d] || (instance.near[d] = new Uint8Array(cells.length)) }
  for (let i = 0; i < cells.length; i++) near.mask[i] = instance.mask[i] === walk.visit ? 1 : 0
  if (placed.length > 1 && tourBoundIsDead(instance, placed, open, allowed, near, size)) {
    yield puzzle.removeCandidateFromCell(d, cells[placed[0]])
    return null
  }
  const out = open.filter(i => !near.mask[i]).map(i => cells[i])
  if (out.length) yield puzzle.removeCandidateFromCells(d, out)
  yield * cutRule(instance, puzzle, state, d, size, near)
  return near.mask
}

function * silentDigitRule (instance, puzzle, state, d, size) {
  const { cells } = instance
  const { open, allowed } = state[d]
  const near = instance.near[d] || (instance.near[d] = new Uint8Array(cells.length))
  near.fill(0)
  const small = []
  const smallCells = []
  let big = false
  for (const start of open) {
    if (near[start]) continue
    const comp = reachSize(instance, [start], Infinity, allowed)
    for (const i of open) if (instance.mask[i] === comp.visit) { near[i] = 1; if (comp.size < size) { small.push(i); smallCells.push(cells[i]) } }
    if (comp.size >= size) big = true
  }
  if (!big) { yield puzzle.removeCandidatesFromCell(instance.allMask, cells[open[0]]); return null }
  for (const i of small) near[i] = 0
  if (smallCells.length) yield puzzle.removeCandidateFromCells(d, smallCells)
  return near
}

// Returns the digit's `near` bound for the budget -- a mask of the cells its
// region can still reach -- or null when no rule drew one.
function * digitRule (instance, puzzle, state, d, size) {
  const { cells } = instance
  const { placed, open, allowed } = state[d]
  let walk = null
  if (placed.length > 0) {
    walk = seedWalk(instance, placed[0], size - placed.length, allowed, instance.value, d)
    if (seedIsDead(instance, placed, walk, size)) {
      yield puzzle.removeCandidateFromCell(d, cells[placed[0]])
      return null
    }
  }
  if (placed.length === size) {
    if (open.length) yield puzzle.removeCandidateFromCells(d, open.map(i => cells[i]))
  } else if (placed.length + open.length === size) {
    if (open.length) yield puzzle.removeCandidatesFromCells(instance.others[d], open.map(i => cells[i]))
  } else if (placed.length > 0) {
    return yield * seededRule(instance, puzzle, state, d, size, walk)
  } else if (open.length > 0) {
    return yield * silentDigitRule(instance, puzzle, state, d, size)
  }
  return null
}

function * update (instance, puzzle) {
  const { cells } = instance
  const lo = instance.lowestDigit ?? helpers.digits.minDigit
  const hi = helpers.digits.maxDigit
  const size = cells.length / (hi - lo + 1)
  if (!Number.isInteger(size)) {
    // stop, not throw: a throw in update reaches only the console, and the
    // board would solve as if ISOFILL were absent.
    yield puzzle.stop(`ISOFILL: ${cells.length} cells do not split evenly among digits ${lo}-${hi}`, cells)
    return
  }
  const state = scanBoard(instance, puzzle, lo, hi)
  const near = []
  for (let d = lo; d <= hi; d++) near[d] = yield * digitRule(instance, puzzle, state, d, size)
  const b = budget(instance, state, near, lo, hi, size)
  if (b.dead >= 0) yield puzzle.removeCandidatesFromCell(instance.allMask, cells[b.dead])
  for (let d = lo; d <= hi; d++) {
    const out = []
    for (let k = 0; k < b.dropCount; k++) if (b.dropDigit[k] === d) out.push(cells[b.dropCell[k]])
    if (out.length) yield puzzle.removeCandidateFromCells(d, out)
  }
  yield * perimeterRule(instance, puzzle, lo, hi)
}

// Perimeter: two disjoint orthogonally connected regions cannot interleave
// round the border. There are no four border cells in cyclic order a, b, a, b:
// region a holds a path joining its two cells and region b one joining its
// own, and extending each path's ends to the grid edge inside their own cells
// gives two curves in the rectangle whose ends interleave on its boundary, so
// the curves cross -- and two axis-aligned centre-to-centre paths cross only at
// a cell centre, which the regions cannot share.
function * perimeterRule (instance, puzzle, lo, hi) {
  const { cells, border, value, at, dig } = instance
  const arcOf = instance.arcOf || (instance.arcOf = new Int8Array(hi + 1))
  const n = border.length
  let m = 0
  let mask = 0
  for (let k = 0; k < n; k++) {
    const d = value[border[k]]
    if (d >= 0) { at[m] = k; dig[m++] = d; mask |= 1 << d }
  }
  if (m < 2) return
  // Digit a's border cells cut the cycle into arcs; a digit that lands in two
  // of them interleaves with it.
  for (let a = lo; a <= hi; a++) {
    if (!(mask & (1 << a))) continue
    let first = -1
    let count = 0
    for (let s = 0; s < m; s++) if (dig[s] === a) { count++; if (first < 0) first = s }
    if (count < 2) continue
    arcOf.fill(-1)
    let id = -1
    for (let t = 0; t < m; t++) {
      const d = dig[(first + t) % m]
      if (d === a) { id++; continue }
      if (arcOf[d] < 0) arcOf[d] = id
      else if (arcOf[d] !== id) { yield puzzle.removeCandidateFromCell(a, cells[border[at[first]]]); return }
    }
  }
  for (let s = 0; s < m; s++) {
    const a = dig[s]
    if (dig[(s + 1) % m] !== a) continue
    const strip = mask & ~(1 << a)
    if (!strip) continue
    const q = at[(s + 1) % m]
    const gap = []
    for (let k = at[s] + 1 >= n ? 0 : at[s] + 1; k !== q; k = k + 1 >= n ? 0 : k + 1) gap.push(cells[border[k]])
    if (gap.length) yield puzzle.removeCandidatesFromCells(strip, gap)
  }
}

// Bipartite matching, open cells to digits, where digit d has (size - placed)
// slots and offers them only to open cells inside its walk. Kuhn's augmenting
// path per cell. `dead` is the first cell no matching covers (else -1).
// Then Régin's prune on a perfect matching: an unmatched pair (cell, digit)
// lies in some other perfect matching only if cell and digit share a strongly
// connected component of the residual graph (cell -> digit for an unmatched
// pair, digit -> cell for a matched one). Every other pair is in no solution,
// so they go in `dropCell`/`dropDigit`.
// Returns the reused scratch object `instance.budget`: `dead` (a cell, or -1)
// and `dropCell[k]`/`dropDigit[k]` for k < `dropCount`.
function budget (instance, state, near, lo, hi, size) {
  const n = state[lo].allowed.length
  const D = hi + 1
  const b = instance.budget || (instance.budget = {
    D,
    isOpen: new Uint8Array(n),
    optCount: new Uint8Array(n),
    optList: new Uint8Array(n * D), // cell x -> optList[x * D ...], ascending digits
    taken: new Int16Array(D * size), // digit d -> cells matched to it, taken[d * size ...]
    takenLen: new Uint8Array(D),
    matched: new Int8Array(n),
    seen: newVisitMarks(Uint32Array, D),
    seenVisit: 0,
    adjStart: new Int32Array(n + D + 1),
    adjFill: new Int32Array(n + D),
    adjList: new Int32Array(n * D),
    idx: new Int32Array(n + D),
    low: new Int32Array(n + D),
    comp: new Int32Array(n + D),
    stack: new Int32Array(n + D),
    dropCell: new Int16Array(n * D),
    dropDigit: new Int8Array(n * D),
    dead: -1,
    dropCount: 0,
    size,
    state: null,
    sp: 0,
    next: 0,
    count: 0
  })
  b.state = state
  b.size = size
  b.dead = -1
  b.dropCount = 0
  b.isOpen.fill(0)
  b.optCount.fill(0)
  b.takenLen.fill(0)
  b.matched.fill(-1)
  let slots = 0
  for (let d = lo; d <= hi; d++) {
    slots += size - state[d].placed.length
    for (const i of state[d].open) {
      b.isOpen[i] = 1
      if (!near[d] || near[d][i]) b.optList[i * D + b.optCount[i]++] = d
    }
  }
  let open = 0
  for (let x = 0; x < n; x++) {
    if (!b.isOpen[x]) continue
    open++
    b.seenVisit = nextVisit(b.seen, b.seenVisit)
    if (!augment(b, x)) { b.dead = x; return b }
  }
  if (open !== slots) return b // an emptied cell: not perfect, prune unsound
  // Residual graph over cells 0..n-1 and digits n+d, in CSR form.
  const V = n + D
  b.adjStart.fill(0)
  for (let x = 0; x < n; x++) {
    for (let k = 0; k < b.optCount[x]; k++) {
      const d = b.optList[x * D + k]
      b.adjStart[(d === b.matched[x] ? n + d : x) + 1]++
    }
  }
  for (let v = 0; v < V; v++) { b.adjStart[v + 1] += b.adjStart[v]; b.adjFill[v] = b.adjStart[v] }
  for (let x = 0; x < n; x++) {
    for (let k = 0; k < b.optCount[x]; k++) {
      const d = b.optList[x * D + k]
      if (d === b.matched[x]) b.adjList[b.adjFill[n + d]++] = x; else b.adjList[b.adjFill[x]++] = n + d
    }
  }
  b.idx.fill(-1)
  b.comp.fill(-1)
  b.sp = 0
  b.next = 0
  b.count = 0
  for (let v = 0; v < V; v++) if (b.idx[v] < 0) sccVisit(b, v)
  for (let x = 0; x < n; x++) {
    for (let k = 0; k < b.optCount[x]; k++) {
      const d = b.optList[x * D + k]
      if (d !== b.matched[x] && b.comp[x] !== b.comp[n + d]) { b.dropCell[b.dropCount] = x; b.dropDigit[b.dropCount++] = d }
    }
  }
  return b
}

function augment (b, x) {
  const { D, size, state, taken, takenLen, seen } = b
  for (let k = 0; k < b.optCount[x]; k++) {
    const d = b.optList[x * D + k]
    if (seen[d] === b.seenVisit) continue
    seen[d] = b.seenVisit
    if (takenLen[d] < size - state[d].placed.length) { taken[d * size + takenLen[d]++] = x; b.matched[x] = d; return true }
    for (let j = 0; j < takenLen[d]; j++) {
      if (augment(b, taken[d * size + j])) { taken[d * size + j] = x; b.matched[x] = d; return true }
    }
  }
  return false
}

function sccVisit (b, v) {
  const { idx, low, comp, stack, adjStart, adjList } = b
  idx[v] = low[v] = b.next++
  stack[b.sp++] = v
  for (let e = adjStart[v]; e < adjStart[v + 1]; e++) {
    const w = adjList[e]
    if (idx[w] < 0) { sccVisit(b, w); low[v] = Math.min(low[v], low[w]) } else if (comp[w] < 0) low[v] = Math.min(low[v], idx[w])
  }
  if (low[v] === idx[v]) {
    let w
    do { w = stack[--b.sp]; comp[w] = b.count } while (w !== v)
    b.count++
  }
}

function validate (instance, puzzle) {
  const { cells, nbrs } = instance
  if (!puzzle.getCellsAreFilled(cells)) return true
  const lo = instance.lowestDigit ?? helpers.digits.minDigit
  const hi = helpers.digits.maxDigit
  const size = cells.length / (hi - lo + 1)
  const allowed = instance.holds
  for (let d = lo; d <= hi; d++) {
    allowed.fill(0)
    let first = -1
    let count = 0
    for (let i = 0; i < cells.length; i++) {
      if (puzzle.getValue(cells[i]) !== d) continue
      allowed[i] = 1
      count++
      if (first < 0) first = i
    }
    if (count !== size || reachSize(instance, [first], size, allowed).size !== size) return false
  }
  return true
}
