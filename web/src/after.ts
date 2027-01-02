// Somebody who has to sign in first goes on to where they wanted to be: the Forum or LARIS Builder. Only these addresses of our own are kept or followed.
const OK = /^(#\/forum(\/(new|check|\d{1,18}))?|\/builder)$/
export const keepAfter = (to: string) => { try { if (OK.test(to)) sessionStorage.setItem('after', to) } catch { /* storage blocked: they land on Home */ } }
export const takeAfter = (): string | undefined => { try { const h = sessionStorage.getItem('after'); sessionStorage.removeItem('after'); return h && OK.test(h) ? h : undefined } catch { return undefined } }
