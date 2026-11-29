// The search counter (examples/_shared/bundle-search-count.mjs) on the
// committed timing fixtures: the same counts on every run, the cap flag on a
// hard board, and the stdin protocol a generator keeps open.
// Run: node examples/greatest-line/search-count.test.mjs

import assert from 'assert'
import { spawnSync } from 'child_process'
import { join } from 'path'
import { countSearch } from '../_shared/bundle-search-count.mjs'
import { decodeLinkFile } from '../_shared/bundle-solve-lib.mjs'

const HERE = import.meta.dirname
const COUNTER = join(HERE, '..', '_shared', 'bundle-search-count.mjs')
const fixture = (board) => decodeLinkFile(join(HERE, `timing-fixture-${board}.txt`))

// Same board, same count, run after run: branch points are search states, not
// a clock. The Greatest Line fixture finishes in 6.
{
  const doc = fixture('greatest-line')
  const first = await countSearch(doc)
  const second = await countSearch(doc)
  assert.deepStrictEqual(first, { branchPoints: 6, solutions: 1, capped: false })
  assert.deepStrictEqual(second, first)
}

// Quartet cannot finish under a small cap: the run ends with the flag set,
// one branch point past the cap, and no solution yet.
{
  const capped = await countSearch(fixture('quartet'), { maxBranchPoints: 50 })
  assert.deepStrictEqual(capped, { branchPoints: 51, solutions: 0, capped: true })
}

// A cap equal to the board's count changes nothing: the cap stops a search only
// past it.
{
  const roomy = await countSearch(fixture('greatest-line'), { maxBranchPoints: 6 })
  assert.deepStrictEqual(roomy, { branchPoints: 6, solutions: 1, capped: false })
}

// A board the solver rejects throws, never a silent zero.
await assert.rejects(countSearch(fixture('eight-columns')), /rows 1-5 need 30 digits/)

// A component that throws mid-search, which the bundle only logs, throws here
// too, never a count; and console.error is the real one again afterwards.
{
  const doc = fixture('greatest-line')
  const mine = doc.puzzle.constraints.find(c => c.definition?.name === 'Greatest Line')
  const code = mine.definition.components.find(c => c.name === 'GreatestLineComponent')
  code.code += '\nfunction validate () { throw new Error(\'component blew up\') }\n'
  const before = console.error
  await assert.rejects(countSearch(doc), /component blew up/)
  assert.strictEqual(console.error, before, 'console.error left patched')
}

// The CLI: one document per stdin line, one JSON answer per line, the rejected
// board answered with `error` and the run carrying on.
{
  const doc = JSON.stringify(fixture('greatest-line'))
  const bad = JSON.stringify(fixture('eight-columns'))
  const run = spawnSync('node', [COUNTER, '50'], { input: `${doc}\n${bad}\n${doc}\n`, encoding: 'utf8' })
  assert.strictEqual(run.status, 0, run.stderr)
  const answers = run.stdout.trim().split('\n').map(line => JSON.parse(line))
  assert.deepStrictEqual(answers[0], { branchPoints: 6, solutions: 1, capped: false })
  assert.match(answers[1].error, /rows 1-5 need 30 digits/)
  assert.deepStrictEqual(answers[2], answers[0])
}
console.log('search-count: counts, cap flag, rejected board and stdin protocol ok')
