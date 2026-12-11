// Practice mode: the app runs on the built-in sample data (mock.ts) instead of the server, so it can never mix with real records.
// The switch is per tab. While it is on, window.fetch refuses every API call, so even code that skips api() cannot reach real data.
const KEY = 'laris.sandbox'
export const sandboxOn = (): boolean => { try { return sessionStorage.getItem(KEY) === '1' } catch { return false } }
export const toServer = (url: string): boolean => /^\/(api|webhooks)(\/|\?|$)/.test(new URL(url, 'http://x').pathname)

export function guardFetch(w: { fetch: typeof fetch }) {
  const real = w.fetch
  w.fetch = (input, init) => (toServer(input instanceof Request ? input.url : String(input)) ? Promise.reject(new Error('Practice mode: nothing is sent to the server.')) : real(input, init))
}

// A full reload both ways, so nothing read in one mode is still on screen in the other.
export function setSandbox(on: boolean) {
  try { if (on) sessionStorage.setItem(KEY, '1'); else sessionStorage.removeItem(KEY) } catch { return }
  location.hash = '#/home'
  location.reload()
}
