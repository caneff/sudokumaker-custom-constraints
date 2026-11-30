// What the example's tests share: the committed board read three ways. gen.json
// is the CP-SAT board data, the link is what ships, and `registered` is what
// the link's own main code makes of its groups, with each constructor recorded
// instead of run.

import { readFileSync } from 'fs'
import { join } from 'path'
import { decodeLinkFile } from '../_shared/bundle-solve-lib.mjs'
import { mockRegistrar, runBackend } from '../_shared/backend-runner.mjs'
import { assembleSource } from '../_shared/include.mjs'

const HERE = import.meta.dirname
export const N = 9
export const CONSTRAINT_NAME = 'Paired Diagonal Clues'
export const LINK = join(HERE, 'PUZZLE_LINK.txt')
export const MAIN = assembleSource(join(HERE, 'main.js'))

export const gen = JSON.parse(readFileSync(join(HERE, 'gen.json'), 'utf8'))
// The solution, cell id (row * 9 + column) to digit.
export const solution = [...gen.grid.join('')].map(Number)

// The committed link's document and its custom constraint.
export function linkDocument () {
  const doc = decodeLinkFile(LINK)
  const mine = doc.puzzle.constraints.find(c => c.definition?.name === CONSTRAINT_NAME)
  return { doc, mine }
}

// What main code registers on `groups`: one [name, clueA, cellsA, clueB, cellsB]
// per pair, in registration order.
export function registeredPairs (groups, main = MAIN) {
  const puzzle = mockRegistrar()
  runBackend(main, { puzzle, helpers: {}, input: { groups } })
  return puzzle.registered.map(c => {
    if (c.ctor !== 'PairedDiagonalComponent') throw new Error(`registered a ${c.ctor}`)
    return c.args
  })
}

export const digitsOf = cells => cells.map(c => solution[c])
