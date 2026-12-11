import { lazy } from 'react'
import type { ComponentType, LazyExoticComponent } from 'react'

// Views are separate files in the build (React.lazy). After a redeploy an open tab asks for files that are gone: reload the page once to get
// the new ones. A second failure within a minute is not a redeploy, so it goes to the error boundary instead of reloading in a loop.
const KEY = 'laris.chunk.reload'
export const mayReload = (last: string | null, now: number, online: boolean) => online && !(now - Number(last) < 60_000)

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type View = ComponentType<any>
export function lazyNamed<M extends Record<K, View>, K extends keyof M & string>(load: () => Promise<M>, name: K) {
  return lazy<View>(() => load().then(m => ({ default: m[name] }), (e: unknown) => {
    try {
      if (mayReload(sessionStorage.getItem(KEY), Date.now(), navigator.onLine)) {
        sessionStorage.setItem(KEY, String(Date.now()))
        location.reload()
        return new Promise<never>(() => undefined)
      }
    } catch { /* storage blocked: no automatic reload, the error page has a button */ }
    throw Object.assign(e instanceof Error ? e : new Error(String(e)), { chunk: true })
  })) as unknown as LazyExoticComponent<M[K]>
}
