import { publicApi } from './api'

// Sign in with Google through Firebase (server: src/api/google_auth.py). The app never loads Firebase: it opens /google.html in a small
// window (a page with its own, looser security policy that holds no business data) and receives the Firebase ID token from it.
export interface GoogleConfig { enabled: boolean }

/** Shown beside the greyed button while the server has Google sign-in switched off. */
export const GOOGLE_OFF = { en: 'Not available yet. Sign in with your password for now.', ms: 'Belum tersedia. Log masuk dengan kata laluan anda buat masa ini.', zh: '暂未开放。请先使用密码登录。', ta: 'இன்னும் கிடைக்கவில்லை. இப்போதைக்கு உங்கள் கடவுச்சொல்லால் உள்நுழையவும்.' }

let cached: Promise<GoogleConfig> | undefined
export const googleConfig = (): Promise<GoogleConfig> => (cached ??= publicApi<GoogleConfig>('GET', '/auth/google').catch(() => ({ enabled: false })))

export class GoogleCancelled extends Error {}

/** Call straight from a click (browsers block a window opened later). Resolves with the ID token; rejects with GoogleCancelled if the window is closed first. */
export const googleToken = () => smallWindow('/google.html?mode=token', 'laris-google', d => typeof d.token === 'string').then(d => d.token as string)

/** One of our own pages in a small window, and the one message it sends back. */
export function smallWindow(url: string, name: string, good: (d: Record<string, unknown>) => boolean): Promise<Record<string, unknown>> {
  const win = window.open(url, name, 'popup,width=520,height=700')
  if (!win) return Promise.reject(new Error('The browser blocked the sign-in window. Allow pop-ups for this site and try again.'))
  return new Promise((resolve, reject) => {
    const done = (fn: () => void) => { clearInterval(watch); removeEventListener('message', on); fn() }
    const on = (e: MessageEvent) => {
      const d = e.data as Record<string, unknown> | null
      if (e.origin === location.origin && e.source === win && d?.type === name && good(d)) done(() => resolve(d))
    }
    const watch = setInterval(() => { if (win.closed) done(() => reject(new GoogleCancelled())) }, 500)
    addEventListener('message', on)
  })
}
