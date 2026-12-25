// The one page that talks to Google and Firebase (/google.html). It is separate from the app on purpose: Firebase's sign-in window needs
// a looser Content-Security-Policy (a script from apis.google.com), and the server gives it only to this page, which holds no business data.
//   ?mode=token            opened by the app in a small window: signs in, posts the Firebase ID token back to the app (same site only) and closes
//   ?mode=device&code=ABCD  opened by the LARIS Desktop app: signs in and approves the code; the desktop collects the session itself
import { initializeApp, getApps } from '@firebase/app'
import { getAuth, GoogleAuthProvider, signInWithPopup, signOut } from '@firebase/auth'

type Text = { en: string; ms: string; zh: string; ta: string }
const W: Record<string, Text> = {
  h: { en: 'Sign in with Google', ms: 'Log masuk dengan Google', zh: '使用 Google 登录', ta: 'Google மூலம் உள்நுழைக' },
  hd: { en: 'Sign in to LARIS Desktop with Google', ms: 'Log masuk ke LARIS Desktop dengan Google', zh: '用 Google 登录 LARIS Desktop', ta: 'Google மூலம் LARIS Desktopபில் உள்நுழைக' },
  lead: { en: 'Only works for an account you linked to Google under Account.', ms: 'Hanya berfungsi untuk akaun yang anda pautkan dengan Google di bawah Akaun.', zh: '仅适用于您在“账户”中已关联 Google 的账户。', ta: 'கணக்கு பக்கத்தில் Google உடன் இணைத்த கணக்குக்கு மட்டுமே வேலை செய்யும்.' },
  leadd: { en: 'Check that this code is the one shown in the desktop app, then continue with Google.', ms: 'Semak kod ini sama dengan yang dipaparkan dalam aplikasi desktop, kemudian teruskan dengan Google.', zh: '请确认此代码与桌面应用上显示的一致，然后继续使用 Google。', ta: 'இந்த குறியீடு டெஸ்க்டாப் செயலியில் காட்டப்பட்டதே என்பதை சரிபார்த்து, Google மூலம் தொடரவும்.' },
  go: { en: 'Continue with Google', ms: 'Teruskan dengan Google', zh: '继续使用 Google', ta: 'Google மூலம் தொடரவும்' },
  wait: { en: 'Please wait...', ms: 'Sila tunggu...', zh: '请稍候...', ta: 'காத்திருக்கவும்...' },
  done: { en: 'Done. Go back to the LARIS Desktop app: it signs you in. You can close this tab.', ms: 'Selesai. Kembali ke aplikasi LARIS Desktop: ia akan melog masuk anda. Anda boleh menutup tab ini.', zh: '完成。请回到 LARIS Desktop 应用，它会自动为您登录。可以关闭此标签页。', ta: 'முடிந்தது. LARIS Desktop செயலிக்குத் திரும்புங்கள்: அது உங்களை உள்நுழைக்கும். இந்த தாவலை மூடலாம்.' },
  fail: { en: 'Could not finish the sign-in. Try again.', ms: 'Tidak dapat melengkapkan log masuk. Cuba lagi.', zh: '无法完成登录，请重试。', ta: 'உள்நுழைவை முடிக்க முடியவில்லை. மீண்டும் முயலவும்.' },
  off: { en: 'Google sign-in is not switched on for this server.', ms: 'Log masuk Google tidak dihidupkan untuk pelayan ini.', zh: '此服务器未开启 Google 登录。', ta: 'இந்த சர்வரில் Google உள்நுழைவு இயக்கப்படவில்லை.' },
  nocode: { en: 'This page needs the code from the desktop app. Start from the sign-in screen of the app.', ms: 'Halaman ini memerlukan kod daripada aplikasi desktop. Mulakan dari skrin log masuk aplikasi.', zh: '此页面需要桌面应用中的代码。请从应用的登录画面开始。', ta: 'இந்தப் பக்கத்திற்கு டெஸ்க்டாப் செயலியின் குறியீடு தேவை. செயலியின் உள்நுழைவுத் திரையிலிருந்து தொடங்கவும்.' },
}
const stored = (() => { try { return localStorage.getItem('laris.lang') } catch { return null } })()
const lang = (['en', 'ms', 'zh', 'ta'].includes(stored ?? '') ? stored : (navigator.language || 'en').slice(0, 2)) as keyof Text
const tx = (k: string) => (W[k][lang] ?? W[k].en)

const q = new URLSearchParams(location.search)
const device = q.get('mode') === 'device'
const code = (q.get('code') ?? '').toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 12)
const app = document.getElementById('app') as HTMLElement
document.documentElement.lang = lang

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text = '', cls = '') => { const e = document.createElement(tag); e.textContent = text; if (cls) e.className = cls; return e }

function show(...nodes: HTMLElement[]) { app.replaceChildren(...nodes) }

async function config(): Promise<{ enabled: boolean; web: Record<string, string> }> {
  try { const r = await fetch('/api/auth/google'); return await r.json() } catch { return { enabled: false, web: {} } }
}

async function idToken(web: Record<string, string>): Promise<string> {
  const auth = getAuth(getApps()[0] ?? initializeApp(web))
  const provider = new GoogleAuthProvider()
  provider.setCustomParameters({ prompt: 'select_account' })
  const { user } = await signInWithPopup(auth, provider)
  const token = await user.getIdToken()
  await signOut(auth)  // LARIS keeps its own session; Firebase's is not needed
  return token
}

async function main() {
  const cfg = await config()
  const h = el('h1', tx(device ? 'hd' : 'h'))
  if (!cfg.enabled) return show(h, el('p', tx('off'), 'warn'))
  if (device && !code) return show(h, el('p', tx('nocode'), 'warn'))
  const msg = el('p', '', 'warn'); msg.setAttribute('role', 'alert')
  const btn = el('button', tx('go')); btn.type = 'button'
  const nodes = [h, el('p', tx(device ? 'leadd' : 'lead'))]
  if (device) nodes.push(el('p', `${code.slice(0, 4)} ${code.slice(4)}`, 'code'))
  show(...nodes, msg, btn)
  btn.focus()
  btn.onclick = async () => {
    btn.disabled = true; btn.textContent = tx('wait'); msg.textContent = ''
    try {
      const token = await idToken(cfg.web)
      if (device) {
        const r = await fetch('/api/login/google/device/approve', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code, id_token: token }) })
        const body = await r.json().catch(() => ({}))
        if (!r.ok) throw new Error(body?.error?.message ?? tx('fail'))
        return show(h, el('p', tx('done')))
      }
      if (!window.opener) throw new Error(tx('fail'))
      window.opener.postMessage({ type: 'laris-google', token }, location.origin)  // same site only
      window.close()
    } catch (e) {
      const c = (e as { code?: string }).code ?? ''
      btn.disabled = false; btn.textContent = tx('go')
      if (c !== 'auth/popup-closed-by-user' && c !== 'auth/cancelled-popup-request') msg.textContent = c.startsWith('auth/') ? `${tx('fail')} (${c})` : ((e as Error).message || tx('fail'))
    }
  }
}
void main()
