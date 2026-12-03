// Run the app's real solver in Node, on a decoded puzzle document, without a
// browser. Loads the renamed solver bundle through bundle-load.mjs's
// `loadBundle`, then drives it through its own
// `onmessage` wire protocol -- the same "start" then "findAll" messages the
// real worker gets, read straight from the bundle body
// (bundle.claude.js:11461-11591; docs/research/bundle-api-reference.md
// "Worker handler for..." entries), never guessed.

import { execFileSync } from 'child_process'
import { join } from 'path'
import { createInterface } from 'readline'
import { loadBundle } from './bundle-load.mjs'

const HERE = import.meta.dirname
const DECODE_CLI = join(HERE, 'link_codec_cli.py')

// The worker's own sentinel for "no value in this cell"
// (bundle.claude.js:4860, `EmptyValueSentinel = 4294967295`).
const EMPTY_VALUE = 4294967295

// Every LogicStepType string, read off the live bundle at load time
// (loadWorker's `LogicStepType` expose) rather than hand-copied here, so a
// bundle refresh can never drift this out of sync with bundle.claude.js:4752-
// 4768. The search itself (`Solver.findSolutions`) is correct with any subset
// enabled or none at all -- these only pick which cheap deductions run
// between branch points (bundle-api-reference.md "Solver internals") -- so
// running every step is the safe, fast default; nothing here trades
// correctness for speed. Kept only as the default `buildStartMessage` falls
// back to when called without a bundle-derived list (its unit tests).
const FALLBACK_STEP_TYPES = [
  'nakedSets', 'hiddenSets', 'pointingSets', 'xWings', 'fishes', 'yWings',
  'skyscrapers', 'unorthodoxNakedSets', 'simpleSumsLogic', 'consecutiveSetsLogic',
  'kropkiDotsLogic', 'unorthodoxFishes', 'countingCircles', 'byContradiction'
]

// Decodes a SudokuMaker link into its puzzle document. There is no JS
// LZString decoder in this repo -- the sudoku-kit library's link codec,
// pinned in `pyproject.toml`, is the only codec dependency -- so
// this shells out to the existing Python codec (link_codec_cli.py) rather
// than adding one.
export function decodeLinkFile (linkFile) {
  const out = execFileSync('uv', ['run', DECODE_CLI, linkFile], { encoding: 'utf8' })
  return JSON.parse(out)
}

// Maps a decoded puzzle document straight onto the worker's "start" message
// (bundle.claude.js:11511 `handleStartMessage({ spec, grid, constraints,
// strategy, verbose })`). `stepTypes` defaults to FALLBACK_STEP_TYPES for
// standalone/test use; solveDocument passes the live bundle's own list.
export function buildStartMessage (doc, { stepTypes = FALLBACK_STEP_TYPES, wide = false } = {}) {
  const p = doc.puzzle
  const cellCount = p.width * p.height
  if (p.cells.length !== cellCount) {
    throw new Error(`${p.cells.length} cells for a ${p.width}x${p.height} board`)
  }

  // spec: puzzle-api.md "spec" -- size, minDigit, maxDigit, type. A document
  // that does not declare minDigit/maxDigit defaults to 1..9 whatever the
  // width: the live app's own default for a custom puzzle, probed in
  // docs/research/2026-09-20-default-digit-range/. A board narrower or
  // wider than 9 that wants another range must declare it, as
  // examples/_shared/frame-rowcol.js does ("Hit Counts runs minDigit 0").
  // Do not default to 1..width: the 6x6 docs/research/fillomino-baseline
  // link solves 1..9 (as the app does), and a minDigit-0 link with no max
  // (the isofill 10x10s) is 0..9 and clears the single-digit guard below.
  const minDigit = p.minDigit ?? 1
  const maxDigit = p.maxDigit ?? 9
  // gridBufferToDigits stringifies one character per cell (bottom of this
  // file), so a two-digit maxDigit would make two distinct solutions
  // stringify the same -- a shipped board already reaches this: the
  // skyscraper 10x10 frame link declares maxDigit 10. Check it here, once,
  // before any solve runs, rather than per solution found: a two-digit board
  // with zero solutions would otherwise report a clean "0 solutions" instead
  // of failing loud. A caller that does not read solutions as strings, or reads
  // them as number lists (`wide`), opts out.
  if (maxDigit > 9 && !wide) throw new Error(`buildStartMessage: maxDigit ${maxDigit} is not a single digit`)
  const spec = {
    size: { width: p.width, height: p.height },
    minDigit,
    maxDigit,
    // puzzle-api.md's spec section: digitCount is read straight off `spec`
    // (bundle.claude.js:1651 `setPuzzleSpec` deep-clones the object handed
    // to it, it is not derived from minDigit/maxDigit inside the bundle).
    digitCount: maxDigit - minDigit + 1,
    type: p.type
  }

  // grid: two words per cell, value then candidate-filter mask
  // (bundle.claude.js:11479 applyInitialGridToState). A cell carries its
  // value whenever it has one, `given` or not: outside clues on a frame
  // board live in the cell array as a non-given value
  // (examples/numbered-rooms/build_clued.py's `fill_ring`,
  // docs/real-app-timing.md "Numbered Rooms, Skyscraper"), and the worker
  // protocol itself makes no given/non-given distinction -- only the
  // document does, for the app's own display and export. A cell with
  // neither carries EMPTY_VALUE and no extra filter; component `initialize`
  // supplies its starting candidates.
  const grid = []
  for (const cell of p.cells) {
    grid.push(cell.value ?? EMPTY_VALUE, 0)
  }

  // constraints: setupPuzzle reads `constraint.config.type`
  // (bundle.claude.js:9351-9352), so each raw constraint record from the
  // document is wrapped, unchanged, as one `{ config }` entry -- the numeric
  // `type` codes in a saved link already match `ConstraintType`
  // (bundle.claude.js:9395-9454) one for one.
  // A saved constraint switched off in the app carries `disabled: true`, and
  // one marked "Disable for solver" carries `solverIgnored: true`
  // (docs/research/count-digits-gac/demo/README.md). The app's main thread
  // hands the solver only `enabled && !solverIgnored` constraints
  // (`getConstraintsForSolver` in main-IgwNn95P.js), so the bundle never reads
  // either key. Both are dropped here so a probe solves what the app would.
  const constraints = p.constraints
    .filter(config => !config.disabled && !config.solverIgnored)
    .map(config => ({ config }))

  return {
    type: 'start',
    spec,
    grid,
    constraints,
    strategy: { stepTypes, useRandomness: false },
    verbose: false
  }
}

// Loads the renamed solver bundle into stubbed worker globals and returns
// `{ onmessage, handleStartMessage, LogicStepType, drain }`. `onmessage` is
// the bundle's own dispatcher (bundle.claude.js:11461), used for "findAll" (a
// plain, blocking function -- bundle.claude.js:11578 -- so a thrown-and-
// caught component error surfaces synchronously through the console.error
// override in solveDocument). `handleStartMessage` and `LogicStepType` are
// exposed separately, through loadBundle's `expose` list:
// `handleStartMessage` is itself `async` with no internal `await`
// (bundle.claude.js:11511), so calling it through `onmessage`'s fire-and-
// forget dispatch turns a thrown error into an unobserved rejected promise
// instead of a catchable throw -- awaiting it directly avoids that; and
// `LogicStepType` is module-local (bundle.claude.js:4752), so this is the
// only way to build a `strategy.stepTypes` list pinned to the loaded bundle.
function loadWorker () {
  const { onmessage, drain, exposed } = loadBundle({ expose: ['handleStartMessage', 'LogicStepType'] })
  return { onmessage, drain, ...exposed }
}

// Runs `run` with every error the bundle logs thrown instead, and resolves to
// what it returns.
//
// Every error path in the bundle -- a bad initial grid, a custom
// component's `initialize`/`update`/`validate` throwing, the main backend
// code throwing -- is caught internally and only `console.error`'d
// (`logConstraintError`, bundle.claude.js:9911); nothing propagates to the
// worker's own postMessage protocol. A batch scorer cannot afford that: a
// broken constraint would silently score every puzzle as "no solutions"
// instead of failing loud. So `console.error` is made to throw for the
// duration of the run, restored after. This is a process-global patch, so
// two overlapping runs in the same process are not safe; fine for these
// CLIs' one-run-at-a-time use, not for a worker pool.
export async function failOnLoggedError (run) {
  const realConsoleError = console.error
  console.error = (error) => { throw error instanceof Error ? error : new Error(String(error)) }
  try {
    return await run()
  } finally {
    console.error = realConsoleError
  }
}

// Starts the real solver on a decoded puzzle document and hands the started
// worker to `run`, under the error trap below; resolves to what `run`
// returns. `verbose` is the start message's flag. Throws when the solver
// rejects the initial grid.
async function withStartedWorker (doc, run, { verbose = false, wide = false, stepTypes = null } = {}) {
  const worker = loadWorker()
  const start = { ...buildStartMessage(doc, { stepTypes: stepTypes ?? Object.values(worker.LogicStepType), wide }), verbose }

  return failOnLoggedError(async () => {
    // Awaited directly, not through onmessage's fire-and-forget dispatch --
    // see loadWorker's comment: handleStartMessage is `async` with no
    // internal `await`, so a thrown error only surfaces this way.
    await worker.handleStartMessage(start)
    const init = worker.drain().find(m => m.type === 'init')
    if (!init) throw new Error('no init message from the bundle')
    // Success and failure are told apart by which fields are present, not by
    // `changed` (bundle.claude.js:11518-11537): success always posts
    // `sudoku` (`changed` there is a legitimate `false`, meaning setup
    // changed nothing -- not a failure); failure never does, and its
    // `error` can itself be `undefined` (`createFailedResultForCell` builds
    // a failed result with no message, bundle-api-reference.md:3659-3663).
    // Keying on `sudoku`'s absence catches that case instead of letting a
    // message-less failure through to a silent zero-solutions run.
    if (!('sudoku' in init)) {
      throw new Error(`solver rejected the initial grid: ${init.error ?? '(no message)'}`)
    }
    return run(worker)
  })
}

// Runs a decoded puzzle document through the real solver: a "start" message,
// then "findAll" (bundle.claude.js:11578 handleFindAllMessage), and returns
// every solution found plus the wall-clock time of the whole run. It sends
// every logic step type; the app's "Find all solutions" button sends none by
// default, so this time is not the app's cold-search time
// (docs/research/2026-11-29-app-search-vs-autostep/). A solution is a digit
// string, one character per cell; with `wide` a board may offer digits past 9
// and a solution is the list of its cells' values instead. `stepTypes: []` is
// the app's own default (no logic between branch points), which a board whose
// components make the logic steps slow needs to finish in Node.
export async function solveDocument (doc, { wide = false, stepTypes = null } = {}) {
  const t0 = process.hrtime.bigint()
  return withStartedWorker(doc, worker => {
    worker.onmessage({ data: { type: 'findAll' } })
    const updates = worker.drain()
    const ms = Number(process.hrtime.bigint() - t0) / 1e6
    const solutions = updates
      .filter(m => m.type === 'update' && m.sudokuData)
      .map(m => (wide ? gridBufferToValues : gridBufferToDigits)(m.sudokuData, doc.puzzle.width * doc.puzzle.height))
    return { solutions, ms }
  }, { wide, stepTypes })
}

// The most single steps one logical solve may take: each step places a digit
// or removes candidates, so a board that needs more has gone wrong.
const MAX_LOGIC_STEPS = 100000

// Runs the app's logical solver to its fixpoint -- what the AutoStep button
// does: "step" messages (bundle.claude.js:11539 handleStepMessage, one
// `Solver.step` each, never a guess) until one changes nothing. Every logic
// step type is on, the app's own default for its logical solver (its
// `logicalSolverSettings`, read from the recorded app's main bundle); the
// bundle filters a custom document's list itself. The worker runs verbose, as
// the app's logical solver does (its `Mp` solver passes verboseSolving true):
// verbose is not only logging, since house validation then also looks for
// naked subsets (bundle.claude.js:3118-3128) and different-digits components
// validate during the solve (3171). Returns `{ grid, solved }`:
// the grid as a digit string with '.' for a cell logic left open, and whether
// every cell holds a digit. Throws when a step reports a broken board.
// With `trace`, the answer also carries `candidates`, each cell's final
// candidate mask (bit d for digit d), and `deductions`, the description of
// every deduction the steps applied, in order: `{ type, parameters }` as the
// bundle's verbose results give it (VerboseChangeApplier.getVerboseResults).
export async function logicalSolveDocument (doc, { trace = false } = {}) {
  const cellCount = doc.puzzle.width * doc.puzzle.height
  return withStartedWorker(doc, worker => {
    let last = null
    const deductions = []
    for (let steps = 0; ; steps++) {
      if (steps === MAX_LOGIC_STEPS) throw new Error(`logic did not settle in ${MAX_LOGIC_STEPS} steps`)
      worker.onmessage({ data: { type: 'step' } })
      const update = worker.drain().find(m => m.type === 'update')
      if (!update) throw new Error('no update message from a logic step')
      if (!update.valid) throw new Error(`a logic step broke the board: ${update.error ?? '(no message)'}`)
      if (update.sudokuData) last = update.sudokuData
      for (const result of update.deductionResults ?? []) deductions.push(result.description)
      if (!update.changed) break
    }
    let grid = ''
    for (let i = 0; i < cellCount; i++) {
      grid += last[i * 2] === EMPTY_VALUE ? '.' : String(last[i * 2])
    }
    const answer = { grid, solved: !grid.includes('.') }
    if (!trace) return answer
    const candidates = Array.from({ length: cellCount }, (_, i) => last[i * 2 + 1])
    return { ...answer, candidates, deductions }
  }, { verbose: true })
}

// A solved grid's two-word buffer, read back as a plain digit string (one
// digit per cell, row-major) -- the same shape as a CP-SAT solution string,
// so a test can compare the two directly. One character per cell only holds
// for a single-digit domain; buildStartMessage's maxDigit guard (above) is
// what stops a two-digit board reaching here unless the caller said `wide`,
// which reads the grid with gridBufferToValues instead.
function gridBufferToDigits (buffer, cellCount) {
  let out = ''
  for (let i = 0; i < cellCount; i++) out += String(buffer[i * 2])
  return out
}

// The same buffer read back as a list of numbers, one per cell, row-major:
// what `wide` solves return, since a value past 9 takes two characters.
function gridBufferToValues (buffer, cellCount) {
  return Array.from({ length: cellCount }, (_, i) => buffer[i * 2])
}

// The stdin protocol of the solver scripts a generator keeps open
// (bundle-logic.mjs, bundle-search-count.mjs): one decoded puzzle document per
// stdin line, one JSON answer per line, in order, as soon as each is read. A
// document `answer` throws on is answered `{ "error": "<message>" }` and the
// run carries on.
export async function answerLines (answer) {
  for await (const line of createInterface({ input: process.stdin })) {
    if (line.trim() === '') continue
    let out
    try {
      out = await answer(JSON.parse(line))
    } catch (e) {
      out = { error: e.message }
    }
    console.log(JSON.stringify(out))
  }
}
