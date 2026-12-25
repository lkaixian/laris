import { useEffect, useRef, useState } from 'react'
import { api, publicApi, setNotice, setPrefill, ApiError } from './api'
import { AuthPage } from './Login'
import { Card, Checklist, Field } from './Signup'
import { msg, useFetch } from './ui'
import { Icon } from './icons'
import { useToast } from './Toast'
import { t, useLang } from './i18n'

// Businesses with a database of their own (docs/STORES.md): the way to their address, the recovery code, and the owner's settings for it.
const S = {
  title: { en: 'Open your business', ms: 'Buka perniagaan anda', zh: '打开您的商家', ta: 'உங்கள் வணிகத்தைத் திறக்கவும்' },
  lead: { en: 'Every business has its own address on LARIS, and signs in there.', ms: 'Setiap perniagaan mempunyai alamatnya sendiri di LARIS, dan log masuk di sana.', zh: '每个商家在 LARIS 都有自己的地址，并在那里登录。', ta: 'ஒவ்வொரு வணிகத்திற்கும் LARIS இல் சொந்த முகவரி உண்டு; அங்கேயே உள்நுழைய வேண்டும்.' },
  label: { en: 'Address name', ms: 'Nama alamat', zh: '地址名称', ta: 'முகவரிப் பெயர்' },
  hint: { en: 'The first part of the address, for example kedai-ali. It is in your invitation email.', ms: 'Bahagian pertama alamat, contohnya kedai-ali. Ia ada dalam e-mel jemputan anda.', zh: '地址的第一部分，例如 kedai-ali。邀请邮件中可以找到。', ta: 'முகவரியின் முதல் பகுதி, எடுத்துக்காட்டாக kedai-ali. அது உங்கள் அழைப்பு மின்னஞ்சலில் உள்ளது.' },
  go: { en: 'Go to sign-in', ms: 'Pergi ke log masuk', zh: '前往登录', ta: 'உள்நுழைவுக்குச் செல்' },
  wait: { en: 'Looking...', ms: 'Mencari...', zh: '查找中...', ta: 'தேடுகிறது...' },
  empty: { en: 'Type your business\'s address name.', ms: 'Taip nama alamat perniagaan anda.', zh: '请输入商家的地址名称。', ta: 'உங்கள் வணிகத்தின் முகவரிப் பெயரைத் தட்டச்சு செய்யவும்.' },
  none: { en: 'No business uses this address. Check the spelling.', ms: 'Tiada perniagaan menggunakan alamat ini. Semak ejaannya.', zh: '没有商家使用此地址，请检查拼写。', ta: 'இந்த முகவரியை எந்த வணிகமும் பயன்படுத்தவில்லை. எழுத்துகளைச் சரிபார்க்கவும்.' },
  before: { en: 'Opened on this browser before', ms: 'Pernah dibuka pada pelayar ini', zh: '此浏览器打开过的商家', ta: 'இந்த உலாவியில் முன்பு திறந்தவை' },
  forget: { en: 'Forget', ms: 'Lupakan', zh: '移除', ta: 'மற' },
  main: { en: 'Sign in here instead', ms: 'Log masuk di sini', zh: '改在此处登录', ta: 'இங்கேயே உள்நுழைக' },
  recTitle: { en: 'Open with the recovery code', ms: 'Buka dengan kod pemulihan', zh: '使用恢复码打开', ta: 'மீட்புக் குறியீட்டால் திற' },
  recLead: { en: 'For the owner, when nobody can sign in. The code opens this business\'s records and sets a new password for you.', ms: 'Untuk pemilik, apabila tiada siapa boleh log masuk. Kod ini membuka rekod perniagaan dan menetapkan kata laluan baharu untuk anda.', zh: '供老板在无人能登录时使用。恢复码会打开商家的记录，并为您设置新密码。', ta: 'யாராலும் உள்நுழைய முடியாதபோது உரிமையாளருக்காக. இக்குறியீடு வணிகப் பதிவுகளைத் திறந்து உங்களுக்குப் புதிய கடவுச்சொல்லை அமைக்கும்.' },
  code: { en: 'Recovery code', ms: 'Kod pemulihan', zh: '恢复码', ta: 'மீட்புக் குறியீடு' },
  codeHint: { en: '24 letters and digits in six groups', ms: '24 huruf dan digit dalam enam kumpulan', zh: '六组共 24 个字母和数字', ta: 'ஆறு குழுக்களில் 24 எழுத்துகளும் இலக்கங்களும்' },
  login: { en: 'Your email or user name', ms: 'E-mel atau nama pengguna anda', zh: '您的邮箱或用户名', ta: 'உங்கள் மின்னஞ்சல் அல்லது பயனர் பெயர்' },
  pw: { en: 'New password', ms: 'Kata laluan baharu', zh: '新密码', ta: 'புதிய கடவுச்சொல்' },
  open: { en: 'Open and set password', ms: 'Buka dan tetapkan kata laluan', zh: '打开并设置密码', ta: 'திறந்து கடவுச்சொல்லை அமை' },
  opened: { en: 'It is open. Sign in with your new password.', ms: 'Sudah dibuka. Log masuk dengan kata laluan baharu anda.', zh: '已打开。请用新密码登录。', ta: 'திறக்கப்பட்டது. புதிய கடவுச்சொல்லால் உள்நுழையவும்.' },
  back: { en: 'Back to sign-in', ms: 'Kembali ke log masuk', zh: '返回登录', ta: 'உள்நுழைவுக்குத் திரும்பு' },
  ready: { en: 'Your business is ready', ms: 'Perniagaan anda sudah sedia', zh: '您的商家已准备好', ta: 'உங்கள் வணிகம் தயார்' },
  addr: { en: 'Your address', ms: 'Alamat anda', zh: '您的地址', ta: 'உங்கள் முகவரி' },
  keep: { en: 'Keep this code somewhere safe, on paper or in a password manager. Your records are locked with a key only your people have. If everybody forgets their password, this code is the only way back in. We cannot make another one for you.', ms: 'Simpan kod ini di tempat selamat, pada kertas atau dalam pengurus kata laluan. Rekod anda dikunci dengan kunci yang hanya dimiliki oleh orang anda. Jika semua orang terlupa kata laluan, kod ini satu-satunya jalan masuk. Kami tidak boleh membuat yang lain untuk anda.', zh: '请把此恢复码保存在安全的地方，写在纸上或存入密码管理器。您的记录由只有您的人员持有的密钥锁住。如果所有人都忘记密码，这是唯一的入口，我们无法为您重新生成。', ta: 'இக்குறியீட்டைத் தாளிலோ கடவுச்சொல் மேலாளரிலோ பாதுகாப்பாக வைத்திருங்கள். உங்கள் பதிவுகள் உங்கள் ஆட்களிடம் மட்டுமே உள்ள சாவியால் பூட்டப்பட்டுள்ளன. எல்லோரும் கடவுச்சொல்லை மறந்தால் இதுவே ஒரே வழி. எங்களால் வேறொன்றை உருவாக்க முடியாது.' },
  copy: { en: 'Copy code', ms: 'Salin kod', zh: '复制恢复码', ta: 'குறியீட்டை நகலெடு' },
  copied: { en: 'Copied', ms: 'Disalin', zh: '已复制', ta: 'நகலெடுக்கப்பட்டது' },
  noCopy: { en: 'Could not copy. Select the code and copy it yourself.', ms: 'Tidak dapat disalin. Pilih kod dan salin sendiri.', zh: '无法复制，请选中后自行复制。', ta: 'நகலெடுக்க முடியவில்லை. குறியீட்டைத் தேர்ந்து நீங்களே நகலெடுக்கவும்.' },
  saved: { en: 'I have kept the code', ms: 'Saya sudah menyimpan kod ini', zh: '我已保存恢复码', ta: 'குறியீட்டைச் சேமித்துவிட்டேன்' },
  own: { en: 'Your own database', ms: 'Pangkalan data anda sendiri', zh: '您的独立数据库', ta: 'உங்கள் சொந்தத் தரவுத்தளம்' },
  own1: { en: 'This business\'s records are in a database of their own, apart from every other business. The key is held by the people who sign in here, and by the recovery code.', ms: 'Rekod perniagaan ini berada dalam pangkalan datanya sendiri, berasingan daripada perniagaan lain. Kuncinya dipegang oleh orang yang log masuk di sini, dan oleh kod pemulihan.', zh: '本商家的记录存放在独立的数据库中，与其他商家分开。密钥由在此登录的人员和恢复码持有。', ta: 'இவ்வணிகத்தின் பதிவுகள் மற்ற வணிகங்களிலிருந்து பிரிந்து, தனித் தரவுத்தளத்தில் உள்ளன. சாவி இங்கு உள்நுழைபவர்களிடமும் மீட்புக் குறியீட்டிடமும் உள்ளது.' },
  night: { en: 'Open by itself after a restart', ms: 'Buka sendiri selepas dimulakan semula', zh: '重启后自动打开', ta: 'மறுதொடக்கத்திற்குப் பின் தானாகத் திற' },
  night1: { en: 'Off: after LARIS restarts, customer links, messages and reminders wait until one of you signs in. On: they go on at once, but the server then keeps a copy of the key.', ms: 'Mati: selepas LARIS dimulakan semula, pautan pelanggan, mesej dan peringatan menunggu sehingga seorang daripada anda log masuk. Hidup: semuanya terus berjalan, tetapi pelayan menyimpan satu salinan kunci.', zh: '关闭：LARIS 重启后，客户链接、消息和提醒会等到你们有人登录。开启：立即继续，但服务器会保留一份密钥。', ta: 'அணை: LARIS மறுதொடங்கிய பின், உங்களில் ஒருவர் உள்நுழையும் வரை வாடிக்கையாளர் இணைப்புகள், செய்திகள், நினைவூட்டல்கள் காத்திருக்கும். இயக்கு: உடனே தொடரும், ஆனால் சேவையகம் சாவியின் நகலை வைத்திருக்கும்.' },
  newCode: { en: 'Make a new recovery code', ms: 'Buat kod pemulihan baharu', zh: '生成新的恢复码', ta: 'புதிய மீட்புக் குறியீட்டை உருவாக்கு' },
  newLead: { en: 'The old code stops working. Your password confirms it is you.', ms: 'Kod lama tidak lagi berfungsi. Kata laluan mengesahkan ini anda.', zh: '旧的恢复码将失效。请用密码确认身份。', ta: 'பழைய குறியீடு செயலிழக்கும். கடவுச்சொல் இது நீங்கள்தான் என உறுதிசெய்யும்.' },
  yourPw: { en: 'Your password', ms: 'Kata laluan anda', zh: '您的密码', ta: 'உங்கள் கடவுச்சொல்' },
}

interface Place { name: string; url: string }
const KEY = 'laris.places'
const places = (): Place[] => { try { const x = JSON.parse(localStorage.getItem(KEY) ?? '[]'); return Array.isArray(x) ? x.filter(p => typeof p?.name === 'string' && /^https?:\/\//.test(p?.url)) : [] } catch { return [] } }
const keepPlaces = (p: Place[]) => { try { localStorage.setItem(KEY, JSON.stringify(p.slice(0, 6))) } catch { /* storage blocked: it just is not remembered */ } }

/** What somebody types or pastes: "kedai-ali", or the whole address. */
export const addressName = (s: string) => s.trim().toLowerCase().replace(/^https?:\/\//, '').split(/[./:?#]/)[0]

export function OpenPlace({ dark, setDark, missing }: { dark: boolean; setDark: (d: boolean) => void; missing: boolean }) {
  useLang()
  const [name, setName] = useState('')
  const [err, setErr] = useState(missing ? t(S.none) : '')
  const [busy, setBusy] = useState(false)
  const [known, setKnown] = useState(places)
  const go = async () => {
    const n = addressName(name)
    if (busy) return
    if (!n) { setErr(t(S.empty)); return }
    setBusy(true); setErr('')
    try {
      const p = await publicApi<Place>('GET', `/door/${encodeURIComponent(n)}`)
      keepPlaces([p, ...places().filter(x => x.url !== p.url)])
      location.assign(p.url + '/#/login')
    } catch (e) { setErr(e instanceof ApiError && e.status === 404 ? t(S.none) : msg(e)); setBusy(false) }
  }
  return (
    <AuthPage dark={dark} setDark={setDark} busy={busy} oops={!!err}>
      <Card title={t(S.title)} lead={t(S.lead)} focusKey="open" onSubmit={() => void go()}>
        {known.length > 0 && <section className="grid gap-2" aria-labelledby="known">
          <h2 id="known" className="text-sm font-semibold">{t(S.before)}</h2>
          <ul className="grid gap-2">{known.map(p => <li key={p.url} className="flex gap-2">
            <a className="btn min-h-11 min-w-0 flex-1 justify-start" href={p.url + '/#/login'}><span className="truncate">{p.name}</span></a>
            <button type="button" className="btn min-h-11" aria-label={`${t(S.forget)}: ${p.name}`} onClick={() => { const rest = known.filter(x => x.url !== p.url); keepPlaces(rest); setKnown(rest) }}>{t(S.forget)}</button>
          </li>)}</ul>
        </section>}
        <Field label={t(S.label)} name="address" autoComplete="off" autoCapitalize="none" spellCheck={false} maxLength={200} value={name} onChange={e => setName(e.target.value)} error={err} hint={t(S.hint)} />
        <button type="submit" className="btn btn-primary" aria-disabled={busy || undefined}>{busy ? t(S.wait) : t(S.go)}</button>
      </Card>
      <p className="text-center text-sm"><a className="link inline-flex min-h-11 items-center" href="#/login">{t(S.main)}</a></p>
    </AuthPage>
  )
}

function Code({ code }: { code: string }) {
  const [said, setSaid] = useState('')
  const copy = async () => { try { await navigator.clipboard.writeText(code); setSaid(t(S.copied)) } catch { setSaid(t(S.noCopy)) } }
  return (
    <div className="grid gap-2">
      <p className="rounded-ui border border-line bg-tint p-3 text-center font-mono text-md font-semibold break-words select-all">{code}</p>
      <div className="flex flex-wrap items-center gap-3"><button type="button" className="btn min-h-11" onClick={() => void copy()}>{t(S.copy)}</button><span role="status" className="text-sm text-muted">{said}</span></div>
    </div>
  )
}

/** Right after sign-up: the new address, and the recovery code, which is never shown again. */
export function NewPlace({ dark, setDark, address, code, name }: { dark: boolean; setDark: (d: boolean) => void; address: string; code: string; name: string }) {
  useLang()
  const [kept, setKept] = useState(false)
  useEffect(() => { keepPlaces([{ name, url: address }, ...places().filter(x => x.url !== address)]) }, [name, address])
  return (
    <AuthPage mode="register" dark={dark} setDark={setDark}>
      <Card title={t(S.ready)} focusKey="ready" onSubmit={() => { if (kept) location.assign(address + '/#/login') }}>
        <p>{t(S.addr)}: <strong className="break-words">{address.replace(/^https?:\/\//, '')}</strong></p>
        <h2 className="font-semibold">{t(S.code)}</h2>
        <p className="text-sm">{t(S.keep)}</p>
        <Code code={code} />
        <label className="flex min-h-11 items-center gap-3"><input type="checkbox" className="size-5" checked={kept} onChange={e => setKept(e.target.checked)} />{t(S.saved)}</label>
        <button type="submit" className="btn btn-primary" disabled={!kept}>{t(S.go)}</button>
      </Card>
    </AuthPage>
  )
}

export function Recover({ dark, setDark }: { dark: boolean; setDark: (d: boolean) => void }) {
  useLang()
  const [f, setF] = useState({ code: '', login: '', new_password: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })
  const go = async () => {
    if (busy) return
    setBusy(true); setErr('')
    try {
      await publicApi('POST', '/store/recover', { ...f, code: f.code.trim(), login: f.login.trim() })
      setPrefill(f.login.trim()); setNotice(t(S.opened)); location.hash = '#/login'
    } catch (e) { setErr(msg(e)) } finally { setBusy(false) }
  }
  return (
    <AuthPage dark={dark} setDark={setDark} busy={busy} oops={!!err}>
      <Card title={t(S.recTitle)} lead={t(S.recLead)} focusKey="recover" onSubmit={() => void go()}>
        <Field label={t(S.code)} name="code" autoComplete="off" autoCapitalize="characters" spellCheck={false} maxLength={60} value={f.code} onChange={set('code')} hint={t(S.codeHint)} />
        <Field label={t(S.login)} name="login" autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={254} value={f.login} onChange={set('login')} />
        <Field label={t(S.pw)} name="new_password" type="password" autoComplete="new-password" maxLength={200} aria-describedby="rec-rules" value={f.new_password} onChange={set('new_password')} />
        <Checklist id="rec-rules" pw={f.new_password} avoid={[f.login, f.login.split('@')[0]]} />
        {err && <p role="alert" className="text-sm text-warn">{err}</p>}
        <button type="submit" className="btn btn-primary" disabled={busy || f.code.length < 20 || !f.login.trim() || f.new_password.length < 10}>{t(S.open)}</button>
      </Card>
      <p className="text-center text-sm"><a className="link inline-flex min-h-11 items-center" href="#/login">{t(S.back)}</a></p>
    </AuthPage>
  )
}

/** On Database and storage, for a business with a database of its own; nothing for anybody else. */
export function OwnDatabase() {
  useLang()
  const toast = useToast()
  const s = useFetch<{ own_database: boolean; address: string | null; keep_open: boolean }>('/store')
  const [asking, setAsking] = useState(false)
  const [pw, setPw] = useState('')
  const [code, setCode] = useState('')
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const field = useRef<HTMLInputElement>(null)
  useEffect(() => { if (asking) field.current?.focus() }, [asking])
  if (!s.data?.own_database) return null
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); setErr(''); try { await f() } catch (e) { setErr(msg(e)) } finally { setBusy(false) } }
  const night = (on: boolean) => run(async () => { await api('PUT', '/store/keep-open', { on }); s.reload(); toast(`${t(S.night)}: ${on ? t({ en: 'on', ms: 'hidup', zh: '开启', ta: 'இயக்கு' }) : t({ en: 'off', ms: 'mati', zh: '关闭', ta: 'அணை' })}`) })
  const make = () => run(async () => { const r = await api<{ code: string }>('POST', '/store/recovery-code', { password: pw }); setCode(r.code); setPw(''); setAsking(false) })
  return (
    <section className="card grid gap-3" aria-labelledby="sto-own">
      <h2 id="sto-own" className="text-md font-semibold">{t(S.own)}</h2>
      <p>{t(S.own1)}</p>
      <p className="break-words">{t(S.addr)}: <strong>{s.data.address?.replace(/^https?:\/\//, '')}</strong></p>
      <label className="flex min-h-11 items-start gap-3 border-t border-hairline pt-3"><input type="checkbox" className="mt-0.5 size-5 shrink-0" checked={s.data.keep_open} disabled={busy} aria-describedby="sto-night" onChange={e => void night(e.target.checked)} /><span className="font-semibold">{t(S.night)}</span></label>
      <p id="sto-night" className="text-sm text-muted">{t(S.night1)}</p>
      <div className="grid gap-3 border-t border-hairline pt-3">
        {code ? <><p className="text-sm">{t(S.keep)}</p><Code code={code} /><button type="button" className="btn min-h-11 w-fit" onClick={() => setCode('')}>{t(S.saved)}</button></>
          : asking ? <form className="grid gap-3" onSubmit={e => { e.preventDefault(); void make() }}>
            <p className="text-sm">{t(S.newLead)}</p>
            <label className="flex flex-col gap-1 text-sm font-semibold">{t(S.yourPw)}<input ref={field} type="password" className="input font-normal" autoComplete="current-password" maxLength={200} value={pw} onChange={e => setPw(e.target.value)} /></label>
            <div className="flex flex-wrap gap-2"><button type="submit" className="btn btn-primary min-h-11" disabled={busy || !pw}>{t(S.newCode)}</button><button type="button" className="btn min-h-11" onClick={() => { setAsking(false); setPw(''); setErr('') }}>{t({ en: 'Cancel', ms: 'Batal', zh: '取消', ta: 'ரத்து' })}</button></div>
          </form>
          : <button type="button" className="btn min-h-11 w-fit" onClick={() => setAsking(true)}><Icon name="lock" className="size-4" />{t(S.newCode)}</button>}
        {err && <p role="alert" className="text-sm text-warn">{err}</p>}
      </div>
    </section>
  )
}
