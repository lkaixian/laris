// The server pages (/status, /privacy, ...) follow the background and panel tint saved in Settings (web/src/skin.ts). Styles: src/sitepage.py.
try { for (const k of ['bg', 'glass']) { const v = localStorage.getItem('laris.' + k); if (v) document.documentElement.dataset[k] = v } } catch {}
// The download pages in the language chosen in LARIS (web/src/i18n.ts) rather than the browser's; a language picked on the page itself (?lang=) wins.
try { const l = localStorage.getItem('laris.lang'), u = new URL(location); if (l && l !== document.documentElement.lang && /^\/download(\/android)?$/.test(u.pathname) && !u.searchParams.has('lang')) { u.searchParams.set('lang', l); location.replace(u) } } catch {}
// light look on a weak computer unless chosen otherwise (web/src/skin.ts)
try { const l = localStorage.getItem('laris.lite'); if (l === '1' || (l === null && ((navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4))) document.documentElement.dataset.lite = '' } catch {}
// Signed in (web/src/api.ts getToken): the way back into LARIS instead of "Sign in", as in web/src/SiteChrome.tsx. The server cannot see the session, so it always writes "Sign in".
// Not on this tab? Then another open one may be, and shares it (web/src/tabs.ts).
addEventListener('DOMContentLoaded', () => {
  // the Product and Community menus, as MenuButton in web/src/SiteChrome.tsx
  for (const box of document.querySelectorAll('.sc-prod')) {
    const press = box.querySelector('button'), set = on => { clearTimeout(box.wait); box.toggleAttribute('data-open', on); press.ariaExpanded = String(on) }
    box.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') set(true) })
    box.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') box.wait = setTimeout(set, 120, false) })
    box.addEventListener('focusout', e => { if (!box.contains(e.relatedTarget)) set(false) })
    box.addEventListener('keydown', e => { if (e.key === 'Escape') set(false) })
    press.addEventListener('click', e => { press.focus(); set(e.pointerType === 'mouse' || !box.hasAttribute('data-open')) })
  }
  const show = () => {
    const who = (sessionStorage.getItem('acct') || 'A')[0].toUpperCase()
    for (const a of document.querySelectorAll('.sc-bar a[href="/#/register"]')) a.remove()
    for (const a of document.querySelectorAll('a[href="/#/login"]')) {
      if (a.closest('footer')) { a.closest('li').remove(); continue }
      const dot = document.createElement('span')
      dot.className = 'who'; dot.textContent = who; dot.ariaHidden = 'true'
      a.href = '/#/home'; a.className = 'sc-cta'; a.replaceChildren(dot, 'Open LARIS')
    }
  }
  try {
    if (sessionStorage.getItem('token')) return show()
    if (localStorage.getItem('laris.in') !== '1') return
    const ch = new BroadcastChannel('laris')
    ch.onmessage = e => {
      const k = e.data.give
      if (!k) return
      ch.close()
      sessionStorage.setItem('token', k.token)
      if (k.acct) sessionStorage.setItem('acct', k.acct)
      show()
    }
    ch.postMessage({ ask: true })
  } catch {}
})
