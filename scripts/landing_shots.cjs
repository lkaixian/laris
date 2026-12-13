// Remakes web/public/shots/*.webp, the "real screen, sample data" pictures on the homepage, with one recipe so every picture has the same scale:
// the app in a 1440x900 window (the backdrop looks as it does on a real screen), the page panel cropped with the same 24 px margin on the left, right
// and above the page title (or the named section), 16:10, saved 960x600 WebP. Banners above the page are hidden.
// Run against a local server with the synthetic demo data (DEMO_MODE=1 JSSEZ_OPPORTUNITIES=1, db/johor_demo.sql):  NODE_PATH=$(npm root -g) node scripts/landing_shots.cjs http://localhost:8055
// Needs Playwright with Chromium installed globally (not a project dependency).
const { chromium } = require('playwright')
const path = require('path')
const base = process.argv[2] || 'http://localhost:8055'
const out = path.join(__dirname, '..', 'web', 'public', 'shots')
// name: [route, element the crop starts at (default: the page title), document number to open from the quotes list]
const SHOTS = {
  approvals: ['approvals'], catalog: ['catalog'], chat: ['inbox'], customers: ['contacts'], delivery: ['customers'],
  esg: ['readiness', 'section:has(> h2:text-is("ESG starter report")), section:has(h2:text-is("ESG starter report"))'],
  followups: ['followups'], government: ['government'], jobs: ['jobs'], money: ['receivables'], opportunities: ['opportunities'],
  pricing: ['settings/pricing'], privacy: ['privacy'], readiness: ['readiness'], reports: ['reports'],
  sgd: ['tracker', null, 'DEMO-QT-SGD'], stock: ['stock'], suppliers: ['suppliers'], team: ['team'],
}
;(async () => {
  const b = await chromium.launch()
  const p = await b.newPage({ viewport: { width: 1440, height: 900 } })
  await p.goto(base + '/#/home', { waitUntil: 'networkidle' })
  // no floating helper, banners or toasts in the pictures
  const hide = '.bot,.lp-toast,.toast,[role="status"]{visibility:hidden!important} #main[data-shell]>:not(.glass-stage){display:none!important} header.glass-pane{visibility:hidden!important}'
  for (const [name, [route, start, click]] of Object.entries(SHOTS)) {
    const list = click && p.waitForResponse(r => /\/api\/tracker(\?|$)/.test(r.url()))
    await p.goto(base + '/#/' + route, { waitUntil: 'networkidle' })
    if (click) {  // open that document's page: its id comes from the list the quotes page just loaded
      const find = o => o && typeof o === 'object' ? (o.doc_no === click ? o.id : Object.values(o).map(find).find(Boolean)) : undefined
      const id = find(await (await list).json())
      await p.goto(base + '/#/doc/' + id, { waitUntil: 'networkidle' })
    }
    await p.addStyleTag({ content: hide })
    await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(2500)  // page transitions finish
    const top = start ? p.locator(start).first() : p.locator('#main h1').first()
    await top.scrollIntoViewIfNeeded()
    const y0 = await top.evaluate(e => { const r = e.getBoundingClientRect(); window.scrollBy(0, r.top - 90); return 0 })
    await p.waitForTimeout(600)
    const clip = await p.evaluate(sel => {
      const G = 24, m = (document.querySelector('#main .glass-stage') || document.getElementById('main')).getBoundingClientRect()
      const t = (sel ? document.querySelector(sel) : document.querySelector('#main h1')).getBoundingClientRect()
      const w = m.width + 2 * G
      return { x: m.left - G, y: Math.max(0, t.top - G), width: w, height: Math.round(w * 0.625) }
    }, start && start.split(',')[0].replace(/:text-is\("[^"]*"\)/, '')).catch(() => null)
    const png = await p.screenshot({ clip: clip ?? { x: 258, y: 99, width: 1165, height: 728 } })
    const webp = await p.evaluate(async b64 => {
      const img = new Image(); img.src = 'data:image/png;base64,' + b64; await img.decode()
      const c = Object.assign(document.createElement('canvas'), { width: 960, height: 600 })
      c.getContext('2d').drawImage(img, 0, 0, 960, 600)
      return c.toDataURL('image/webp', 0.86).split(',')[1]
    }, png.toString('base64'))
    require('fs').writeFileSync(path.join(out, name + '.webp'), Buffer.from(webp, 'base64'))
    console.log(name, y0 === 0 ? 'ok' : '')
  }
  await b.close()
})()
