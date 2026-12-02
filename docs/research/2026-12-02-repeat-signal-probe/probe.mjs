// Probe for #1068: what the live SudokuMaker app answers to
// getCellsCanHaveRepeats on fillomino, ISOFILL and sudoku boards, read by a
// custom constraint loaded from a link. See README.md beside this file.
//
//   uv run docs/research/2026-12-02-repeat-signal-probe/build.py .scratch/repeat-probe
//   node docs/research/2026-12-02-repeat-signal-probe/probe.mjs .scratch/repeat-probe
//
// Loads sudokumaker.app itself (not the recorded HAR). Prints the app version
// and each board's answers, then exits 1 if any answer differs from EXPECTED
// or a board logged nothing.

import fs from 'fs'
import path from 'path'
import { withApp, openLink } from '../../../examples/_shared/app-session.mjs'
import { clickIcon } from '../../../examples/_shared/app-dom.mjs'
import { parseVersion } from '../../../examples/_shared/app-solve-lib.mjs'

// What each base's own rules say. `true` = the cells may repeat a digit.
// `seenCells` counts the (cell, cell it must differ from) pairs on the whole
// board: 0 means every list of distinct cells can repeat; a 9x9 sudoku has
// 81 cells x 20 peers.
const BARE = { row: true, column: true, 'bent line': true, 'one-box diagonal': true, 'rows that can repeat': 'all', 'columns that can repeat': 'all', seenCells: 0 }
const EXPECTED = {
  fillomino: BARE,
  isofill: BARE,
  sudoku: { row: false, column: false, 'bent line': true, 'one-box diagonal': false, 'rows that can repeat': 'none', 'columns that can repeat': 'none', seenCells: 81 * 20 }
}

const dir = process.argv[2]
if (!dir) {
  console.error('usage: probe.mjs <dir of links build.py wrote>')
  process.exit(2)
}

const failures = []
await withApp({ live: true }, async app => {
  for (const [board, expected] of Object.entries(EXPECTED)) {
    const link = fs.readFileSync(path.join(dir, `${board}.txt`), 'utf8').trim()
    const page = await app.newPage()
    let answer = null
    const logged = new Promise(resolve => page.on('console', m => {
      if (m.text().startsWith('[probe] ')) resolve(JSON.parse(m.text().slice('[probe] '.length)))
    }))
    let version = null
    try {
      await openLink(page, link, { pinSettings: false })
      version = parseVersion(await page.evaluate(() => document.body.innerText))
      if (!await clickIcon(page, 'ShowCandidates')) throw new Error('solve button not found')
      let timer
      answer = await Promise.race([logged, new Promise(resolve => { timer = setTimeout(resolve, 60000, null) })])
      clearTimeout(timer)
    } catch (e) {
      // Playwright puts the URL in its messages; a full link never reaches a log.
      throw new Error(`${board}: ${e.message.replaceAll(link, '<link>').replace(/https:\/\/sudokumaker\.app\/\?puzzle=\S+/g, '<link>')}`)
    }
    await app.closePage(page)
    console.log(JSON.stringify({ board, version, answer }))
    if (answer === null) { failures.push(`${board}: the probe constraint logged nothing`); continue }
    if (version === null) failures.push(`${board}: no app version read off the page`)
    for (const [key, want] of Object.entries(expected)) {
      if (answer[key] !== want) failures.push(`${board}: ${key} is ${answer[key]}, expected ${want}`)
    }
  }
})

for (const f of failures) console.error(`FAIL ${f}`)
console.log(failures.length === 0 ? 'every answer matches' : `${failures.length} mismatches`)
process.exit(failures.length === 0 ? 0 : 1)
