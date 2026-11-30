// The floor is a frozen copy, `.golden/IndexLinesComponent.floor.js`, as every
// strength test's floor is: the Pants sandbox the suite runs in holds no git
// history to read an earlier version from. It is named `.floor.js`, not for a
// commit, because the component and its floor land in one squash-merged pull
// request (docs/example-layout.md). Raising the floor means replacing that
// copy in the same commit as the stronger component.

import { construct, fixpoint, installGlobals, makeIo, makeRng, randomCandidates, strengthSweep } from '../_shared/harness-lib.mjs'
import { randomInvolution } from './fixture.mjs'

const HERE = import.meta.dirname
const { load } = makeIo(HERE)

const cur = load('IndexLinesComponent.js')
const ref = load('.golden/IndexLinesComponent.floor.js')

const { rnd } = makeRng(10541)

// States are drawn around a random involution so none die, every cell's
// candidates keeping its digit, the line declared as one house. Lengths run
// past the exact walk's 16-cell cutoff on the 1-29 range, so the pair rule is
// held to the floor too.
for (const [lo, hi] of [[1, 9], [0, 8], [1, 16], [1, 29]]) {
  installGlobals(lo, hi)
  for (const n of [2, 3, 5, 8, 9, 12, 16, 17, 20, 29]) {
    if (n > hi) continue
    const line = Array.from({ length: n }, (_, i) => i)
    strengthSweep(`index line ${n} cells, ${lo}-${hi}`, {
      solvable: true,
      cur,
      ref,
      apply: (mod, p) => fixpoint(mod, construct(mod, 'index line', line), p),
      opts: { houses: [line] },
      * states () {
        for (let rep = 0; rep < 1000; rep++) {
          const f = randomInvolution(rnd, n)
          yield new Map(line.map(c => [c, randomCandidates(rnd, lo, hi, f[c])]))
        }
      }
    })
  }
}
console.log('PASS')
