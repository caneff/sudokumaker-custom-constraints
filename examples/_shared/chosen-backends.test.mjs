// The chosen lane of the outside-clue examples: main-chosen.js reads one drawn
// group, the ring cells to activate, and registers what main-global.js
// registers on those lines. Run:
//   node examples/_shared/chosen-backends.test.mjs

import assert from 'assert'
import { join } from 'path'
import { mockBoard, runBackend } from './backend-runner.mjs'
import { assembleSource } from './include.mjs'
import { boxRegions } from './box-regions.mjs'
import { frameGeometry } from './frame-geometry.mjs'
import { makeIo } from './harness-lib.mjs'

const EXAMPLES = join(import.meta.dirname, '..')
const NAMES = ['hit-counts', 'numbered-rooms', 'outside-sudoku', 'running-start', 'skyscraper']
// 11x8 reads one dimension twice off the board; see global-backends.test.mjs.
const BOARDS = [[11, 11], [11, 8]]

const helpers = {
  naming: {
    getCellsDescription: cells => cells.join(','),
    getCellName: cell => `#${cell}`
  }
}

function run (name, file, [W, H], groups) {
  const puzzle = { ...mockBoard({ width: W, height: H }), ...boxRegions(W, H) }
  const input = groups ? { groups } : undefined
  runBackend(assembleSource(join(EXAMPLES, name, file)), { puzzle, helpers, input })
  return puzzle.registered
}

const chosen = (name, board, ...selections) =>
  run(name, 'main-chosen.js', board, selections.map(cells => ({ cells, value: '' })))

const key = c => JSON.stringify([c.ctor, ...c.args])
const keys = list => list.map(key).sort()
const kinds = list => list.map(c => c.ctor).sort()

function frame ([W, H]) {
  const geom = frameGeometry(W - 2, [3, 3], H - 2)
  const ring = geom.groups.map(g => g.cells[0])
  return { geom, ring, clue: (side, i) => geom.clueCell(side, i), lineOf: c => geom.groups.find(g => g.cells[0] === c).cells.slice(1) }
}

// The clue ids a component was handed: bare numbers among the ring cells ahead
// of its first array (a later bare number is a length), or a leading clue list.
function cluesOf (c, ring) {
  const first = c.args.findIndex(a => Array.isArray(a))
  const bare = c.args.slice(0, first).filter(a => typeof a === 'number')
  const list = c.args[first].every(a => ring.includes(a)) ? c.args[first] : []
  return [...bare, ...list]
}

for (const board of BOARDS) {
  const f = frame(board)
  for (const name of NAMES) {
    const where = `${name} on ${board.join('x')}`
    const global = run(name, 'main-global.js', board)

    // Every ring cell chosen is the global lane, component for component.
    assert.deepStrictEqual(keys(chosen(name, board, f.ring)), keys(global),
      `${where}: choosing the whole ring must register what the global lane does`)

    // Nothing chosen activates nothing.
    assert.deepStrictEqual(chosen(name, board), [], `${where}: no group must register nothing`)
    assert.deepStrictEqual(chosen(name, board, []), [], `${where}: an empty group must register nothing`)

    // One clue, and only it, is a clue: its whole line, read inward from it.
    for (const side of 'LRTB') {
      const clue = f.clue(side, 1)
      const got = chosen(name, board, [clue])
      assert.ok(got.length > 0, `${where}: clue ${side}1 registered nothing`)
      for (const c of got) {
        assert.deepStrictEqual(cluesOf(c, f.ring), [clue], `${where}: ${c.ctor} must hold clue ${side}1 alone`)
        assert.ok(c.args.some(a => Array.isArray(a) && a.join() === f.lineOf(clue).join()),
          `${where}: ${c.ctor} must read the line of clue ${side}1 inward`)
      }
    }

    // A corner, an interior cell, or a second group is refused: one component
    // that stops the solve, and no clue enforced beside it.
    const clue = f.clue('L', 0)
    const corner = 0
    const interior = f.geom.interior(0, 0)
    const bad = {
      'a corner': [[clue, corner]],
      'an interior cell': [[clue, interior]],
      'two groups': [[clue], [f.clue('R', 0)]]
    }
    for (const [what, selections] of Object.entries(bad)) {
      const got = chosen(name, board, ...selections)
      assert.deepStrictEqual(kinds(got), ['RefuseSelectionComponent'], `${where}: ${what} must be refused`)
      const [, cells, reason] = got[0].args
      const wanted = what === 'two groups' ? [clue, f.clue('R', 0)] : [selections[0][1]]
      assert.deepStrictEqual(cells, wanted, `${where}: ${what} must name the cells at fault`)
      assert.match(reason, what === 'two groups' ? /one group/ : new RegExp(`not a clue cell.*#${wanted[0]}$`), `${where}: ${what} reason`)
    }
    // A second group still being drawn, with no cell yet, is not a refusal.
    assert.deepStrictEqual(keys(chosen(name, board, [clue], [])), keys(chosen(name, board, [clue])),
      `${where}: an empty second group changes nothing`)
  }

  // What each example registers on one clue, on both ends of a line, and on a
  // whole side. `L0`/`R0` are the two ends of interior row 0.
  const one = [f.clue('L', 0)]
  const both = [f.clue('L', 0), f.clue('R', 0)]
  const expect = (name, cells, want) => assert.deepStrictEqual(kinds(chosen(name, board, cells)), want.slice().sort(),
    `${name} on ${board.join('x')} with ${cells.length} cells`)
  expect('numbered-rooms', one, ['NumberedRoomsComponent'])
  expect('numbered-rooms', both, ['NumberedRoomsComponent', 'NumberedRoomsComponent'])
  expect('outside-sudoku', both, ['OutsideSudokuComponent', 'OutsideSudokuComponent'])
  expect('running-start', one, ['RunningStartComponent'])
  expect('running-start', both, ['RunningStartComponent', 'RunningStartComponent', 'RunningStartPairComponent'])
  // Skyscraper and hit-counts have no line component in the global lane: the
  // pair is the line rule, so a clue chosen without its opposite takes the
  // one-clue component the local lane uses.
  expect('skyscraper', one, ['SkyscraperOneSidedComponent'])
  expect('skyscraper', both, ['SkyscraperPairComponent'])
  expect('hit-counts', one, ['HitCountsComponent'])
  expect('hit-counts', both, ['HitCountsPairComponent'])

  // A side component needs every clue on its side, and brings only its side.
  const nh = board[1] - 2
  const left = Array.from({ length: nh }, (_, i) => f.clue('L', i))
  const whole = chosen('hit-counts', board, left)
  const sided = whole.filter(c => c.ctor.startsWith('Side'))
  assert.deepStrictEqual(kinds(sided), ['SideHitMatchingComponent', 'SideSumComponent'])
  for (const c of sided) {
    assert.match(c.args[0], /left/)
    assert.deepStrictEqual(c.args[1], left)
  }
  assert.deepStrictEqual(kinds(chosen('hit-counts', board, left.slice(1))), Array(nh - 1).fill('HitCountsComponent'),
    'a side short of one clue gets no side component')
}

// A paste that left the refusal component out fails on its first run, a valid
// selection included, and names it: failing only on a bad selection would leave
// the setter with a constraint that looks whole until the one time it matters.
for (const name of NAMES) {
  const puzzle = { ...mockBoard({ width: 11 }), ...boxRegions(11, 11) }
  assert.throws(() => runBackend(assembleSource(join(EXAMPLES, name, 'main-chosen.js')),
    { puzzle, helpers, input: { groups: [] }, ctors: { RefuseSelectionComponent: 'not pasted' } }),
  /paste RefuseSelectionComponent/, name)
}

// The refusal component stops the solve with its reason, on the cells at fault,
// and rejects a filled grid.
{
  const { getAffectedCells, setParams, update, validate } = makeIo(import.meta.dirname)
    .load('RefuseSelectionComponent.js', ['getAffectedCells', 'setParams', 'update', 'validate'])
  assert.deepStrictEqual(getAffectedCells([3, 4], 'why'), [3, 4])
  const instance = { cells: [3, 4] }
  setParams(instance, [3, 4], 'why')
  const stops = [...update(instance, { stop: (message, cells) => ({ message, cells }) })]
  assert.deepStrictEqual(stops, [{ message: 'why', cells: [3, 4] }])
  assert.strictEqual(validate(instance), false)
}

console.log(`PASS (${NAMES.length} chosen backends, ${BOARDS.length} board shapes)`)
