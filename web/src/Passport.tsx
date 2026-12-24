import { useEffect, useState } from 'react'
import './passport.css'
import { MOCK, api, publicApi } from './api'
import { Async, msg, useFetch } from './ui'
import { Icon } from './icons'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The JS-SEZ Supplier Passport. Public page: #/p/<token> (also #/passport/<token>), no sign-in, English and Malay.
// Every line arrives from src/passport.py already worded in both languages and already labelled by fixed rules: this file only draws it. No AI.
type L = 'en' | 'ms'
type Bi = { en: string; ms: string }
type Label = 'verified' | 'measured' | 'self_declared' | 'insufficient' | 'not_provided'
interface Item { key: string; name: Bi; label: Label; value: Bi | null; evidence: Bi | null; data: Record<string, unknown> }
export interface PassportData { business: string; generated_at: string; period: { days: number; from: string; to: string }; min_records: number; groups: { key: string; name: Bi; items: Item[] }[] }

const W = {
  title: { en: 'JS-SEZ Supplier Passport', ms: 'Pasport Pembekal JS-SEZ' }, updated: { en: 'Last updated', ms: 'Dikemas kini' },
  verified: { en: 'VERIFIED', ms: 'DISAHKAN' }, measured: { en: 'MEASURED', ms: 'DIUKUR' }, self_declared: { en: 'SELF-DECLARED', ms: 'DINYATAKAN SENDIRI' },
  insufficient: { en: 'Not enough records yet', ms: 'Rekod belum cukup' }, not_provided: { en: 'Not provided', ms: 'Tiada maklumat' },
  vHelp: { en: 'confirmed by a third party', ms: 'disahkan pihak ketiga' }, mHelp: { en: "calculated by LARIS from the supplier's own records, period shown", ms: 'dikira oleh LARIS daripada rekod pembekal sendiri, tempoh ditunjukkan' },
  sHelp: { en: 'stated by the supplier, not checked', ms: 'dinyatakan pembekal, tidak disemak' },
  note: { en: 'No AI makes these labels or figures: fixed rules decide them. Nothing here is audited by LARIS. It shows no prices, costs, customer names or personal data.', ms: 'Tiada AI membuat label atau angka ini: peraturan tetap yang menentukannya. LARIS tidak mengaudit apa-apa di sini. Harga, kos, nama pelanggan dan data peribadi tidak ditunjukkan.' },
  pdf: { en: 'Download PDF', ms: 'Muat turun PDF' }, print: { en: 'Print', ms: 'Cetak' }, loading: { en: 'Loading...', ms: 'Memuatkan...' }, lang: { en: 'Language', ms: 'Bahasa' },
} satisfies Record<string, Bi>
const ICON = { verified: 'check', measured: 'gauge', self_declared: 'pencil', insufficient: 'warn', not_provided: 'warn' } as const

export const Chip = ({ label, lang }: { label: Label; lang: L }) => <span className={`pp-chip pp-${label}`}><Icon name={ICON[label]} className="size-3.5" />{W[label][lang]}</span>

export function PassportView({ d, lang }: { d: PassportData; lang: L }) {
  const when = new Date(d.generated_at).toLocaleString(lang === 'ms' ? 'ms-MY' : 'en-GB', { dateStyle: 'medium', timeStyle: 'short' })
  return (
    <div className="grid gap-4">
      <section className="card grid gap-2" aria-labelledby="pp-h">
        <p className="text-sm uppercase tracking-wide text-muted">{W.title[lang]}</p>
        <h1 id="pp-h" className="text-2xl font-semibold">{d.business}</h1>
        <p className="text-sm text-muted">{W.updated[lang]}: {when}</p>
        <ul className="grid gap-1 text-sm">{(['verified', 'measured', 'self_declared'] as const).map(k => <li key={k} className="flex flex-wrap items-center gap-2"><Chip label={k} lang={lang} /><span>{k === 'verified' ? W.vHelp[lang] : k === 'measured' ? W.mHelp[lang] : W.sHelp[lang]}</span></li>)}</ul>
      </section>
      {d.groups.filter(g => g.items.length).map(g => (
        <section key={g.key} className="card" aria-labelledby={`pp-${g.key}`}>
          <h2 id={`pp-${g.key}`} className="mb-1 text-lg font-semibold">{g.name[lang]}</h2>
          {g.items.map(i => (
            <div key={i.key} className="pp-row">
              <div className="text-sm font-semibold">{i.name[lang]}</div>
              <div className="text-sm">{i.value ? i.value[lang] : <span className="text-muted">{W[i.label === 'not_provided' ? 'not_provided' : 'insufficient'][lang]}</span>}</div>
              <div>{i.label !== 'insufficient' && i.label !== 'not_provided' && <Chip label={i.label} lang={lang} />}</div>
              {i.evidence && <div className="pp-ev">{i.evidence[lang]}</div>}
            </div>
          ))}
        </section>
      ))}
      <p className="text-sm text-muted">{W.note[lang]}</p>
    </div>
  )
}

export default function Passport({ token }: { token: string }) {
  const [d, setD] = useState<PassportData | null>(null)
  const [error, setError] = useState('')
  const [lang, setLang] = useState<L>(() => (typeof navigator !== 'undefined' && navigator.language?.toLowerCase().startsWith('ms') ? 'ms' : 'en'))
  useEffect(() => { publicApi<PassportData>('GET', `/public/passport/${encodeURIComponent(token)}`).then(setD, e => setError(msg(e))) }, [token])
  return (
    <main className="pp-sheet mx-auto grid max-w-3xl gap-4 p-4" lang={lang}>
      <div className="pp-noprint flex flex-wrap items-center justify-between gap-2">
        <div role="group" aria-label={W.lang[lang]} className="flex gap-2">{(['en', 'ms'] as const).map(l => <button key={l} type="button" lang={l} className={`btn ${lang === l ? 'btn-primary' : ''}`} aria-pressed={lang === l} onClick={() => setLang(l)}>{l === 'en' ? 'English' : 'Bahasa Melayu'}</button>)}</div>
        {d && <div className="flex gap-2"><a className="btn" href={`/api/public/passport/${encodeURIComponent(token)}/pdf?lang=${lang}`} download>{W.pdf[lang]}</a><button type="button" className="btn" onClick={() => window.print()}>{W.print[lang]}</button></div>}
      </div>
      {error && <p className="card" role="alert">{error}</p>}
      {!d && !error && <p className="card text-muted">{W.loading[lang]}</p>}
      {d && <PassportView d={d} lang={lang} />}
    </main>
  )
}

// ---- the owner's side (Readiness page): preview exactly what a buyer sees, the link, its QR, the description ----
const S = {
  h: { en: 'Supplier Passport', ms: 'Pasport Pembekal', zh: '供应商护照', ta: 'சப்ளையர் பாஸ்போர்ட்' },
  hint: { en: 'One link and QR code a Singapore or JS-SEZ buyer opens on a phone. Each line says whether it is verified, measured from your records, or only stated by you. It never shows prices, costs, customer names or personal data. Send the link yourself; it is shown once.', ms: 'Satu pautan dan kod QR yang dibuka pembeli Singapura atau JS-SEZ pada telefon. Setiap baris menyatakan sama ada ia disahkan, diukur daripada rekod anda atau hanya dinyatakan oleh anda. Harga, kos, nama pelanggan dan data peribadi tidak ditunjukkan. Hantar pautan sendiri; ia ditunjukkan sekali.', zh: '一个链接和二维码，新加坡或 JS-SEZ 买家可在手机上打开。每一行都注明是已核实、根据您的记录实测，还是仅由您声明。绝不显示价格、成本、客户名称或个人资料。请自行发送链接；链接只显示一次。', ta: 'சிங்கப்பூர் அல்லது JS-SEZ வாங்குபவர் தொலைபேசியில் திறக்கும் ஓர் இணைப்பும் QR குறியீடும். ஒவ்வொரு வரியும் சரிபார்க்கப்பட்டதா, உங்கள் பதிவுகளிலிருந்து அளவிடப்பட்டதா, நீங்கள் கூறியது மட்டுமா என்று சொல்லும். விலைகள், செலவுகள், வாடிக்கையாளர் பெயர்கள், தனிப்பட்ட தரவு ஒருபோதும் காட்டப்படாது. இணைப்பை நீங்களே அனுப்புங்கள்; அது ஒருமுறை மட்டுமே காட்டப்படும்.' },
  about: { en: 'What your business does, in English', ms: 'Perniagaan anda buat apa, dalam bahasa Inggeris', zh: '您的业务简介（英文）', ta: 'உங்கள் வணிகம் என்ன செய்கிறது (ஆங்கிலத்தில்)' }, save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, saved: { en: 'Saved', ms: 'Disimpan', zh: '已保存', ta: 'சேமிக்கப்பட்டது' },
  active: { en: 'Link active until', ms: 'Pautan aktif sehingga', zh: '链接有效至', ta: 'இணைப்பு செல்லுபடியாகும் வரை' }, none: { en: 'No active link.', ms: 'Tiada pautan aktif.', zh: '没有有效链接。', ta: 'செயலில் உள்ள இணைப்பு இல்லை.' },
  make: { en: 'Make a new link', ms: 'Buat pautan baharu', zh: '生成新链接', ta: 'புதிய இணைப்பை உருவாக்கு' }, revoke: { en: 'Revoke', ms: 'Batalkan', zh: '撤销', ta: 'ரத்து செய்' }, replaces: { en: 'A new link stops the old one.', ms: 'Pautan baharu menghentikan yang lama.', zh: '生成新链接后，旧链接即失效。', ta: 'புதிய இணைப்பு பழையதை நிறுத்தும்.' },
  preview: { en: 'Preview what a buyer sees', ms: 'Pratonton apa yang pembeli lihat', zh: '预览买家看到的内容', ta: 'வாங்குபவர் பார்ப்பதை முன்னோட்டமிடு' }, hide: { en: 'Hide preview', ms: 'Sembunyikan pratonton', zh: '隐藏预览', ta: 'முன்னோட்டத்தை மறை' },
  qr: { en: 'QR code for the new link. Save it now: it is not shown again.', ms: 'Kod QR untuk pautan baharu. Simpan sekarang: ia tidak ditunjukkan lagi.', zh: '新链接的二维码。请立即保存，之后不再显示。', ta: 'புதிய இணைப்பின் QR குறியீடு. இப்போதே சேமிக்கவும்: மீண்டும் காட்டப்படாது.' },
} satisfies Record<string, Text>

export function PassportCard() {
  useLang()
  const s = useFetch<{ link: { expires_at: string } | null; about: string | null }>(MOCK ? null : '/settings/buyer-link')
  const toast = useToast()
  const [about, setAbout] = useState('')
  const [made, setMade] = useState<{ url: string; qr: string } | null>(null)
  const [show, setShow] = useState(false)
  const pv = useFetch<PassportData>(show ? '/settings/passport/preview' : null)
  useEffect(() => { setAbout(s.data?.about ?? '') }, [s.data])
  if (MOCK) return null
  const go = (p: Promise<unknown>) => p.then(s.reload).catch(e => toast.error(msg(e)))
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="pass-h">
      <h2 id="pass-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <form className="grid gap-2" onSubmit={e => { e.preventDefault(); void api('PUT', '/settings/buyer-link/about', { about }).then(() => { toast(t(S.saved)); if (show) pv.reload() }, x => toast.error(msg(x))) }}>
        <label className="grid gap-1 text-sm"><span>{t(S.about)}</span><textarea className="input min-h-24" maxLength={1000} value={about} onChange={e => setAbout(e.target.value)} /></label>
        <p><button type="submit" className="btn">{t(S.save)}</button></p>
      </form>
      <Async s={s}><p className="text-sm">{s.data?.link ? `${t(S.active)} ${new Date(s.data.link.expires_at).toLocaleDateString()}` : t(S.none)}</p></Async>
      {made && <div className="grid gap-2"><input className="input" readOnly value={made.url} aria-label={t(S.h)} onFocus={e => e.target.select()} />
        <div className="flex items-center gap-3"><img className="pp-qr" alt="" src={'data:image/svg+xml,' + encodeURIComponent(made.qr)} /><p className="text-sm text-muted">{t(S.qr)}</p></div></div>}
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn" onClick={() => void go(api<{ path: string; qr: string }>('POST', '/settings/buyer-link').then(x => setMade({ url: location.origin + x.path, qr: x.qr })))}>{t(S.make)}</button>
        {s.data?.link && <button type="button" className="btn" onClick={() => void go(api('DELETE', '/settings/buyer-link').then(() => setMade(null)))}>{t(S.revoke)}</button>}
        <button type="button" className="btn" aria-expanded={show} onClick={() => setShow(!show)}>{show ? t(S.hide) : t(S.preview)}</button>
      </div>
      <p className="text-xs text-muted">{t(S.replaces)}</p>
      {show && <Async s={pv}>{pv.data && <PassportView d={pv.data} lang="en" />}</Async>}
    </section>
  )
}
