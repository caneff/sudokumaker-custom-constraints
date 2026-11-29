// Run the app's logical solver (the AutoStep button's loop) in Node on puzzle
// documents, for a generator that keeps only boards logic can finish.
//
//   node examples/_shared/bundle-logic.mjs < docs.jsonl
//
// Reads one decoded puzzle document per stdin line and prints one JSON line
// per document, in order: `{ "grid": "<digits, '.' open>", "solved": bool }`,
// or `{ "error": "<message>" }` when the solver rejects the board. Each answer
// is written as soon as its line is read, so a caller can keep one process
// open and ask board by board. bundle-solve-lib.mjs's logicalSolveDocument
// holds the step loop.

import { answerLines, logicalSolveDocument } from './bundle-solve-lib.mjs'

await answerLines(doc => logicalSolveDocument(doc))
