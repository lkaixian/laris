// Offline shell only. It keeps the app's own page and its built files, never anything from the API: no business data is stored on the device.
const CACHE = 'laris-shell-v1'
const STATIC = /^\/(assets|fonts|brand)\//

self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.add('/')).then(() => self.skipWaiting())) })
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())) })

// Anything not matched here (every /api and /webhooks call, every request carrying a sign-in) goes to the network untouched.
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url)
  if (r.method !== 'GET' || u.origin !== self.location.origin || r.headers.has('authorization')) return
  const keep = res => { if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(r.mode === 'navigate' ? '/' : r, copy)) } return res }
  if (r.mode === 'navigate' && u.pathname === '/') e.respondWith(fetch(r).then(keep).catch(() => caches.match('/')))
  else if (STATIC.test(u.pathname)) e.respondWith(caches.match(r).then(hit => hit || fetch(r).then(keep)))
})

// Phone alerts (src/push.py). The text arrives already free of prices and phone numbers; nothing is stored, and a tap opens a screen of this site only.
self.addEventListener('push', e => {
  let d = {}
  try { d = e.data ? e.data.json() : {} } catch { d = {} }
  e.waitUntil(self.registration.showNotification(String(d.title || 'LARIS').slice(0, 60), { body: String(d.body || '').slice(0, 120), tag: String(d.tag || 'laris'), data: { url: String(d.url || '/#/') } }))
})
self.addEventListener('notificationclick', e => {
  e.notification.close()
  const to = new URL(e.notification.data && e.notification.data.url || '/#/', self.location.origin)
  const url = to.origin === self.location.origin ? to.href : self.location.origin + '/'
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(ws => {
    const w = ws.find(x => x.url.startsWith(self.location.origin))
    return w ? w.focus().then(() => w.navigate ? w.navigate(url) : undefined) : self.clients.openWindow(url)
  }))
})
