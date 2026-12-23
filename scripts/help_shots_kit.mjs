// Browser helpers for scripts/help_shots.mjs.
import { mkdirSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { launch } from './cdp.mjs'

const BASE = process.env.BASE || 'http://127.0.0.1:5151/', OUT = process.env.OUT || 'web/public/help', PASSWORD = 'sample-pictures-2026'
const only = process.argv.slice(2), want = g => !only.length || only.includes(g)
const W = 660, H = 380, made = {}, failed = []
mkdirSync(OUT, { recursive: true })
const HIDE = `.bot,.lp-toast,.toast,.hello,[data-testid=hello]{display:none!important} #main[data-shell]>:not(.glass-stage){display:none!important} *{animation:none!important;transition:none!important;caret-color:transparent!important}`
const wait = (b, ms) => b.eval(`new Promise(r => setTimeout(r, ${ms}))`)

async function open(width = 1100, height = 900, port = 9395) {
  const b = await launch({ width, height, port })
  await b.goto(BASE + '#/login')
  await b.waitFor(`!!document.querySelector('form')`, 15000)
  return b
}
const css = b => b.eval(`(() => { let s = document.getElementById('hs'); if (!s) { s = document.createElement('style'); s.id = 'hs'; document.head.append(s) } s.textContent = ${JSON.stringify(HIDE)};
  [...document.querySelectorAll('button')].filter(x => ['Ask me later', 'Not now'].includes(x.innerText.trim())).forEach(x => x.click()) })()`)
async function go(b, route, ms = 1100) { await b.eval(`location.hash = '#/${route}'`); await wait(b, ms); await css(b); await wait(b, 150) }
async function signIn(b, who = 'demo.owner') { await b.type('Email or username', who); await b.type('Password', PASSWORD); await b.click('Sign in', 'form button'); await b.waitFor(`!!document.querySelector('#main[data-shell]')`, 15000); await wait(b, 900); await css(b) }

/** name: file. at: [css selector, words it holds, wider part to ring]; of the visible matches, the one with the fewest other words gets the ring. */
async function shot(b, name, at, { w = W, h = H, up = 0 } = {}) {
  try {
    await css(b)
    const r = await b.eval(`(async () => {
      const [sel, text, around] = ${JSON.stringify(at)}, words = x => (x.innerText || x.value || x.getAttribute('aria-label') || '').trim()
      const seen = [...document.querySelectorAll(sel)].filter(x => x.getClientRects().length && (text || x.id || x.offsetHeight === undefined || x.offsetHeight > 24) && (!text || words(x).includes(text) || (x.getAttribute('aria-label') ?? '').includes(text)))
      let e = seen.sort((a, c) => words(a).length - words(c).length)[0]
      if (!e) throw new Error('not found: ' + sel + ' ' + text)
      if (around) e = e.closest(around)
      e.scrollIntoView({ block: 'center', behavior: 'instant' }); await new Promise(r => setTimeout(r, 500))
      const q = e.getBoundingClientRect(), d = document.createElement('div'); d.id = 'hsr'
      d.style.cssText = 'position:fixed;z-index:2147483647;pointer-events:none;border:4px solid #d9480f;border-radius:14px;box-shadow:0 0 0 3px #fff;left:' + (q.left - 8) + 'px;top:' + (q.top - 8) + 'px;width:' + (q.width + 16) + 'px;height:' + (q.height + 16) + 'px'
      document.body.append(d)
      const m = (e.closest('dialog,[role=dialog]') ?? document.querySelector('#main .glass-stage') ?? document.body).getBoundingClientRect()
      return { x: q.left + q.width / 2, y: q.top + q.height / 2, left: Math.max(0, Math.min(m.left, q.left - 24)), right: Math.min(innerWidth, Math.max(m.right, q.right + 24)), sx: scrollX, sy: scrollY, vw: innerWidth, vh: innerHeight }
    })()`)
    const x = Math.max(0, Math.min(Math.max(r.left, Math.min(r.x - w / 2, r.right - w)), r.vw - w)), y = Math.max(0, Math.min(r.y - h / 2 + up, r.vh - h))
    writeFileSync(join(OUT, name + '.webp'), await b.clip({ x: x + r.sx, y: y + r.sy, width: w, height: h, scale: 1.5 }))
    made[name] = [w, h]
  } catch (e) { failed.push(name + ': ' + e.message.split('\n')[0]) } finally { await b.eval(`document.getElementById('hsr')?.remove()`) }
}
export { BASE, failed, go, made, only, open, OUT, shot, signIn, wait, want }
