// The one page that talks to Meta (/whatsapp.html), opened by Settings > Channels in a small window. Like google.html it is separate from the app on purpose:
// Meta's script needs a looser Content-Security-Policy, and the server gives it only to this page, which holds no business data and no session.
// It posts {code, waba_id, phone_number_id} back to the app (same site only) and closes. The code is useless without our app secret, which only the server has.
import type { Text } from './i18n'

const W: Record<string, Text> = {
  h: { en: 'Connect WhatsApp', ms: 'Sambungkan WhatsApp', zh: '连接 WhatsApp', ta: 'WhatsApp ஐ இணைக்கவும்' },
  lead: { en: 'Which number shall your customers write to? Meta opens its own window next, and asks you to sign in with Facebook.', ms: 'Nombor mana yang akan dihubungi pelanggan anda? Meta akan membuka tetingkapnya sendiri dan meminta anda log masuk dengan Facebook.', zh: '客户要发消息到哪个号码？接下来 Meta 会打开自己的窗口，请您用 Facebook 登录。', ta: 'உங்கள் வாடிக்கையாளர்கள் எந்த எண்ணுக்கு எழுத வேண்டும்? அடுத்து Meta தன் சாளரத்தைத் திறந்து, Facebook மூலம் உள்நுழையக் கேட்கும்.' },
  app: { en: 'The number I use in the WhatsApp Business app', ms: 'Nombor yang saya guna dalam aplikasi WhatsApp Business', zh: '我在 WhatsApp Business 应用中使用的号码', ta: 'நான் WhatsApp Business செயலியில் பயன்படுத்தும் எண்' },
  appd: { en: 'The app on your phone keeps working. From then on LARIS answers new messages from customers by itself, and you can write along.', ms: 'Aplikasi pada telefon anda terus berfungsi. Selepas itu LARIS menjawab mesej baharu pelanggan secara automatik, dan anda masih boleh menulis.', zh: '手机上的应用照常使用。此后 LARIS 会自动回复客户的新消息，您也可以同时回复。', ta: 'உங்கள் தொலைபேசியில் செயலி தொடர்ந்து இயங்கும். அதன்பின் LARIS வாடிக்கையாளர்களின் புதிய செய்திகளுக்குத் தானாகப் பதிலளிக்கும், நீங்களும் எழுதலாம்.' },
  other: { en: 'Another number', ms: 'Nombor lain', zh: '另一个号码', ta: 'வேறு எண்' },
  otherd: { en: 'A number that is not in use in WhatsApp. It must be able to receive a text message or a call once.', ms: 'Nombor yang tidak digunakan dalam WhatsApp. Ia mesti boleh menerima SMS atau panggilan sekali.', zh: '未在 WhatsApp 使用的号码，需能接收一次短信或电话。', ta: 'WhatsApp இல் பயன்பாட்டில் இல்லாத எண். அது ஒருமுறை SMS அல்லது அழைப்பைப் பெற முடிய வேண்டும்.' },
  wait: { en: 'Finish the steps in the window of Meta...', ms: 'Selesaikan langkah dalam tetingkap Meta...', zh: '请在 Meta 窗口中完成步骤...', ta: 'Meta சாளரத்தில் படிகளை முடிக்கவும்...' },
  fail: { en: 'Meta did not finish the connection. Try again.', ms: 'Meta tidak menyelesaikan sambungan. Cuba lagi.', zh: 'Meta 未完成连接，请重试。', ta: 'Meta இணைப்பை முடிக்கவில்லை. மீண்டும் முயலவும்.' },
  load: { en: 'The page of Meta could not be loaded. An ad blocker or tracking protection may stop it: switch it off for this page and try again.', ms: 'Halaman Meta tidak dapat dimuatkan. Penyekat iklan atau perlindungan penjejakan mungkin menghalangnya: matikannya untuk halaman ini dan cuba lagi.', zh: '无法加载 Meta 的页面。可能被广告拦截或跟踪保护阻止：请为此页面关闭后重试。', ta: 'Meta பக்கத்தை ஏற்ற முடியவில்லை. விளம்பரத் தடுப்பான் தடுத்திருக்கலாம்: இந்தப் பக்கத்திற்கு அதை அணைத்து மீண்டும் முயலவும்.' },
  off: { en: 'Connecting WhatsApp through LARIS is not switched on for this server.', ms: 'Menyambung WhatsApp melalui LARIS belum dihidupkan untuk pelayan ini.', zh: '此服务器未开启通过 LARIS 连接 WhatsApp。', ta: 'LARIS வழியாக WhatsApp ஐ இணைப்பது இந்தச் சேவையகத்தில் இயக்கப்படவில்லை.' },
}
interface FBLogin { authResponse?: { code?: string } | null }
interface FBSdk { init(o: object): void; login(cb: (r: FBLogin) => void, o: object): void }
declare global { interface Window { FB?: FBSdk; fbAsyncInit?: () => void } }

const stored = (() => { try { return localStorage.getItem('laris.lang') } catch { return null } })()
const lang = (['en', 'ms', 'zh', 'ta'].includes(stored ?? '') ? stored : (navigator.language || 'en').slice(0, 2)) as keyof Text
const tx = (k: string) => (W[k][lang] ?? W[k].en)
const app = document.getElementById('app') as HTMLElement
document.documentElement.lang = ['en', 'ms', 'zh', 'ta'].includes(lang) ? lang : 'en'
const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text = '', cls = '') => { const e = document.createElement(tag); e.textContent = text; if (cls) e.className = cls; return e }

const sdk = (app_id: string) => new Promise<FBSdk>((resolve, reject) => {
  window.fbAsyncInit = () => { window.FB!.init({ appId: app_id, autoLogAppEvents: false, xfbml: false, version: 'v27.0' }); resolve(window.FB!) }
  const s = document.createElement('script')
  s.src = 'https://connect.facebook.net/en_US/sdk.js'; s.async = true; s.crossOrigin = 'anonymous'; s.onerror = () => reject(new Error('load'))
  document.head.append(s)
  setTimeout(() => reject(new Error('load')), 20_000)
})

async function main() {
  const h = el('h1', tx('h'))
  const ids = await fetch('/api/whatsapp-signup').then(r => r.json()).catch(() => ({})) as { app_id?: string; config_id?: string }
  if (!ids.app_id || !window.opener) return app.replaceChildren(h, el('p', tx('off'), 'warn'))
  const said = el('p', '', 'warn'); said.setAttribute('role', 'alert')
  let fb: FBSdk
  try { fb = await sdk(ids.app_id) } catch { said.textContent = tx('load'); return app.replaceChildren(h, said) }

  let code = '', at: { waba_id: string; phone_number_id?: string } | null = null
  const send = () => {  // the two halves come on their own ways, in either order
    if (!code || !at) return
    window.opener.postMessage({ type: 'laris-whatsapp', code, ...at }, location.origin)  // same site only
    window.close()
  }
  addEventListener('message', e => {
    let host = ''
    try { host = new URL(e.origin).hostname } catch { return }
    if (host !== 'facebook.com' && !host.endsWith('.facebook.com')) return
    let d: { type?: string; event?: string; data?: { waba_id?: unknown; phone_number_id?: unknown } }
    try { d = typeof e.data === 'string' ? JSON.parse(e.data) : e.data } catch { return }
    if (d?.type !== 'WA_EMBEDDED_SIGNUP' || !String(d.event).startsWith('FINISH') || !d.data?.waba_id) return
    at = { waba_id: String(d.data.waba_id), ...(d.data.phone_number_id ? { phone_number_id: String(d.data.phone_number_id) } : {}) }
    send()
  })
  const buttons: HTMLButtonElement[] = []
  const choice = (name: string, about: string, cls: string, extra: object) => {
    const b = el('button', tx(name), cls); b.type = 'button'
    b.onclick = () => {
      code = ''; at = null; said.className = 'small'; said.textContent = tx('wait'); buttons.forEach(x => { x.disabled = true })
      const again = () => { buttons.forEach(x => { x.disabled = false }); said.className = 'warn'; said.textContent = tx('fail'); b.focus() }
      fb.login(r => {
        code = r.authResponse?.code ?? ''
        if (!code) return again()
        send()
        setTimeout(() => { if (!at) again() }, 5000)
      }, { config_id: ids.config_id, response_type: 'code', override_default_response_type: true, extras: { setup: {}, sessionInfoVersion: '3', ...extra } })
    }
    buttons.push(b)
    return [b, el('p', tx(about), 'small')]
  }
  app.replaceChildren(h, el('p', tx('lead')), ...choice('app', 'appd', '', { featureType: 'whatsapp_business_app_onboarding' }), ...choice('other', 'otherd', 'second', {}), said)
  buttons[0].focus()
}
void main()
