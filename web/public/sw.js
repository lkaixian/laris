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
