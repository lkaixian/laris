import assert from 'node:assert'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'

test('the service worker answers only for the shell and built files, never the API or a signed-in request', () => {
  const on: Record<string, (e: unknown) => void> = {}
  const self = { addEventListener: (k: string, f: (e: unknown) => void) => { on[k] = f }, location: { origin: 'https://x.test' } }
  const none = new Promise(() => undefined)
  new Function('self', 'caches', 'fetch', readFileSync(new URL('../public/sw.js', import.meta.url), 'utf8'))(self, { match: () => none, open: () => none }, () => none)
  const handled = (path: string, o: { mode?: string; method?: string; auth?: boolean } = {}) => {
    let yes = false
    on.fetch({ request: { url: new URL(path, 'https://x.test').href, method: o.method ?? 'GET', mode: o.mode ?? 'cors', headers: { has: () => !!o.auth } }, respondWith: () => { yes = true } })
    return yes
  }
  assert.ok(handled('/', { mode: 'navigate' }) && handled('/assets/index-abc.js') && handled('/brand/laris-mark.png'))
  for (const p of ['/api/me', '/api/documents/1/pdf', '/webhooks/telegram', '/status', '/health']) assert.ok(!handled(p) && !handled(p, { mode: 'navigate' }), p)
  assert.ok(!handled('/assets/a.js', { auth: true }) && !handled('/assets/a.js', { method: 'POST' }) && !handled('https://other.test/assets/a.js'))
})

test('push alerts show only short text and a tap opens this site, never another', async () => {
  const on: Record<string, (e: unknown) => void> = {}
  const shown: unknown[][] = []; const opened: string[] = []
  const self = {
    addEventListener: (k: string, f: (e: unknown) => void) => { on[k] = f }, location: { origin: 'https://x.test' },
    registration: { showNotification: (...a: unknown[]) => { shown.push(a); return Promise.resolve() } },
    clients: { matchAll: () => Promise.resolve([]), openWindow: (u: string) => { opened.push(u); return Promise.resolve() } },
  }
  const none = new Promise(() => undefined)
  new Function('self', 'caches', 'fetch', readFileSync(new URL('../public/sw.js', import.meta.url), 'utf8'))(self, { match: () => none, open: () => none }, () => none)
  const wait: Promise<unknown>[] = []
  on.push({ data: { json: () => ({ title: 'New enquiry', body: 'From Aisyah', url: '/#/inbox', tag: 'enquiry' }) }, waitUntil: (p: Promise<unknown>) => wait.push(p) })
  on.push({ data: { json: () => { throw new Error('not json') } }, waitUntil: (p: Promise<unknown>) => wait.push(p) })
  await Promise.all(wait)
  assert.deepStrictEqual(shown[0], ['New enquiry', { body: 'From Aisyah', tag: 'enquiry', data: { url: '/#/inbox' } }])
  assert.strictEqual(shown[1][0], 'LARIS')
  const click = async (url: string) => { const w: Promise<unknown>[] = []; on.notificationclick({ notification: { close: () => undefined, data: { url } }, waitUntil: (p: Promise<unknown>) => w.push(p) }); await Promise.all(w) }
  await click('/#/inbox'); await click('https://evil.test/phish')
  assert.deepStrictEqual(opened, ['https://x.test/#/inbox', 'https://x.test/'])
})
