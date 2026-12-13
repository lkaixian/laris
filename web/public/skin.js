// The server pages (/status, /privacy, ...) follow the background and panel tint saved in Settings (web/src/skin.ts). Styles: src/sitepage.py.
try { for (const k of ['bg', 'glass']) { const v = localStorage.getItem('laris.' + k); if (v) document.documentElement.dataset[k] = v } } catch {}
// light look on a weak computer unless chosen otherwise (web/src/skin.ts)
try { const l = localStorage.getItem('laris.lite'); if (l === '1' || (l === null && ((navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4))) document.documentElement.dataset.lite = '' } catch {}
