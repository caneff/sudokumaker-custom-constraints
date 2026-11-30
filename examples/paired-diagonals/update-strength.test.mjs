// Strength check for the shared PairedDiagonalComponent, as this example uses
// it: on the diagonals of this board's own pairs. The current component must
// never prune LESS than the commit that introduced it.
//
// The component lives in `_shared`, not here, so the floor is pinned at the
// commit that shipped it, as house-gac's is (docs/example-layout.md): a frozen
// copy in this example's `.golden/`, named for the commit, with its
// `// #include` already spliced in, since a copy under `.golden/` has no
// `_shared/` beside it. Raising the floor means replacing that copy in the
// same commit as the stronger component.

import { join } from 'path'
import { construct, fixpoint, installGlobals, makeIo, makeRng, randomCandidates, strengthSweep } from '../_shared/harness-lib.mjs'
import { linkDocument, registeredPairs, solution } from './fixture.mjs'

const HERE = import.meta.dirname
const { load } = makeIo(join(HERE, '..', '_shared'))
const { load: loadGolden } = makeIo(join(HERE, '.golden'))

installGlobals(1, 9) // the component reads helpers.digits at load time

const REF_COMMIT = '8c2f0dd'
const cur = load('PairedDiagonalComponent.js')
const ref = loadGolden(`PairedDiagonalComponent.${REF_COMMIT}.js`)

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
