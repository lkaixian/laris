// The code of a LARIS Enterprise setup that waits for this person (Installer.tsx), kept while they sign in or register: that can take several pages, or an email.
const K = 'installer.code', HALF_HOUR = 30 * 60_000
export const codeIn = (hash: string) => (/^#\/installer\?(?:.*&)?code=([A-Za-z-]{8,9})/.exec(hash)?.[1] ?? '').toUpperCase()
export const keepCode = (code: string) => { try { if (code) localStorage.setItem(K, JSON.stringify({ code, at: Date.now() })); else localStorage.removeItem(K) } catch { /* storage blocked: the person opens the page again from the setup */ } }
export const keptCode = (): string => { try { const v = JSON.parse(localStorage.getItem(K) ?? '') as { code: string; at: number }; return Date.now() - v.at < HALF_HOUR ? v.code : '' } catch { return '' } }
