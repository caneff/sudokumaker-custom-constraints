// The two readings of a paired diagonal clue, from the spec's named examples
// (#1043). The JS and the CP-SAT model agreeing on every filling is
// paired_diagonal_model.test.py. Run:
//   node examples/_shared/paired-diagonal.test.mjs

import assert from 'assert'
import { makeIo } from './harness-lib.mjs'

const { load } = makeIo(import.meta.dirname)
const { littleKillerReading: sum, lookAndSayReading: say, pairReading: pair } =
  load('paired-diagonal.js', ['littleKillerReading', 'lookAndSayReading', 'pairReading'])

// cells holding 12 and 13 supply two 1s, one 2 and one 3
assert.strictEqual(say('211213', [12, 13]), true)
assert.strictEqual(say('211213', [12, 3]), false, 'one 1 only')

// a 0-count pair forbids the digit inside multi-digit values too
for (const v of [1, 10, 11, 12, 21]) assert.strictEqual(say('01', [v]), false, `01 rules out ${v}`)
for (const v of [2, 3, 20, 23]) assert.strictEqual(say('01', [v]), true, `01 allows ${v}`)

// a cell holding 3 supplies one 3 and no 0; 10 supplies a 1 and a 0
assert.strictEqual(say('1003', [3]), false, 'no 0 inside a 3')
assert.strictEqual(say('1301', [3]), true)
assert.strictEqual(say('1110', [10]), true)
assert.strictEqual(say('1110', [1]), false, '`1110` wants a 0 as well, and a 1 supplies none')

// the count 0 pair may lead: `03` is legal as look-and-say
assert.strictEqual(say('03', [1, 2]), true)
assert.strictEqual(say('03', [3]), false)

// digits the clue does not name are free, and repeats are allowed
assert.strictEqual(say('21', [1, 1, 7, 7, 7]), true)

// an odd-length clue, one naming a digit twice, a non-numeral and an empty clue
assert.strictEqual(say('211', [1, 1]), false)
assert.strictEqual(say('1121', [1, 1]), false, 'digit 1 twice')
assert.strictEqual(say('0101', []), false, 'digit 1 twice')
assert.strictEqual(say('1x', [1]), false)
assert.strictEqual(say('', [1]), false)

// the sum: whole values, a leading zero reads as the plain number
assert.strictEqual(sum('03', [3]), true, '`03` as a sum means 3')
assert.strictEqual(sum('03', [1, 2]), true)
assert.strictEqual(sum('25', [12, 13]), true, 'a 12 adds 12')
assert.strictEqual(sum('7', [12, 13]), false)
assert.strictEqual(sum('', [0]), false)
assert.strictEqual(sum('1x', [1]), false)
assert.strictEqual(sum('-3', [-3]), false)

// the pair: one clue only a sum, the other only a look-and-say
assert.strictEqual(pair('12', [3, 9], '12', [2]), true, 'A sums to 12, B is one 2')
assert.strictEqual(pair('12', [2], '12', [3, 9]), true, 'either clue may be the sum')
assert.strictEqual(pair('12', [3, 9], '12', [3, 9]), false, 'neither is a look-and-say')
assert.strictEqual(pair('12', [2], '12', [2]), false, 'neither is a sum')
// 10 and 2 sum to 12 and hold one 2: a clue satisfying both readings breaks the pair
assert.strictEqual(pair('12', [10, 2], '12', [2]), false, 'A is both')
assert.strictEqual(pair('12', [2], '12', [10, 2]), false, 'B is both')
// a value that fails to parse names no reading
assert.strictEqual(pair('1x', [1], '12', [2]), false)
console.log('paired-diagonal.test.mjs: ok')
