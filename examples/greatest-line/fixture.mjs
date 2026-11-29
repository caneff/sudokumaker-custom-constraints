import assert from 'assert'
import { readFileSync } from 'fs'
import { join } from 'path'
import { decodeLinkFile } from '../_shared/bundle-solve-lib.mjs'

const HERE = import.meta.dirname

// The tree's main.js and component source, which treeFixture puts in a
// document by default.
export const MAIN = readFileSync(join(HERE, 'main.js'), 'utf8')
export const COMPONENT = readFileSync(join(HERE, 'GreatestLineComponent.js'), 'utf8')
// The wire type of the regions constraint (docs/gotchas.md #9).
const REGIONS = 1

// A fixture link with the tree's code, so a test reads the tree, not the code
// the link embeds: `link` names the fixture file (eight columns by default);
// `backend` is its main code; `houses`
// false makes it a "custom" board without its regions constraint; `lines`
// replaces its drawn groups; `givens`, a map of cell id to digit, replaces
// its givens; `component` replaces the component's source.
export function treeFixture ({ link = 'timing-fixture-eight-columns.txt', backend = MAIN, houses = true, lines = null, givens = null, component = null } = {}) {
  const doc = decodeLinkFile(join(HERE, link))
  const mine = doc.puzzle.constraints.find(c => c.definition?.name === 'Greatest Line')
  mine.definition.backend.code = backend
  const [segment] = mine.definition.components
  assert.strictEqual(segment.name, 'GreatestLineComponent')
  segment.code = component ?? COMPONENT
  if (!houses) {
    doc.puzzle.type = 'custom'
    doc.puzzle.constraints = doc.puzzle.constraints.filter(c => c.type !== REGIONS)
  }
  if (lines) mine.input.groups = lines.map(cells => ({ cells, value: '' }))
  if (givens) doc.puzzle.cells = doc.puzzle.cells.map((_, i) => (i in givens ? { value: givens[i], given: true } : {}))
  return doc
}

// The Greatest Line rule on a full line, for the harnesses' own oracles: some
// cell beats the sum of the two largest other cells. Written from the rules
// text, not from the component, so a harness that checks the component
// against it is not checking the component against itself.
export function greatestLineHolds (digits) {
  return digits.some((g, i) => {
    const rest = digits.filter((_, j) => j !== i).sort((a, b) => b - a)
    return g > rest[0] + rest[1]
  })
}

// A random legal line of `n` cells over lo..hi: the greatest cell's value v,
// the largest other value m (at most v - 1 - lo, so a second cell still fits),
// and every remaining cell at most min(m, v - 1 - m), so the top two of the
// rest sum below v. Returns null when lo..hi leaves no room (v - 1 - m < lo).
export function legalLine (rnd, n, lo, hi) {
  const draw = (a, b) => a + ((rnd() * (b - a + 1)) | 0)
  for (let tries = 0; tries < 100; tries++) {
    const v = draw(lo, hi)
    if (v - 1 - lo < lo) continue
    const m = draw(lo, v - 1 - lo)
    const cap = Math.min(m, v - 1 - m)
    if (cap < lo) continue
    const line = [v, m]
    while (line.length < n) line.push(draw(lo, cap))
    for (let i = line.length - 1; i > 0; i--) {
      const j = (rnd() * (i + 1)) | 0
      ;[line[i], line[j]] = [line[j], line[i]]
    }
    return line
  }
  return null
}
