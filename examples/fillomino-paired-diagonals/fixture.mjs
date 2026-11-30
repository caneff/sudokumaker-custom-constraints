// What the example's tests share: the committed board read three ways. gen.json
// is the CP-SAT board data, the link is what ships, and `registered` is what
// the link's own main code makes of its groups, with each constructor recorded
// instead of run.

import { readFileSync } from 'fs'
import { join } from 'path'
import { decodeLinkFile } from '../_shared/bundle-solve-lib.mjs'
import { mockBoard, runBackend } from '../_shared/backend-runner.mjs'
import { assembleSource } from '../_shared/include.mjs'

const HERE = import.meta.dirname
export const CONSTRAINT_NAME = 'Paired Diagonal Fillomino'
export const LINK = join(HERE, 'PUZZLE_LINK.txt')
export const MAIN = assembleSource(join(HERE, 'main.js'))

export const gen = JSON.parse(readFileSync(join(HERE, 'gen.json'), 'utf8'))
export const { width, height, cap } = gen
// The solution, cell id (row * width + column) to digit.
export const solution = gen.grid.flat()

// The committed link's document and its custom constraint.
export function linkDocument () {
  const doc = decodeLinkFile(LINK)
  const mine = doc.puzzle.constraints.find(c => c.definition?.name === CONSTRAINT_NAME)
  return { doc, mine }
}

// What main code registers on `groups`: the fillomino component's recorded
// arguments, and one [name, clueA, cellsA, clueB, cellsB] per pair, in
// registration order.
export function registered (groups, main = MAIN) {
  const puzzle = mockBoard({ width, height })
  const helpers = { cellIds: { getIdFromCoordsSafe: ({ x, y }) => x + y * width } }
  runBackend(main, { puzzle, helpers, input: { groups } })
  const [fillomino, ...pairs] = puzzle.registered
  if (fillomino.ctor !== 'FillominoComponent') throw new Error(`registered a ${fillomino.ctor} first`)
  for (const c of pairs) {
    if (c.ctor !== 'PairedDiagonalComponent') throw new Error(`registered a ${c.ctor}`)
  }
  return { fillomino: fillomino.args, pairs: pairs.map(c => c.args) }
}

export const registeredPairs = (groups, main = MAIN) => registered(groups, main).pairs

export const digitsOf = cells => cells.map(c => solution[c])
