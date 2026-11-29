// Probe for #1022: run the app's own search (Solver.findSolutions) in Node on
// one puzzle link, under the settings each app button sends, and report time,
// search nodes and solutions. See README.md beside this file.
//
//   node docs/research/2026-11-29-app-search-vs-autostep/probe.mjs <link_file> <config> [cap_seconds]
//
// <config> is one of CONFIGS below. Each run is one process: verboseSolving is
// a one-way module flag (bundle.claude.js:1657), and the console.error trap
// in bundle-solve-lib is process-global. Prints one JSON line.

import { loadBundle } from '../../../examples/_shared/bundle-load.mjs'
import { decodeLinkFile, buildStartMessage } from '../../../examples/_shared/bundle-solve-lib.mjs'

// stepTypes: picks the list sent, from every LogicStepType the bundle
// defines and the by-contradiction type's name.
const every = (all) => all
const CONFIGS = {
  // "Find all solutions and valid candidates" with the app's default
  // solverSettings: strategy.stepTypes [] (main-IgwNn95P.js `Xl` getDefault),
  // and the s6 finder passes verboseSolving false.
  'find-all-default': { stepTypes: () => [], verbose: false, mode: 'search' },
  // The same search with every step type on, quiet as the finder runs it.
  'find-all-all-steps': { stepTypes: every, verbose: false, mode: 'search' },
  // The same search with every step type on and verbose on, as AutoStep runs.
  'find-all-all-steps-verbose': { stepTypes: every, verbose: true, mode: 'search' },
  // Every step type but by-contradiction, quiet.
  'find-all-no-contradiction': { stepTypes: (all, bc) => all.filter(t => t !== bc), verbose: false, mode: 'search' },
  // AutoStep: "step" messages until one changes nothing, every step type on,
  // verbose (the Mp logical solver passes verboseSolving true).
  autostep: { stepTypes: every, verbose: true, mode: 'autostep' }
}

const [linkFile, configName, capArg] = process.argv.slice(2)
const config = CONFIGS[configName]
if (!linkFile || !config) {
  console.error(`usage: probe.mjs <link_file> <${Object.keys(CONFIGS).join('|')}> [cap_seconds]`)
  process.exit(2)
}
const capSeconds = Number(capArg ?? 120)
if (!(capSeconds > 0)) {
  console.error(`cap_seconds must be a positive number, got ${capArg}`)
  process.exit(2)
}
const capMs = capSeconds * 1000

const doc = decodeLinkFile(linkFile)
const { onmessage, drain, exposed, nodes } = loadBundle({
  expose: ['handleStartMessage', 'LogicStepType', 'Solver'],
  countNodes: true
})
const stepTypes = config.stepTypes(Object.values(exposed.LogicStepType), exposed.LogicStepType.ByContradiction)

// Count every Solver.step call and the branch points findSolutions reaches:
// a step that returns no deductionResults on an unsolved valid state is
// where findSolutions builds a BranchCellRanking (bundle.claude.js:8364-8388).
let steps = 0
let branchPoints = 0
let emptyArrayProgress = 0
const realStep = exposed.Solver.prototype.step
exposed.Solver.prototype.step = function () {
  steps++
  const r = realStep.call(this)
  if (config.mode === 'search' && r.valid && !r.deductionResults && !this.state.isSolved()) branchPoints++
  if (Array.isArray(r.deductionResults) && r.deductionResults.length === 0) emptyArrayProgress++
  if (performance.now() - t0 > capMs) throw new Error('cap')
  return r
}

// The bundle only console.error's a throwing component (bundle.claude.js:9911);
// make it fail loud, as bundle-solve-lib's withStartedWorker does.
console.error = (e) => { throw e instanceof Error ? e : new Error(String(e)) }

const t0 = performance.now()
const start = { ...buildStartMessage(doc, { stepTypes }), verbose: config.verbose }
await exposed.handleStartMessage(start)
const init = drain().find(m => m.type === 'init')
if (!init || !('sudoku' in init)) throw new Error(`init failed: ${init?.error}`)

let outcome = 'finished'
let solutions = 0
let firstSolutionMs = null
let logicSolved = null
try {
  if (config.mode === 'search') {
    // The button's sequence: findNext for the first solution, then findAll
    // on the same iterator for the rest (main-IgwNn95P.js findSolution,
    // findRemainingSolutions).
    onmessage({ data: { type: 'findNext' } })
    if (drain().some(m => m.sudokuData)) { solutions++; firstSolutionMs = Math.round(performance.now() - t0) }
    onmessage({ data: { type: 'findAll' } })
  } else {
    let last
    for (;;) {
      onmessage({ data: { type: 'step' } })
      const u = drain().find(m => m.type === 'update')
      if (!u) throw new Error('no update message from a logic step')
      if (!u.valid) throw new Error(`step broke the board: ${u.error}`)
      if (u.sudokuData) last = u.sudokuData
      if (!u.changed) break
    }
    logicSolved = true
    for (let i = 0; i < last.length; i += 2) if (last[i] === 4294967295) logicSolved = false
  }
} catch (e) {
  if (e.message !== 'cap') throw e
  outcome = `capped at ${capSeconds}s`
}
// Solutions findAll posted before the cap stopped it are still queued.
if (config.mode === 'search') solutions += drain().filter(m => m.sudokuData).length

console.log(JSON.stringify({
  config: configName,
  // Step types sent; a "custom" board's worker keeps only nine of them
  // (CustomLogicStepsGenerator, bundle.claude.js:4841).
  stepTypesSent: stepTypes.length,
  verbose: config.verbose,
  outcome,
  ms: Math.round(performance.now() - t0),
  firstSolutionMs,
  solutions: config.mode === 'search' ? solutions : undefined,
  logicSolved: logicSolved ?? undefined,
  nodes: nodes(),
  steps,
  branchPoints,
  emptyArrayProgress
}))
