// Run the app's logical solver (the AutoStep button's loop) in Node on puzzle
// documents, for a generator that keeps only boards logic can finish.
//
//   node examples/_shared/bundle-logic.mjs < docs.jsonl
//
// Reads one decoded puzzle document per stdin line and prints one JSON line
// per document, in order: `{ "grid": "<digits, '.' open>", "solved": bool }`,
// or `{ "error": "<message>" }` when the solver rejects the board.
// bundle-solve-lib.mjs's logicalSolveDocument holds the step loop.

import { readFileSync } from 'fs'
import { logicalSolveDocument } from './bundle-solve-lib.mjs'

for (const line of readFileSync(0, 'utf8').split('\n')) {
  if (line.trim() === '') continue
  let out
  try {
    out = await logicalSolveDocument(JSON.parse(line))
  } catch (e) {
    out = { error: e.message }
  }
  console.log(JSON.stringify(out))
}
