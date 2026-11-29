// Browser-page helpers shared by the Playwright drivers that automate the
// live SudokuMaker app (app-solve.mjs, app-strip.mjs). Needs a live `page`,
// so it runs only under Playwright -- the pure, node:assert-testable logic
// lives in app-solve-lib.mjs and app-strip-lib.mjs instead. The exception is
// solveLogically, which app-dom.test.mjs drives against a stub page.

import fs from 'fs'
import { cellCenter, gridRows, parseCells } from './app-solve-lib.mjs'

// Serve the app from a recorded HAR so repeated runs stay off the network.
// No HAR yet, or SM_LIVE=1: load live and record it (written when the
// CONTEXT closes -- browser.close() alone drops it, so the drivers close
// their context first). Otherwise replay from disk. The puzzle rides in the
// `?puzzle=` query, so on replay the document request is rewritten to `/`
// (the same SPA index the HAR holds); the page's own location keeps the
// query, so the app still reads the puzzle. Replay pins the app version --
// re-record with SM_LIVE=1 after a SudokuMaker release.
export async function useRecordedApp (context) {
  const har = new URL('./sudokumaker.har', import.meta.url).pathname
  const update = process.env.SM_LIVE === '1' || !fs.existsSync(har)
  // embed: one file, no sidecar assets beside it.
  await context.routeFromHAR(har, { update, updateContent: 'embed', notFound: 'abort' })
  if (!update) {
    // SM_OFFLINE=1 cuts the browser's network: proof the replay is complete.
    if (process.env.SM_OFFLINE === '1') await context.setOffline(true)
    await context.route(/^https:\/\/sudokumaker\.app\/\?puzzle=/,
      route => route.fallback({ url: 'https://sudokumaker.app/' }))
  }
  console.error(update ? `app: live, recording ${har}` : `app: replay from ${har}`)
}

// Every cell the app draws, as parseCells (app-solve-lib.mjs) returns them:
// { row, col, transform, content, fill } per <svg text> at a cell transform.
// `fill` is the text's own attribute, else its computed style. The one reader
// behind readGrid, cellScreenPoint's callers and the searchable-link check.
export async function readCells (page) {
  const raw = await page.evaluate(() =>
    [...document.querySelectorAll('svg text')].map(t => {
      const cellGroup = t.closest('g[transform]')
      return {
        content: t.textContent,
        fill: t.getAttribute('fill') || window.getComputedStyle(t).fill,
        transform: cellGroup ? cellGroup.getAttribute('transform') : null
      }
    }))
  return parseCells(raw)
}

// The digits the app draws on a `size`-wide board, as one string per row ('.'
// for a cell with none). The caller gives the size: see gridRows.
export const readGrid = async (page, size) => gridRows(await readCells(page), size)

// Screen point of cell (row, col)'s center, via the grid <g>'s own CTM: this
// survives the app's zoom and pan, which hardcoded pixel offsets would not.
export function cellScreenPoint (page, row, col) {
  const { x, y } = cellCenter(row, col)
  return page.evaluate(({ x, y }) => {
    const svg = [...document.querySelectorAll('svg')].find(s => s.getAttribute('class') === 'SudokuSvg')
    const pt = svg.createSVGPoint()
    pt.x = x
    pt.y = y
    const screenPt = pt.matrixTransform(svg.querySelector('g').getScreenCTM())
    return { x: screenPt.x, y: screenPt.y }
  }, { x, y })
}

// Click the innermost element whose exact trimmed text equals `t`.
export const clickText = (page, t) => page.evaluate((t) => {
  const els = [...document.querySelectorAll('*')]
    .filter(e => e.textContent.replace(/\s+/g, ' ').trim() === t)
  const el = els[els.length - 1]
  if (el) { el.click(); return true }
  return false
}, t)

// Click a toolbar icon button by its `<svg class="Icon NAME">`. See
// app-solve.mjs's header comment for why the icons are addressed this way.
export const clickIcon = (page, iconName) => page.evaluate((icon) => {
  const s = [...document.querySelectorAll('svg')].find(e => e.getAttribute('class') === 'Icon ' + icon)
  if (s) { s.closest('button').click(); return true }
  return false
}, iconName)

// Turn OFF "Non-deterministic solve" so the solver walks a fixed order and
// timing/results are repeatable, then pin the logical-steps list on the same
// panel (clearLogicSteps) and return its setting, 'none'. Path: Tools tab ->
// cog icon -> Solver settings modal -> Solutions finder tab -> Advanced
// settings -> the toggle and the list. Throws if any step is missing: a
// silently-skipped toggle would run a non-deterministic solve, and callers
// rely on this having actually landed.
export async function makeDeterministic (page) {
  await clickText(page, 'Tools')
  await page.waitForTimeout(300)
  const cog = await clickIcon(page, 'CogWheel')
  if (!cog) throw new Error('cog icon not found')
  await page.waitForTimeout(500)
  if (!await clickText(page, 'Solver settings')) throw new Error('Solver settings button not found')
  await page.waitForTimeout(600)
  if (!await clickText(page, 'Solutions finder')) throw new Error('Solutions finder tab not found')
  await page.waitForTimeout(400)
  if (!await clickText(page, 'Advanced settings')) throw new Error('Advanced settings section not found')
  await page.waitForTimeout(500)
  const state = await page.evaluate(() => {
    const label = [...document.querySelectorAll('label.clickable')]
      .find(e => /Non-deterministic solve/i.test(e.textContent))
    if (!label) return 'no-label'
    const input = document.getElementById(label.getAttribute('for'))
    if (!input) return 'no-input'
    if (input.checked) label.click()
    return document.getElementById(label.getAttribute('for')).checked ? 'still-on' : 'off'
  })
  if (state !== 'off') throw new Error('non-deterministic toggle: ' + state)
  const logicSteps = await clearLogicSteps(page)
  await page.keyboard.press('Escape')
  await page.waitForTimeout(300)
  return logicSteps
}

// More passes than the finder has step types (13 in v2026.10.05), so a list
// that keeps shrinking always clears before the cap.
const LOGIC_STEP_PASSES = 16

// Pin the solution finder's "Logical steps to try before brute-forcing" list
// to empty, the app default and what a player gets (#1026, Chris 2026-11-29),
// and return the setting the run used, 'none'. The list decides whether a hard
// board finishes (docs/research/2026-11-29-app-search-vs-autostep/), so a run
// that times it with a step on would not be comparable with any earlier row.
// Runs on the Advanced settings panel makeDeterministic opens. One step is
// cleared per pass: the app's LogicStepSelector emits the list minus a step
// computed from its last rendered list, so a second click before the re-render
// puts the first step back. The list is read back from each item's rendered
// `selected` class. Throws when the list is missing, has no items, or keeps a
// step on.
export async function clearLogicSteps (page) {
  const stepsOn = () => page.evaluate(() => {
    const selector = document.querySelector('.LogicStepSelector')
    if (!selector) return 'no-selector'
    const items = [...selector.querySelectorAll('.LogicStepItem')]
    if (!items.length) return 'no-items'
    return items.filter(i => i.classList.contains('selected'))
      .map(i => i.querySelector('label span').textContent.trim())
  })
  let on
  for (let pass = 0; pass < LOGIC_STEP_PASSES; pass++) {
    on = await stepsOn()
    if (typeof on === 'string') throw new Error('logic steps: ' + on)
    if (!on.length) return 'none'
    await page.evaluate(({ name }) => {
      const item = [...document.querySelector('.LogicStepSelector').querySelectorAll('.LogicStepItem')]
        .find(i => i.querySelector('label span').textContent.trim() === name)
      item.querySelector('label.clickable').click()
    }, { name: on[0] })
    await page.waitForTimeout(200)
  }
  throw new Error('logic steps: still on after clearing: ' + on.join(', '))
}

// Open the on-screen digit pad and reselect "Given digits" as the active
// editing element. Needed once, before the first digit above 9 is entered
// (fillomino's 9x9-digits-1-12 boards -- SudokuMaker has no keyboard hotkey
// past 9): opening the pad (Icon DigitBox) drops "Given digits" as the
// selected element, so a pad click would otherwise land as an entered
// (played) value instead of a given -- verified empirically by comparing the
// clicked cell's fill (#000 for a given, the entered-value blue otherwise).
export async function openWidePad (page) {
  if (!await clickIcon(page, 'DigitBox')) throw new Error('DigitBox icon not found')
  await page.waitForTimeout(300)
  if (!await clickText(page, 'Given digits')) throw new Error('"Given digits" element not found')
  await page.waitForTimeout(300)
}

// Enter `digit` into the already-selected cell as a GIVEN. 1-9 uses the
// keyboard hotkey; above 9 there is none, so this clicks the on-screen pad
// instead. Once the pad is open (openWidePad has run), the keyboard hotkeys
// address whichever of the pad's two screens is currently showing -- 1-9 on
// its first screen, 10-12 on its second, and pressing "2" while the second
// screen shows does nothing at all (verified empirically) -- so this
// pages to the right screen (the "..." button, Icon VerticalDots) before
// either a click or a keypress, whenever the pad is open. With no pad open
// (a cap <= 9 run, openWidePad never called) 1-9 just presses the key.
export async function enterDigit (page, digit) {
  const padOpen = await page.evaluate(() => !!document.querySelector('div.grid'))
  if (digit <= 9 && !padOpen) {
    await page.keyboard.press(String(digit))
    return
  }
  const shown = await page.evaluate(() =>
    [...document.querySelectorAll('div.grid button span')].map(s => s.textContent))
  if (!shown.includes(String(digit))) {
    const paged = await page.evaluate(() => {
      const btn = [...document.querySelectorAll('div.grid button')].find(b => b.querySelector('svg.Icon.VerticalDots'))
      if (!btn) return false
      btn.click()
      return true
    })
    if (!paged) throw new Error('digit pad pager (Icon VerticalDots) not found')
    await page.waitForTimeout(150)
  }
  if (digit <= 9) {
    await page.keyboard.press(String(digit))
    return
  }
  const clicked = await page.evaluate((d) => {
    const btn = [...document.querySelectorAll('div.grid button')].find(b => b.querySelector('span')?.textContent === d)
    if (!btn) return false
    btn.click()
    return true
  }, String(digit))
  if (!clicked) throw new Error(`digit pad button "${digit}" not found`)
}

// How long solveLogically waits for the app's logic pass to settle. The app's
// own solve limit is 300 s, so a pass that outlives this has stalled, not
// merely taken a while.
const LOGIC_SETTLE_TIMEOUT_MS = 300000

// Run the app's own logical solver to its fixpoint: the state a player reaches
// before any search. `AutoStep` is the run-to-fixpoint button, not `SingleStep`
// (one step) beside it. Settled means the "Stop solving" button has been gone
// for three consecutive samples 500 ms apart. The board is no signal: the pass
// can run for minutes with no board change (fillomino 1-29 stopped changing at
// 33.7 s and was still running at 90 s and at 300 s, #881). The button's text
// gains a "(Esc)" hotkey hint once a key is pressed or the mouse moves, so it
// is matched by its prefix. A pass that can end before the first sample leaves
// no sighting to require. Throws when the pass has not settled in time, so a
// run never times a half-finished logic pass. `now` is the clock, a parameter
// for the test's stub page.
export async function solveLogically (page, { now = Date.now } = {}) {
  if (!await clickIcon(page, 'AutoStep')) throw new Error('logical solver not found: Icon AutoStep')
  const deadline = now() + LOGIC_SETTLE_TIMEOUT_MS
  const stopShown = () => page.evaluate(() =>
    [...document.querySelectorAll('button')].some(b => /^Stop solving\b/.test(b.textContent.replace(/\s+/g, ' ').trim())))
  let gone = 0
  while (gone < 3) {
    if (now() > deadline) {
      throw new Error(`logical solver did not settle within ${LOGIC_SETTLE_TIMEOUT_MS}ms`)
    }
    await page.waitForTimeout(500)
    gone = await stopShown() ? 0 : gone + 1
  }
}
