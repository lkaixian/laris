import { useEffect, useRef, useState } from 'react'
import { login, loginGoogle, hostBusiness, door, takeNotice, takePrefill, checkApproval, startQr, ApiError, MOCK } from './api'
import { googleConfig, googleToken, GoogleCancelled, GOOGLE_OFF } from './google'
import { canPasskey, loginPasskey, passkeyClosed } from './passkey'
import type { Business, Way } from './api'
import type { CSSProperties, ReactNode } from 'react'
import { Brand } from './ui'
import { svgSrc } from './payPng'
import { LangSelect } from './SiteChrome'
import { HOME, OWN, STORE, HOUSE } from './own'
import { Icon } from './icons'
import './auth.css'
import { useBuddy } from './Buddy'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

const S = {
  kicker: { en: 'JS-SEZ readiness', ms: 'Kesediaan JS-SEZ', zh: 'JS-SEZ 就绪', ta: 'JS-SEZ தயார்நிலை' },
  heroH: { en: 'Get ready for JS-SEZ buyers.', ms: 'Bersedia untuk pembeli JS-SEZ.', zh: '为 JS-SEZ 买家做好准备。', ta: 'JS-SEZ வாங்குநர்களுக்குத் தயாராகுங்கள்.' },
  heroP: { en: 'Quotes, records and readiness checks, from the chats you already use.', ms: 'Sebut harga, rekod dan semakan kesediaan, daripada sembang yang anda sudah guna.', zh: '报价、记录和就绪检查，全在您常用的聊天里完成。', ta: 'நீங்கள் ஏற்கனவே பயன்படுத்தும் அரட்டைகளிலிருந்தே விலைப்புள்ளி, பதிவுகள், தயார்நிலை சோதனைகள்.' },
  stat1: { en: 'readiness checks', ms: 'semakan kesediaan', zh: '项就绪检查', ta: 'தயார்நிலை சோதனைகள்' },
  stat2: { en: 'prices set by AI', ms: 'harga ditetapkan AI', zh: '个价格由 AI 决定', ta: 'AI நிர்ணயிக்கும் விலைகள்' },
  stat3: { en: 'languages', ms: 'bahasa', zh: '种语言', ta: 'மொழிகள்' },
  kickerR: { en: 'Free to start', ms: 'Percuma untuk bermula', zh: '免费开始', ta: 'இலவசமாகத் தொடங்கு' },
  heroHR: { en: 'Open your free account in three steps.', ms: 'Buka akaun percuma anda dalam tiga langkah.', zh: '三步开通免费账户。', ta: 'மூன்று படிகளில் இலவசக் கணக்கைத் திற.' },
  rstat1: { en: 'free plan', ms: 'pelan percuma', zh: '免费套餐', ta: 'இலவசத் திட்டம்' }, rstat2: { en: 'quotes a month', ms: 'sebut harga sebulan', zh: '份报价每月', ta: 'மாதம் மேற்கோள்கள்' }, rstat3: { en: 'seat included', ms: 'tempat disertakan', zh: '个席位', ta: 'இருக்கை' },
  home: { en: 'Back to home', ms: 'Kembali ke laman utama', zh: '返回首页', ta: 'முகப்புக்குத் திரும்பு' },
  goSignIn: { en: 'LARIS, go to sign in', ms: 'LARIS, pergi ke log masuk', zh: 'LARIS，前往登录', ta: 'LARIS, உள்நுழைவுக்குச் செல்' },
  title: { en: 'Sign in', ms: 'Log masuk', zh: '登录', ta: 'உள்நுழை' },
  need: { en: 'Enter your email or username and your password.', ms: 'Masukkan e-mel atau nama pengguna dan kata laluan anda.', zh: '请输入您的邮箱或用户名以及密码。', ta: 'உங்கள் மின்னஞ்சல் அல்லது பயனர்பெயரையும் கடவுச்சொல்லையும் உள்ளிடவும்.' },
  fail: { en: 'Could not sign in.', ms: 'Tidak dapat log masuk.', zh: '无法登录。', ta: 'உள்நுழைய முடியவில்லை.' },
  choose: { en: 'Choose a business', ms: 'Pilih perniagaan', zh: '选择企业', ta: 'வணிகத்தைத் தேர்ந்தெடுக்கவும்' },
  chooseLead: { en: 'This email is used by more than one business. Pick the one to sign in to.', ms: 'E-mel ini digunakan oleh lebih daripada satu perniagaan. Pilih perniagaan untuk log masuk.', zh: '此邮箱被多家企业使用。请选择要登录的企业。', ta: 'இந்த மின்னஞ்சல் ஒன்றுக்கு மேற்பட்ட வணிகங்களால் பயன்படுத்தப்படுகிறது. உள்நுழைய வேண்டியதைத் தேர்ந்தெடுக்கவும்.' },
  business: { en: 'Business', ms: 'Perniagaan', zh: '企业', ta: 'வணிகம்' },
  signingIn: { en: 'Signing in...', ms: 'Sedang log masuk...', zh: '正在登录...', ta: 'உள்நுழைகிறது...' },
  next: { en: 'Continue', ms: 'Teruskan', zh: '继续', ta: 'தொடரவும்' },
  back: { en: 'Back', ms: 'Kembali', zh: '返回', ta: 'பின்செல்' },
  heading: { en: 'Sign in to LARIS', ms: 'Log masuk ke LARIS', zh: '登录 LARIS', ta: 'LARIS இல் உள்நுழைக' },
  tag: { en: 'Quote with confidence when supplier prices move.', ms: 'Beri sebut harga dengan yakin apabila harga pembekal berubah.', zh: '供应商价格变动时，报价依然有把握。', ta: 'சப்ளையர் விலைகள் மாறும்போதும் நம்பிக்கையுடன் மேற்கோள் தரவும்.' },
  user: { en: 'Email or username', ms: 'E-mel atau nama pengguna', zh: '邮箱或用户名', ta: 'மின்னஞ்சல் அல்லது பயனர்பெயர்' },
  pw: { en: 'Password', ms: 'Kata laluan', zh: '密码', ta: 'கடவுச்சொல்' },
  hide: { en: 'Hide', ms: 'Sembunyi', zh: '隐藏', ta: 'மறை' },
  show: { en: 'Show', ms: 'Tunjuk', zh: '显示', ta: 'காட்டு' },
  pwWord: { en: ' password', ms: ' kata laluan', zh: '密码', ta: ' கடவுச்சொல்' },
  caps: { en: 'Caps Lock is on.', ms: 'Caps Lock dihidupkan.', zh: '大写锁定已开启。', ta: 'Caps Lock இயக்கத்தில் உள்ளது.' },
  wait: { en: 'Wait a moment...', ms: 'Tunggu sebentar...', zh: '请稍候...', ta: 'சற்று காத்திருக்கவும்...' },
  help: { en: 'Help with signing in', ms: 'Bantuan log masuk', zh: '登录帮助', ta: 'உள்நுழைவு உதவி' },
  forgot: { en: 'Forgot password?', ms: 'Lupa kata laluan?', zh: '忘记密码？', ta: 'கடவுச்சொல்லை மறந்துவிட்டீர்களா?' },
  google: { en: 'Sign in with Google', ms: 'Log masuk dengan Google', zh: '使用 Google 登录', ta: 'Google மூலம் உள்நுழைக' },
  passkey: { en: 'Sign in with a passkey', ms: 'Log masuk dengan kunci laluan', zh: '使用通行密钥登录', ta: 'பாஸ்கீ மூலம் உள்நுழைக' },
  or: { en: 'or', ms: 'atau', zh: '或', ta: 'அல்லது' },
  googleNote: { en: 'Only works for an account you linked to Google under Account.', ms: 'Hanya berfungsi untuk akaun yang anda pautkan dengan Google di bawah Akaun.', zh: '仅适用于您在“账户”中已关联 Google 的账户。', ta: 'கணக்கு பக்கத்தில் Google உடன் இணைத்த கணக்குக்கு மட்டுமே வேலை செய்யும்.' },
  create: { en: 'Create a business account', ms: 'Cipta akaun perniagaan', zh: '创建企业账户', ta: 'வணிகக் கணக்கை உருவாக்கு' },
} satisfies Record<string, Text>

const COOLDOWN_MS = 3000 // button pause after a 429, so a held Enter key does not hammer the server

// Last business chosen per email, so the picker preselects it. Convenience only: a blocked or corrupt store is ignored.
const BIZ_KEY = 'laris.biz'
const lastBiz = (email: string): string => { try { return JSON.parse(localStorage.getItem(BIZ_KEY) ?? '{}')[email.toLowerCase()] ?? '' } catch { return '' } }
const rememberBiz = (email: string, id: string) => { try { const m = JSON.parse(localStorage.getItem(BIZ_KEY) ?? '{}'); m[email.toLowerCase()] = id; localStorage.setItem(BIZ_KEY, JSON.stringify(m)) } catch { /* storage blocked */ } }

const PERKS: Text[] = [{ en: 'Run the ten readiness checks on your own records', ms: 'Jalankan sepuluh semakan kesediaan pada rekod anda sendiri', zh: '用自己的记录跑十项就绪检查', ta: 'உங்கள் சொந்தப் பதிவுகளில் பத்து சோதனைகளை இயக்குங்கள்' },
    { en: 'Quote from Telegram or WhatsApp, priced by your rules', ms: 'Sebut harga dari Telegram atau WhatsApp, harga ikut peraturan anda', zh: '在 Telegram 或 WhatsApp 报价，按您的规则定价', ta: 'டெலிகிராம் அல்லது வாட்ஸ்அப்பில் மேற்கோள்' },
    { en: 'Nothing goes to a customer until you approve it', ms: 'Tiada apa dihantar kepada pelanggan tanpa kelulusan anda', zh: '您批准前不会发给客户任何内容', ta: 'நீங்கள் ஒப்புக்கொள்ளும் வரை எதுவும் செல்லாது' }]

// The first page of a business's own server: its name and logo, the way in, and the few places a person may need before that. Nothing about LARIS plans.
const OWN_LINKS: [string, Text][] = [
  ['/download', { en: 'Get the apps', ms: 'Dapatkan aplikasi', zh: '获取应用', ta: 'செயலிகளைப் பெறுங்கள்' }],
  ['#/support', { en: 'Help', ms: 'Bantuan', zh: '帮助', ta: 'உதவி' }],
  ['/status', { en: 'Is the server working?', ms: 'Adakah pelayan berfungsi?', zh: '服务器正常吗？', ta: 'சேவையகம் இயங்குகிறதா?' }],
  ['#/report', { en: 'Report a problem', ms: 'Lapor masalah', zh: '报告问题', ta: 'சிக்கலைத் தெரிவிக்கவும்' }],
  ['/privacy', { en: 'Privacy', ms: 'Privasi', zh: '隐私', ta: 'தனியுரிமை' }],
]
function OwnPage({ dark, children }: { dark: boolean; children: ReactNode }) {
  const b = hostBusiness()
  return (
    <main id="content" tabIndex={-1} className="auth-page">
      <div className="own-shell">
        <header className="own-who">
          {b?.logo_url && <img src={b.logo_url} alt="" className="own-logo" />}
          {b ? <p className="own-name">{b.name}</p> : <Brand dark={dark} />}
          {b && <p className="own-by">{t(STORE ? { en: 'Runs on LARIS, with its own database', ms: 'Menggunakan LARIS, dengan pangkalan data sendiri', zh: '使用 LARIS，拥有独立数据库', ta: 'LARIS இல், சொந்தத் தரவுத்தளத்துடன் இயங்குகிறது' } : { en: 'Runs on LARIS, on its own server', ms: 'Menggunakan LARIS, di pelayan sendiri', zh: '使用 LARIS，运行在自己的服务器上', ta: 'LARIS இல், சொந்த சேவையகத்தில் இயங்குகிறது' })}</p>}
        </header>
        <div className="auth-form own-form grid content-center gap-4">{children}</div>
        <nav className="own-links" aria-label={t({ en: 'Other pages', ms: 'Halaman lain', zh: '其他页面', ta: 'பிற பக்கங்கள்' })}>
          {HOME && <a href={HOME}>{t({ en: 'Home page', ms: 'Laman utama', zh: '主页', ta: 'முகப்புப் பக்கம்' })}</a>}
          {OWN_LINKS.map(([to, l]) => <a key={to} href={to}>{t(l)}</a>)}
          {STORE && door.frontDoor && <a href={door.frontDoor + '/#/open'}>{t({ en: 'Another business', ms: 'Perniagaan lain', zh: '其他商家', ta: 'வேறு வணிகம்' })}</a>}
          <LangSelect />
        </nav>
      </div>
    </main>
  )
}

// Full-bleed centred page for sign-in, register, verify and reset: logo, theme toggle, then the card(s). No sidebar.
// The logo always links to sign-in; `onBrand` lets a page intercept the click (e.g. confirm before leaving a half-done sign-up).
export function AuthPage({ dark, children, onBrand, busy, oops, mode = 'login' }: { mode?: 'login' | 'register'; busy?: boolean; oops?: boolean; dark: boolean; setDark?: (d: boolean) => void; children: ReactNode; onBrand?: (e: { preventDefault: () => void }) => void }) {
  useLang()
  const { robot, watch } = useBuddy(busy, oops)
  if (HOUSE) return <OwnPage dark={dark}>{children}</OwnPage>
  const rise = (i: number) => ({ '--i': i } as CSSProperties)
  return (
    <main id="content" tabIndex={-1} className={`auth-page auth-${mode}`}>
      <div className="auth-shell">
        <header className="auth-head auth-bar auth-rise" style={rise(0)}>
          <a href="#/login" aria-label={t(S.goSignIn)} onClick={onBrand}><Brand dark={dark} /></a>
          <a href="#/welcome" onClick={onBrand} className="auth-home"><span className="coin"><Icon name="home" className="size-5" /></span><Icon name="left" className="arr" />{t(S.home)}</a>
        </header>
        <section className="auth-hero auth-rise" style={rise(1)} aria-label="LARIS">
          <span className="auth-kicker"><i aria-hidden />{t(mode === 'register' ? S.kickerR : S.kicker)}</span>
          <h2>{t(mode === 'register' ? S.heroHR : S.heroH)}</h2>
          {mode === 'register'
            ? <ul className="auth-perks">{PERKS.map(p => <li key={p.en}><Icon name="check" className="size-4" />{t(p)}</li>)}</ul>
            : <p className="lead">{t(S.heroP)}</p>}
          {robot}
        </section>
        <div className="auth-form auth-card auth-rise grid gap-6" style={rise(2)} {...watch}>{children}</div>
        <div className="auth-stats" aria-hidden>
          {(mode === 'register' ? [['RM 0', S.rstat1], ['20', S.rstat2], ['1', S.rstat3]] : [['10', S.stat1], ['0', S.stat2], ['4', S.stat3]]).map(([n, l], i) => <div key={i} className="auth-stat auth-rise" style={rise(3 + i)}><b>{n as string}</b><span>{t(l as Text)}</span></div>)}
        </div>
      </div>
    </main>
  )
}

const WAY: Record<Way, Text> = {
  app: { en: 'Approve on my phone instead', ms: 'Luluskan pada telefon saya', zh: '改为在手机上批准', ta: 'என் தொலைபேசியில் அனுமதிக்கிறேன்' },
  totp: { en: 'Use my authenticator app instead', ms: 'Guna aplikasi pengesah saya', zh: '改用验证器应用', ta: 'என் authenticator செயலியைப் பயன்படுத்துகிறேன்' },
  email: { en: 'E-mail me a code instead', ms: 'E-melkan kod kepada saya', zh: '改为发送邮箱验证码', ta: 'குறியீட்டை மின்னஞ்சலில் அனுப்பு' },
}

const Q = {
  h: { en: 'Scan with your phone', ms: 'Imbas dengan telefon anda', zh: '用手机扫描', ta: 'உங்கள் தொலைபேசியால் ஸ்கேன் செய்யவும்' },
  a: { en: 'Point your phone\'s camera at the code.', ms: 'Halakan kamera telefon anda pada kod.', zh: '将手机相机对准二维码。', ta: 'தொலைபேசி கேமராவைக் குறியீட்டின் மீது காட்டவும்.' },
  b: { en: 'Open the page it finds, and press Open the LARIS app.', ms: 'Buka halaman yang ditemui, dan tekan Buka aplikasi LARIS.', zh: '打开识别出的页面，点击“打开 LARIS 应用”。', ta: 'அது காட்டும் பக்கத்தைத் திறந்து, LARIS செயலியைத் திற என்பதை அழுத்தவும்.' },
  c: { en: 'Confirm with your fingerprint or screen lock.', ms: 'Sahkan dengan cap jari atau kunci skrin.', zh: '用指纹或屏幕锁确认。', ta: 'கைரேகை அல்லது திரைப் பூட்டால் உறுதிசெய்யவும்.' },
  alt: { en: 'QR code to sign in', ms: 'Kod QR untuk log masuk', zh: '登录二维码', ta: 'உள்நுழைவுக்கான QR குறியீடு' },
  wait: { en: 'Waiting for your phone. The code works for two minutes.', ms: 'Menunggu telefon anda. Kod sah selama dua minit.', zh: '正在等待您的手机，二维码两分钟内有效。', ta: 'உங்கள் தொலைபேசிக்காகக் காத்திருக்கிறது. குறியீடு இரண்டு நிமிடங்கள் செல்லும்.' },
  btn: { en: 'Scan with the LARIS app', ms: 'Imbas dengan aplikasi LARIS', zh: '用 LARIS 应用扫码登录', ta: 'LARIS செயலியால் ஸ்கேன் செய்யவும்' },
} satisfies Record<string, Text>
// The app only talks to an https address, and a phone cannot scan its own screen.
const canScan = !MOCK && (location.protocol === 'https:' || location.hostname === 'localhost') && !/Android|iPhone|iPad/.test(navigator.userAgent)

// Sign-in screen. Accounts come from self-service sign-up (#/register), an owner (Team page) or `scripts/create_token.py account`.
export default function Login({ dark, setDark, onDone }: { dark: boolean; setDark: (d: boolean) => void; onDone: () => void; demo?: boolean }) {
  const [lang] = useLang()
  const [username, setUsername] = useState(takePrefill)  // the email from sign-up or reset, when there is one
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [needCode, setNeedCode] = useState(false)
  const [approval, setApproval] = useState<NonNullable<ApiError['approval']>>()  // waiting for the phone
  const [ways, setWays] = useState<Way[]>([])  // the ways this person has on, when the second step was asked for
  const [byEmail, setByEmail] = useState(false)  // the code is one we e-mailed, not one from an app
  const [show, setShow] = useState(false)
  const [caps, setCaps] = useState(false)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [cooling, setCooling] = useState(false)
  const [notice] = useState(takeNotice)  // 'Your session ended' or 'Your account is ready'; read once
  const [choices, setChoices] = useState<Business[]>()  // set after 409 choose_business: the picker step. Credentials stay in this component's memory only.
  const [biz, setBiz] = useState('')
  const [gtok, setGtok] = useState('')  // a Google sign-in waiting for a second step or a business choice (kept in memory only)
  const [gOn, setGOn] = useState<boolean>()  // undefined until the server has answered; the button is grey unless it says yes
  useEffect(() => { void googleConfig().then(c => setGOn(c.enabled)) }, [])
  const first = useRef<HTMLInputElement>(null)
  const pw = useRef<HTMLInputElement>(null)
  useEffect(() => { document.title = `${t(S.title)} · ${hostBusiness()?.name ?? 'LARIS'}`; (username ? pw : first).current?.focus() }, [lang])  // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { if (choices) document.getElementById('biz-' + biz)?.focus() }, [choices])  // eslint-disable-line react-hooks/exhaustive-deps
  const submit = async (businessId?: string, newCode = false, fresh?: string, use?: Way) => {
    if (busy || cooling) return
    const g = fresh ?? gtok
    if (!g && (!username.trim() || !password)) { setErr(t(S.need)); (username.trim() ? pw : first).current?.focus(); return }
    setBusy(true); setErr('')
    try {
      if (g) await loginGoogle(g, businessId, newCode ? undefined : code.trim() || undefined, use)
      else { await login(username.trim(), password, businessId, newCode ? undefined : code.trim() || undefined, use); if (businessId) rememberBiz(username.trim(), businessId) }
      onDone()
    }
    catch (e) {
      if (e instanceof ApiError && e.methods) setWays(e.methods)
      if (e instanceof ApiError && e.code === 'choose_business' && e.businesses?.length) {
        const l = lastBiz(username.trim())
        setBiz(e.businesses.some(b => b.id === l) ? l : e.businesses[0].id); setChoices(e.businesses); setBusy(false); return
      }
      if (e instanceof ApiError && e.approval) { setApproval(e.approval); setChoices(undefined); setBusy(false); return }
      const second = e instanceof ApiError && (e.code === 'totp_required' || e.code === 'bad_code' || e.code === 'email_code_required')  // the password was right
      if (second) { setNeedCode(true); setCode(''); if (e.code !== 'bad_code') setByEmail(e.code === 'email_code_required') }
      setChoices(undefined)  // any other answer (wrong password, 429) goes back to the form with the normal error
      setErr(e instanceof ApiError ? e.message : t(S.fail))
      if (e instanceof ApiError && e.status === 429) { setCooling(true); setTimeout(() => setCooling(false), COOLDOWN_MS) }
      if (g && !second && !(e instanceof ApiError && e.code === 'choose_business')) setGtok('')  // the Google sign-in itself failed: start again
      if (!second && (!(e instanceof ApiError) || (e.status >= 400 && e.status < 500 && e.status !== 429))) setPassword('')  // keep it on network, timeout and server errors: nothing was wrong with the password
      pw.current?.focus()
    } finally { setBusy(false) }
  }

  // The other ways this person has on: LARIS is asked again, for that one.
  const others = (now: Way) => ways.filter(w => w !== now).map(w => (
    <button key={w} type="button" className="btn text-sm" disabled={busy || cooling} onClick={() => { setApproval(undefined); setNeedCode(false); setCode(''); void submit(biz || undefined, true, undefined, w) }}>{t(WAY[w])}</button>))

  const google = async () => {
    if (busy || cooling) return
    setErr('')
    try { const tok = await googleToken(); setGtok(tok); await submit(undefined, false, tok) }
    catch (e) { if (!(e instanceof GoogleCancelled)) setErr(e instanceof ApiError ? e.message : t(S.fail)) }
  }

  const passkey = async () => {
    if (busy || cooling) return
    setBusy(true); setErr('')
    try { await loginPasskey(); onDone() }
    catch (e) { if (!passkeyClosed(e)) setErr(e instanceof ApiError ? e.message : t(S.fail)) }
    finally { setBusy(false) }
  }

  useEffect(() => {  // ask every two seconds whether the phone has answered
    if (!approval) return
    let stop = false
    const timer = setInterval(async () => {
      try { if (await checkApproval(approval.challenge, approval.secret, gtok ? undefined : username.trim()) === 'approved' && !stop) { stop = true; onDone() } }
      catch (e) { if (!stop) { stop = true; setApproval(undefined); setPassword(''); setErr(e instanceof ApiError ? e.message : t(S.fail)) } }
    }, 2000)
    return () => { stop = true; clearInterval(timer) }
  }, [approval])  // eslint-disable-line react-hooks/exhaustive-deps

  const scan = async () => {
    if (busy || cooling) return
    setBusy(true); setErr('')
    try { setUsername(''); setPassword(''); setApproval(await startQr()) }
    catch (e) { setErr(e instanceof ApiError ? e.message : t(S.fail)) }
    finally { setBusy(false) }
  }

  if (approval?.qr) return (
    <AuthPage dark={dark} setDark={setDark} busy={false} oops={false}>
      <div className="card grid justify-items-start gap-4">
        <h1 className="text-lg font-semibold">{t(Q.h)}</h1>
        <ol className="grid list-decimal gap-1 pl-5 text-sm"><li>{t(Q.a)}</li><li>{t(Q.b)}</li><li>{t(Q.c)}</li></ol>
        <img className="size-60 bg-white p-2" alt={t(Q.alt)} src={svgSrc(approval.qr)} />
        <p role="status" className="text-sm text-muted">{t(Q.wait)}</p>
        <button type="button" className="btn" onClick={() => setApproval(undefined)}>{t({ en: 'Cancel', ms: 'Batal', zh: '取消', ta: 'ரத்து' })}</button>
      </div>
    </AuthPage>)

  if (approval) return (
    <AuthPage dark={dark} setDark={setDark} busy={false} oops={false}>
      <div className="card grid gap-4" role="status" aria-live="polite">
        <h1 className="text-lg font-semibold">{t({ en: 'Approve this sign-in on your phone', ms: 'Luluskan log masuk ini pada telefon anda', zh: '请在手机上批准此次登录', ta: 'இந்த உள்நுழைவை உங்கள் தொலைபேசியில் அனுமதிக்கவும்' })}</h1>
        <p className="text-sm">{t({ en: 'Open the LARIS app and type this number:', ms: 'Buka aplikasi LARIS dan taip nombor ini:', zh: '打开 LARIS 应用，输入这个数字：', ta: 'LARIS செயலியைத் திறந்து இந்த எண்ணை உள்ளிடவும்:' })}</p>
        <p className="text-5xl font-semibold tabular-nums" aria-label={String(approval.number)}>{approval.number}</p>
        <p className="text-sm text-muted">{t({ en: 'If you did not just try to sign in, choose No in the app.', ms: 'Jika bukan anda yang cuba log masuk, pilih Tidak dalam aplikasi.', zh: '如果不是您本人在登录，请在应用中选择“否”。', ta: 'நீங்கள் உள்நுழைய முயலவில்லை எனில், செயலியில் இல்லை என்பதைத் தேர்ந்தெடுக்கவும்.' })}</p>
        <div className="flex flex-wrap gap-2">
          {others('app')}
          <button type="button" className="btn" onClick={() => { setApproval(undefined); setByEmail(false); setCode(''); setNeedCode(true) }}>{t({ en: 'No phone? Use a recovery code', ms: 'Tiada telefon? Guna kod pemulihan', zh: '手机不在身边？使用恢复码', ta: 'தொலைபேசி இல்லையா? மீட்புக் குறியீட்டைப் பயன்படுத்தவும்' })}</button>
          <button type="button" className="btn" onClick={() => { setApproval(undefined); setPassword(''); setGtok('') }}>{t({ en: 'Cancel', ms: 'Batal', zh: '取消', ta: 'ரத்து' })}</button>
        </div>
      </div>
    </AuthPage>)

  if (choices) return (
    <AuthPage dark={dark} setDark={setDark} busy={busy} oops={!!err}>
      <form className="card grid gap-4" onSubmit={e => { e.preventDefault(); submit(biz) }} aria-labelledby="choose-h" noValidate>
        <div>
          <h1 id="choose-h" tabIndex={-1} className="text-2xl font-semibold">{t(S.choose)}</h1>
          <p className="mt-1 text-sm text-muted">{t(S.chooseLead)}</p>
        </div>
        <fieldset className="grid gap-2">
          <legend className="sr-only">{t(S.business)}</legend>
          {choices.map(b => (
            <label key={b.id} className={`flex min-h-11 cursor-pointer items-center gap-3 rounded-ui border p-3 text-sm font-semibold ${biz === b.id ? 'border-accent bg-tint' : 'border-soft'}`}>
              <input id={'biz-' + b.id} type="radio" name="business" value={b.id} checked={biz === b.id} onChange={() => setBiz(b.id)} />
              <span className="min-w-0 break-words">{b.name}</span>
            </label>
          ))}
        </fieldset>
        {err && <p role="alert" className="text-sm text-warn">{err}</p>}
        <div className="flex flex-wrap gap-2">
          <button type="submit" className="btn btn-primary" aria-disabled={busy || undefined}>{busy ? t(S.signingIn) : t(S.next)}</button>
          <button type="button" className="btn" onClick={() => { setChoices(undefined); setErr(''); requestAnimationFrame(() => pw.current?.focus()) }}>{t(S.back)}</button>
        </div>
      </form>
    </AuthPage>
  )

  return (
    <AuthPage dark={dark} setDark={setDark} busy={busy} oops={!!err}>
      <form className="card grid gap-4" onSubmit={e => { e.preventDefault(); submit() }} aria-labelledby="signin" noValidate>
        <div>
          <h1 id="signin" tabIndex={-1} className="text-2xl font-semibold">{t(S.heading)}</h1>
          {!HOUSE && <p className="mt-1 text-sm text-muted">{t(S.tag)}</p>}
        </div>
        {door.locked && !err && <p role="status" className="rounded-ui border border-soft bg-tint p-2 text-sm">{t({ en: 'LARIS was restarted, so this business is still locked. Sign in with your password to open it for everybody. Google, passkey and phone sign-in work again after that.', ms: 'LARIS telah dimulakan semula, jadi perniagaan ini masih berkunci. Log masuk dengan kata laluan anda untuk membukanya bagi semua orang. Log masuk Google, passkey dan telefon berfungsi semula selepas itu.', zh: 'LARIS 已重启，本商家仍处于锁定状态。请用密码登录，为所有人打开。之后 Google、通行密钥和手机登录即可恢复使用。', ta: 'LARIS மறுதொடங்கப்பட்டதால் இவ்வணிகம் இன்னும் பூட்டியுள்ளது. எல்லோருக்கும் திறக்க உங்கள் கடவுச்சொல்லால் உள்நுழையவும். Google, passkey, தொலைபேசி உள்நுழைவு அதன் பின் மீண்டும் இயங்கும்.' })}</p>}
        {notice && !err && <p role="status" className="rounded-ui border border-soft bg-tint p-2 text-sm">{notice}</p>}
        <label className="flex flex-col gap-1 text-sm font-semibold">{t(S.user)}
          <input ref={first} className="input font-normal" autoComplete="username" autoCapitalize="none" spellCheck={false}
            aria-describedby={err ? 'signin-err' : undefined} value={username} onChange={e => setUsername(e.target.value)} />
        </label>
        <label className="flex flex-col gap-1 text-sm font-semibold">{t(S.pw)}
          <span className="flex gap-2">
            <input ref={pw} className="input min-w-0 flex-1 font-normal" type={show ? 'text' : 'password'} autoComplete="current-password"
              aria-describedby={err ? 'signin-err' : caps ? 'signin-caps' : undefined}
              value={password} onChange={e => setPassword(e.target.value)}
              onKeyUp={e => setCaps(e.getModifierState('CapsLock'))} onBlur={() => setCaps(false)} />
            <button type="button" className="btn" aria-pressed={show} onClick={() => setShow(!show)}>{show ? t(S.hide) : t(S.show)}<span className="sr-only">{t(S.pwWord)}</span></button>
          </span>
        </label>
        {needCode && <label className="flex flex-col gap-1 text-sm font-semibold">{byEmail
          ? t({ en: 'The 6-digit code we e-mailed you, or a recovery code', ms: 'Kod 6 digit yang kami e-melkan kepada anda, atau kod pemulihan', zh: '我们发到您邮箱的 6 位验证码，或恢复码', ta: 'நாங்கள் மின்னஞ்சலில் அனுப்பிய 6 இலக்கக் குறியீடு அல்லது மீட்புக் குறியீடு' })
          : t({ en: 'Code from your authenticator app, or a recovery code', ms: 'Kod daripada aplikasi pengesah, atau kod pemulihan', zh: '验证器应用中的验证码，或恢复码', ta: 'Authenticator செயலிக் குறியீடு அல்லது மீட்புக் குறியீடு' })}
          <input autoFocus className="input font-normal" autoComplete="one-time-code" maxLength={20} value={code} onChange={e => setCode(e.target.value)} /></label>}
        {needCode && byEmail && <button type="button" className="btn w-fit text-sm" disabled={busy || cooling} onClick={() => void submit(biz || undefined, true, undefined, 'email')}>{t({ en: 'E-mail me a new code', ms: 'E-melkan kod baharu kepada saya', zh: '重新发送验证码', ta: 'புதிய குறியீட்டை மின்னஞ்சலில் அனுப்பு' })}</button>}
        {needCode && ways.length > 1 && <div className="flex flex-wrap gap-2">{others(byEmail ? 'email' : 'totp')}</div>}
        {caps && <p id="signin-caps" role="status" className="text-sm text-muted">{t(S.caps)}</p>}
        {err && <p id="signin-err" role="alert" className="text-sm text-warn">{err}</p>}
        <button type="submit" className="btn btn-primary" aria-disabled={busy || cooling || undefined}>{busy ? t(S.signingIn) : cooling ? t(S.wait) : t(S.title)}</button>
        {(!OWN || canPasskey || canScan || gOn) && !door.locked && <div className="grid gap-2">
          <p className="flex items-center gap-3 text-sm text-muted" aria-hidden="true"><span className="h-px flex-1 bg-soft" />{t(S.or)}<span className="h-px flex-1 bg-soft" /></p>
          {canPasskey && <button type="button" className="btn" aria-disabled={busy || cooling || undefined} onClick={() => void passkey()}>{t(S.passkey)}</button>}
          {canScan && <button type="button" className="btn" aria-disabled={busy || cooling || undefined} onClick={() => void scan()}>{t(Q.btn)}</button>}
          {(!OWN || gOn) && <><button type="button" className="btn" disabled={!gOn || busy || cooling} aria-describedby="google-note" onClick={() => void google()}>{t(S.google)}</button>
          <p id="google-note" className="text-xs text-muted">{t(gOn === false ? GOOGLE_OFF : S.googleNote)}</p></>}
        </div>}
        <p className="flex flex-wrap items-center justify-between gap-x-4 text-sm">
          <a className="link inline-flex min-h-11 items-center" href="#/forgot">{t(S.forgot)}</a>
          <a className="link inline-flex min-h-11 items-center" href="#/support/sign-in">{t(S.help)}</a>
          {!HOUSE && <a className="link inline-flex min-h-11 items-center" href="#/register">{t(S.create)}</a>}
          {STORE && <a className="link inline-flex min-h-11 items-center" href="#/recover">{t({ en: 'Use the recovery code', ms: 'Guna kod pemulihan', zh: '使用恢复码', ta: 'மீட்புக் குறியீட்டைப் பயன்படுத்து' })}</a>}
          {door.stores && <a className="link inline-flex min-h-11 items-center" href="#/open">{t({ en: 'My business has its own address', ms: 'Perniagaan saya ada alamat sendiri', zh: '我的商家有自己的地址', ta: 'என் வணிகத்திற்குச் சொந்த முகவரி உண்டு' })}</a>}
        </p>
      </form>
    </AuthPage>
  )
}
