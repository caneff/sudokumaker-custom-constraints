// Strength check for the shared PairedDiagonalComponent, as this example uses
// it: on the diagonals of this board's own pairs, over the digits 1 to 29. The
// current component must never prune LESS than the floor. The floor is a frozen
// copy in this example's `.golden/`, the same file the 9x9 example freezes (the
// sandbox holds no git history, docs/pants.md); raising the component's floor
// replaces both copies in the same commit.

import { join } from 'path'
import { construct, fixpoint, installGlobals, makeIo, makeRng, randomCandidates, strengthSweep } from '../_shared/harness-lib.mjs'
import { cap, linkDocument, registeredPairs, solution } from './fixture.mjs'

const HERE = import.meta.dirname
const { load } = makeIo(join(HERE, '..', '_shared'))
const { load: loadGolden } = makeIo(join(HERE, '.golden'))

installGlobals(1, cap) // the component reads helpers.digits when it runs

const cur = load('PairedDiagonalComponent.js')
const ref = loadGolden('PairedDiagonalComponent.floor.js')

const { rnd } = makeRng(1048)
const pairs = registeredPairs(linkDocument().mine.input.groups)

const REPS = 3000
strengthSweep('fillomino-paired-diagonals', {
  solvable: true,
  cur,
  ref,
  apply: (mod, p, [name, ...args]) => fixpoint(mod, construct(mod, name, ...args), p),
  * states () {
    for (let rep = 0; rep < REPS; rep++) {
      const [name, clueA, cellsA, clueB, cellsB] = pairs[rep % pairs.length]
      const start = new Map()
      for (const c of new Set([...cellsA, ...cellsB])) start.set(c, randomCandidates(rnd, 1, cap, solution[c]))
      yield { start, params: [name, clueA, cellsA, clueB, cellsB] }
    }
  }
})
console.log('PASS')
