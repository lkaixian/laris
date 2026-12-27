// Tabs of one browser share a sign-in. It stays in sessionStorage, so it still ends when the last LARIS tab closes (a shared computer); a tab without one asks the
// open tabs over a BroadcastChannel, which only pages of this address can hear. The website pages do the same (public/skin.js).
export interface Kept { token: string; acct: string | null }
type Msg = { ask: true } | { give: Kept } | { out: string } | { busy: string }
interface Tab { kept: () => Kept | null; take: (k: Kept) => void; out: () => void; seen?: () => void }

export function answer(m: Msg, tab: Tab, say: (m: Msg) => void) {
  const k = tab.kept()
  if ('ask' in m) { if (k) say({ give: k }) }
  else if ('give' in m) { if (!k) tab.take(m.give) }
  else if (!k) return
  else if ('out' in m) { if (m.out === k.token) tab.out() }  // another account in this tab stays
  else if (m.busy === k.token) tab.seen?.()
}

const HINT = 'laris.in'  // "some tab is signed in, or was": without it nobody is asked, so a visitor's first page never waits
const hint = () => { try { return localStorage.getItem(HINT) === '1' } catch { return false } }
const remember = () => { try { localStorage.setItem(HINT, '1') } catch { /* storage blocked */ } }
const ch = typeof window !== 'undefined' && typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('laris') : undefined
const say = (m: Msg) => ch?.postMessage(m)

export const tellIn = (k: Kept) => { remember(); say({ give: k }) }
export const tellOut = (token: string) => { try { localStorage.removeItem(HINT) } catch { /* storage blocked */ } say({ out: token }) }
export const tellBusy = (token: string) => say({ busy: token })

export const listen = (tab: Tab) => { ch?.addEventListener('message', e => { answer(e.data as Msg, tab, say); if (tab.kept()) remember() }) }

/** Before the first page: the sign-in of another tab, if one answers within a moment. A later answer still signs this tab in. */
export function askTabs(have: () => boolean): Promise<void> {
  if (!ch || have() || !hint()) return Promise.resolve()
  return new Promise(done => {
    const end = () => { clearTimeout(timer); ch.removeEventListener('message', heard); done() }
    const heard = () => { if (have()) end() }
    const timer = setTimeout(end, 300)
    ch.addEventListener('message', heard)
    say({ ask: true })
  })
}
