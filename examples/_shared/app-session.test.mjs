// openLink, solveOpen and solveInApp against the recorded app (the HAR replay adapter): a real
// browser opens a committed link and the readout comes back as one record.
// Run: node examples/_shared/app-session.test.mjs
//
// Needs Playwright's Chromium (`npx playwright install chromium`); CI's check
// leg installs it. The recorded app pins the version, so the version string
// is the HAR's own.

import assert from 'assert'
import fs from 'fs'
import { withApp, openLink, solveOpen, solveInApp, readVerdict } from './app-session.mjs'
import { readTrialVerdict } from './app-strip.mjs'

// readVerdict against a stub page: it waits for the verdict pattern (plus an
// extra pattern when given), then reads the readout and refuses a verdict the
// app judged from marks unless marks are expected, in one message that names
// the caller's `name`. app-strip's trial read refuses through the same one.
{
  const stub = text => {
    const waits = []
    return {
      waits,
      waitForFunction: async (fn, arg, opts) => { waits.push({ arg, opts }) },
      waitForTimeout: async () => {},
      evaluate: async () => text
    }
  }
  const ok = 'Solved took 1.0s\nThis is a unique solution. Solutions took 2.0s'
  const page = stub(ok)
  const r = await readVerdict(page, { timeout: 1234, alsoWaitFor: /rejected/ })
  assert.strictEqual(r.verdict, 'unique')
  assert.strictEqual(r.text, ok)
  assert.strictEqual(page.waits[0].opts.timeout, 1234)
  assert.match(page.waits[0].arg[0], /\|rejected$/)

  const marked = stub(ok + ' (based on already entered values and pencil marks.)')
  const refused = /^Error: cell \(1,2\): the app judged "based on already entered values" -- .*instead of searching: strip the link, or clear the marks an earlier solve on this page left \(app-strip\.mjs: settleAfterSolve\)$/
  await assert.rejects(readVerdict(marked, { name: 'cell (1,2)' }), refused)
  assert.strictEqual((await readVerdict(marked, { marksExpected: true })).verdict, 'unique')
  await assert.rejects(readTrialVerdict(marked, 1, 2), /^Error: \(1,2\): the app judged "based on already entered values" -- /)
  assert.strictEqual((await readTrialVerdict(stub(ok), 1, 2)).verdict, 'unique')

  // a wait that times out reads '?', never throws
  const slow = { ...stub('nothing yet'), waitForFunction: async () => { throw new Error('timeout') } }
  assert.strictEqual((await readVerdict(slow, {})).verdict, '?')
}

// openLink is the one way a script opens a link: goto on networkidle, one
// 1500 ms settle, then the finder-settings clicks (unless turned off).
{
  const calls = []
  const page = {
    goto: async (url, opts) => { calls.push(['goto', url, opts.waitUntil]) },
    waitForTimeout: async ms => { calls.push(['wait', ms]) }
  }
  assert.deepStrictEqual(await openLink(page, 'https://example.invalid/p', { pinSettings: false }), { logicSteps: null })
  assert.deepStrictEqual(calls, [['goto', 'https://example.invalid/p', 'networkidle'], ['wait', 1500]])
}

// The finder-settings clicks are part of every default open, and
// solveInApp forwards `pinSettings` to openLink: a stub page that answers
// pinFinderSettings's DOM calls records the path it clicked. Without these
// clicks every timing would run with "Non-deterministic solve" on and no
// test would notice (spec #953 review, C1).
{
  const settingsPage = () => {
    const calls = []
    return {
      calls,
      goto: async url => { calls.push('goto') },
      waitForTimeout: async () => {},
      // clickText/clickIcon pass the text or icon as the argument and get a
      // click back; the toggle read passes none and gets 'off', the
      // logical-steps read none and an empty list (#1026). Anything
      // else (solveOpen's board read) ends the stub's run.
      evaluate: async (fn, arg) => {
        if (typeof arg === 'string') { calls.push(arg); return true }
        if (arg === undefined && String(fn).includes('Non-deterministic')) { calls.push('toggle'); return 'off' }
        // the logical-steps read finds the app default, nothing on
        if (arg === undefined && String(fn).includes('LogicStepSelector')) { calls.push('logic steps'); return [] }
        throw new Error('stub: no board')
      },
      keyboard: { press: async key => { calls.push(key) } }
    }
  }
  const clicks = ['Tools', 'CogWheel', 'Solver settings', 'Solutions finder', 'Advanced settings', 'toggle', 'logic steps', 'Escape']

  // openLink returns the logical-steps setting the run used; a probe that
  // skips the clicks set nothing, so it has none to report.
  const opened = settingsPage()
  assert.deepStrictEqual(await openLink(opened, 'https://example.invalid/p'), { logicSteps: 'none' })
  assert.deepStrictEqual(opened.calls, ['goto', ...clicks])

  const whole = settingsPage()
  await assert.rejects(solveInApp(whole, 'https://example.invalid/p'), /stub: no board/)
  assert.deepStrictEqual(whole.calls, ['goto', ...clicks])

  const loose = settingsPage()
  await assert.rejects(solveInApp(loose, 'https://example.invalid/p', { pinSettings: false }), /stub: no board/)
  assert.deepStrictEqual(loose.calls, ['goto'])
}

const link = name => fs.readFileSync(new URL(`../${name}`, import.meta.url), 'utf8').trim()

await withApp({ live: false }, async app => {
  // A 9x9 whose search runs for seconds: the first "took" prints long before
  // the verdict, so a wait that ends on the first readout, or no wait at all,
  // reads a null sum here. The default options also run both guards below
  // (searchable link, "already entered" verdict) on a board that passes them.
  const page = await app.newPage()
  const r = await solveInApp(page, link('up-to-n/PUZZLE_LINK_9x9.txt'))
  assert.strictEqual(r.verdict, 'unique')
  assert.ok(r.sum > 3000, `the sum spans the whole search, got ${r.sum}`)
  assert.ok(r.unique > 0 && r.first >= 0, `both readouts read, got ${r.first}, ${r.unique}`)
  assert.match(r.version, /^v\d{4}\.\d{2}\.\d{2}-[0-9a-f]+$/)
  // the logical-steps setting the open pinned rides on the record to
  // app-solve.mjs's JSON line (#1026)
  assert.strictEqual(r.logicSteps, 'none')
  assert.match(r.text, /unique solution/i)

  // The split form reads the readout the one-call form always has on this
  // link: a unique verdict, both times read, the recorded app's version.
  // Fixed values, not a second solveInApp call: solveInApp is now this same
  // pair, so comparing the two could never fail.
  const split = await app.newPage()
  await openLink(split, link('up-to-n/PUZZLE_LINK_4x4.txt'))
  const s = await solveOpen(split)
  assert.strictEqual(s.verdict, 'unique')
  assert.ok(Number.isFinite(s.unique) && Number.isFinite(s.first), `both readouts read, got ${s.first}, ${s.unique}`)
  assert.strictEqual(s.version, r.version, 'the recorded app pins one version')
  assert.match(s.text, /unique solution/i)

  // A board holding entered values is refused before it is solved: the
  // solver would verify, not search, and the time would mean nothing.
  const clued = await app.newPage()
  await assert.rejects(solveInApp(clued, link('numbered-rooms/PUZZLE_LINK_clued.txt')), /entered values on the board/)

  // The app's own "already entered values" verdict is refused too: a board
  // with pencil marks and no entered value passes the searchable-link check, so this
  // is the refusal's only guard. The phrase is planted into the page, since
  // no committed link carries marks only.
  const marked = await app.newPage()
  await marked.addInitScript(() => {
    setInterval(() => {
      if (document.body && !document.getElementById('planted')) {
        const d = document.createElement('div')
        d.id = 'planted'
        d.textContent = 'This is a unique solution. (based on already entered values and pencil marks.)'
        document.body.appendChild(d)
      }
    }, 50)
  })
  await assert.rejects(solveInApp(marked, link('up-to-n/PUZZLE_LINK_4x4.txt'), { name: '4x4' }),
    /^Error: 4x4: the app judged "based on already entered values" -- .*instead of searching: strip the link, or clear the marks an earlier solve on this page left \(app-strip\.mjs: settleAfterSolve\)$/)
})

console.log('app-session.test.mjs: all seams pass')
