// The floor is a frozen copy, `.golden/GreatestLineComponent.floor.js`, as
// every strength test's floor is: the Pants sandbox the suite runs in holds no
// git history to read an earlier version from. It is named `.floor.js`, not
// for a commit, because the component and its floor land in one
// squash-merged pull request (docs/example-layout.md). Raising the floor means
// replacing that copy in the same commit as the stronger component.

import { construct, installGlobals, makeIo, makeRng, fixpoint, randomCandidates, strengthSweep, shuffle } from '../_shared/harness-lib.mjs'
import { legalLine } from './fixture.mjs'

const HERE = import.meta.dirname
const { load } = makeIo(HERE)

const cur = load('GreatestLineComponent.js')
const ref = load('.golden/GreatestLineComponent.floor.js')

const { rnd } = makeRng(10040)
const REPS = 3000

// States are drawn around a real line so none die: a legal line, every
// cell's candidates keeping its digit, in a random cell order. A crossing
// line declares one house over its first half (cells 0..h-1), as a line
// crossing a box edge does, and its digits are redrawn until that half holds
// no repeat. Lengths run past both enumeration cutoffs, so both the
// enumeration and the fallback are held to the floor.
for (const [lo, hi] of [[1, 9], [0, 8], [1, 16]]) {
  installGlobals(lo, hi)
  for (const n of [3, 5, 8, 10, 12, 14]) {
    // Both sides of each cutoff: 8 above 9 digits, 13 at most 9. A legal
    // line of 12 or more cells rarely holds 6 distinct digits in its first
    // half, so those lengths run bare only, and on fewer states.
    if (hi >= 16 && n > 10) continue
    const reps = n > 10 ? 500 : REPS
    const half = Array.from({ length: Math.ceil(n / 2) }, (_, i) => i)
    for (const kind of n > 10 ? ['bare'] : ['bare', 'crossing']) {
      const houses = kind === 'crossing' ? [half] : []
      const fits = digits => houses.every(h => new Set(h.map(c => digits[c])).size === h.length)
      strengthSweep(`greatest-line ${kind} ${n} cells, ${lo}-${hi}`, {
        solvable: true,
        cur,
        ref,
        apply: (mod, p, { line }) => fixpoint(mod, construct(mod, 'greatest-line', line), p),
        opts: { houses },
        * states () {
          for (let rep = 0; rep < reps; rep++) {
            let digits
            do digits = legalLine(rnd, n, lo, hi); while (!fits(digits))
            const line = shuffle(rnd, Array.from({ length: n }, (_, i) => i))
            const start = new Map()
            for (let c = 0; c < n; c++) start.set(c, randomCandidates(rnd, lo, hi, digits[c]))
            yield { start, params: { line } }
          }
        }
      })
    }
  }
}
console.log('PASS')
