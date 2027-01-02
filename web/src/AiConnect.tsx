import { useState } from 'react'
import { ApiError, api, logout } from './api'
import { FRESH, LimitsFields } from './aiLimits'
import { useProof } from './TwoFactor'
import { useToast } from './Toast'
import { Async, PageHeader, msg, useFetch } from './ui'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// #/ai-connect?name&client_id&redirect_uri&code_challenge&state: an AI tool sent the person here to sign in (src/api/ai_connect.py). Each business is
// allowed while signed in to that business; the ticket, kept in this tab, ties several of them to one connection.
const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  h: x('Connect {0}', 'Sambungkan {0}', '连接 {0}', '{0} ஐ இணைக்கவும்'),
  what: x('{0} will be able to read from {1}. It cannot send or approve a quote or a message, and phone numbers and the names in your address book are hidden from it.', '{0} akan dapat membaca daripada {1}. Ia tidak boleh menghantar atau meluluskan sebut harga atau mesej, dan nombor telefon serta nama dalam buku alamat anda disembunyikan daripadanya.', '{0} 将能够读取 {1} 的资料。它不能发送或批准报价和消息，也看不到电话号码和您通讯录中的姓名。', '{0} ஆல் {1} இலிருந்து படிக்க முடியும். அது மேற்கோளையோ செய்தியையோ அனுப்பவோ அங்கீகரிக்கவோ முடியாது; தொலைபேசி எண்களும் முகவரிப் புத்தகப் பெயர்களும் அதற்கு மறைக்கப்படும்.'),
  here: x('Access goes to a program on this computer.', 'Akses diberikan kepada program pada komputer ini.', '访问权限将交给这台电脑上的程序。', 'அணுகல் இந்தக் கணினியில் உள்ள ஒரு நிரலுக்குச் செல்லும்.'),
  site: x('Access goes to {0}.', 'Akses diberikan kepada {0}.', '访问权限将交给 {0}。', 'அணுகல் {0} க்குச் செல்லும்.'),
  odd: x('LARIS does not know {0}. Continue only if you are sure this is your AI tool: whoever runs that address will be able to read what you allow.', 'LARIS tidak mengenali {0}. Teruskan hanya jika anda pasti ini alat AI anda: sesiapa yang mengendalikan alamat itu boleh membaca apa yang anda benarkan.', 'LARIS 不认识 {0}。只有确定这是您的 AI 工具时才继续：该地址的运营者将能读取您允许的内容。', '{0} ஐ LARIS அறியாது. இது உங்கள் AI கருவி என்று உறுதியாக இருந்தால் மட்டும் தொடரவும்: அந்த முகவரியை நடத்துபவர் நீங்கள் அனுமதிப்பதைப் படிக்க முடியும்.'),
  only: x('Continue only if you just started this from your AI tool.', 'Teruskan hanya jika anda baru memulakannya daripada alat AI anda.', '只有当您刚刚从 AI 工具发起此操作时才继续。', 'இதை உங்கள் AI கருவியிலிருந்து இப்போது நீங்கள் தொடங்கியிருந்தால் மட்டும் தொடரவும்.'),
  more: x('Choose exactly what it can use', 'Pilih dengan tepat apa yang boleh digunakannya', '选择它可以使用的内容', 'அது எதைப் பயன்படுத்தலாம் என்பதைத் தேர்ந்தெடுக்கவும்'),
  agreeH: x('Before AI can read your records', 'Sebelum AI boleh membaca rekod anda', '在 AI 读取您的记录之前', 'AI உங்கள் பதிவுகளைப் படிக்கும் முன்'),
  agree: x('I have read this and I will tell my customers. This also lets Ask Laris answer from my records.', 'Saya telah membaca ini dan akan memberitahu pelanggan saya. Ini juga membolehkan Ask Laris menjawab daripada rekod saya.', '我已阅读并会告知我的客户。这也会让 Ask Laris 根据我的记录回答。', 'இதைப் படித்தேன், என் வாடிக்கையாளர்களிடம் தெரிவிப்பேன். இது Ask Laris என் பதிவுகளிலிருந்து பதிலளிக்கவும் அனுமதிக்கும்.'),
  tick: x('Tick the box above to continue.', 'Tandakan kotak di atas untuk meneruskan.', '请勾选上方的方框以继续。', 'தொடர மேலே உள்ள பெட்டியைத் தேர்வு செய்யவும்.'),
  one: x('Leave at least one thing it can do.', 'Tinggalkan sekurang-kurangnya satu perkara yang boleh dilakukannya.', '请至少保留一项它可以做的事。', 'அது செய்யக்கூடிய ஒன்றையாவது விட்டுவைக்கவும்.'),
  go: x('Allow', 'Benarkan', '允许', 'அனுமதி'), add: x('Allow, then add another business', 'Benarkan, kemudian tambah perniagaan lain', '允许，然后添加另一家企业', 'அனுமதித்து, மற்றொரு வணிகத்தைச் சேர்'),
  have: x('Already allowed: {0}', 'Sudah dibenarkan: {0}', '已允许：{0}', 'ஏற்கனவே அனுமதித்தவை: {0}'), skip: x('Finish without {0}', 'Selesai tanpa {0}', '完成，不包括 {0}', '{0} இல்லாமல் முடி'),
  other: x('Sign in to another business', 'Log masuk ke perniagaan lain', '登录另一家企业', 'மற்றொரு வணிகத்தில் உள்நுழை'),
  staff: x('Only the owner of {0} can connect an AI tool to it. Ask them to do this from their own account.', 'Hanya pemilik {0} boleh menyambungkan alat AI kepadanya. Minta mereka melakukannya dari akaun mereka sendiri.', '只有 {0} 的负责人可以连接 AI 工具。请让对方用自己的账户操作。', '{0} இன் உரிமையாளர் மட்டுமே AI கருவியை இணைக்க முடியும். அவர்களின் சொந்தக் கணக்கில் இதைச் செய்யச் சொல்லுங்கள்.'),
  done: x('Connected. Going back to {0}.', 'Disambungkan. Kembali ke {0}.', '已连接，正在返回 {0}。', 'இணைக்கப்பட்டது. {0} க்குத் திரும்புகிறது.'),
  back: x('Go back to {0}', 'Kembali ke {0}', '返回 {0}', '{0} க்குத் திரும்பு'),
  later: x('You can change, pause or stop this at any time under Connect to external platforms.', 'Anda boleh mengubah, menjeda atau menghentikannya pada bila-bila masa di Sambung ke platform luar.', '您可以随时在“连接外部平台”中更改、暂停或停止。', 'வெளி தளங்களுடன் இணைக்கவும் என்பதில் இதை எப்போது வேண்டுமானாலும் மாற்றலாம், இடைநிறுத்தலாம், நிறுத்தலாம்.'),
  bad: x('Start from your AI tool', 'Mulakan dari alat AI anda', '请从您的 AI 工具开始', 'உங்கள் AI கருவியிலிருந்து தொடங்கவும்'),
  bad1: x('This page is opened by an AI tool when it asks to connect. The request that brought you here is missing or not valid, so nothing was connected.', 'Halaman ini dibuka oleh alat AI apabila ia meminta sambungan. Permintaan yang membawa anda ke sini tiada atau tidak sah, jadi tiada apa-apa disambungkan.', '此页面由 AI 工具在请求连接时打开。带您来到这里的请求缺失或无效，因此没有建立任何连接。', 'ஒரு AI கருவி இணைக்கக் கேட்கும்போது இந்தப் பக்கம் திறக்கும். உங்களை இங்கே கொண்டுவந்த கோரிக்கை இல்லை அல்லது செல்லாது, எனவே எதுவும் இணைக்கப்படவில்லை.'),
  how: x('See how to connect a tool', 'Lihat cara menyambungkan alat', '查看如何连接工具', 'கருவியை இணைப்பது எப்படி என்று பார்'),
}
const KNOWN = ['claude.ai', 'claude.com', 'antigravity.google', 'antigravity.google.com']
const HERE = ['localhost', '127.0.0.1', '[::1]']
interface Ai { mode: string; consent: { version: number | null }; rag_disclosure: { version: number; text: string } }
interface Kept { ticket: string; orgs: string[]; of: string }
const read = (of: string): Kept | undefined => { try { const k = JSON.parse(sessionStorage.getItem('ai.ticket') ?? '') as Kept; return k.of === of ? k : undefined } catch { return undefined } }
const host = (u: string) => { try { return new URL(u).hostname } catch { return '' } }

export function AiConnect({ org, owner }: { org: string; owner: boolean }) {
  useLang()
  const toast = useToast()
  const proof = useProof(toast)
  const q = new URLSearchParams(location.hash.split('?')[1] ?? '')
  const g = (k: string) => q.get(k) ?? ''
  const name = g('name'), to = host(g('redirect_uri')), of = g('code_challenge')
  const ai = useFetch<Ai>(owner ? '/settings/ai' : null)
  const [v, setV] = useState(FRESH)
  const [tick, setTick] = useState(false)
  const [older, setOlder] = useState(false)  // signed in more than five minutes ago: the password is asked for
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [link, setLink] = useState('')
  const [kept, setKept] = useState(() => read(of))
  const head = <PageHeader title={t(S.h).replace('{0}', name)} />
  if (!name || !to || !of || q.has('error')) return (
    <section className="card grid max-w-xl gap-3"><PageHeader title={t(S.bad)} /><p>{t(S.bad1)}</p><p><a className="btn" href="#/api-access">{t(S.how)}</a></p></section>)
  if (link) return (
    <section className="card grid max-w-xl gap-3">{head}<p role="status">{t(S.done).replace('{0}', name)}</p><p><a className="btn btn-primary" href={link}>{t(S.back).replace('{0}', name)}</a></p><p className="text-sm text-muted">{t(S.later)}</p></section>)

  const agreed = ai.data?.mode === 'rag' && (ai.data.consent.version ?? 0) >= ai.data.rag_disclosure.version
  const finish = (ticket: string) => api<{ to: string }>('POST', '/oauth/finish', { ticket, state: g('state') }).then(r => {
    try { sessionStorage.removeItem('ai.ticket') } catch { /* storage blocked */ }
    setLink(r.to); location.href = r.to
  })
  const fail = (e: unknown) => {
    if (e instanceof ApiError && e.code === 'password_needed') return setOlder(true)
    if (e instanceof ApiError && e.code === 'start_again') { try { sessionStorage.removeItem('ai.ticket') } catch { /* storage blocked */ } setKept(undefined) }
    setErr(msg(e))
  }
  const allow = async (another: boolean) => {
    if (busy) return
    setErr('')
    if (!agreed && !tick) return setErr(t(S.tick))
    if (!v.tools.length) return setErr(t(S.one))
    setBusy(true)
    try {
      if (!agreed) { await api('POST', '/settings/ai', { mode: 'rag', accept_disclosure: true }); ai.reload() }
      const body = { client_id: g('client_id'), redirect_uri: g('redirect_uri'), code_challenge: of, ...v, ...(kept ? { ticket: kept.ticket } : {}) }
      const next = async (r: { ticket: string }) => {
        if (!another) return finish(r.ticket)
        try { sessionStorage.setItem('ai.ticket', JSON.stringify({ ticket: r.ticket, of, orgs: [...new Set([...(kept?.orgs ?? []), org])] } satisfies Kept)) } catch { /* storage blocked: the next visit starts a new connection */ }
        await logout()  // of this tab only: the sign-in page opens and comes back here
      }
      if (older) await proof.run('/me/ai-connect', r => { void next(r).catch(fail) }, body)
      else await next(await api<{ ticket: string }>('POST', '/me/ai-connect', body))
    } catch (e) { fail(e) } finally { setBusy(false) }
  }
  const known = KNOWN.includes(to) || HERE.includes(to)
  return (
    <section className="card grid max-w-2xl gap-4">
      {head}
      {kept && <p role="status" className="badge w-fit">{t(S.have).replace('{0}', kept.orgs.join(', '))}</p>}
      {!owner ? <p>{t(S.staff).replace('{0}', org)}</p> : (
        <Async s={ai} empty={false} rows={4}>
          <form className="grid gap-4" onSubmit={e => { e.preventDefault(); void allow(false) }}>
            <p>{t(S.what).replace('{0}', name).replace('{1}', org)}</p>
            <p className={known ? 'text-sm text-muted' : 'card border-warn bg-warn-bg text-warn'}>{t(!known ? S.odd : HERE.includes(to) ? S.here : S.site).replace('{0}', to)}</p>
            <details className="rounded-ui border border-soft p-3"><summary className="min-h-6 cursor-pointer text-sm font-semibold">{t(S.more)}</summary><div className="mt-3"><LimitsFields v={v} set={setV} /></div></details>
            {ai.data && !agreed && <section className="grid gap-2 rounded-ui border border-soft p-3" aria-labelledby="ai-c-n">
              <h2 id="ai-c-n" className="text-sm font-semibold">{t(S.agreeH)}</h2>
              <p className="max-h-48 overflow-y-auto text-sm" tabIndex={0}>{ai.data.rag_disclosure.text}</p>
              <label className="flex min-h-11 items-start gap-2 text-sm font-semibold"><input type="checkbox" className="mt-0.5 size-5 shrink-0" checked={tick} onChange={e => setTick(e.target.checked)} />{t(S.agree)}</label>
            </section>}
            <p className="font-semibold">{t(S.only)}</p>
            {older && proof.fields}
            {err && <p role="alert" className="card border-warn bg-warn-bg text-warn">{err}</p>}
            <div className="flex flex-wrap gap-2">
              <button type="submit" className="btn btn-primary" aria-disabled={busy || (older && !proof.ready) || undefined}>{t(S.go)}</button>
              <button type="button" className="btn" aria-disabled={busy || (older && !proof.ready) || undefined} onClick={() => void allow(true)}>{t(S.add)}</button>
            </div>
            <p className="text-sm text-muted">{t(S.later)}</p>
          </form>
        </Async>)}
      {(!owner || kept) && <div className="flex flex-wrap gap-2 border-t border-soft pt-4">
        {kept && !kept.orgs.includes(org) && <button type="button" className="btn" onClick={() => finish(kept.ticket).catch(fail)}>{t(S.skip).replace('{0}', org)}</button>}
        <button type="button" className="btn" onClick={() => void logout()}>{t(S.other)}</button>
      </div>}
    </section>)
}
