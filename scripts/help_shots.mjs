// Remakes web/public/help/*.webp: for a step of a Support or Help guide, the real screen with a ring round the control the step names.
//   python scripts/help_shots_server.py          (one window: throwaway sample data)
//   node scripts/help_shots.mjs [guide id ...]   (another: all pictures, or only those guides)
// Names are <guide id>-<block>-<step>.webp; web/src/help/figures.ts lists them with their descriptions. English screens. Build web/dist first.
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { BASE, failed, OUT, go, made, only, open, shot, signIn, wait, want } from './help_shots_kit.mjs'

const S = 'button,a,summary,[role=tab]'
const tab = async (b, name) => { await go(b, 'settings', 900); const at = `[...document.querySelectorAll('main button,main [role=tab],main a')].find(x => x.innerText.trim() === '${name}')`; await b.waitFor('!!' + at, 15000); await b.eval(at + '.click()'); await wait(b, 900) }
const upload = (b, sel, bytes, name, type) => b.eval(`(() => { const i = document.querySelector(${JSON.stringify(sel)}), d = new DataTransfer(); d.items.add(new File([Uint8Array.from(atob('${Buffer.from(bytes).toString('base64')}'), c => c.charCodeAt(0))], '${name}', { type: '${type}' })); i.files = d.files; i.dispatchEvent(new Event('change', { bubbles: true })) })()`)
const guard = async (name, f) => { try { await f() } catch (e) { failed.push(name + ' (steps): ' + e.message.split('\n')[0]) } }

async function signedOut() {
  const b = await open(1100, 900, 9401)
  if (want('create-an-account')) await guard('create-an-account', async () => {
    await shot(b, 'create-an-account-0-0', [S, 'Create a business account'])
    await b.eval(`location.hash = '#/register'`); await wait(b, 900)
    await b.type('Business name', 'Kedai Contoh'); await shot(b, 'create-an-account-0-1', [S, 'Check availability'])
    await b.click('Check availability'); await wait(b, 900)
    await b.eval(`[...document.querySelectorAll('button')].find(x => /^(Continue|Next)/.test(x.innerText.trim()))?.click()`); await wait(b, 600)
    await shot(b, 'create-an-account-0-2', ['input[type=password]', ''])
    await b.type('Your name', 'Aina'); await b.type('Email', 'aina@example.test'); await b.type('Password', 'sample-pictures-2026'); await b.type('Confirm password', 'sample-pictures-2026'); await b.eval(`document.querySelector('form input[type=checkbox]:not(:checked)')?.click()`)
    await b.eval(`document.querySelector('form').requestSubmit()`); await wait(b, 1800)
    await shot(b, 'create-an-account-0-3', ['input[autocomplete=one-time-code],input[inputmode=numeric]', ''])
  })
  if (want('scan-qr')) { await go(b, 'login', 900); await shot(b, 'scan-qr-1-1', [S, 'Scan with the LARIS app']) }
  if (want('sign-in-problems')) { await go(b, 'login', 900); await shot(b, 'sign-in-problems-0-0', [S, 'Forgot password']) }
  if (want('email-code-missing')) await guard('email-code-missing', async () => {
    await go(b, 'forgot', 900); await b.eval(`(() => { const i = document.querySelector('form input'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(i, 'owner@example.test'); i.dispatchEvent(new Event('input', { bubbles: true })); i.form.requestSubmit() })()`)
    await wait(b, 1500); await shot(b, 'email-code-missing-0-2', [S, 'new code'])
  })
  if (want('desktop-install')) { await b.goto(BASE + 'download'); await wait(b, 1500); await shot(b, 'desktop-install-0-0', ['a,button', 'Download']) }
  if (want('cannot-reach-laris')) { await b.goto(BASE + 'status'); await wait(b, 900); await shot(b, 'cannot-reach-laris-0-1', ['h1', ''], { w: 860 }) }
  await b.close()
}

async function settings() {
  const b = await open(1100, 900, 9402); await signIn(b)
  await tab(b, 'Business'); await shot(b, 'first-things-to-set-up-0-0', ['fieldset', 'Bank account for payments'], { w: 800 })
  await tab(b, 'Quotes'); await shot(b, 'first-things-to-set-up-0-1', ['label', 'Margin floor'], { w: 800 }); await shot(b, 'how-a-quote-is-priced-2-0', ['label', 'Margin floor'], { w: 800 })
  await tab(b, 'Channels'); await shot(b, 'first-things-to-set-up-0-3', ['h2', 'Your customer bot', 'section']); await shot(b, 'connect-customer-bot-0-0', ['h2', 'Your customer bot', 'section'])
  await shot(b, 'connect-customer-bot-0-2', ['label', 'Bot token'])
  await tab(b, 'Getting paid'); await wait(b, 900); await b.eval(`[...document.querySelectorAll('main summary')].find(x => x.innerText.includes('Add another QR'))?.click()`); await wait(b, 400); await shot(b, 'get-paid-by-qr-1-0', ['label', 'Picture of the QR'])
  await go(b, 'team'); await shot(b, 'invite-your-team-0-0', [S, 'Invite person'])
  await b.click('Invite person'); await wait(b, 700); await shot(b, 'invite-your-team-0-1', ['dialog,[role=dialog],form', 'mail'])
  await go(b, 'home', 500); await go(b, 'team')
  await b.eval(`[...document.querySelectorAll('main button')].find(x => x.textContent.includes('actions for SAMPLE Staff')).click()`); await wait(b, 500)
  await shot(b, 'invite-your-team-0-3', ['button,[role=menuitem]', 'Deactivate']); await shot(b, 'sign-in-problems-0-1', ['button,[role=menuitem]', 'Set a new password']); await shot(b, 'link-staff-telegram-0-0', ['main button', 'Link Telegram'])
  await go(b, 'roles'); await shot(b, 'roles-and-hidden-costs-3-0', [S, 'New role'])
  await go(b, 'account'); await b.waitFor(`[...document.querySelectorAll('main button')].some(x => /Change email|Add an email/.test(x.innerText))`, 15000); await shot(b, 'your-email-0-1', ['main button', 'email'])
  await shot(b, 'account-and-password-0-1', ['form', 'New password']); await shot(b, 'account-and-password-0-2', ['main button', 'Sign out']); await shot(b, 'lost-phone-0-3', ['main button', 'Sign out'])
  await shot(b, 'link-staff-telegram-0-2', [S, 'Link Telegram']); await shot(b, 'android-pair-1-0', [S, 'Pair a phone']); await shot(b, 'android-change-phone-0-0', [S, 'Pair a phone'])
  await shot(b, 'two-step-sign-in-1-2', [S, 'E-mail me a code'])
  await shot(b, 'two-step-sign-in-1-0', ['main button', 'Set up'])
  await go(b, 'api-access'); await shot(b, 'api-access-1-0', [S, 'Create key'])
  await go(b, 'ai-settings'); await shot(b, 'ai-guide-2-0', ['label', 'Guide only'])
  await b.close()
}

async function work() {
  const b = await open(1100, 900, 9403); await signIn(b)
  await go(b, 'jobs')
  await shot(b, 'keyboard-shortcuts-0-0', ['header button,header [role=search],button', 'Search or jump to'])
  const avatar = `[...document.querySelectorAll('header button')].filter(x => x.getAttribute('aria-haspopup') || x.getAttribute('aria-expanded')).pop()`
  await b.eval(`void (${avatar}.id = 'me-menu')`); await shot(b, 'account-and-password-0-0', ['#me-menu', ''])
  await b.eval(`${avatar}.click()`); await wait(b, 500); await shot(b, 'language-and-look-0-0', ['button,[role=menuitemradio],[role=menuitem]', 'Bahasa Melayu']); await shot(b, 'take-the-tour-0-0', ['button,a,[role=menuitem]', 'tour'])
  await guard('order', async () => {   // the sample quote, answered by the customer, becomes an order
    await go(b, 'tracker'); await shot(b, 'approve-send-export-quote-0-0', ['main a', 'SAMPLE-QT'])
    await b.eval(`[...document.querySelectorAll('main a')].find(x => x.innerText.includes('SAMPLE-QT')).click()`); await wait(b, 1500)
    await shot(b, 'approve-send-export-quote-1', [S, 'Export']); await shot(b, 'approve-send-export-quote-0-3', [S, 'Record customer accepted'])
    await b.click('Change this quote', S); await wait(b, 500); await b.click('Revise this quote', S); await wait(b, 700); await b.click('Save new version'); await wait(b, 1800)
    await shot(b, 'approve-send-export-quote-0-1', [S, 'Approve quote']); await b.click('Approve quote'); await wait(b, 1200)
    await shot(b, 'approve-send-export-quote-0-2', [S, 'Send quote to customer'])
    await go(b, 'jobs', 1500); await shot(b, 'jobs-board-1-1', ['main button,main a,main summary', 'Edit'])
    await go(b, 'customers', 1500); await b.eval(`[...document.querySelectorAll('main a[href^="#/deals/"]')].find(x => x.innerText.trim()).click()`); await wait(b, 1800); await b.click('Payment QR codes', 'summary'); await wait(b, 500); await b.click('Show pay QR'); await wait(b, 900)
    await shot(b, 'get-paid-by-qr-1-1', [S, 'Show pay QR']); await shot(b, 'get-paid-by-qr-1-2', ['figure img', ''])
    await shot(b, 'invoices-and-myinvois-1', ['h2', 'Next step', 'section'], { w: 830 })
  })
  await go(b, 'followups'); await shot(b, 'follow-ups-and-tracker-1-0', ['aside a,nav a', 'Follow-ups'])
  await go(b, 'jobs'); await shot(b, 'jobs-board-1-0', [S, 'Agenda']); await shot(b, 'jobs-board-1-2', [S, 'Overdue'])
  await go(b, 'alerts'); await shot(b, 'stale-costs-1-0', ['main h1', 'Cost changes'])
  await go(b, 'catalog'); await shot(b, 'ask-suppliers-and-catalog-3-0', [S, 'Upload photo'])
  if (want('online-shop')) await guard('online-shop', async () => {
    await go(b, 'online-shop', 1200); await shot(b, 'online-shop-0-1', [S, 'Make your website'])
    await b.goto(BASE + 'builder#/website'); await b.waitFor(`[...document.querySelectorAll('button')].some(x => x.innerText.trim() === 'Shop, three pages')`, 15000); await shot(b, 'online-shop-0-2', [S, 'Shop, three pages'])
    await b.click('Shop, three pages'); await wait(b, 900); await shot(b, 'online-shop-0-3', [S, 'Publish'])
    await b.click('Share'); await wait(b, 700); await shot(b, 'online-shop-0-4', ['dialog label', 'Customers can open the website']); await b.goto(BASE + '#/home'); await wait(b, 1500)
  })
  await go(b, 'tracker'); await shot(b, 'first-things-to-set-up-0-2', [S, 'Upload quote']); await shot(b, 'how-a-quote-is-priced-2-1', [S, 'Upload quote'])
  await b.close()
}

async function phone() {
  const b = await open(390, 780, 9404); await signIn(b)
  await go(b, 'jobs', 1500); await b.eval(`document.querySelector('header button').id = 'menu'; 0`); await shot(b, 'laris-on-a-phone-0-2', ['#menu', ''], { w: 390, h: 430 })
  await b.eval(`Object.defineProperty(navigator, 'userAgent', { value: 'Mozilla/5.0 (Linux; Android 15; K) Chrome/140.0 Mobile' }); 0`)
  await go(b, 'connect?key=' + 'a'.repeat(64)); await shot(b, 'android-sign-in-0-2', ['main button', 'Connect this phone'], { w: 390, h: 440, up: -60 })
  await b.close()
}
// The other android-* pictures come from the app on an emulator: scripts/help_shot_android.py, one at a time. They stay in pictures.ts as they are (PHONE below).
// The desktop app draws its own pictures: cd desktop; LARIS_SHOTS=<folder> cargo test shots -- --ignored. DESK=<folder> crops them here.
const DESK = { 'desktop-install-0-1': ['installer', 8, 8, 640, 424], 'desktop-install-0-3': ['login', 270, 90, 660, 550], 'desktop-first-steps-1-0': ['finder', 8, 8, 900, 540], 'desktop-first-steps-1-3': ['device', 8, 8, 900, 540],
  'desktop-lock-and-offline-0': ['lock', 270, 90, 660, 400], 'desktop-own-server-0-0': ['login', 270, 90, 660, 550], 'desktop-update-remove-0-0': ['installer-update', 8, 8, 640, 424], 'android-approve-0-0': ['approval', 270, 160, 660, 380] }
async function desktop() {
  if (!process.env.DESK) return
  const b = await open(1200, 800, 9405)
  for (const [name, [file, x, y, w, h]] of Object.entries(DESK)) await guard(name, async () => {
    if (!want(name.replace(/-\d(-\d)?$/, '')) || !existsSync(join(process.env.DESK, file + '.png'))) return
    const [iw, ih] = await b.eval(`(async () => { document.body.innerHTML = '<img style="position:absolute;left:0;top:0">'; const i = document.querySelector('img'); i.src = 'data:image/png;base64,${readFileSync(join(process.env.DESK, file + '.png')).toString('base64')}'; await i.decode(); scrollTo(0, 0); return [i.naturalWidth, i.naturalHeight] })()`)
    const cw = Math.min(w, iw - x), ch = Math.min(h, ih - y)
    writeFileSync(join(OUT, name + '.webp'), await b.clip({ x, y, width: cw, height: ch, scale: 1.5 })); made[name] = [cw, ch]
  })
  await b.close()
}
// One group per browser window, side by side.
await Promise.all([signedOut(), settings(), work(), phone(), desktop()].map(p => p.catch(e => failed.push(e.message.split('\n')[0]))))
const PHONE = [...readFileSync('web/src/help/pictures.ts', 'utf8').matchAll(/'((?:android|scan-qr)-[^']+)': \[(\d+),(\d+)\]/g)].filter(m => !made[m[1]] && existsSync(join(OUT, m[1] + '.webp')))
if (!only.length) for (const [, k, w, h] of PHONE) made[k] = [+w, +h]
if (!only.length) writeFileSync(process.env.LIST || 'web/src/help/pictures.ts', `// Written by scripts/help_shots.mjs: <guide>-<block>-<step> of each picture in web/public/help, with its size.\nexport const PICTURES: Record<string, [w: number, h: number]> = {\n${Object.keys(made).sort().map(k => `  '${k}': [${made[k]}],`).join('\n')}\n}\n`)
console.log(Object.keys(made).length, 'pictures')
if (failed.length) { console.log('FAILED\n' + failed.join('\n')); process.exitCode = 1 }
process.exit()
