// Shared scaffold for the fuzz harnesses. A soundness harness checks that a
// component never removes a cell's TRUE value; an update-strength test checks
// the other direction, that it never prunes LESS than a pinned earlier version.
// Each example supplies its own seeding and test cases; the parts every harness
// copies live here.
//
// A component reads two globals at update time: SudokuDigitSet.from(array) and
// helpers.digits.{minDigit,maxDigit}. Call installGlobals once before running.

import assert from 'assert'
import { join } from 'path'
import { Script } from 'vm'
import { assembleSource } from './include.mjs'

// The app's DigitSet, as read from its bundle (docs/puzzle-api.md): a bitmask
// where bit d is digit d. The algebra methods MUTATE and return this.
export class DigitSet {
  constructor (mask = 0) { this.mask = +mask }
  static from (digits) { let m = 0; for (const d of digits) m |= 1 << d; return new this(m) }
  get size () { let n = 0; for (let m = this.mask; m; m &= m - 1) n++; return n }
  has (d) { return (this.mask & (1 << d)) !== 0 }
  // Copied from the bundle's SudokuDigitSet and its SmallNumberSet base
  // (bundle.claude.js:541-626): every member, each reading its argument through `valueOf` as the app does. A
  // member left out fails silently, not loudly -- `new SudokuDigitSet(set)`
  // without `valueOf` is an empty set. `getUnion` returns a fresh set.
  add (n) { this.mask |= 1 << n }
  delete (n) { this.mask &= ~(1 << n) }
  clear () { this.mask = 0 }
  union (other) { this.mask |= other.valueOf(); return this }
  intersect (other) { this.mask &= other.valueOf(); return this }
  xor (other) { this.mask ^= other.valueOf(); return this }
  subtract (other) { this.mask &= ~other.valueOf(); return this }
  equals (other) { return this.mask === +other }
  isSubsetOf (other) { return (this.mask & other.valueOf()) === this.mask }
  isSupersetOf (other) { const m = other.valueOf(); return (this.mask & m) === m }
  isDisjointFrom (other) { return (this.mask & other.valueOf()) === 0 }
  intersects (other) { return (this.mask & other.valueOf()) !== 0 }
  valueOf () { return this.mask }
  getSmallestNumber () { if (this.mask !== 0) return 31 - Math.clz32(this.mask & -this.mask) }
  getLargestNumber () { if (this.mask !== 0) return 31 - Math.clz32(this.mask) }
  // The subclass SudokuDigitSet's two members (bundle.claude.js:619-626).
  getSmallestDigit () { return this.getSmallestNumber() }
  getLargestDigit () { return this.getLargestNumber() }
  static getUnion (sets) { const u = new this(); for (const s of sets) u.union(s); return u }
  static getIntersection (sets) { const i = new this(2147483647); for (const s of sets) i.intersect(s); return i }
  * [Symbol.iterator] () { for (let m = this.mask; m; m &= m - 1) yield 31 - Math.clz32(m & -m) }
}

// The app's built-in RequiredDigitsComponent as far as a harness needs it:
// what a component hands `replaceComponent` to record that `cellIds` hold the
// digits of `values` (docs/research/bundle-api-reference.md, RequiredDigits).
// The mock keeps the record and checks it against the truth (fuzzSoundness);
// it runs none of the component's own update.
export class RequiredDigitsComponent {
  constructor (name, values, cellIds) {
    this.name = name
    this.values = values
    this.cellIds = cellIds
  }
}

// A cell's `R#C#` label as the app builds it on a 9-wide board. A harness line
// is cells 0..n-1 whatever the example's size, so on every size it names the
// line's cells R1C1..R1Cn: enough for a message to name the right cell.
const getCellName = cell => `R${Math.floor(cell / 9) + 1}C${(cell % 9) + 1}`

// Set the globals a component reads. minDigit/maxDigit differ per example
// (Hit Counts allows a 0 clue, Running Start does not). The naming helpers
// only build message strings, but they build them the way the app does: a
// cage is named after its SMALLEST cell id, not its first
// (docs/research/bundle-api-reference.md, `getCageName`), so a component that
// names the wrong cell reads wrong here too.
export function installGlobals (minDigit, maxDigit) {
  globalThis.SudokuDigitSet = DigitSet
  globalThis.RequiredDigitsComponent = RequiredDigitsComponent
  globalThis.helpers = {
    digits: { minDigit, maxDigit },
    naming: {
      getCageName: (name, cells) => `the ${name} at ${getCellName(Math.min(...cells))}`,
      getCellName
    }
  }
}

// The five functions the app's component wrapper copies off a component file
// (docs/research/bundle-api-reference.md, compileCustomComponentClass).
export const LIFECYCLE = ['getAffectedCells', 'setParams', 'initialize', 'update', 'validate']

// Which lifecycle functions a loaded module's source defined, keyed on a
// symbol so Object.keys still lists only the functions, while a spread or a
// rest copy of the module keeps it: fuzzSoundness reads it to refuse a module
// that lost the `validate` its file defines.
const DEFINES = Symbol('defines')
// The same record keyed on each lifecycle function a load returned, so a
// wrapper module that reuses one of them still names its file.
const ORIGIN = new WeakMap()

// Bind file reads to the example's own directory. `read` returns a file's text
// with its `// #include` directives spliced in (include.mjs), so a probe runs
// the same assembled paste target the link ships;
// `load` evals a component file and returns every lifecycle function it
// defines plus the extra names a caller asks for,
// after `patch(source)` when one is given -- the file keeps its own name
// either way, so V8 coverage (c8) still attributes the run to it;
// `loadSource` does the same for source a caller already holds, which is how a
// harness runs one component twice with a flag at the top of the file flipped.
// A strength test holds a component to the floor it set by loading a frozen
// copy of the earlier version from its example's `.golden/` with `load`.
export function makeIo (here) {
  const read = f => assembleSource(join(here, f))
  // vm.Script instead of eval so V8 coverage (c8) attributes the component's
  // execution to its own file, not to this harness. A lifecycle name the
  // source does not declare is read through `typeof`, so it is left out
  // rather than thrown on.
  const evalNamed = (src, names = [], filename = 'loadSource.js') => {
    const extra = names.filter(n => !LIFECYCLE.includes(n))
    const lifecycle = LIFECYCLE.map(n => `${n}: typeof ${n} === 'function' ? ${n} : undefined`)
    const out = new Script('(function(){' + src + '\n return {' + [...lifecycle, ...extra].join(',') + '};})()', { filename }).runInThisContext()
    for (const n of LIFECYCLE) if (out[n] === undefined) delete out[n]
    out[DEFINES] = { file: filename, names: LIFECYCLE.filter(n => n in out) }
    for (const n of out[DEFINES].names) ORIGIN.set(out[n], out[DEFINES])
    return out
  }
  const load = (file, names, patch = src => src) => evalNamed(patch(read(file)), names, join(here, file))
  return { read, load, loadSource: evalNamed }
}

// Build an instance as the app's component constructor does: `cells` is
// getAffectedCells's result (the first argument when the file defines none),
// set before setParams runs with the same arguments.
export function construct (mod, name, ...args) {
  const inst = { name, cells: mod.getAffectedCells ? mod.getAffectedCells(...args) : args[0] }
  if (mod.setParams) mod.setParams(inst, ...args)
  return inst
}

// Edit component source at an anchor that has to be there exactly once: a
// string, or a RegExp. The app pastes each file as its own segment, so a flag
// is a source edit, not a parameter, and a harness makes the same edit. An
// anchor that moved would otherwise patch nothing, silently, and the harness
// would test the component against itself.
export function patchSource (src, anchor, replacement) {
  const hits = typeof anchor === 'string'
    ? src.split(anchor).length - 1
    : (src.match(new RegExp(anchor.source, anchor.flags.replace('g', '') + 'g')) || []).length
  if (hits === 0) throw new Error(`patchSource: no ${anchor} in the source`)
  if (hits > 1) throw new Error(`patchSource: ${anchor} is not unique in the source`)
  return src.replace(anchor, replacement)
}

// The tie flag a line component carries at the top of its file
// (docs/line-contract.md); patch it to run the component under either reading.
export const TIES_FLAG = /^const ALLOW_TIES = (?:true|false)$/m

// A random candidate set over lo..hi: pinned, the full range, or a random
// subset. With `keep` given, that digit is in every set, so the state still
// allows a known solution — a component whose rules only bite on consistent
// states needs that. Pinned cells are what makes a rule fire, so the mix of
// pinned and open cells matters more than the exact rates.
export function randomCandidates (rnd, lo, hi, keep = null) {
  const draw = () => lo + ((rnd() * (hi - lo + 1)) | 0)
  const r = rnd()
  if (r < 0.35) return [keep === null ? draw() : keep]
  const s = new Set(keep === null ? [] : [keep])
  if (r < 0.55) { for (let d = lo; d <= hi; d++) s.add(d) } else { for (let d = lo; d <= hi; d++) if (rnd() < 0.5) s.add(d) }
  if (s.size === 0) s.add(draw())
  return [...s]
}

// A seed function for makePuzzle over `digits`: each call draws a mode --
// 'pin' (the true value alone), 'full' (every digit), or 'subset' (the true
// value plus each digit at even odds) -- uniformly from `modes`. The even
// three-way mix is the distribution the examples' soundness pools were tuned
// on; repeat a mode in `modes` to weight it.
export function makeSeeder (rnd, digits, modes = ['pin', 'full', 'subset']) {
  return (c, v) => {
    const mode = modes[(rnd() * modes.length) | 0]
    if (mode === 'pin') return [v]
    if (mode === 'full') return [...digits]
    const s = new Set([v])
    for (const d of digits) if (rnd() < 0.5) s.add(d)
    return [...s]
  }
}

// Fisher-Yates, in place, off the harness's own RNG.
export function shuffle (rnd, a) {
  for (let i = a.length - 1; i > 0; i--) { const j = (rnd() * (i + 1)) | 0; [a[i], a[j]] = [a[j], a[i]] }
  return a
}

// Run one starting state (cell -> candidate array) through two versions of a
// component and report the candidates `cur` keeps that `ref` removed — the
// cells where `cur` prunes less. `apply` sets a version's params and runs it.
// Returns null for a dead state (some cell emptied by either side): that state
// has no solution, so "weaker" means nothing there. `opts` is passed to
// `makePuzzle`: a gated component only prunes on a state whose declared houses
// open its gate, so compare it on one (docs/line-contract.md). `params` is
// handed to `apply` as its third argument.
export function compareStrength (cur, ref, apply, start, opts = {}, params) {
  const cells = {}; for (const c of start.keys()) cells[c] = 0
  const seed = c => start.get(c)
  const pCur = makePuzzle(cells, seed, opts); apply(cur, pCur, params)
  const pRef = makePuzzle(cells, seed, opts); apply(ref, pRef, params)
  // A stop() is the same dead-state signal as an emptied cell (older pinned
  // versions empty a cell where current code stops).
  if (pCur.isDead() || pRef.isDead()) return null
  const weaker = []
  for (const c of start.keys()) {
    for (const d of pCur._cand.get(c)) if (!pRef._cand.get(c).has(d)) weaker.push({ cell: c, digit: d })
  }
  return weaker
}

// The share of drawn states a strength sweep must get to compare. A state
// either version empties has no solution, so it compares nothing; a sweep
// whose states mostly die has proved little, whatever its weaker count.
const MIN_COMPARED = 0.25

// The never-weaker contract (docs/example-layout.md, update-strength): over
// every state in `states` -- an iterable, or a generator function to call --
// `cur` keeps no candidate `ref` removed. A state is a
// start map (cell -> candidate array), or `{ start, params }` when `apply`
// needs something per state. Logs one summary line under `label`, throws on a
// weaker cell or on too few states compared, and returns the counts.
//
// `solvable`: every state is built around a real solution, so none may die --
// a death is a version emptying a cell the solution needs, and the sweep
// throws on the first, not at MIN_COMPARED.
export function strengthSweep (label, { cur, ref, apply, states, opts = {}, solvable = false }) {
  let drawn = 0
  let compared = 0
  let weaker = 0
  for (const state of (typeof states === 'function' ? states() : states)) {
    const { start, params } = state instanceof Map ? { start: state } : state
    drawn++
    const w = compareStrength(cur, ref, apply, start, opts, params)
    if (w === null) continue
    compared++
    weaker += w.length
    if (w.length > 0 && weaker <= 5) console.log(label, 'weaker at', w[0], 'start', [...start])
  }
  console.log(`${label}:`, compared, 'of', drawn, 'states compared,', weaker, 'weaker cells')
  if (solvable) assert.strictEqual(compared, drawn, `${label}: ${drawn - compared} states built around a solution died`)
  assert.ok(compared >= drawn * MIN_COMPARED, `${label}: ${compared} of ${drawn} states compared; the rest died`)
  assert.strictEqual(weaker, 0, `${label}: ${weaker} weaker cells`)
  return { drawn, compared, weaker }
}

// Deterministic RNG. `rnd` returns a float in [0,1); `pick` chooses from an array.
export function makeRng (seed = 12345) {
  let rng = seed
  // Math.imul keeps the product's low 32 bits exactly; a float multiply
  // passes 2^53, loses them, and cuts the 2^31 period to a short cycle (#1028).
  const rnd = () => { rng = (Math.imul(rng, 1103515245) + 12345) & 0x7fffffff; return rng / 0x7fffffff }
  const pick = arr => arr[(rnd() * arr.length) | 0]
  return { rnd, pick }
}

// A line of digits for a soundness fuzz pool, per docs/line-contract.md's
// three line kinds. The example's own clue function derives the truth clue
// from the returned digits; this only builds the line.
//   bare     — `n` random digits from 1..D, any length, may repeat.
//   house    — `n` distinct digits from 1..D, in random order (`n` must be <= D).
//   fullHouse — every digit 1..D exactly once, in random order (`n` is unused).
export function makeLine (rnd, kind, n, D) {
  const all = []; for (let d = 1; d <= D; d++) all.push(d)
  if (kind === 'fullHouse') return shuffle(rnd, all)
  if (kind === 'house') {
    if (n >= D) throw new RangeError(`a house needs n < D (n=${n}, D=${D})`)
    return shuffle(rnd, all).slice(0, n)
  }
  if (kind === 'bare') {
    const line = []; for (let i = 0; i < n; i++) line.push(1 + ((rnd() * D) | 0))
    return line
  }
  throw new RangeError(`unknown line kind: ${kind}`)
}

// The digit argument of a change builder, as a bitmask. The app stores it raw
// and only ever uses it under `&` (docs/research/bundle-api-reference.md, the
// six change builders), so a DigitSet and a plain integer both work there --
// a negative one included, since `~used` is how "everything but these" is
// written without allocating a set. An array does not work: its `valueOf` is
// not a number, so the `&` gives 0 and the change silently removes nothing.
// That is the hazard this check exists to catch.
function maskOf (s, caller) {
  if (s instanceof DigitSet) return s.mask
  if (Number.isInteger(s)) return s
  throw new TypeError(`${caller} wants a DigitSet or a bitmask integer, got ${typeof s}`)
}

// The puzzle API a component calls, over cell -> Set<digit> read live through
// `getSet`, so it serves a fixed map (makePuzzle) and a map a search reassigns
// wholesale (recovery-lib's makeCandidateState) alike.
//
// The change builders edit nothing: as in the app, each returns a Change for
// the component to yield (docs/research/bundle-api-reference.md, the six
// change builders), and `applyChange` is what the solver does with one it was
// handed. The singular forms build the plural Change over one cell; the type
// names are the app's ChangeType members.
//
// `houses` are the cell groups the board declares all-different. They answer
// `getCellsCanHaveRepeats` for a query of distinct cells, the only kind a line
// component makes: false exactly when one house holds every one of them. The
// app's own answer is pairwise -- every two cells see each other -- and true
// for a list that repeats a cell id (docs/research/bundle-api-reference.md);
// a query that needs either difference needs more than this mock. Declared, never inferred from the
// digits seeded, so a test cannot pass by accident (docs/line-contract.md) --
// and a clue cell is in no house with its line, so a component that passes it
// into the query reads "may repeat" and stands its gate down. No houses: every
// line is bare.
export function makePuzzleApi (getSet, { houses = [] } = {}) {
  const houseSets = houses.map(h => new Set(h))
  const remove = (value, cells) => ({ type: 'RemoveCandidatesFromCells', value, cells })
  const filter = (value, cells) => ({ type: 'FilterCandidatesAtCells', value, cells })
  return {
    hasValue: c => getSet(c).size === 1,
    // The solved digit, undefined while the cell is open (docs/puzzle-api.md).
    getValue: c => (getSet(c).size === 1 ? [...getSet(c)][0] : undefined),
    // A fresh DigitSet per call, as in the app -- mutating it is safe.
    getCandidates: c => DigitSet.from(getSet(c)),
    getCandidatesBitMask: c => { let m = 0; for (const d of getSet(c)) m |= 1 << d; return m },
    getCellsAreFilled: cs => cs.every(c => getSet(c).size === 1),
    getCellsCanHaveRepeats: cs => !houseSets.some(h => cs.every(c => h.has(c))),
    // The cells that must differ from `c`: every cell sharing a declared house
    // with it, as a fresh Set without `c` (the app's own union of exclusion
    // groups, bundle.claude.js:9309).
    getCellsSeenByCell: c => {
      const out = new Set()
      for (const h of houseSets) if (h.has(c)) for (const x of h) if (x !== c) out.add(x)
      return out
    },
    // Whether every two cells of the list share a declared house.
    getCellsSeeEachOther: cs => cs.every((a, i) => cs.every((b, j) => j <= i || houseSets.some(h => h.has(a) && h.has(b)))),
    removeCandidateFromCell: (d, c) => remove(1 << d, [c]),
    removeCandidatesFromCell: (s, c) => remove(maskOf(s, 'removeCandidatesFromCell'), [c]),
    removeCandidatesFromCells: (s, cs) => remove(maskOf(s, 'removeCandidatesFromCells'), cs),
    removeCandidateFromCells: (d, cs) => remove(1 << d, cs),
    filterCandidatesInCell: (s, c) => filter(maskOf(s, 'filterCandidatesInCell'), [c]),
    filterCandidatesInCells: (s, cs) => filter(maskOf(s, 'filterCandidatesInCells'), cs),
    // The app's shape: the replacements as a list; which component is
    // replaced is the solver's choice, never the first argument.
    replaceComponent: (component, replacement) => ({ type: 'ReplaceComponent', with: [replacement].flat() }),
    // Apply one removal or filter Change; false when it emptied a cell, the
    // app's `failed` result. Any other type throws: only the builders above
    // make a Change here, and the app silently skips a type outside its enum,
    // so a hand-built Change would prune nothing there. Iterating a copy leaves
    // the live set free to shrink underneath.
    applyChange (change) {
      const keep = change.type === 'FilterCandidatesAtCells'
      if (!keep && change.type !== 'RemoveCandidatesFromCells') {
        throw new TypeError(`unknown Change type ${JSON.stringify(change.type)}: the app would skip it, so it prunes nothing there`)
      }
      let ok = true
      for (const c of change.cells) {
        const set = getSet(c)
        for (const d of [...set]) if (((change.value & (1 << d)) !== 0) !== keep) set.delete(d)
        if (set.size === 0) ok = false
      }
      return ok
    }
  }
}

// The change builders makePuzzleApi exports, which makeMockCore watches.
const BUILDERS = ['removeCandidateFromCell', 'removeCandidatesFromCell', 'removeCandidatesFromCells',
  'removeCandidateFromCells', 'filterCandidatesInCell', 'filterCandidatesInCells', 'replaceComponent']

// The mock puzzle a harness runs components on: makePuzzleApi over the map
// `getMap()` returns, read live so a search may reassign it wholesale, plus
// the stop a component calls and the outcome a harness asks about. makePuzzle
// and recovery-lib's makeCandidateState are both built on it.
//   stop(message, cells)  the app's stop(): builds an AbortSolver Change, which
//                         stops the branch when it is yielded, like any other
//   applyChange(change)   applies a yielded Change (drainChanges calls it);
//                         false when it failed: a stop, or a cell emptied.
//                         A ReplaceComponent keeps its replacements for
//                         takeReplacement and its RequiredDigitsComponents'
//                         records for requiredRecords
//   takeReplacement()     the replacements of the last ReplaceComponent
//                         applied, or null, and forgets them
//   requiredRecords()     every { values, cells } a RequiredDigitsComponent
//                         recorded, in order
//   takeUnyielded()       the Changes built since the last call and never
//                         applied, and forgets them; drainChanges asserts none
//   stopMessage()         the stop's message ('stopped' when it gave none),
//                         or null while nothing has stopped
//   isDead()              stopped, or some cell emptied: no solution here
//   reset()               clears the stop, as a backtrack does; an emptied
//                         cell stays empty
//   total()               the candidates left, summed over every cell
export function makeMockCore (getMap, { houses = [] } = {}) {
  const api = makePuzzleApi(c => getMap().get(c), { houses })
  let stopped = null
  let replacement = null
  const required = []
  const unyielded = new Set()
  const built = change => { unyielded.add(change); return change }
  const core = {
    ...api,
    stop: (message = '', cells = []) => built({ type: 'AbortSolver', message, cells }),
    applyChange (change) {
      if (change === null || typeof change !== 'object') {
        throw new TypeError(`update yielded ${change === null ? 'null' : typeof change}, not a Change: the app reads .type off it`)
      }
      unyielded.delete(change)
      if (change.type === 'ReplaceComponent') {
        replacement = change.with
        for (const c of change.with) {
          if (c instanceof RequiredDigitsComponent) required.push({ values: c.values, cells: c.cellIds })
        }
        return true
      }
      if (change.type !== 'AbortSolver') return api.applyChange(change)
      stopped = change.message || 'stopped'
      return false
    },
    takeUnyielded: () => { const out = [...unyielded]; unyielded.clear(); return out },
    takeReplacement: () => { const out = replacement; replacement = null; return out },
    requiredRecords: () => required,
    stopMessage: () => stopped,
    isDead: () => {
      if (stopped !== null) return true
      for (const s of getMap().values()) if (s.size === 0) return true
      return false
    },
    reset: () => { stopped = null },
    total: () => { let n = 0; for (const s of getMap().values()) n += s.size; return n }
  }
  for (const name of BUILDERS) core[name] = (...args) => built(api[name](...args))
  return core
}

// A mock puzzle over a truth map (cell -> true value). Each cell starts with a
// candidate set that always contains its true value. `seed(cell, value)` returns
// the starting candidate array; `houses` is makePuzzleApi's. `width` names the
// row length of a board that is not square; without it the cells must form one.
export function makePuzzle (truth, seed, { houses = [], width } = {}) {
  const cand = new Map()
  for (const [c, v] of Object.entries(truth)) cand.set(+c, new Set(seed(+c, v)))
  const p = {
    ...makeMockCore(() => cand, { houses }),
    // The map itself, for a harness that reads or edits one cell's
    // candidates directly; the outcome questions go through the core.
    _cand: cand,
    // The whole-grid calls a region-building component makes. Neighbours come
    // from the rows the cells form, row-major, the way the app numbers a
    // custom board.
    getCellsOrthogonallyAdjacentToCell: c => {
      const n = cand.size
      const side = width ?? Math.round(Math.sqrt(n))
      if (n % side !== 0 || (width === undefined && side * side !== n)) {
        throw new RangeError('orthogonal neighbours need a square board or a width')
      }
      const out = []
      if (c % side > 0) out.push(c - 1)
      if (c % side < side - 1) out.push(c + 1)
      if (c >= side) out.push(c - side)
      if (c + side < n) out.push(c + side)
      return out
    }
  }
  return p
}

// The houses a harness line declares for one of docs/line-contract.md's three
// kinds: none for a bare line, the line itself for a house or a full house.
export const housesOf = (kind, cells) => (kind === 'bare' ? [] : [cells])

// The columns of a square board of `width`, each a list of row-major cell ids
// top to bottom: the houses a column-rule example declares.
export const columnsOf = width => Array.from({ length: width }, (_, col) => Array.from({ length: width }, (_, row) => row * width + col))

// The 27 houses of a 9x9 sudoku, row-major cell ids: rows, columns, boxes.
export const sudokuHouses = () => {
  const nine = [...Array(9).keys()]
  return [
    ...nine.map(r => nine.map(c => r * 9 + c)),
    ...columnsOf(9),
    ...nine.map(b => nine.map(k => (Math.floor(b / 3) * 3 + Math.floor(k / 3)) * 9 + (b % 3) * 3 + (k % 3)))
  ]
}

// Drain a generator of Changes the way the app's runPass does
// (bundle.claude.js:9006-9030): apply each yielded Change before resuming the
// generator, and end the drain on the first one that fails -- a stop, or a
// cell emptied -- or on a ReplaceComponent, which is terminal there too
// (bundle.claude.js:9107). Returns the Changes applied, or null when one
// failed. A drain
// that ran to its end
// asserts the generator built no Change it never yielded: the app ignores
// one, so a component that forgets to yield a removal prunes nothing there.
export function drainChanges (changes, p) {
  p.takeUnyielded() // a Change built before this drain is not this drain's
  const applied = []
  for (const change of changes) {
    applied.push(change)
    if (!p.applyChange(change)) { p.takeUnyielded(); return null }
    if (change.type === 'ReplaceComponent') break
  }
  const lost = p.takeUnyielded()
  assert.strictEqual(lost.length, 0,
    `a component built ${lost.length} change${lost.length === 1 ? '' : 's'} it never yielded: ${JSON.stringify(lost[0])}`)
  return applied
}

// One call of a component's `update` on the mock, drained as the app drains it.
export const runUpdate = (mod, inst, p) => drainChanges(mod.update(inst, p), p)

// The solver may run another component between two of one component's yields.
// Run `inst`'s update to its first yield and apply that change, as the app
// applies a change before it resumes the generator; then `between()`; then
// drain the rest. A first change that fails ends the drain there, as it does
// in the app, and `between()` still runs. Returns whether the update had a
// first yield to suspend at.
export function interleaveAtFirstYield (mod, inst, p, between) {
  const gen = mod.update(inst, p)
  const first = gen.next()
  const live = !first.done && p.applyChange(first.value)
  between()
  if (live) drainChanges(gen, p)
  return !first.done
}

// Run components' updates until a pass removes nothing. `parts` is a list of
// `{ mod, inst }`, run in order each pass. A failed change -- a stop() or an
// emptied cell -- means the branch is dead, and that ends propagation for
// every part at once, mid-pass included, as a failed result ends the app's
// whole fixpoint. A part whose update yields a ReplaceComponent runs on as
// the replacement that is not a RequiredDigitsComponent, and is marked
// `removed` and skipped when there is none; a pass that replaced a part runs
// another, as the app reruns the replacement's update when it registers it.
// Reaching MAX_PASSES throws: a harness that checked a state short of its
// fixpoint has not checked what it claims.
const MAX_PASSES = 20
export function fixpointAll (parts, p) {
  for (let pass = 0; pass < MAX_PASSES; pass++) {
    const before = p.total()
    let replaced = false
    for (const part of parts) {
      if (part.removed) continue
      if (!runUpdate(part.mod, part.inst, p)) return
      const next = p.takeReplacement()
      if (next === null) continue
      replaced = true
      const self = next.find(c => !(c instanceof RequiredDigitsComponent))
      if (self === undefined) part.removed = true
      else part.inst = self
    }
    if (p.total() === before && !replaced) return
  }
  throw new Error(`fixpointAll: never settled within ${MAX_PASSES} passes`)
}

// A solver that runs a component's `update` only when a cell in `cells` (its
// getAffectedCells list) has changed since the last call. `wake()` is that
// solver's call; `settle()` takes the current candidates as already seen, which
// is what a backtrack does: it restores candidates without waking anyone.
export function makeWaker (mod, inst, p, cells) {
  const snapshot = () => cells.map(c => p.getCandidatesBitMask(c)).join()
  let seen = null
  return {
    wake () {
      if (snapshot() === seen) return
      runUpdate(mod, inst, p)
      seen = snapshot()
    },
    settle () { seen = snapshot() }
  }
}

export const fixpoint = (mod, inst, p) => fixpointAll([{ mod, inst }], p)

// Run to a fixpoint, then report a cell that lost its true value or went
// empty. Returns null when the true values all survive. A stop() is a
// violation outright: it kills the whole branch, and every harness state
// still contains the true solution, so no branch here is ever dead.
export function violates (mod, inst, p, truth) {
  fixpoint(mod, inst, p)
  return lostTruth(p, truth)
}

// What `violates` reads off a puzzle already run to a fixpoint.
// A recorded digit counts once per time it is recorded over a list of cells:
// the truth's cells there must hold it at least that often.
function lostTruth (p, truth) {
  if (p.stopMessage() !== null) return { stopped: p.stopMessage() }
  for (const { values, cells } of p.requiredRecords()) {
    const held = cells.map(c => truth[c])
    for (const v of values) {
      const at = held.indexOf(v)
      if (at < 0) return { required: values, cells }
      held.splice(at, 1)
    }
  }
  for (const [c, v] of Object.entries(truth)) {
    if (!p._cand.get(+c).has(v)) return { cell: +c, lost: v }
    if (p._cand.get(+c).size === 0) return { cell: +c, empty: true }
  }
  return null
}

// A module whose file defines `validate` but which lacks it -- dropped from a
// copy, or left off a wrapper built field by field -- would skip fuzzSoundness's
// validate check and read as a pass. The file is found from the module's
// DEFINES record, which a spread or rest copy keeps, or else from any
// lifecycle function the module carries over from a loaded file. A wrapper that
// leaves validate out on purpose says so with an explicit `validate: undefined`.
function refuseLostValidate (mod) {
  if ('validate' in mod) return
  const defines = mod[DEFINES] ?? LIFECYCLE.map(n => ORIGIN.get(mod[n])).find(Boolean)
  if (defines && defines.names.includes('validate')) {
    throw new Error(`${defines.file} defines validate, but the module fuzzSoundness was handed lacks it`)
  }
}

// The soundness runner: draw `iters` states, run the components to a fixpoint,
// count the states where a true value was lost (or the branch stopped) and the
// states where something was pruned, log the first five violations and one
// summary line, and also ask each part's `validate` to accept the true
// solution -- the solver calls it at every node, and a validate that rejects
// the truth rules the answer out as surely as a bad prune.
//
// `draw(iter)` supplies a state: `{ truth, seed, parts, houses?, note?, inspect? }`
// -- the cell -> true value map, makePuzzle's seed function, the `{ mod, inst }`
// list to run, the declared houses, what to print beside a violation, and
// `inspect(p)`, called on the seeded puzzle before it runs, for a harness's
// own coverage counts. The oracle is the example's: it derives `truth` from
// whatever it draws.
// Returns `{ tests, violations, validateRejects, failures, fired, ok }`;
// `failures` is the two counts summed and `ok` is true when it is zero.
// Whether `fired` is enough coverage is the harness's call, so it can differ
// per pool. A part with no `validate` is not asked one; a part whose file
// defines one its module lacks is refused (refuseLostValidate).
export function fuzzSoundness (label, { iters, draw, log = console.log }) {
  let violations = 0
  let validateRejects = 0
  let fired = 0
  for (let iter = 0; iter < iters; iter++) {
    const { truth, seed, parts, houses = [], note = '', inspect } = draw(iter)
    for (const { mod } of parts) refuseLostValidate(mod)
    const p = makePuzzle(truth, seed, { houses })
    if (inspect) inspect(p)
    const before = p.total()
    fixpointAll(parts, p)
    if (p.total() < before) fired++
    const v = lostTruth(p, truth)
    if (v) { violations++; if (violations <= 5) log(label, 'violation', v, note) }
    const filled = makePuzzle(truth, (c, val) => [val], { houses })
    for (const { mod, inst } of parts) {
      if (typeof mod.validate !== 'function' || mod.validate(inst, filled)) continue
      validateRejects++
      if (validateRejects <= 5) log(label, 'validate rejected the true solution', note)
    }
  }
  log(`${label}:`, iters, 'tests,', violations, 'violations,', validateRejects, 'validate rejections,', fired, 'states pruned')
  const failures = violations + validateRejects
  return { tests: iters, violations, validateRejects, failures, fired, ok: failures === 0 }
}

export function finishHarness (ok) {
  console.log(ok ? 'PASS' : 'FAIL')
  process.exit(ok ? 0 : 1)
}
