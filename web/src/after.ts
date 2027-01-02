// Somebody who signs in from the Forum goes back to where they wanted to write. Only our own forum addresses are kept or followed.
const OK = /^#\/forum(\/(new|check|\d{1,18}))?$/
export const keepForum = (hash: string) => { try { if (OK.test(hash)) sessionStorage.setItem('after', hash) } catch { /* storage blocked: they land on Home */ } }
export const backToForum = (): string | undefined => { try { const h = sessionStorage.getItem('after'); sessionStorage.removeItem('after'); return h && OK.test(h) ? h : undefined } catch { return undefined } }
