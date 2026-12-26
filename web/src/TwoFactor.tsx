import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, MOCK, api, logout } from './api'
import { Async, msg, useFetch } from './ui'
import { canPasskey, makePasskey, passkeyClosed } from './passkey'
import type { PasskeyOptions } from './passkey'
import { deviceLabel, relTime } from './Team'
import { googleToken, GoogleCancelled, GOOGLE_OFF } from './google'
import { useToast } from './Toast'
import { svgSrc } from './payPng'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Two-step sign-in for your own account (src/api/auth_routes.py).
const S = {
  h: { en: 'Two-step sign-in', ms: 'Log masuk dua langkah', zh: '两步验证', ta: 'இருபடி உள்நுழைவு' },
  hint: { en: 'A second proof after your password. Switch on one way or more, and choose at sign-in which to use. Each way is also a way in, so keep only the ones you use.', ms: 'Bukti kedua selepas kata laluan anda. Hidupkan satu cara atau lebih, dan pilih semasa log masuk. Setiap cara juga ialah jalan masuk, jadi simpan yang anda guna sahaja.', zh: '输入密码后再验证一次。可以开启一种或多种方式，登录时自己选择。每种方式也是一个入口，只保留您在用的。', ta: 'கடவுச்சொல்லுக்குப் பிறகு இரண்டாவது சான்று. ஒன்று அல்லது அதற்கு மேற்பட்ட வழிகளை இயக்கி, உள்நுழையும்போது தேர்ந்தெடுக்கவும். ஒவ்வொரு வழியும் ஒரு நுழைவாயில்தான், எனவே பயன்படுத்துவதை மட்டும் வைத்திருங்கள்.' },
  on: { en: 'The app shows a new 6-digit code every 30 seconds, also without internet.', ms: 'Aplikasi memaparkan kod 6 digit baharu setiap 30 saat, juga tanpa internet.', zh: '应用每 30 秒显示一个新的 6 位验证码，不联网也可以。', ta: 'செயலி ஒவ்வொரு 30 விநாடிக்கும் புதிய 6 இலக்கக் குறியீட்டைக் காட்டும்; இணையம் இல்லாமலும் இயங்கும்.' },
  totp: { en: 'Authenticator app', ms: 'Aplikasi pengesah', zh: '验证器应用', ta: 'Authenticator செயலி' },
  required: { en: 'Your business asks everybody for two-step sign-in, so one way has to stay on.', ms: 'Perniagaan anda meminta log masuk dua langkah daripada semua orang, jadi satu cara mesti kekal hidup.', zh: '您的公司要求所有人使用两步登录，因此必须保留至少一种方式。', ta: 'உங்கள் வணிகம் அனைவரிடமும் இருபடி உள்நுழைவைக் கேட்கிறது, எனவே ஒரு வழியாவது இயக்கத்தில் இருக்க வேண்டும்.' },
  same: { en: 'Switched on. The recovery codes you kept go on working.', ms: 'Dihidupkan. Kod pemulihan yang anda simpan masih sah.', zh: '已开启。您保存的恢复码继续有效。', ta: 'இயக்கப்பட்டது. நீங்கள் வைத்திருக்கும் மீட்புக் குறியீடுகள் தொடர்ந்து செல்லும்.' },
  pw: { en: 'Your password', ms: 'Kata laluan anda', zh: '您的密码', ta: 'உங்கள் கடவுச்சொல்' }, code: { en: 'Code', ms: 'Kod', zh: '验证码', ta: 'குறியீடு' },
  start: { en: 'Set up', ms: 'Sediakan', zh: '设置', ta: 'அமை' }, enable: { en: 'Switch on', ms: 'Hidupkan', zh: '开启', ta: 'இயக்கு' }, off: { en: 'Switch off', ms: 'Matikan', zh: '关闭', ta: 'அணை' },
  scan: { en: 'Scan this with your authenticator app, or type the key, then enter the code it shows.', ms: 'Imbas dengan aplikasi pengesah, atau taip kuncinya, kemudian masukkan kod yang dipaparkan.', zh: '用验证器应用扫描，或手动输入密钥，然后填入它显示的验证码。', ta: 'authenticator செயலியில் ஸ்கேன் செய்யவும் அல்லது சாவியைத் தட்டச்சு செய்து, காட்டும் குறியீட்டை உள்ளிடவும்.' },
  keep: { en: 'Keep these recovery codes somewhere safe, not only on your phone. Each signs you in once if you lose your phone or cannot get a code. They are shown only now.', ms: 'Simpan kod pemulihan ini di tempat selamat, bukan pada telefon sahaja. Setiap satu membolehkan anda log masuk sekali jika telefon hilang atau kod tidak diterima. Dipaparkan sekarang sahaja.', zh: '请把这些恢复码存放在安全的地方，不要只存在手机里。手机丢失或收不到验证码时，每个可用于登录一次。只在此时显示。', ta: 'இந்த மீட்புக் குறியீடுகளைப் பாதுகாப்பான இடத்தில் வைக்கவும், தொலைபேசியில் மட்டும் அல்ல. தொலைபேசி தொலைந்தால் அல்லது குறியீடு கிடைக்காவிட்டால் ஒவ்வொன்றும் ஒருமுறை உள்நுழைய உதவும். இப்போது மட்டுமே காட்டப்படும்.' },
  rec: { en: 'Recovery codes', ms: 'Kod pemulihan', zh: '恢复码', ta: 'மீட்புக் குறியீடுகள்' },
  left: { en: 'Codes left: {0}. Each signs you in once without your phone or email.', ms: 'Baki kod: {0}. Setiap satu membolehkan anda log masuk sekali tanpa telefon atau e-mel.', zh: '剩余 {0} 个。每个可在没有手机或邮箱时登录一次。', ta: 'மீதமுள்ளவை: {0}. தொலைபேசி அல்லது மின்னஞ்சல் இல்லாமல் ஒவ்வொன்றும் ஒருமுறை உள்நுழைய உதவும்.' },
  none: { en: 'You have no recovery codes. Make them now: without them a lost phone or mailbox can lock you out.', ms: 'Anda tiada kod pemulihan. Buat sekarang: tanpanya, telefon atau e-mel yang hilang boleh menyebabkan anda terkunci.', zh: '您没有恢复码。请立即生成，否则丢失手机或邮箱后可能无法登录。', ta: 'உங்களிடம் மீட்புக் குறியீடுகள் இல்லை. இப்போதே உருவாக்கவும்: அவை இல்லாமல் தொலைபேசி அல்லது மின்னஞ்சலை இழந்தால் உள்நுழைய முடியாமல் போகலாம்.' },
  make: { en: 'Make new codes', ms: 'Buat kod baharu', zh: '生成新恢复码', ta: 'புதிய குறியீடுகளை உருவாக்கு' },
  both: { en: 'Signs in and approves sign-ins.', ms: 'Log masuk dan meluluskan log masuk.', zh: '可登录，也可批准登录。', ta: 'உள்நுழையும், உள்நுழைவுகளை அனுமதிக்கும்.' },
  approves: { en: 'Approves sign-ins.', ms: 'Meluluskan log masuk.', zh: '可批准登录。', ta: 'உள்நுழைவுகளை அனுமதிக்கும்.' },
  oneCode: { en: 'A code of a way that is on, or a recovery code', ms: 'Kod daripada cara yang hidup, atau kod pemulihan', zh: '已开启方式的验证码，或恢复码', ta: 'இயக்கத்தில் உள்ள வழியின் குறியீடு அல்லது மீட்புக் குறியீடு' },
  last: { en: 'To change phones: pair the new one first, then remove the old one.', ms: 'Untuk menukar telefon: pasangkan yang baharu dahulu, kemudian buang yang lama.', zh: '更换手机：先配对新手机，再移除旧手机。', ta: 'தொலைபேசியை மாற்ற: முதலில் புதியதை இணைத்து, பிறகு பழையதை நீக்கவும்.' },
  mail: { en: 'Sign-in code by e-mail', ms: 'Kod log masuk melalui e-mel', zh: '邮件登录验证码', ta: 'மின்னஞ்சல் வழி உள்நுழைவுக் குறியீடு' },
  mailHint: { en: 'If you cannot use an authenticator app: each sign-in sends a 6-digit code to {0}. It works once and expires in 10 minutes. An app is safer, because anyone who can read your mailbox could read the code.', ms: 'Jika anda tidak boleh guna aplikasi pengesah: setiap log masuk menghantar kod 6 digit ke {0}. Ia sah sekali dan tamat dalam 10 minit. Aplikasi lebih selamat, kerana sesiapa yang boleh baca peti mel anda boleh baca kod itu.', zh: '如果无法使用验证器应用：每次登录会向 {0} 发送 6 位验证码，仅可使用一次，10 分钟后失效。验证器应用更安全，因为能读取您邮箱的人也能看到验证码。', ta: 'authenticator செயலியைப் பயன்படுத்த முடியாவிட்டால்: ஒவ்வொரு உள்நுழைவிலும் {0} முகவரிக்கு 6 இலக்கக் குறியீடு அனுப்பப்படும். அது ஒருமுறை மட்டுமே செல்லும்; 10 நிமிடங்களில் காலாவதியாகும். செயலி பாதுகாப்பானது; உங்கள் அஞ்சல்பெட்டியைப் படிக்க முடிந்தவர் குறியீட்டையும் படிக்க முடியும்.' },
  mailOn: { en: 'On. Codes go to {0}.', ms: 'Aktif. Kod dihantar ke {0}.', zh: '已开启。验证码发送到 {0}。', ta: 'இயக்கத்தில். குறியீடுகள் {0} முகவரிக்குச் செல்லும்.' },
  send: { en: 'E-mail me a code', ms: 'E-melkan kod kepada saya', zh: '给我发送验证码', ta: 'குறியீட்டை மின்னஞ்சலில் அனுப்பு' },
  sent: { en: 'We sent a code to {0}.', ms: 'Kami menghantar kod ke {0}.', zh: '已向 {0} 发送验证码。', ta: '{0} முகவரிக்குக் குறியீடு அனுப்பப்பட்டது.' },
  phone: { en: 'Approve sign-ins on your phone', ms: 'Luluskan log masuk pada telefon anda', zh: '在手机上批准登录', ta: 'உள்நுழைவுகளை தொலைபேசியில் அனுமதிக்கவும்' },
  phoneHint: { en: 'With the LARIS Android app: each sign-in shows a number, and you type it on your phone and confirm with your fingerprint or screen lock. Nothing secret leaves the phone.', ms: 'Dengan aplikasi LARIS Android: setiap log masuk memaparkan satu nombor; anda taip nombor itu pada telefon dan sahkan dengan cap jari atau kunci skrin. Tiada rahsia keluar dari telefon.', zh: '使用 LARIS 安卓应用：每次登录会显示一个数字，您在手机上输入它，并用指纹或屏幕锁确认。手机上的密钥不会外传。', ta: 'LARIS Android செயலியுடன்: ஒவ்வொரு உள்நுழைவிலும் ஒரு எண் காட்டப்படும்; அதைத் தொலைபேசியில் உள்ளிட்டு, கைரேகை அல்லது திரைப் பூட்டால் உறுதிப்படுத்தவும். இரகசியம் எதுவும் தொலைபேசியை விட்டு வெளியேறாது.' },
  isOn: { en: 'On', ms: 'Aktif', zh: '已开启', ta: 'இயக்கத்தில்' }, isOff: { en: 'Off', ms: 'Tidak aktif', zh: '未开启', ta: 'அணைக்கப்பட்டது' },
  another: { en: 'Pair another phone', ms: 'Pasangkan telefon lain', zh: '配对另一部手机', ta: 'வேறொரு தொலைபேசியை இணை' },
  pair: { en: 'Pair a phone', ms: 'Pasangkan telefon', zh: '配对手机', ta: 'தொலைபேசியை இணை' },
  pairCode: { en: 'In the app choose Pair, then type this code and this server address. It works once, for {0} minutes.', ms: 'Dalam aplikasi pilih Pasangkan, kemudian taip kod ini dan alamat pelayan ini. Ia sah sekali, selama {0} minit.', zh: '在应用中选择“配对”，然后输入此代码和本服务器地址。仅可使用一次，{0} 分钟内有效。', ta: 'செயலியில் இணை என்பதைத் தேர்ந்தெடுத்து, இந்தக் குறியீட்டையும் சேவையக முகவரியையும் உள்ளிடவும். ஒருமுறை மட்டும், {0} நிமிடங்கள்.' },
  pairScan: { en: 'Scan this with the phone\'s camera, then open the LARIS app.', ms: 'Imbas ini dengan kamera telefon, kemudian buka aplikasi LARIS.', zh: '用手机相机扫描，然后打开 LARIS 应用。', ta: 'இதைத் தொலைபேசி கேமராவால் ஸ்கேன் செய்து, LARIS செயலியைத் திறக்கவும்.' },
  copy: { en: 'Copy code', ms: 'Salin kod', zh: '复制代码', ta: 'குறியீட்டை நகலெடு' }, copied: { en: 'Code copied.', ms: 'Kod disalin.', zh: '代码已复制。', ta: 'குறியீடு நகலெடுக்கப்பட்டது.' },
  noCopy: { en: 'Your browser did not allow copying. Type the code into the app instead.', ms: 'Pelayar anda tidak membenarkan salinan. Taip kod itu dalam aplikasi.', zh: '浏览器不允许复制，请在应用中手动输入代码。', ta: 'உங்கள் உலாவி நகலெடுக்க அனுமதிக்கவில்லை. குறியீட்டைச் செயலியில் உள்ளிடவும்.' },
  waiting: { en: 'Waiting for your phone. This page updates by itself.', ms: 'Menunggu telefon anda. Halaman ini dikemas kini sendiri.', zh: '正在等待您的手机，此页面会自动更新。', ta: 'உங்கள் தொலைபேசிக்காகக் காத்திருக்கிறது. இந்தப் பக்கம் தானாகப் புதுப்பிக்கப்படும்.' },
  paired: { en: '{0} is paired.', ms: '{0} telah dipasangkan.', zh: '{0} 已配对。', ta: '{0} இணைக்கப்பட்டது.' },
  next: { en: 'One more step: this is still off, so signing in only asks for your password. Type your password and press Switch on.', ms: 'Satu langkah lagi: ini masih dimatikan, jadi log masuk hanya meminta kata laluan. Taip kata laluan anda dan tekan Hidupkan.', zh: '还差一步：此功能尚未开启，登录仍只需密码。请输入密码并点击“开启”。', ta: 'இன்னும் ஒரு படி: இது இன்னும் அணைக்கப்பட்டுள்ளது, எனவே உள்நுழைய கடவுச்சொல் மட்டுமே கேட்கப்படும். உங்கள் கடவுச்சொல்லை உள்ளிட்டு இயக்கு என்பதை அழுத்தவும்.' },
  late: { en: 'The code ran out. Press Pair a phone for a new one.', ms: 'Kod telah tamat tempoh. Tekan Pasangkan telefon untuk kod baharu.', zh: '代码已过期。请点击“配对手机”获取新代码。', ta: 'குறியீடு காலாவதியானது. புதியதற்கு தொலைபேசியை இணை என்பதை அழுத்தவும்.' },
  android: { en: 'Android phone', ms: 'Telefon Android', zh: '安卓手机', ta: 'Android தொலைபேசி' },
  added: { en: 'Added {0}.', ms: 'Ditambah {0}.', zh: '添加于{0}。', ta: 'சேர்த்தது: {0}.' }, used: { en: 'Last used {0}.', ms: 'Kali terakhir digunakan {0}.', zh: '上次使用：{0}。', ta: 'கடைசியாகப் பயன்படுத்தியது: {0}.' }, never: { en: 'Not used yet.', ms: 'Belum digunakan.', zh: '尚未使用。', ta: 'இன்னும் பயன்படுத்தவில்லை.' },
  remove: { en: 'Remove', ms: 'Buang', zh: '移除', ta: 'நீக்கு' },
  phoneOn: { en: 'On: every sign-in must be approved on a paired phone.', ms: 'Aktif: setiap log masuk mesti diluluskan pada telefon yang dipasangkan.', zh: '已开启：每次登录都需在已配对的手机上批准。', ta: 'இயக்கத்தில்: ஒவ்வொரு உள்நுழைவும் இணைக்கப்பட்ட தொலைபேசியில் அனுமதிக்கப்பட வேண்டும்.' },
} satisfies Record<string, Text>

type State = { enabled: boolean; recovery_left: number; email_enabled?: boolean; app_enabled?: boolean; email_usable?: boolean; email?: string | null; required?: boolean }

type Made = { recovery_codes?: string[] }
// Taking protection away needs the password and a sign-in of the last minutes, or a recovery code: the field for one appears when the server asks.
export function useProof(toast: ReturnType<typeof useToast>) {
  const [password, setPassword] = useState(''), [code, setCode] = useState(''), [asked, setAsked] = useState(false)
  const run = (path: string, then?: (r: never) => void, more: object = {}) => api('POST', path, { ...more, password, ...(code.trim() ? { code: code.trim() } : {}) })
    .then(r => { setPassword(''); setCode(''); setAsked(false); then?.(r as never) }, e => { if (e instanceof ApiError && e.code === 'sign_in_again') setAsked(true); toast.error(msg(e)) })
  const fields = <>
    <label className="grid gap-1 text-sm"><span>{t(S.pw)}</span><input className="input" type="password" required value={password} autoComplete="current-password" onChange={e => setPassword(e.target.value)} /></label>
    {asked && <label className="grid gap-1 text-sm"><span>{t(S.oneCode)}</span><input className="input" autoComplete="one-time-code" autoCapitalize="none" spellCheck={false} maxLength={20} value={code} onChange={e => setCode(e.target.value)} /></label>}</>
  return { run, fields, ready: !!password }
}

function Recovery({ left, onCodes }: { left: number; onCodes: (c?: string[]) => void }) {
  const proof = useProof(useToast())
  return (
    <div className="mt-4 grid gap-2 border-t border-soft pt-4" role="group" aria-labelledby="tfa-rec">
      <h3 id="tfa-rec" className="text-sm font-semibold">{t(S.rec)}</h3>
      <p className={`text-sm ${left ? 'text-muted' : 'text-warn'}`}>{t(left ? S.left : S.none).replace('{0}', String(left))}</p>
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void proof.run('/me/2fa/recovery', (r: Made) => onCodes(r.recovery_codes)) }}>
        {proof.fields}<button type="submit" className="btn">{t(S.make)}</button>
      </form>
    </div>)
}

const Badge = ({ on }: { on?: boolean }) => <span className="badge">{t(on ? S.isOn : S.isOff)}</span>

// The e-mailed code: for people who cannot use an app. Needs a verified address.
function EmailCode({ s, onCodes }: { s: { data?: State; reload: () => void }; onCodes: (c?: string[]) => void }) {
  const toast = useToast()
  const proof = useProof(toast)
  const [code, setCode] = useState('')
  const [sentTo, setSentTo] = useState('')
  const d = s.data
  if (!d || !(d.email_usable || d.email_enabled)) return null
  const finish = () => api<Made>('POST', '/me/2fa/email/enable', { code }).then(r => { setCode(''); setSentTo(''); onCodes(r.recovery_codes) }, e => toast.error(msg(e)))
  const go = () => sentTo ? finish() : d.email_enabled ? proof.run('/me/2fa/email/disable', () => onCodes()) : proof.run('/me/2fa/email/send', (r: { to: string }) => { setSentTo(r.to); setCode('') })
  return (
    <div className="mt-4 grid gap-2 border-t border-soft pt-4" role="group" aria-labelledby="tfa-mail">
      <h3 id="tfa-mail" className="flex flex-wrap items-center gap-2 text-sm font-semibold">{t(S.mail)} <Badge on={d.email_enabled} /></h3>
      <p className="text-sm text-muted">{t(d.email_enabled ? S.mailOn : S.mailHint).replace('{0}', d.email ?? '')}</p>
      {sentTo && <p role="status" className="text-sm">{t(S.sent).replace('{0}', sentTo)}</p>}
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void go() }}>
        {sentTo ? <label className="grid gap-1 text-sm"><span>{t(S.code)}</span><input className="input" required autoComplete="one-time-code" inputMode="numeric" maxLength={20} value={code} onChange={e => setCode(e.target.value)} /></label> : proof.fields}
        <button type="submit" className="btn">{t(sentTo ? S.enable : d.email_enabled ? S.off : S.send)}</button>
      </form>
    </div>)
}

// The authenticator app: any of them, on any phone or computer.
function Authenticator({ on, onCodes }: { on: boolean; onCodes: (c?: string[]) => void }) {
  const toast = useToast()
  const proof = useProof(toast)
  const [code, setCode] = useState('')
  const [setup, setSetup] = useState<{ secret: string; svg: string }>()
  const finish = () => api<Made>('POST', '/me/2fa/enable', { code }).then(r => { setSetup(undefined); setCode(''); onCodes(r.recovery_codes) }, e => toast.error(msg(e)))
  const go = () => setup ? finish() : on ? proof.run('/me/2fa/disable', () => onCodes()) : proof.run('/me/2fa/setup', (r: { secret: string; svg: string }) => setSetup(r))
  return (
    <div className="mt-2 grid gap-2" role="group" aria-labelledby="tfa-app">
      <h3 id="tfa-app" className="flex flex-wrap items-center gap-2 text-sm font-semibold">{t(S.totp)} <Badge on={on} /></h3>
      <p className="text-sm text-muted">{t(S.on)}</p>
      {setup && <div className="grid gap-2 text-sm"><p>{t(S.scan)}</p><img className="size-60 bg-white p-2" alt="" src={svgSrc(setup.svg)} /><code className="break-all">{setup.secret}</code></div>}
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void go() }}>
        {setup ? <label className="grid gap-1 text-sm"><span>{t(S.code)}</span><input className="input" required autoComplete="one-time-code" inputMode="numeric" maxLength={20} value={code} onChange={e => setCode(e.target.value)} /></label> : proof.fields}
        <button type="submit" className="btn">{t(setup ? S.enable : on ? S.off : S.start)}</button>
      </form>
    </div>)
}

type Phone = { enabled: boolean; devices: { id: string; name: string; model?: string | null; signs_in?: boolean; created_at: string; last_seen_at: string | null }[] }

// One paired phone or passkey: its name, what it is, when it was added and last used.
function DeviceCard({ name, kind, added, used, children }: { name: string; kind?: string; added: string; used: string | null; children?: ReactNode }) {
  return (
    <li className="card flex flex-wrap items-center justify-between gap-3">
      <div className="min-w-0 [overflow-wrap:anywhere]"><p className="font-semibold">{name}</p>{kind && <p>{kind}</p>}
        <p className="text-muted">{t(S.added).replace('{0}', relTime(added))} {used ? t(S.used).replace('{0}', relTime(used)) : t(S.never)}</p></div>
      {children}
    </li>)
}

// Approval on a paired phone (src/api/app_auth.py).
function PhoneApp({ onCodes }: { onCodes: (c?: string[]) => void }) {
  const p = useFetch<Phone>('/me/app')
  const toast = useToast()
  const proof = useProof(toast)
  const [pairing, setPairing] = useState<{ code: string; minutes: number; qr?: string | null }>()
  const d = p.data
  useEffect(() => {  // while a code shows, look every three seconds whether a phone has used it
    if (!pairing) return
    const known = new Set(d?.devices.map(x => x.id)), end = Date.now() + pairing.minutes * 60_000
    let stop = false
    const timer = setInterval(() => {
      if (Date.now() > end) { setPairing(undefined); toast.error(t(S.late)); return }
      void api<Phone>('GET', '/me/app').then(r => {
        const made = r.devices.find(x => !known.has(x.id))
        if (made && !stop) { setPairing(undefined); toast(t(S.paired).replace('{0}', made.name)); p.reload() }
      }, () => undefined)  // no answer this time: ask again
    }, 3000)
    return () => { stop = true; clearInterval(timer) }
  }, [pairing])  // eslint-disable-line react-hooks/exhaustive-deps
  if (!d) return null
  const act = (path: string, then?: (r: never) => void) => void proof.run(path, (r: never) => { then?.(r); p.reload() })
  const todo = !pairing && !d.enabled && d.devices.length > 0  // a phone is connected but sign-in does not ask it yet: that is the next thing to do
  const pair = () => act('/me/app/pair', r => setPairing(r as { code: string; minutes: number; qr?: string | null }))
  const flip = () => act(d.enabled ? '/me/app/disable' : '/me/app/enable', (r: Made) => { setPairing(undefined); onCodes(r.recovery_codes) })
  const code = pairing ? `${pairing.code.slice(0, 3)} ${pairing.code.slice(3, 6)} ${pairing.code.slice(6)}` : ''
  return (
    <div className="mt-4 grid gap-2 border-t border-soft pt-4" role="group" aria-labelledby="tfa-phone">
      <h3 id="tfa-phone" className="flex flex-wrap items-center gap-2 text-sm font-semibold">{t(S.phone)} <Badge on={d.enabled} /></h3>
      <p className="text-sm text-muted">{t(d.enabled ? S.phoneOn : S.phoneHint)} <a className="link" href="/download/android" target="_blank" rel="noreferrer">{t({ en: 'Get the Android app', ms: 'Dapatkan aplikasi Android', zh: '获取安卓应用', ta: 'Android செயலியைப் பெறு' })}</a></p>
      {pairing && <div className="card">{pairing.qr && <><p className="text-sm font-semibold">{t(S.pairScan)}</p><img className="my-2 size-48 bg-white p-2" alt={t(S.pairScan)} src={svgSrc(pairing.qr)} /></>}<p className="text-sm">{t(S.pairCode).replace('{0}', String(pairing.minutes))}</p><div className="mt-1 flex flex-wrap items-center gap-3"><p className="font-mono text-2xl tracking-widest">{code}</p>
        {'clipboard' in navigator && <button type="button" className="btn" onClick={() => void navigator.clipboard.writeText(pairing.code).then(() => toast(t(S.copied)), () => toast.error(t(S.noCopy)))}>{t(S.copy)}</button>}</div>
        <p className="mt-1 break-all text-sm">{location.origin}</p><p role="status" className="mt-2 text-sm text-muted">{t(S.waiting)}</p></div>}
      {todo && <p className="card text-sm font-semibold text-warn">{t(S.next)}</p>}
      <form className="grid gap-3" onSubmit={e => { e.preventDefault(); (todo ? flip : pair)() }}>
        <div className="flex flex-wrap items-end gap-2">{proof.fields}
          {todo && <button type="submit" className="btn btn-primary">{t(S.enable)}</button>}
          <button type={todo ? 'button' : 'submit'} className="btn" disabled={todo && !proof.ready} onClick={todo ? pair : undefined}>{t(d.devices.length ? S.another : S.pair)}</button>
          {d.enabled && <button type="button" className="btn" disabled={!proof.ready} onClick={flip}>{t(S.off)}</button>}</div>
        {d.devices.length > 0 && <ul className="grid gap-2 text-sm">{d.devices.map(x => (
          <DeviceCard key={x.id} name={x.name} kind={`${x.model || t(S.android)}. ${t(x.signs_in ? S.both : S.approves)}`} added={x.created_at} used={x.last_seen_at}>
            {!(d.enabled && d.devices.length === 1) && <button type="button" className="btn" disabled={!proof.ready} aria-label={`${t(S.remove)}: ${x.name}`} onClick={() => act(`/me/app/devices/${x.id}/remove`)}>{t(S.remove)}</button>}</DeviceCard>))}</ul>}
        {d.enabled && d.devices.length === 1 && <p className="text-sm text-muted">{t(S.last)}</p>}
      </form>
    </div>)
}

type GoogleState = { available: boolean; linked: boolean; email: string | null }

const G = {
  h: { en: 'Sign in with Google', ms: 'Log masuk dengan Google', zh: '使用 Google 登录', ta: 'Google மூலம் உள்நுழைவு' },
  hint: { en: 'Link your Google account to sign in with one click, on the website and the desktop app. Two-step sign-in, if you use it, is still asked for.', ms: 'Pautkan akaun Google anda untuk log masuk dengan satu klik, di laman web dan aplikasi desktop. Log masuk dua langkah, jika anda guna, masih diminta.', zh: '关联您的 Google 账户，即可在网站和桌面应用一键登录。若您开启了两步登录，仍会要求验证。', ta: 'உங்கள் Google கணக்கை இணைத்தால் இணையதளத்திலும் டெஸ்க்டாப் செயலியிலும் ஒரே கிளிக்கில் உள்நுழையலாம். இரண்டு-படி உள்நுழைவு இருந்தால் அதுவும் கேட்கப்படும்.' },
  linked: { en: 'Linked to {0}.', ms: 'Dipautkan kepada {0}.', zh: '已关联 {0}。', ta: '{0} உடன் இணைக்கப்பட்டது.' },
  link: { en: 'Link a Google account', ms: 'Pautkan akaun Google', zh: '关联 Google 账户', ta: 'Google கணக்கை இணை' },
  unlink: { en: 'Unlink', ms: 'Nyahpaut', zh: '解除关联', ta: 'இணைப்பை நீக்கு' },
  pw: { en: 'Password', ms: 'Kata laluan', zh: '密码', ta: 'கடவுச்சொல்' },
  done: { en: 'Google account linked.', ms: 'Akaun Google dipautkan.', zh: 'Google 账户已关联。', ta: 'Google கணக்கு இணைக்கப்பட்டது.' },
  gone: { en: 'Google account unlinked.', ms: 'Akaun Google dinyahpaut.', zh: '已解除 Google 账户关联。', ta: 'Google கணக்கு நீக்கப்பட்டது.' },
} satisfies Record<string, Text>

// Linking needs the password and a fresh Google sign-in: only the person who owns the LARIS account can attach a Google account to it.
export function GoogleLink() {
  useLang()
  const s = useFetch<GoogleState>('/me/google')
  const toast = useToast()
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const d = s.data
  if (MOCK || !d) return null
  const off = !d.available
  const run = async () => {
    setBusy(true)
    try {
      if (d.linked) { await api('DELETE', '/me/google', { password }); toast(t(G.gone)) }
      else { await api('POST', '/me/google/link', { password, id_token: await googleToken() }); toast(t(G.done)) }
      setPassword(''); s.reload()
    } catch (e) { if (!(e instanceof GoogleCancelled)) toast.error(msg(e)) } finally { setBusy(false) }
  }
  return (
    <section className="mt-8 grid max-w-xl gap-3 border-t border-soft pt-6" aria-labelledby="google-h">
      <h2 id="google-h" className="text-base font-semibold">{t(G.h)}</h2>
      <p id="google-hint" className="text-sm text-muted">{t(off ? GOOGLE_OFF : G.hint)}</p>
      {d.linked && <p className="text-sm font-semibold">{t(G.linked).replace('{0}', d.email ?? '')}</p>}
      {off && !d.linked ? <button type="button" className="btn w-fit" disabled aria-describedby="google-hint">{t(G.link)}</button> : <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void run() }}>
        <label className="grid gap-1 text-sm"><span>{t(G.pw)}</span><input className="input" type="password" required value={password} autoComplete="current-password" onChange={e => setPassword(e.target.value)} /></label>
        <button type="submit" className="btn" disabled={busy}>{t(d.linked ? G.unlink : G.link)}</button>
      </form>}
    </section>)
}

const K = {
  h: { en: 'Passkeys', ms: 'Kunci laluan', zh: '通行密钥', ta: 'பாஸ்கீகள்' },
  hint: { en: 'Sign in with your fingerprint, face or screen lock instead of a password. It works only on the real LARIS address, so a copied site cannot use it. It counts as both steps of two-step sign-in.', ms: 'Log masuk dengan cap jari, wajah atau kunci skrin anda, bukan kata laluan. Ia hanya berfungsi di alamat LARIS yang sebenar, jadi laman tiruan tidak boleh menggunakannya. Ia dikira sebagai kedua-dua langkah log masuk dua langkah.', zh: '用指纹、面容或屏幕锁登录，无需密码。它只在真正的 LARIS 网址上有效，仿冒网站无法使用。它等同于完成两步验证的两个步骤。', ta: 'கடவுச்சொல்லுக்குப் பதிலாக உங்கள் கைரேகை, முகம் அல்லது திரைப் பூட்டு மூலம் உள்நுழையுங்கள். இது உண்மையான LARIS முகவரியில் மட்டுமே செயல்படும்; போலித் தளம் பயன்படுத்த முடியாது. இது இருபடி உள்நுழைவின் இரண்டு படிகளாகவும் கருதப்படும்.' },
  no: { en: 'Not possible at this address: passkeys need LARIS to have its own web address with https.', ms: 'Tidak boleh di alamat ini: kunci laluan memerlukan LARIS mempunyai alamat web sendiri dengan https.', zh: '此地址无法使用：通行密钥要求 LARIS 有自己的 https 网址。', ta: 'இந்த முகவரியில் இயலாது: பாஸ்கீக்கு LARIS தனக்கான https இணைய முகவரியைக் கொண்டிருக்க வேண்டும்.' },
  name: { en: 'Name for this passkey', ms: 'Nama kunci laluan ini', zh: '此通行密钥的名称', ta: 'இந்தப் பாஸ்கீயின் பெயர்' },
  add: { en: 'Add a passkey', ms: 'Tambah kunci laluan', zh: '添加通行密钥', ta: 'பாஸ்கீயைச் சேர்' },
  added: { en: 'Passkey added. You can use it the next time you sign in.', ms: 'Kunci laluan ditambah. Anda boleh menggunakannya pada log masuk seterusnya.', zh: '已添加通行密钥，下次登录即可使用。', ta: 'பாஸ்கீ சேர்க்கப்பட்டது. அடுத்த உள்நுழைவில் பயன்படுத்தலாம்.' },
  have: { en: 'This device already has a passkey for your account.', ms: 'Peranti ini sudah ada kunci laluan untuk akaun anda.', zh: '此设备已有您账户的通行密钥。', ta: 'இந்தச் சாதனத்தில் உங்கள் கணக்கிற்கான பாஸ்கீ ஏற்கனவே உள்ளது.' },
  fail: { en: 'This browser could not make a passkey. Check that the device has a screen lock, or try another browser.', ms: 'Pelayar ini tidak dapat membuat kunci laluan. Pastikan peranti mempunyai kunci skrin, atau cuba pelayar lain.', zh: '此浏览器无法创建通行密钥。请确认设备已设置屏幕锁，或换一个浏览器。', ta: 'இந்த உலாவியால் பாஸ்கீயை உருவாக்க முடியவில்லை. சாதனத்தில் திரைப் பூட்டு உள்ளதா எனப் பார்க்கவும், அல்லது வேறு உலாவியை முயலவும்.' },
} satisfies Record<string, Text>
type Passkey = { id: string; name: string; created_at: string; last_used_at: string | null }

export function Passkeys() {
  useLang()
  const s = useFetch<{ available: boolean; rows: Passkey[] }>('/me/passkeys')
  const toast = useToast()
  const proof = useProof(toast)
  const [name, setName] = useState(() => deviceLabel(navigator.userAgent))
  const [busy, setBusy] = useState(false)
  if (MOCK) return null
  const make = async (o: PasskeyOptions) => {
    setBusy(true)
    try { await api('POST', '/me/passkeys', { name: name.trim(), ...await makePasskey(o) }); toast(t(K.added)); s.reload() }
    catch (e) { if (!passkeyClosed(e)) toast.error(e instanceof ApiError ? msg(e) : t(e instanceof DOMException && e.name === 'InvalidStateError' ? K.have : K.fail)) }
    finally { setBusy(false) }
  }
  return (
    <section className="mt-8 grid max-w-xl gap-3 border-t border-soft pt-6" aria-labelledby="passkeys">
      <h2 id="passkeys" className="text-base font-semibold">{t(K.h)}</h2>
      <p className="text-sm text-muted">{t(K.hint)}</p>
      <Async s={s} empty={false}>{s.data && <form className="grid gap-3" onSubmit={e => { e.preventDefault(); void proof.run('/me/passkeys/options', (o: PasskeyOptions) => void make(o)) }}>
        {s.data.rows.length > 0 && <ul className="grid gap-2 text-sm">{s.data.rows.map(x => (
          <DeviceCard key={x.id} name={x.name} added={x.created_at} used={x.last_used_at}>
            <button type="button" className="btn" disabled={!proof.ready} aria-label={`${t(S.remove)}: ${x.name}`} onClick={() => void proof.run(`/me/passkeys/${x.id}/remove`, () => s.reload())}>{t(S.remove)}</button></DeviceCard>))}</ul>}
        {canPasskey && s.data.available
          ? <div className="flex flex-wrap items-end gap-2">{proof.fields}
            <label className="grid gap-1 text-sm"><span>{t(K.name)}</span><input className="input" required maxLength={60} value={name} onChange={e => setName(e.target.value)} /></label>
            <button type="submit" className="btn" disabled={busy}>{t(K.add)}</button></div>
          : <><p className="text-sm">{t(K.no)}</p>{s.data.rows.length > 0 && <div className="flex flex-wrap items-end gap-2">{proof.fields}</div>}</>}
      </form>}</Async>
    </section>)
}

// A QR code that opens this LARIS in the app: no address to type. It holds the address only, so the person still signs in on the phone.
const O = {
  h: { en: 'LARIS on your phone', ms: 'LARIS pada telefon anda', zh: '手机上的 LARIS', ta: 'உங்கள் தொலைபேசியில் LARIS' },
  hint: { en: 'See your customers, jobs and deliveries in the LARIS Android app, and sign in to computers by scanning a code. Install the app first.', ms: 'Lihat pelanggan, kerja dan penghantaran dalam aplikasi LARIS Android, dan log masuk ke komputer dengan mengimbas kod. Pasang aplikasi itu dahulu.', zh: '在 LARIS 安卓应用中查看客户、工作和送货，并可扫码登录电脑。请先安装应用。', ta: 'LARIS Android செயலியில் வாடிக்கையாளர்கள், வேலைகள், டெலிவரிகளைப் பார்க்கவும்; குறியீட்டை ஸ்கேன் செய்து கணினிகளில் உள்நுழையவும். முதலில் செயலியை நிறுவவும்.' },
  show: { en: 'Show the QR code', ms: 'Tunjukkan kod QR', zh: '显示二维码', ta: 'QR குறியீட்டைக் காட்டு' },
  scan: { en: 'Scan it with the phone\'s camera, open the LARIS app, and sign in once.', ms: 'Imbas dengan kamera telefon, buka aplikasi LARIS, dan log masuk sekali.', zh: '用手机相机扫描，打开 LARIS 应用，登录一次即可。', ta: 'தொலைபேசி கேமராவால் ஸ்கேன் செய்து, LARIS செயலியைத் திறந்து, ஒருமுறை உள்நுழையவும்.' },
} satisfies Record<string, Text>
export function OnPhone() {
  useLang()
  const toast = useToast()
  const [qr, setQr] = useState('')
  if (MOCK) return null
  return (
    <section className="mt-8 grid max-w-xl gap-3 border-t border-soft pt-6" aria-labelledby="on-phone">
      <h2 id="on-phone" className="text-base font-semibold">{t(O.h)}</h2>
      <p className="text-sm text-muted">{t(O.hint)}</p>
      {qr ? <><img className="size-48 bg-white p-2" alt={t(O.h)} src={svgSrc(qr)} /><p role="status" className="text-sm">{t(O.scan)}</p></>
        : <div className="flex flex-wrap items-center gap-2"><button type="button" className="btn" onClick={() => void api<{ qr: string }>('GET', '/me/app/qr').then(r => setQr(r.qr), e => toast.error(msg(e)))}>{t(O.show)}</button>
          <a className="link inline-flex min-h-11 items-center" href="/download/android" target="_blank" rel="noreferrer">{t({ en: 'Get the Android app', ms: 'Dapatkan aplikasi Android', zh: '获取安卓应用', ta: 'Android செயலியைப் பெறு' })}</a></div>}
    </section>)
}

export function TwoFactor({ onOn }: { onOn?: (on: boolean) => void } = {}) {
  useLang()
  const s = useFetch<State>('/me/2fa')
  const toast = useToast()
  const [codes, setCodes] = useState<string[]>()
  const d = s.data, on = !!d && (d.enabled || !!d.email_enabled || !!d.app_enabled)
  useEffect(() => { onOn?.(on) }, [on])  // eslint-disable-line react-hooks/exhaustive-deps
  if (MOCK) return null
  const changed = (c?: string[]) => {
    if (c?.length) { setCodes(c); requestAnimationFrame(() => document.getElementById('tfa-codes')?.scrollIntoView({ block: 'center' })) } else if (c) toast(t(S.same))
    s.reload()
  }
  return (
    <section className="mt-8 grid max-w-xl gap-3 border-t border-soft pt-6" aria-labelledby="tfa">
      <h2 id="tfa" className="text-base font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <Async s={s} empty={false}>{d && <>
        {d.required && on && <p className="text-sm font-semibold">{t(S.required)}</p>}
        {codes && on && <div id="tfa-codes" className="card" role="status"><p className="text-sm">{t(S.keep)}</p><ul className="mt-2 grid grid-cols-2 gap-1 font-mono text-sm">{codes.map(c => <li key={c}>{c}</li>)}</ul></div>}
        <Authenticator on={d.enabled} onCodes={changed} />
        <PhoneApp onCodes={changed} />
        <EmailCode s={s} onCodes={changed} />
        {on && <Recovery left={d.recovery_left} onCodes={changed} />}
      </>}</Async>
    </section>
  )
}

const N = {
  h: { en: 'Set up two-step sign-in to continue', ms: 'Sediakan log masuk dua langkah untuk teruskan', zh: '请先设置两步登录', ta: 'தொடர இருபடி உள்நுழைவை அமைக்கவும்' },
  p: { en: 'The owner of {0} asks everybody for a second proof at sign-in. Switch on one of the ways below. The authenticator app is the easiest: it takes a minute.', ms: 'Pemilik {0} meminta bukti kedua daripada semua orang semasa log masuk. Hidupkan salah satu cara di bawah. Aplikasi pengesah paling mudah: ambil masa seminit.', zh: '{0} 的老板要求所有人登录时再验证一次。请开启下面任意一种方式。验证器应用最简单，一分钟即可完成。', ta: '{0} உரிமையாளர் உள்நுழையும்போது அனைவரிடமும் இரண்டாவது சான்றைக் கேட்கிறார். கீழே உள்ள வழிகளில் ஒன்றை இயக்கவும். Authenticator செயலி மிக எளிது: ஒரு நிமிடம் போதும்.' },
  go: { en: 'Continue to LARIS', ms: 'Teruskan ke LARIS', zh: '进入 LARIS', ta: 'LARIS-க்குத் தொடரவும்' },
  first: { en: 'Save your recovery codes, then continue.', ms: 'Simpan kod pemulihan anda, kemudian teruskan.', zh: '请先保存恢复码，再继续。', ta: 'மீட்புக் குறியீடுகளைச் சேமித்து, பிறகு தொடரவும்.' },
  out: { en: 'Sign out', ms: 'Log keluar', zh: '退出登录', ta: 'வெளியேறு' },
} satisfies Record<string, Text>
// All a person without two-step sign-in sees when the owner asks everybody for it (src/api/deps.py, SET_UP). It stays until they press Continue,
// so the recovery codes are not taken off the screen.
export function TwoStepNeeded({ org, onDone }: { org: string; onDone: () => void }) {
  useLang()
  const [on, setOn] = useState(false)
  return (
    <>
      <h1 className="text-2xl font-semibold">{t(N.h)}</h1>
      <p className="mt-2 max-w-xl text-sm text-muted">{t(N.p).replace('{0}', org)}</p>
      <TwoFactor onOn={setOn} />
      <div className="mt-6 flex flex-wrap items-center gap-3 border-t border-soft pt-6">
        {on && <><button type="button" className="btn btn-primary" onClick={onDone}>{t(N.go)}</button><span className="text-sm">{t(N.first)}</span></>}
        <button type="button" className="btn" onClick={() => void logout()}>{t(N.out)}</button>
      </div>
    </>)
}

const F = {
  h: { en: 'Two-step sign-in for everybody', ms: 'Log masuk dua langkah untuk semua orang', zh: '所有人都使用两步登录', ta: 'அனைவருக்கும் இருபடி உள்நுழைவு' },
  hint: { en: 'Whoever has none yet must set it up before LARIS opens for them, on the website and in the desktop app. Phones paired with the LARIS app go on working. API keys and AI tools are not affected.', ms: 'Sesiapa yang belum ada mesti menyediakannya sebelum LARIS dibuka untuk mereka, di laman web dan aplikasi desktop. Telefon yang dipasangkan dengan aplikasi LARIS terus berfungsi. Kunci API dan alat AI tidak terjejas.', zh: '还没有开启的人，必须先设置好才能使用 LARIS（网站和桌面应用都一样）。已与 LARIS 应用配对的手机照常使用。API 密钥和 AI 工具不受影响。', ta: 'இன்னும் அமைக்காதவர்கள், LARIS திறப்பதற்கு முன் அதை அமைக்க வேண்டும் (இணையதளத்திலும் கணினிச் செயலியிலும்). LARIS செயலியுடன் இணைத்த தொலைபேசிகள் தொடர்ந்து இயங்கும். API விசைகளும் AI கருவிகளும் பாதிக்கப்படாது.' },
  on: { en: 'Ask everybody for two-step sign-in', ms: 'Minta log masuk dua langkah daripada semua orang', zh: '要求所有人使用两步登录', ta: 'அனைவரிடமும் இருபடி உள்நுழைவைக் கேள்' },
  all: { en: 'Everybody who signs in with a password has it on.', ms: 'Semua yang log masuk dengan kata laluan sudah menghidupkannya.', zh: '所有用密码登录的人都已开启。', ta: 'கடவுச்சொல்லால் உள்நுழையும் அனைவரும் இதை இயக்கியுள்ளனர்.' },
  not: { en: 'Not yet: {0}.', ms: 'Belum: {0}.', zh: '尚未开启：{0}。', ta: 'இன்னும் இல்லை: {0}.' },
  own: { en: 'Switch it on for yourself first, under Account.', ms: 'Hidupkan untuk diri anda dahulu, di bawah Akaun.', zh: '请先在“账户”中为自己开启。', ta: 'முதலில் கணக்கு பகுதியில் உங்களுக்காக இயக்கவும்.' },
  open: { en: 'Open Account', ms: 'Buka Akaun', zh: '打开账户', ta: 'கணக்கைத் திற' },
  done: { en: 'Saved.', ms: 'Disimpan.', zh: '已保存。', ta: 'சேமிக்கப்பட்டது.' },
} satisfies Record<string, Text>
// Settings, Advanced (owner).
export function TwoStepForAll() {
  useLang()
  const s = useFetch<{ required: boolean; mine: boolean; people: number; without: string[] }>('/settings/two-step')
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  if (MOCK) return null
  const d = s.data
  const flip = () => { if (!d || busy) return; setBusy(true); void api('PUT', '/settings/two-step', { required: !d.required }).then(() => { toast(t(F.done)); s.reload() }, e => toast.error(msg(e))).finally(() => setBusy(false)) }
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="tfa-all">
      <h2 id="tfa-all" className="text-lg font-semibold">{t(F.h)}</h2>
      <p className="text-sm text-muted">{t(F.hint)}</p>
      <Async s={s} rows={2}>{d && <>
        <label className="flex min-h-11 items-center gap-3 font-semibold">
          <input type="checkbox" className="size-5 shrink-0 accent-(--accent)" checked={d.required} disabled={busy || (!d.mine && !d.required)} aria-describedby={d.mine ? undefined : 'tfa-own'} onChange={flip} />{t(F.on)}</label>
        {!d.mine && <p id="tfa-own" className="text-sm">{t(F.own)} <a className="link" href="#/account">{t(F.open)}</a></p>}
        <p className="text-sm [overflow-wrap:anywhere]" role="status">{d.without.length ? t(F.not).replace('{0}', d.without.join(', ')) : t(F.all)}</p>
      </>}</Async>
    </section>)
}
