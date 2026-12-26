import { LANGS, setLang, t, useLang } from './i18n'
import type { Text } from './i18n'

// #/scan: what a phone's own camera opens when it reads one of our QR codes (src/api/app_auth.py). ?s= signs a computer in, ?p= carries a pairing code,
// nothing opens this LARIS in the app. The page only hands it to the app, by its package name, so no other app on the phone gets the code. Without the app, or with one too old for this, the download page opens.
const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  sign: x('Sign in on the computer', 'Log masuk pada komputer', '在电脑上登录', 'கணினியில் உள்நுழைக'),
  signP: x('The LARIS app shows which computer it is. You confirm with your fingerprint or screen lock.', 'Aplikasi LARIS menunjukkan komputer mana. Anda sahkan dengan cap jari atau kunci skrin.', 'LARIS 应用会显示是哪台电脑，您用指纹或屏幕锁确认。', 'எந்தக் கணினி என்பதை LARIS செயலி காட்டும். கைரேகை அல்லது திரைப் பூட்டால் உறுதிசெய்யவும்.'),
  sent: x('Did somebody send you this code? Close this page. It would sign them in as you.', 'Adakah seseorang menghantar kod ini kepada anda? Tutup halaman ini. Kod itu akan melog masuk mereka sebagai anda.', '如果这个二维码是别人发给您的，请关闭此页面，否则对方会以您的身份登录。', 'இந்தக் குறியீட்டை யாராவது உங்களுக்கு அனுப்பினார்களா? இந்தப் பக்கத்தை மூடவும். அது அவர்களை உங்கள் பெயரில் உள்நுழையச் செய்யும்.'),
  pair: x('Pair this phone', 'Pasangkan telefon ini', '配对此手机', 'இந்தத் தொலைபேசியை இணை'),
  pairP: x('The app gets the address and the pairing code. You confirm with your fingerprint or screen lock.', 'Aplikasi menerima alamat dan kod pemasangan. Anda sahkan dengan cap jari atau kunci skrin.', '应用会获得网址和配对代码，您用指纹或屏幕锁确认。', 'முகவரியும் இணைப்புக் குறியீடும் செயலிக்குச் செல்லும். கைரேகை அல்லது திரைப் பூட்டால் உறுதிசெய்யவும்.'),
  add: x('Open this LARIS in the app', 'Buka LARIS ini dalam aplikasi', '在应用中打开此 LARIS', 'இந்த LARIS ஐ செயலியில் திற'),
  addP: x('The app gets the address of this LARIS, and you sign in once.', 'Aplikasi menerima alamat LARIS ini, dan anda log masuk sekali.', '应用会获得此 LARIS 的地址，您只需登录一次。', 'இந்த LARIS இன் முகவரி செயலிக்குச் செல்லும்; நீங்கள் ஒருமுறை உள்நுழைந்தால் போதும்.'),
  open: x('Open the LARIS app', 'Buka aplikasi LARIS', '打开 LARIS 应用', 'LARIS செயலியைத் திற'),
  get: x('No app yet? Get it here', 'Belum ada aplikasi? Dapatkan di sini', '还没有应用？在此获取', 'செயலி இல்லையா? இங்கே பெறவும்'),
  not: x('This works with an Android phone that has the LARIS app. Scan the code with that phone.', 'Ini berfungsi dengan telefon Android yang mempunyai aplikasi LARIS. Imbas kod dengan telefon itu.', '此功能需要装有 LARIS 应用的安卓手机，请用该手机扫描。', 'இது LARIS செயலி உள்ள Android தொலைபேசியில் இயங்கும். அந்தத் தொலைபேசியில் குறியீட்டை ஸ்கேன் செய்யவும்.'),
}

export const onAndroid = () => /Android/.test(navigator.userAgent)
export const appLink = (what: Record<string, string>) => `intent://scan?${new URLSearchParams({ at: location.origin, ...what })}#Intent;scheme=my.laris.app;package=my.laris.app;S.browser_fallback_url=${encodeURIComponent(location.origin + '/download/android')};end`

export default function ScanPage(_: { token?: string }) {
  const [lang] = useLang()
  const q = new URLSearchParams(location.hash.split('?')[1] ?? '')
  const s = /^[\w-]{22}$/.exec(q.get('s') ?? '')?.[0], p = /^\d{9}$/.exec(q.get('p') ?? '')?.[0]
  return (
    <main data-plain className="mx-auto grid max-w-md gap-4 p-4">
      <nav className="flex flex-wrap justify-end gap-1">{LANGS.map(([code, name]) => <button key={code} type="button" className="btn" aria-pressed={lang === code} onClick={() => setLang(code)}>{name}</button>)}</nav>
      <h1 className="text-2xl font-semibold">{t(s ? S.sign : p ? S.pair : S.add)}</h1>
      <p>{t(s ? S.signP : p ? S.pairP : S.addP)}</p>
      {s && <p className="font-semibold">{t(S.sent)}</p>}
      {onAndroid()
        ? <><a className="btn btn-primary justify-center" href={appLink(s ? { s } : p ? { p } : {})}>{t(S.open)}</a><a className="link inline-flex min-h-11 items-center" href="/download/android">{t(S.get)}</a></>
        : <p role="status">{t(S.not)}</p>}
      <p className="text-sm text-muted break-all">{location.host}</p>
    </main>
  )
}
