// Count the app's own search on a puzzle document, in Node: how many branch
// points "Find all solutions and valid candidates" reaches under the app's
// default solver settings (an empty "Logical steps to try before
// brute-forcing" list, quiet), how many solutions it finds, and whether a
// branch cap stopped it. Promoted from the `find-all-default` config of
// docs/research/2026-11-29-app-search-vs-autostep/probe.mjs (#1022).
//
//   node examples/_shared/bundle-search-count.mjs [max_branch_points] < docs.jsonl
//
// Reads one decoded puzzle document per stdin line and prints one JSON line
// per document, in order: `{ "branchPoints": n, "solutions": n, "capped": bool }`,
// or `{ "error": "<message>" }` when the solver rejects the board. A caller
// can keep one process open and ask board by board, as bundle-logic.mjs's
// callers do. Branch points are a count of search states, so the answer is the
// same on every run and every machine; a time cap would not be.

import { createInterface } from 'readline'
import { loadBundle } from './bundle-load.mjs'
import { buildStartMessage } from './bundle-solve-lib.mjs'

// Thrown from inside `Solver.step` to stop the search at the cap.
const CAP = Symbol('branch cap')

// `maxBranchPoints`: stop once the search has reached more branch points than
// this (Infinity: never). Returns `{ branchPoints, solutions, capped }`. A
// capped run's counts are what it reached before the stop. Throws when the
// solver rejects the initial grid.
export async function countSearch (doc, { maxBranchPoints = Infinity } = {}) {
  // Each load patches its own `Solver` and `SolverState`, so loads never share
  // a count. `console.error` is process-global: the bundle only logs a
  // throwing component (bundle.claude.js:9911), so make it fail loud, as
  // bundle-solve-lib's withStartedWorker does, and restore it after.
  const { onmessage, drain, exposed } = loadBundle({ expose: ['handleStartMessage', 'Solver'] })
  let branchPoints = 0
  const realStep = exposed.Solver.prototype.step
  exposed.Solver.prototype.step = function () {
    const r = realStep.call(this)
    // A step that changes nothing, on a valid unsolved state, is where
    // findSolutions builds a BranchCellRanking and branches
    // (bundle.claude.js:8364-8388). A quiet step that changed something
    // carries `deductionResults: []`, which is truthy, so it never counts.
    if (r.valid && !r.deductionResults && !this.state.isSolved()) {
      branchPoints++
      if (branchPoints > maxBranchPoints) throw CAP
    }
    return r
  }
  const realConsoleError = console.error
  console.error = (error) => { throw error instanceof Error ? error : new Error(String(error)) }
  try {
    // Strategy: no step types, the app's default for the solutions finder.
    const start = buildStartMessage(doc, { stepTypes: [] })
    await exposed.handleStartMessage(start)
    const init = drain().find(m => m.type === 'init')
    if (!init || !('sudoku' in init)) throw new Error(`solver rejected the initial grid: ${init?.error ?? '(no message)'}`)
    let solutions = 0
    let capped = false
    try {
      // The button's sequence: findNext for the first solution, then findAll
      // on the same iterator for the rest.
      onmessage({ data: { type: 'findNext' } })
      if (drain().some(m => m.sudokuData)) solutions++
      onmessage({ data: { type: 'findAll' } })
    } catch (e) {
      if (e !== CAP) throw e
      capped = true
    }
    // Solutions findAll posted before a cap stopped it are still queued.
    solutions += drain().filter(m => m.sudokuData).length
    return { branchPoints, solutions, capped }
  } finally {
    console.error = realConsoleError
  }
}

if (import.meta.main) {
  const cap = process.argv[2] === undefined ? Infinity : Number(process.argv[2])
  if (!(cap > 0)) {
    console.error('usage: bundle-search-count.mjs [max_branch_points > 0] < docs.jsonl')
    process.exit(2)
  }
  for await (const line of createInterface({ input: process.stdin })) {
    if (line.trim() === '') continue
    let out
    try {
      out = await countSearch(JSON.parse(line), { maxBranchPoints: cap })
    } catch (e) {
      out = { error: e.message }
    }
    console.log(JSON.stringify(out))
  }
}
