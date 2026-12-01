// Soundness fuzz for IndexLinesComponent: zero removed true candidates.
//
// Each state is a random involution of 1..L (fixture.mjs) with every cell's
// candidates keeping its digit, the line declared as one house as main.js's
// DifferentDigitsComponent makes it. Lengths run from 1 to the range's top
// digit, past the exact walk's cutoff on the wide ranges, so the pair rule is
// fuzzed too, over the digit ranges 1-9, 0-8, 1-16 and 1-29.
//
// A second check holds the exact walk to its claim on short lines: one update
// keeps exactly the digits some involution allowed by the candidates uses,
// and stops the branch exactly when none fits. The oracle lists every
// involution (fixture.mjs), on random candidates not built around a solution.

import assert from 'assert'
import { construct, finishHarness, fixpoint, fuzzSoundness, installGlobals, makeIo, makePuzzle, makeRng, makeSeeder, randomCandidates } from '../_shared/harness-lib.mjs'
import { involutions, randomInvolution } from './fixture.mjs'

const HERE = import.meta.dirname
const { load, read } = makeIo(HERE)
const { rnd } = makeRng(1054)
const mod = load('IndexLinesComponent.js')
const CUTOFF = 16
assert.ok(read('IndexLinesComponent.js').includes(`const EXACT_MAX_CELLS = ${CUTOFF}\n`), 'the cutoff this harness straddles is the component\'s')

let ok = true
for (const [lo, hi] of [[1, 9], [0, 8], [1, 16], [1, 29]]) {
  installGlobals(lo, hi)
  const digits = Array.from({ length: hi - lo + 1 }, (_, i) => lo + i)
  const seed = makeSeeder(rnd, digits)
  for (let n = 1; n <= hi; n++) {
    const r = fuzzSoundness(`index line ${n} cells, ${lo}-${hi}`, {
      iters: n > CUTOFF ? 300 : 1500,
      draw () {
        const f = randomInvolution(rnd, n)
        const line = Array.from({ length: n }, (_, i) => i)
        const truth = Object.fromEntries(line.map(c => [c, f[c]]))
        return { truth, seed, houses: [line], parts: [{ mod, inst: construct(mod, 'index line', line) }], note: f.join('') }
      }
    })
    ok &&= r.ok
    if (n >= 2 && r.fired === 0) { console.log(`index line ${n} cells, ${lo}-${hi}: nothing pruned`); ok = false }
  }
}

// Exact support, against every involution, on lines up to 7 cells.
installGlobals(1, 9)
let exactChecks = 0
let dead = 0
for (let n = 1; n <= 7; n++) {
  const all = involutions(n)
  for (let rep = 0; rep < 2000; rep++) {
    const cands = Array.from({ length: n }, () => randomCandidates(rnd, 1, 9))
    const fits = all.filter(f => f.every((d, i) => cands[i].includes(d)))
    const line = cands.map((_, i) => i)
    const p = makePuzzle(Object.fromEntries(line.map(c => [c, 0])), c => cands[c])
    fixpoint(mod, construct(mod, 'index line', line), p)
    exactChecks++
    if (fits.length === 0) {
      dead++
      if (!p.isDead()) { ok = false; console.log('no involution fits, yet the line lives', n, JSON.stringify(cands)) }
      continue
    }
    for (const c of line) {
      const want = [...new Set(fits.map(f => f[c]))].sort((a, b) => a - b)
      const got = [...p._cand.get(c)].sort((a, b) => a - b)
      if (p.isDead() || want.join() !== got.join()) {
        ok = false
        console.log('not exact', n, JSON.stringify(cands), 'cell', c, 'want', want, 'got', got)
        break
      }
    }
  }
}
console.log(`exact support: ${exactChecks} states, ${dead} with no involution`)
assert.ok(dead > 0 && dead < exactChecks, 'the exact check drew both live and dead states')

finishHarness(ok)
