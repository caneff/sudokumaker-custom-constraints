// Readout parsing and print formats for app-solve.mjs, split out so they run
// under node:assert without a browser. See docs/real-app-timing.md.

import { parseArgs as parseCli } from 'node:util'
import os from 'node:os'

// The app prints "✨ Solved took 3.7s" for the first solution, then "This is
// a unique solution. took 0.4s" once the uniqueness search finishes.
// "Found 10,000 solutions" is the app's cap: many solutions, search ended.
// "This puzzle is broken: <message>" (a component refuted the board in
// initialize) and "Puzzle is impossible" (the first search branch refuted it)
// are the app's two readouts for a board with no solution. Neither prints a
// "took", so the rep has a verdict and no time (ADR 0001: the app's readout is
// the only clock).
// "Stopped solving/counting (time limit ...)" is the app's own timeout: no
// verdict, though a "took" the app printed before stopping still names the
// first-solve time.

// The driver's command line is the USAGE string below.
//
// --ring-clues allows entered values, for edge-clue puzzles whose clues are
// stored as non-given values in the outer ring; without it a link that is
// not a searchable link is refused (see checkSearchable in app-session.mjs).
// --after-logical runs the app's logical solver to its fixpoint before the
// timed search, so the row measures the search a player still faces. Both
// flags may sit anywhere on the line. A flag the driver does not know is a
// usage error: a misspelt --after-logical would otherwise run the cold row
// and print it as the row asked for. Split out here because it is the one
// branchy part of app-solve.mjs a browser is not needed to exercise.
const USAGE = 'usage: app-solve.mjs <link_file> [reps] [icon_name] [--ring-clues] [--after-logical] [--refuse-busy]'
export function parseArgs (argv) {
  let parsed
  try {
    parsed = parseCli({
      args: argv,
      options: { 'ring-clues': { type: 'boolean' }, 'after-logical': { type: 'boolean' }, 'refuse-busy': { type: 'boolean' } },
      allowPositionals: true
    })
  } catch (e) {
    throw new Error(`${USAGE}\n${e.message}`)
  }
  const [linkFile, repsArg, iconArg] = parsed.positionals
  if (!linkFile) throw new Error(USAGE)
  return {
    linkFile,
    // 7 reps: the solve time swings more than 10x run to run, so the default
    // has to be wide enough for a median to mean something.
    reps: parseInt(repsArg || '7', 10),
    // ShowCandidates is "Find all solutions and valid candidates" -- the full
    // search that proves uniqueness, and the only one worth timing by default.
    iconName: iconArg || 'ShowCandidates',
    ringClues: parsed.values['ring-clues'] === true,
    afterLogical: parsed.values['after-logical'] === true,
    refuseBusy: parsed.values['refuse-busy'] === true
  }
}

// Machine load. A solve time read on a busy box is not a measurement: #384's
// same board read 12.2s and 23.6s at a load of 27.7 on 32 cores. The driver
// reads the one-minute load average before and after each rep, prints both on
// the row and in the JSON line, and warns -- or, with --refuse-busy, stops --
// when either reading is above half the core count. Half, not "2 per core":
// 27.7 on 32 cores is under 1 per core and already corrupted that run.
export const busyThreshold = cpus => cpus / 2

// The one-minute load average. APP_SOLVE_LOADAVG stubs it, for the test that
// drives the CLI on a busy box without having one.
export function readLoad (env = process.env) {
  const stub = env.APP_SOLVE_LOADAVG
  if (stub == null || stub === '') return os.loadavg()[0]
  const load = Number(stub)
  // A stub that is not a number would read as a quiet machine (NaN is never
  // above a threshold), so it is refused by name.
  if (!Number.isFinite(load)) throw new Error(`APP_SOLVE_LOADAVG must be a number, got '${stub}'`)
  return load
}

// A reading is busy when it is above the threshold; at the threshold is quiet.
export const isBusy = (load, cpus) => load > busyThreshold(cpus)

// The warning text for one reading, or null when it is quiet.
export function busyMessage (load, when, cpus) {
  if (!isBusy(load, cpus)) return null
  const limit = busyThreshold(cpus)
  return `WARNING: machine busy: one-minute load average ${load.toFixed(2)} ${when} ` +
    `is above ${limit} (half of ${cpus} cores). A solve time read now is not trustworthy; ` +
    'time on a quiet machine (docs/real-app-timing.md, "Quiet machine"). ' +
    'Pass --refuse-busy to stop instead of warn.'
}

// Run `reps` reps, reading the load before and after each through `noteLoad`
// (which may throw to refuse). Returns each rep's result with loadBefore and
// loadAfter added. `runOne(k)` times rep k.
export async function timeReps (reps, noteLoad, runOne) {
  const rows = []
  for (let k = 0; k < reps; k++) {
    const loadBefore = noteLoad(`before rep ${k + 1}`)
    const r = await runOne(k)
    rows.push({ ...r, loadBefore, loadAfter: noteLoad(`after rep ${k + 1}`) })
  }
  return rows
}

// The JSON line's load fields: every rep's before/after, the threshold, and
// whether any reading anywhere in the run (loadLog, [{ when, load }]) was busy.
export function loadSummary (rows, loadLog, cpus) {
  return {
    cpus,
    loadThreshold: busyThreshold(cpus),
    loads: rows.map(r => ({ before: r.loadBefore, after: r.loadAfter })),
    busy: loadLog.some(l => isBusy(l.load, cpus))
  }
}

// Each verdict the app can print, in the order verdictOf tries them: a
// timeout first, since a stopped search can still have printed "unique".
const VERDICTS = [
  ['timeout', /stopped (solving|counting)/i],
  // before unique/not-unique: a refutation's message is the component's own
  // text and may quote "no solution" or "unique solution", which would else
  // read as a verdict with no time, a DNF again. A real unique or not-unique
  // readout never says "puzzle is broken" or "puzzle is impossible".
  ['impossible', /puzzle is broken|puzzle is impossible/i],
  ['unique', /unique solution/i],
  ['not-unique', /multiple solutions|not unique|no solution|found [\d,]+ solutions/i]
]

// Any verdict at all: what a driver waits for in the page before it reads the
// readout. A page function cannot close over it, so pass `.source` and
// `.flags` in and rebuild it there.
export const VERDICT_PATTERN = new RegExp(VERDICTS.map(([, re]) => re.source).join('|'), 'i')

function verdictOf (text) {
  const hit = VERDICTS.find(([, re]) => re.test(text))
  return hit ? hit[0] : '?'
}

// Split the two "took" readouts into first-solve time and uniqueness-search
// time, plus their sum. No verdict means the uniqueness search never
// finished, so a partial "took" is not a time for unique/sum -- both report
// null. A timeout still names the first-solve time when the app printed it,
// so a [timeout] row does not hide whether the app found a first solution.
export function parseReadout (text) {
  const verdict = verdictOf(text)
  if (verdict === '?') return { first: null, unique: null, sum: null, verdict }
  const ms = [...text.matchAll(/took\s+([\d.]+)\s*(ms|s)\b/gi)]
    .map(m => (m[2].toLowerCase() === 's' ? parseFloat(m[1]) * 1000 : parseFloat(m[1])))
  const first = ms.length > 0 ? Math.round(ms[0]) : null
  if (verdict === 'timeout') return { first, unique: null, sum: null, verdict }
  const unique = ms.length > 1 ? Math.round(ms[1]) : null
  const sum = ms.length ? Math.round(ms.reduce((a, b) => a + b, 0)) : null
  return { first, unique, sum, verdict }
}

export const median = xs => {
  const s = xs.filter(x => x != null).sort((a, b) => a - b)
  return s.length ? s[Math.floor(s.length / 2)] : null
}

const fmtMs = v => (v == null ? 'n/a' : `${v}ms`)

// The one-minute load before and after the rep, when the driver read it.
const loadSuffix = r => (r.loadBefore == null ? '' : `  load ${r.loadBefore.toFixed(2)}->${r.loadAfter.toFixed(2)}`)

export function repLine (r) {
  if (r.verdict === 'timeout') {
    return (r.first != null
      ? `  first ${r.first}ms, no verdict  [timeout]`
      : '  no first solve, no verdict  [timeout]') + loadSuffix(r)
  }
  if (r.verdict === 'impossible') return `  refuted, no time  [impossible]${loadSuffix(r)}`
  return `  first ${fmtMs(r.first)}  unique ${fmtMs(r.unique)}  sum ${fmtMs(r.sum)}  [${r.verdict}]${loadSuffix(r)}`
}

// Medians of first, unique, and sum over the reps that returned a verdict
// ('unique' or 'not-unique'). A timeout rep carries a real first-solve
// time (see parseReadout), so it is excluded by verdict here, not by a null
// check -- the app never proved that rep's uniqueness, so its numbers are
// not comparable to a rep that finished.
export function medianLine (rows) {
  const verdicts = rows.filter(r => r.verdict === 'unique' || r.verdict === 'not-unique')
  const n = verdicts.length
  const refuted = rows.filter(r => r.verdict === 'impossible').length
  const first = median(verdicts.map(r => r.first))
  const unique = median(verdicts.map(r => r.unique))
  const sum = median(verdicts.map(r => r.sum))
  return `  MEDIAN first ${fmtMs(first)}  unique ${fmtMs(unique)}  sum ${fmtMs(sum)}  over ${n}/${rows.length} reps${refuted ? `, ${refuted} refuted` : ''}`
}

// The JSON line's aggregate for time_example.py: the median sum over reps
// with a verdict (medianLine's number, unlabeled), plus how many reps ran and
// how many hit the driver's fixed 300s per-rep wait -- a rep whose sum is
// null, whether the app printed its own "stopped solving" ([timeout]) or
// never showed a recognized verdict at all (?). A refuted rep ([impossible])
// also has a null sum but a verdict: it is counted in repsRefuted instead, so
// a null median is repsTimedOut + repsRefuted = repsRun.
export function solveSummary (rows) {
  return {
    median: median(rows.map(r => r.sum)),
    repsRun: rows.length,
    // a refuted rep has a verdict and no time: it is not a timeout
    repsTimedOut: rows.filter(r => r.sum === null && r.verdict !== 'impossible').length,
    repsRefuted: rows.filter(r => r.verdict === 'impossible').length
  }
}

// The app footer prints its own version, e.g. "v2026.08.14-d47fc4b". The
// timing driver (time_example.py) puts it in every printed row so a stale
// number is traceable to the app build that produced it.
export function parseVersion (text) {
  const m = text.match(/\bv\d{4}\.\d{2}\.\d{2}-[0-9a-f]+\b/)
  return m ? m[0] : null
}

// The app appends "(based on already entered values and pencil marks.)" to
// its verdict when it solved from a board that already held values or marks.
// That times a verification of a part-filled grid, not a search, so it is not
// a timing. Two modes put those marks there on purpose and pass
// `marksExpected`: --ring-clues, for an edge-clue puzzle whose clues live as
// ring values, and --after-logical, for marks the app's own logical solver
// made earlier in the same driver run.
export const ALREADY_ENTERED = 'based on already entered values'

export function marksRejected (text, marksExpected) {
  return text.toLowerCase().includes(ALREADY_ENTERED) && !marksExpected
}

// The one message every caller throws when marksRejected says so; `name` is
// what the caller calls the link or cell it was solving. It names both ways
// marks reach a search: a link that was never stripped (the timing driver),
// and marks an earlier solve on the same page left behind (app-strip.mjs,
// whose settleAfterSolve should have cleared them).
export function marksRefusal (name) {
  return `${name}: the app judged "${ALREADY_ENTERED}" -- that verifies a part-filled board ` +
    'instead of searching: strip the link, or clear the marks an earlier solve on this page left ' +
    '(app-strip.mjs: settleAfterSolve)'
}

// A cell's own digit -- given or entered -- renders as an <svg text> whose
// closest ancestor <g> carrying a `transform` sits at that cell's center:
// `translate(<25+50*col> <25+50*row>) scale(25)`, col and row non-negative
// integers (some boards wrap the text in an untransformed styling <g> first,
// so a reader must walk up to the nearest transformed one, not just the direct
// parent). A constraint's own decoration -- e.g. Hit Counts' white ring total
// -- can also draw a non-black <svg text>, but never at this exact transform.
// This is the one definition of that layout: the cell reader (parseCells), the
// click point (cellCenter) and the entered-value count all build on it.
const CELL_TRANSFORM = /^translate\((\d+) (\d+)\) scale\(25\)$/
export const isBlack = fill => /^(#000|black|rgb\(0, 0, 0\))$/i.test(fill)

// Where the app draws cell (row, col): its center in the grid <g>'s local
// coordinates.
export const cellCenter = (row, col) => ({ x: 25 + 50 * col, y: 25 + 50 * row })

// The cell list: `raw` is one { content, fill, transform } per <svg text> on
// the page (`transform` is its closest transformed ancestor <g>'s, or null).
// Keeps the ones at a cell transform, each with its { row, col } parsed out.
export function parseCells (raw) {
  const cells = []
  for (const r of raw) {
    const m = CELL_TRANSFORM.exec(r.transform || '')
    if (m) cells.push({ ...r, col: Math.round((+m[1] - 25) / 50), row: Math.round((+m[2] - 25) / 50) })
  }
  return cells
}

// A board's digits as strings of single digits ('.' for a cell with none).
// `size` is the board's side, and the caller must pass it: the cells alone
// cannot tell a board whose last row or column is empty from a smaller one.
export function gridRows (cells, size) {
  if (!Number.isInteger(size) || size < 1) throw new Error(`gridRows: board size required, got ${size}`)
  const rows = Array.from({ length: size }, () => Array(size).fill('.'))
  for (const c of cells) {
    const v = c.content.trim()
    if (/^[1-9]$/.test(v) && c.row < size && c.col < size) rows[c.row][c.col] = v
  }
  return rows.map(r => r.join(''))
}

// Count entered (non-given) cell values. `cells` is [{ fill, transform }],
// one per <svg text> found on the page: `fill` is that text's own fill, and
// `transform` is the `transform` attribute of its closest ancestor <g> that
// has one (or null/undefined when there is no such ancestor).
export function countEnteredValues (cells) {
  return cells.filter(c => CELL_TRANSFORM.test(c.transform || '') && !isBlack(c.fill)).length
}
