// The server pages (/status, /privacy, ...) follow the background and panel tint saved in Settings (web/src/skin.ts). Styles: src/sitepage.py.
try { for (const k of ['bg', 'glass']) { const v = localStorage.getItem('laris.' + k); if (v) document.documentElement.dataset[k] = v } } catch {}
// light look on a weak computer unless chosen otherwise (web/src/skin.ts)
try { const l = localStorage.getItem('laris.lite'); if (l === '1' || (l === null && ((navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4))) document.documentElement.dataset.lite = '' } catch {}
// Signed in on this tab (web/src/api.ts getToken): the way back into LARIS instead of "Sign in", as in web/src/SiteChrome.tsx. The server cannot see the session, so it always writes "Sign in".
addEventListener('DOMContentLoaded', () => {
  try {
    if (!sessionStorage.getItem('token')) return
    const who = (sessionStorage.getItem('acct') || 'A')[0].toUpperCase()
    for (const a of document.querySelectorAll('a[href="/#/login"]')) {
      if (a.closest('footer')) { a.remove(); continue }
      const dot = document.createElement('span')
      dot.className = 'who'; dot.textContent = who; dot.ariaHidden = 'true'
      a.href = '/#/home'; a.replaceChildren(dot, 'Open LARIS')
    }
  } catch {}
})
