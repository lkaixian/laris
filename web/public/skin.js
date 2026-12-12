// The server pages (/status, /privacy, ...) follow the background and panel tint saved in Settings (web/src/skin.ts). Styles: src/sitepage.py.
try { for (const k of ['bg', 'glass']) { const v = localStorage.getItem('laris.' + k); if (v) document.documentElement.dataset[k] = v } } catch {}
