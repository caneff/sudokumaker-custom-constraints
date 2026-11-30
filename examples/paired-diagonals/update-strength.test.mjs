// Strength check for the shared PairedDiagonalComponent, as this example uses
// it: on the diagonals of this board's own pairs. The current component must
// never prune LESS than the floor.
//
// The component lives in `_shared`, not here, so the floor is a frozen copy in
// this example's `.golden/`, with its `// #include` already spliced in, since
// a copy under `.golden/` has no `_shared/` beside it. It is named `.floor.js`
// because it landed in the same PR as the length cap it freezes (#1047): the
// first version, with every diagonal exact (cap 9), prunes more but solved this
// board 3x to 4x slower, so the cap of 6 is the floor. Replacing the copy in
// the same commit as a change to the component is how the floor moves.

import { join } from 'path'
import { construct, fixpoint, installGlobals, makeIo, makeRng, randomCandidates, strengthSweep } from '../_shared/harness-lib.mjs'
import { linkDocument, registeredPairs, solution } from './fixture.mjs'

const HERE = import.meta.dirname
const { load } = makeIo(join(HERE, '..', '_shared'))
const { load: loadGolden } = makeIo(join(HERE, '.golden'))

installGlobals(1, 9) // the component reads helpers.digits when it runs

const cur = load('PairedDiagonalComponent.js')
const ref = loadGolden('PairedDiagonalComponent.floor.js')

const { rnd } = makeRng(1047)
const pairs = registeredPairs(linkDocument().mine.input.groups)

const REPS = 3000
strengthSweep('paired-diagonals', {
  solvable: true,
  cur,
  ref,
  apply: (mod, p, [name, ...args]) => fixpoint(mod, construct(mod, name, ...args), p),
  * states () {
    for (let rep = 0; rep < REPS; rep++) {
      const [name, clueA, cellsA, clueB, cellsB] = pairs[rep % pairs.length]
      const start = new Map()
      for (const c of new Set([...cellsA, ...cellsB])) start.set(c, randomCandidates(rnd, 1, 9, solution[c]))
      yield { start, params: [name, clueA, cellsA, clueB, cellsB] }
    }
  }
})
console.log('PASS')
