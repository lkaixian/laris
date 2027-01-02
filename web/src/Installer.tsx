import { useEffect, useState } from 'react'
import { ApiError, api, logout } from './api'
import { codeIn, keepCode } from './installerCode'
import { useProof } from './TwoFactor'
import { useToast } from './Toast'
import { ActionError, Async, PageHeader, msg, useFetch } from './ui'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// #/installer?code=ABCD-EFGH: opened by the LARIS Enterprise setup (src/api/installer.py). The person signs in or registers here, presses Allow, and the
// setup receives their name, address and licence key, so nobody copies a key.
const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  h: x('Sign in to LARIS Enterprise setup', 'Log masuk ke persediaan LARIS Enterprise', '登录 LARIS Enterprise 安装程序', 'LARIS Enterprise நிறுவலில் உள்நுழைக'),
  ask: x('Type the code that the setup shows', 'Taip kod yang ditunjukkan oleh persediaan', '输入安装程序显示的代码', 'நிறுவல் காட்டும் குறியீட்டைத் தட்டச்சு செய்யவும்'),
  code: x('Code', 'Kod', '代码', 'குறியீடு'), next: x('Continue', 'Teruskan', '继续', 'தொடரவும்'),
  same: x('The setup shows this code:', 'Persediaan menunjukkan kod ini:', '安装程序显示此代码：', 'நிறுவல் இந்தக் குறியீட்டைக் காட்டுகிறது:'),
  on: x('Computer: {0}', 'Komputer: {0}', '电脑：{0}', 'கணினி: {0}'),
  only: x('Continue only if you just pressed Sign in in the LARIS Enterprise setup and it shows this same code. Did somebody send you this link or code? Press No.', 'Teruskan hanya jika anda baru menekan Sign in dalam persediaan LARIS Enterprise dan ia menunjukkan kod yang sama. Ada orang menghantar pautan atau kod ini kepada anda? Tekan Tidak.', '只有当您刚刚在 LARIS Enterprise 安装程序中按下 Sign in 并且显示相同代码时才继续。如果是别人把这个链接或代码发给您，请按“不允许”。', 'LARIS Enterprise நிறுவலில் நீங்கள் இப்போது Sign in அழுத்தி, அது இதே குறியீட்டைக் காட்டினால் மட்டும் தொடரவும். யாராவது இந்த இணைப்பை அல்லது குறியீட்டை அனுப்பினார்களா? வேண்டாம் என்பதை அழுத்தவும்.'),
  away: x('That computer is on another internet connection than this one. That is right if you use your phone, or set up a server somewhere else. If not, press No.', 'Komputer itu menggunakan sambungan internet yang lain daripada peranti ini. Ini betul jika anda menggunakan telefon, atau menyediakan pelayan di tempat lain. Jika tidak, tekan Tidak.', '那台电脑与此设备使用不同的网络。如果您在用手机，或在别处安装服务器，这是正常的。否则请按“不允许”。', 'அந்தக் கணினி வேறு இணைய இணைப்பில் உள்ளது. நீங்கள் தொலைபேசியைப் பயன்படுத்தினால் அல்லது வேறு இடத்தில் சர்வரை அமைத்தால் இது சரி. இல்லையெனில் வேண்டாம் என்பதை அழுத்தவும்.'),
  gets: x('It receives your name, {0} and the key of the licence above. It never receives your password.', 'Ia menerima nama anda, {0} dan kunci bagi lesen di atas. Ia tidak pernah menerima kata laluan anda.', '它会收到您的姓名、{0} 和上面许可证的密钥，绝不会收到您的密码。', 'அது உங்கள் பெயர், {0}, மேலே உள்ள உரிமத்தின் விசை ஆகியவற்றைப் பெறும். உங்கள் கடவுச்சொல்லை ஒருபோதும் பெறாது.'),
  gets0: x('It receives your name and {0}. It never receives your password.', 'Ia menerima nama anda dan {0}. Ia tidak pernah menerima kata laluan anda.', '它会收到您的姓名和 {0}，绝不会收到您的密码。', 'அது உங்கள் பெயரையும் {0} ஐயும் பெறும். உங்கள் கடவுச்சொல்லை ஒருபோதும் பெறாது.'),
  lic: x('Licence for this server', 'Lesen untuk pelayan ini', '此服务器的许可证', 'இந்தச் சர்வருக்கான உரிமம்'),
  anyone: x('No limit on people, until {1}', 'Tiada had bilangan orang, sehingga {1}', '人数不限，至 {1}', 'ஆட்களுக்கு வரம்பு இல்லை, {1} வரை'),
  seats: x('{0} people, until {1}', '{0} orang, sehingga {1}', '{0} 人，至 {1}', '{0} பேர், {1} வரை'),
  none: x('No licence key found for {0}', 'Tiada kunci lesen ditemui untuk {0}', '未找到 {0} 的许可证密钥', '{0} க்கு உரிம விசை எதுவும் கிடைக்கவில்லை'),
  none1: x('Ask us for one here. You can press Allow now all the same: LARIS is installed and opens for reading only until the licence is there.', 'Minta daripada kami di sini. Anda tetap boleh menekan Benarkan sekarang: LARIS dipasang dan dibuka untuk bacaan sahaja sehingga lesen tersedia.', '您可以在这里向我们申请。现在也可以按“允许”：LARIS 会安装好，在有许可证之前只能查看。', 'இங்கே எங்களிடம் கேளுங்கள். இப்போதே அனுமதி அழுத்தலாம்: LARIS நிறுவப்படும், உரிமம் வரும் வரை படிக்க மட்டும் திறக்கும்.'),
  req: x('Ask for a licence', 'Minta lesen', '申请许可证', 'உரிமம் கேட்கவும்'),
  sent: x('Asked. We answer to {0}. When the licence is there, press Sign in in the setup or in LARIS Enterprise again.', 'Permintaan dihantar. Kami membalas ke {0}. Apabila lesen tersedia, tekan Sign in dalam persediaan atau LARIS Enterprise sekali lagi.', '已申请。我们会回复到 {0}。许可证准备好后，请在安装程序或 LARIS Enterprise 中再次按 Sign in。', 'கேட்கப்பட்டது. {0} க்குப் பதிலளிப்போம். உரிமம் வந்ததும் நிறுவலில் அல்லது LARIS Enterprise இல் மீண்டும் Sign in அழுத்தவும்.'),
  go: x('Allow', 'Benarkan', '允许', 'அனுமதி'), no: x('No', 'Tidak', '不允许', 'வேண்டாம்'),
  done: x('Done. Go back to the setup: it goes on by itself.', 'Selesai. Kembali ke persediaan: ia akan diteruskan sendiri.', '完成。请回到安装程序，它会自动继续。', 'முடிந்தது. நிறுவலுக்குத் திரும்புங்கள்: அது தானாகத் தொடரும்.'),
  refused: x('Refused. Nothing was given to that computer.', 'Ditolak. Tiada apa-apa diberikan kepada komputer itu.', '已拒绝。没有向那台电脑提供任何内容。', 'மறுக்கப்பட்டது. அந்தக் கணினிக்கு எதுவும் வழங்கப்படவில்லை.'),
  close: x('You can close this page.', 'Anda boleh menutup halaman ini.', '您可以关闭此页面。', 'இந்தப் பக்கத்தை மூடலாம்.'),
  staff: x('Only the owner of {0} can do this. Sign in with your own LARIS account, or ask the owner.', 'Hanya pemilik {0} boleh melakukannya. Log masuk dengan akaun LARIS anda sendiri, atau minta pemilik.', '只有 {0} 的负责人可以执行此操作。请用您自己的 LARIS 账户登录，或联系负责人。', '{0} இன் உரிமையாளர் மட்டுமே இதைச் செய்ய முடியும். உங்கள் சொந்த LARIS கணக்கில் உள்நுழையுங்கள், அல்லது உரிமையாளரிடம் கேளுங்கள்.'),
  mail: x('Your account has no confirmed email address, and a licence belongs to an address. Add it under Account, then open this page again.', 'Akaun anda tiada alamat e-mel yang disahkan, dan lesen dimiliki oleh satu alamat. Tambahkannya di Akaun, kemudian buka halaman ini semula.', '您的账户没有已确认的电子邮件地址，而许可证属于一个地址。请在“账户”中添加，然后重新打开此页面。', 'உங்கள் கணக்கில் உறுதிசெய்த மின்னஞ்சல் முகவரி இல்லை; உரிமம் ஒரு முகவரிக்குச் சொந்தமானது. கணக்கு பகுதியில் சேர்த்து, இந்தப் பக்கத்தை மீண்டும் திறக்கவும்.'),
  acc: x('Open Account', 'Buka Akaun', '打开账户', 'கணக்கைத் திற'),
  other: x('Use another account', 'Guna akaun lain', '使用其他账户', 'வேறு கணக்கைப் பயன்படுத்து'),
}
interface Found { computer: string; system: string; elsewhere: boolean; email: string | null; licences: { id: string; name: string; org: string; seats: number | null; expires_at: string | null }[] }
const day = (s: string | null) => (s ? new Date(s).toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' }) : '')

export function Installer({ org, owner, hash }: { org: string; owner: boolean; hash: string }) {
  useLang()
  const code = codeIn(hash)
  const [typed, setTyped] = useState('')
  useEffect(() => { if (code) keepCode(code) }, [code])
  return (
    <section className="card grid max-w-xl gap-4">
      <PageHeader title={t(S.h)} />
      {!owner ? <><p>{t(S.staff).replace('{0}', org)}</p><Other /></>
        : code ? <Decide key={code} code={code} />
          : <form className="grid gap-3" onSubmit={e => { e.preventDefault(); const c = typed.replace(/[^A-Za-z]/g, '').toUpperCase(); if (c.length === 8) location.hash = `#/installer?code=${c.slice(0, 4)}-${c.slice(4)}` }}>
            <label className="grid gap-1 text-sm"><span>{t(S.ask)}</span><input className="input max-w-48 font-mono text-lg uppercase" required pattern="[A-Za-z]{4}[ \-]?[A-Za-z]{4}" title="ABCD-EFGH" maxLength={9} autoComplete="off" autoCapitalize="characters" spellCheck={false} value={typed} onChange={e => setTyped(e.target.value)} /></label>
            <div><button type="submit" className="btn btn-primary">{t(S.next)}</button></div>
          </form>}
    </section>)
}
const Other = () => <div><button type="button" className="btn" onClick={() => void logout()}>{t(S.other)}</button></div>

function Decide({ code }: { code: string }) {
  const toast = useToast()
  const proof = useProof(toast)
  const s = useFetch<Found>(`/license/installer/${code}`)
  const [pick, setPick] = useState<string>()
  const [older, setOlder] = useState(false)  // signed in more than five minutes ago: the password is asked for
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [asked, setAsked] = useState(false)
  const [end, setEnd] = useState<'done' | 'refused'>()
  useEffect(() => { if (s.err instanceof ApiError && s.err.code === 'code_gone') keepCode('') }, [s.err])
  if (end) return <><p role="status" className="font-semibold">{t(S[end])}</p><p className="text-sm text-muted">{t(S.close)}</p></>
  const finish = (how: 'done' | 'refused') => { keepCode(''); setEnd(how) }
  const say = async (allow: boolean) => {
    if (busy) return
    setErr(''); setBusy(true)
    const path = `/license/installer/${code}`, licence = pick ?? s.data?.licences[0]?.id
    try {
      if (allow && older) await proof.run(path, () => finish('done'), { allow, licence })
      else { await api('POST', path, allow ? { allow, licence } : { allow }); finish(allow ? 'done' : 'refused') }
    } catch (e) { if (e instanceof ApiError && e.code === 'password_needed') { e.shown = true; setOlder(true) } else setErr(msg(e)) } finally { setBusy(false) }
  }
  const ask = () => { setErr(''); api('POST', '/license/request', { plan: 'enterprise', seats: 10, note: 'From the LARIS Enterprise setup' }).then(() => setAsked(true), e => setErr(msg(e))) }
  return (
    <Async s={s} empty={false} rows={4}>
      {s.data && (!s.data.email ? <><p>{t(S.mail)}</p><div className="flex flex-wrap gap-2"><a className="btn btn-primary" href="#/account">{t(S.acc)}</a><Other /></div></> : (
        <form className="grid gap-4" onSubmit={e => { e.preventDefault(); void say(true) }}>
          <div><p>{t(S.same)}</p><p className="font-mono text-2xl font-semibold tracking-wide">{code}</p>
            <p className="text-sm text-muted">{t(S.on).replace('{0}', [s.data.computer, s.data.system].filter(Boolean).join(', ') || '?')}</p></div>
          <p className="font-semibold">{t(S.only)}</p>
          {s.data.elsewhere && <p className="card border-warn bg-warn-bg text-warn">{t(S.away)}</p>}
          {s.data.licences.length ? (
            <fieldset className="grid gap-2"><legend className="mb-1 text-sm font-semibold">{t(S.lic)}</legend>
              {s.data.licences.map((l, i) => (
                <label key={l.id} className="flex min-h-11 items-center gap-3 rounded-ui border border-soft p-3">
                  <input type="radio" name="licence" className="size-5 shrink-0" checked={(pick ?? s.data!.licences[0].id) === l.id} onChange={() => setPick(l.id)} autoFocus={i === 0} />
                  <span className="min-w-0"><span className="block break-words font-semibold">{l.name}: {l.org}</span><span className="text-sm text-muted">{t(l.seats === null ? S.anyone : S.seats).replace('{0}', String(l.seats)).replace('{1}', day(l.expires_at))}</span></span>
                </label>))}
            </fieldset>) : (
            <section className="grid gap-2 rounded-ui border border-soft p-3">
              <h2 className="break-words text-sm font-semibold">{t(S.none).replace('{0}', s.data.email)}</h2>
              {asked ? <p role="status" className="text-sm">{t(S.sent).replace('{0}', s.data.email)}</p> : <><p className="text-sm">{t(S.none1)}</p><div><button type="button" className="btn" onClick={ask}>{t(S.req)}</button></div></>}
            </section>)}
          <p className="text-sm text-muted">{t(s.data.licences.length ? S.gets : S.gets0).replace('{0}', s.data.email)}</p>
          {older && proof.fields}
          {err && <ActionError err={{ text: err, retry: false }} onRetry={() => void say(true)} label={t(S.go)} />}
          <div className="flex flex-wrap gap-2">
            <button type="submit" className="btn btn-primary" aria-disabled={busy || (older && !proof.ready) || undefined}>{t(S.go)}</button>
            <button type="button" className="btn" aria-disabled={busy || undefined} onClick={() => void say(false)}>{t(S.no)}</button>
          </div>
          <Other />
        </form>))}
    </Async>)
}
