import { useState } from 'react'
import { ApiError, api, publicApi } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import { Footer } from './Overseas'

// Shipping company directory (src/api/shipping_dir.py). LARIS lists companies; it does not ship, book or guarantee anyone. Admin tools show only for the platform admin
// (the server answers 404 to everyone else). Public form: #/shipping/apply, no sign-in, goes to an admin queue.
const S = {
  title: { en: 'Shipping companies', ms: 'Syarikat penghantaran', zh: '货运公司', ta: 'கப்பல் நிறுவனங்கள்' },
  lead: { en: 'A list of freight companies for overseas orders. LARIS does not ship goods, book, or guarantee any company: contact them yourself and check them.', ms: 'Senarai syarikat pengangkutan untuk pesanan luar negara. LARIS tidak menghantar barang, menempah, atau menjamin mana-mana syarikat: hubungi dan semak sendiri.', zh: '海外订单可用的货运公司名单。LARIS 不运送货物、不订舱，也不为任何公司担保：请自行联系并核实。', ta: 'வெளிநாட்டு ஆர்டர்களுக்கான சரக்கு நிறுவனங்கள். LARIS அனுப்பாது, முன்பதிவு செய்யாது, உத்தரவாதம் தராது.' },
  off: { en: 'The list of shipping companies is not open yet.', ms: 'Senarai syarikat penghantaran belum dibuka.', zh: '货运公司名单尚未开放。', ta: 'கப்பல் நிறுவனங்களின் பட்டியல் இன்னும் திறக்கப்படவில்லை.' },
  none: { en: 'No companies listed yet.', ms: 'Belum ada syarikat disenaraikan.', zh: '暂无公司。', ta: 'இன்னும் நிறுவனங்கள் இல்லை.' },
  fee: { en: 'LARIS may receive a fee', ms: 'LARIS mungkin menerima yuran', zh: 'LARIS 可能收取费用', ta: 'LARIS கட்டணம் பெறலாம்' },
  ver: { en: 'Licences verified by LARIS on', ms: 'Lesen disahkan oleh LARIS pada', zh: 'LARIS 核实牌照于', ta: 'LARIS உரிமங்களை சரிபார்த்த நாள்' },
  claimed: { en: 'Licences claimed by the company (not verified)', ms: 'Lesen didakwa syarikat (belum disahkan)', zh: '公司自称牌照（未核实）', ta: 'நிறுவனம் கூறும் உரிமங்கள் (சரிபார்க்கப்படவில்லை)' },
  syn: { en: 'Synthetic demo company, not real', ms: 'Syarikat demo sintetik, bukan sebenar', zh: '演示用虚构公司', ta: 'டெமோ நிறுவனம், உண்மையல்ல' },
  apply: { en: 'Apply to be listed', ms: 'Mohon untuk disenaraikan', zh: '申请列入名单', ta: 'பட்டியலில் சேர விண்ணப்பிக்க' },
  sent: { en: 'Thank you. We review every application by hand; listing is not automatic and has no fee.', ms: 'Terima kasih. Kami menyemak setiap permohonan secara manual; penyenaraian tidak automatik dan tiada yuran.', zh: '谢谢。每份申请都由人工审核；不会自动列入，也不收费。', ta: 'நன்றி. ஒவ்வொரு விண்ணப்பமும் கையால் பரிசீலிக்கப்படும்.' },
  send: { en: 'Send', ms: 'Hantar', zh: '提交', ta: 'அனுப்பு' },
  rec: { en: 'Recommended', ms: 'Disyorkan', zh: '推荐', ta: 'பரிந்துரைக்கப்பட்டது' },
  com: { en: 'Community', ms: 'Komuniti', zh: '社区', ta: 'சமூகம்' },
  how: { en: 'Show the list by', ms: 'Tunjuk senarai mengikut', zh: '排序方式', ta: 'பட்டியல் வரிசை' },
  recHint: { en: 'Recommended: licences checked by LARIS first, then the share of shipments that arrived on time.', ms: 'Disyorkan: lesen yang disemak LARIS dahulu, kemudian kadar penghantaran tepat masa.', zh: '推荐：先列 LARIS 已核实牌照的公司，再按准时送达比例排序。', ta: 'பரிந்துரை: LARIS சரிபார்த்த உரிமங்கள் முதலில், பின் சரியான நேரத்தில் சேர்ந்த அனுப்பல்களின் விகிதம்.' },
  comHint: { en: 'Community: by the ratings other businesses gave after real shipments.', ms: 'Komuniti: mengikut penilaian perniagaan lain selepas penghantaran sebenar.', zh: '社区：按其他商家在真实货运后的评分排序。', ta: 'சமூகம்: உண்மையான அனுப்பல்களுக்குப் பின் பிற வணிகங்கள் அளித்த மதிப்பீடுகளின்படி.' },
  same: { en: 'Both views list the same companies. A fee or a paid listing never changes either order.', ms: 'Kedua-dua paparan menyenaraikan syarikat yang sama. Yuran atau penyenaraian berbayar tidak mengubah mana-mana susunan.', zh: '两种排序列出相同的公司。费用或付费上架都不会改变任何排序。', ta: 'இரு பார்வைகளும் ஒரே நிறுவனங்களைக் காட்டும். கட்டணம் அல்லது பணம் கொடுத்த பட்டியல் எந்த வரிசையையும் மாற்றாது.' },
  admin: { en: 'Platform admin', ms: 'Pentadbir platform', zh: '平台管理', ta: 'தள நிர்வாகி' },
}
const SERVICES = ['sea_fcl', 'sea_lcl', 'air', 'courier', 'road_sg_jb', 'rail']
const SVC: Record<string, string> = { sea_fcl: 'Sea FCL', sea_lcl: 'Sea LCL', air: 'Air', courier: 'Courier', road_sg_jb: 'Road SG-JB', rail: 'Rail' }
interface Stats { n: number; on_time_pct: number; extra_charges_pct: number | null; rating_avg: number | null; rating_n: number; reviews: { rating: number | null; text: string; reply: string | null }[] }
interface Co { id: string; name: string; legal_entity: string | null; country: string; website: string | null; contact_name: string | null; contact_email: string | null; contact_phone: string | null; services: string[]; lanes: string[]; handles: string | null
  stats?: Stats | null; licences: string[]; licences_verified_on: string | null; languages: string[]; min_shipment: string | null; referral_fee: boolean; synthetic: boolean; status?: string }

function Company({ c }: { c: Co }) {
  return (
    <li className="card grid gap-1 text-sm">
      <h3 className="font-semibold">{c.name} <span className="text-muted">({c.country})</span></h3>
      {c.synthetic && <p role="note" className="font-semibold">{t(S.syn)}</p>}
      <p>{c.services.map(x => SVC[x] ?? x).join(' · ')}{c.min_shipment ? ` · min ${c.min_shipment}` : ''}</p>
      {c.lanes.length > 0 && <p className="text-muted">{c.lanes.join(' · ')}</p>}
      {c.handles && <p>{c.handles}</p>}
      {c.licences_verified_on ? <p>{t(S.ver)} {c.licences_verified_on}: {c.licences.join(', ')}</p> : c.licences.length > 0 && <p className="text-muted">{t(S.claimed)}: {c.licences.join(', ')}</p>}
      {c.stats ? <div className="grid gap-1"><p>{c.stats.n} shipments recorded on LARIS by different businesses · on time {c.stats.on_time_pct}% (owner-reported dates against the quoted days; a quote without days counts as not on time; LARIS does not verify delivery){c.stats.extra_charges_pct != null ? ` · extra charges ${c.stats.extra_charges_pct}%` : ''}{c.stats.rating_avg != null ? ` · rating ${c.stats.rating_avg}/5 (${c.stats.rating_n})` : ''}</p>
        {c.stats.reviews.map((v, i) => <blockquote key={i} className="border-l-2 pl-2 text-muted">{v.rating ? `${v.rating}/5 · ` : ''}{v.text}{v.reply && <div>↳ {v.reply}</div>}</blockquote>)}</div>
        : <p className="text-muted">Not enough history</p>}
      {c.referral_fee && <p className="font-medium">{t(S.fee)}</p>}
      <p>{[c.contact_name, c.contact_email, c.contact_phone].filter(Boolean).join(' · ')}{c.website && <> · <a href={c.website} target="_blank" rel="noreferrer noopener">{c.website.replace('https://', '')}</a></>}</p>
    </li>
  )
}

export function ShippingView() {
  useLang()
  const [view, setView] = useState<'recommended' | 'community'>('recommended')
  const d = useFetch<{ companies: Co[]; note: string; basis: string }>(`/shipping/directory?view=${view}`)
  const adm = useFetch<{ companies: Co[]; applications: (Co & { contact_email: string })[]; log: { at: string; event: string; name: string | null }[] }>('/admin/shipping')
  const toast = useToast()
  const [csv, setCsv] = useState('')
  const act = (fn: () => Promise<unknown>) => void fn().then(() => { adm.reload(); d.reload() }, e => toast.error(msg(e)))
  const a = adm.data
  if (d.err instanceof ApiError && d.err.status === 404) return <main id="main" className="grid gap-4"><h1 className="text-xl font-semibold">{t(S.title)}</h1><p className="card">{t(S.off)}</p></main>  // switched off on this server
  return (
    <main id="main" className="grid gap-4">
      <h1 className="text-xl font-semibold">{t(S.title)}</h1>
      <p className="text-sm text-muted">{t(S.lead)}</p>
      <div role="group" aria-label={t(S.how)} className="flex flex-wrap items-center gap-2 text-sm">
        <span>{t(S.how)}:</span>
        {(['recommended', 'community'] as const).map(v => <button key={v} type="button" className={view === v ? 'btn btn-primary' : 'btn'} aria-pressed={view === v} onClick={() => setView(v)}>{t(v === 'recommended' ? S.rec : S.com)}</button>)}
      </div>
      <p className="text-sm text-muted">{t(view === 'recommended' ? S.recHint : S.comHint)} {t(S.same)}</p>
      <Async s={d} empty={!d.data?.companies.length} emptyText={t(S.none)}>
        <ul className="grid gap-3 md:grid-cols-2">{d.data?.companies.map(c => <Company key={c.id} c={c} />)}</ul>
      </Async>
      <p><a className="underline" href="#/shipping/apply">{t(S.apply)}</a></p>
      {a && <section className="card grid gap-3" aria-label={t(S.admin)}>
        <h2 className="font-semibold">{t(S.admin)}</h2>
        <button type="button" className="btn btn-sm justify-self-start" onClick={() => act(() => api('POST', '/admin/shipping/demo'))}>Add 4 synthetic demo companies</button>
        <ul className="grid gap-2">{a.companies.map(c => <li key={c.id} className="flex flex-wrap items-center gap-2 text-sm"><b>{c.name}</b><span className="chip">{c.status}</span>{c.licences_verified_on ? `verified ${c.licences_verified_on}` : 'not verified'}
          <button type="button" className="btn btn-sm" onClick={() => { if (confirm('Verified at the issuing body?')) act(() => api('POST', `/admin/shipping/companies/${c.id}/verify`, { confirm: true })) }}>Verify</button>
          {(['active', 'paused', 'removed'] as const).filter(x => x !== c.status).map(x => <button key={x} type="button" className="btn btn-sm" onClick={() => act(() => api('POST', `/admin/shipping/companies/${c.id}/status`, { status: x }))}>{x}</button>)}</li>)}</ul>
        <h3 className="font-semibold">Applications ({a.applications.length})</h3>
        <ul className="grid gap-2">{a.applications.map(x => <li key={x.id} className="flex flex-wrap items-center gap-2 text-sm"><b>{x.name}</b> ({x.country}) {x.contact_email}
          <button type="button" className="btn btn-sm" onClick={() => act(() => api('POST', `/admin/shipping/applications/${x.id}/decide`, { approve: true }))}>Approve (paused)</button>
          <button type="button" className="btn btn-sm" onClick={() => act(() => api('POST', `/admin/shipping/applications/${x.id}/decide`, { approve: false }))}>Reject</button></li>)}</ul>
        <label className="grid gap-1 text-sm"><span>CSV import (name,country,services,lanes,website,licences,...; lists with ;)</span><textarea className="input" rows={4} value={csv} onChange={e => setCsv(e.target.value)} /></label>
        <button type="button" className="btn btn-sm justify-self-start" onClick={() => act(async () => { const r = await api<{ created: number; errors: unknown[] }>('POST', '/admin/shipping/import', { csv }); toast(`${r.created} added, ${r.errors.length} skipped`) })}>Import</button>
        <h3 className="font-semibold">Activity</h3>
        <ul className="text-xs text-muted">{a.log.map((l, i) => <li key={i}>{new Date(l.at).toLocaleString()} · {l.name ?? '-'} · {l.event}</li>)}</ul>
      </section>}
    </main>
  )
}

export function ShippingApply() {
  useLang()
  const [f, setF] = useState({ name: '', legal_entity: '', country: 'MY', reg_no: '', website: '', contact_name: '', contact_email: '', lanes: '', handles: '', licences: '', languages: 'en', min_shipment: '' })
  const [services, setServices] = useState<string[]>([])
  const [state, setState] = useState('idle')
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF(x => ({ ...x, [k]: e.target.value }))
  const list = (v: string, sep = ',') => v.split(sep).map(x => x.trim()).filter(Boolean)
  const submit = async () => {
    try { await publicApi('POST', '/public/shipping/apply', { ...f, legal_entity: f.legal_entity || null, reg_no: f.reg_no || null, website: f.website || null, contact_name: f.contact_name || null, handles: f.handles || null, min_shipment: f.min_shipment || null,
      services, lanes: list(f.lanes, ';'), licences: list(f.licences, ';'), languages: list(f.languages) }); setState('sent') } catch (e) { setState(msg(e)) }
  }
  if (state === 'sent') return <main data-plain id="main" className="mx-auto max-w-xl p-4"><p role="status">{t(S.sent)}</p></main>
  const field = (k: keyof typeof f, label: string, p: object = {}) => <label className="grid gap-1 text-sm"><span>{label}</span><input className="input" value={f[k]} onChange={set(k)} {...p} /></label>
  return (
    <main data-plain id="main" className="mx-auto grid max-w-xl gap-3 p-4">
      <h1 className="text-xl font-semibold">{t(S.apply)}</h1>
      <p className="text-sm text-muted">{t(S.lead)}</p>
      <form className="grid gap-3" onSubmit={e => { e.preventDefault(); void submit() }}>
        {field('name', 'Company name', { required: true, maxLength: 120 })}{field('legal_entity', 'Legal entity')}{field('country', 'Country (2 letters)', { maxLength: 2 })}{field('reg_no', 'Registration number')}
        {field('website', 'Website (https://...)')}{field('contact_name', 'Contact name')}{field('contact_email', 'Business email', { type: 'email', required: true })}
        <fieldset className="flex flex-wrap gap-3 text-sm"><legend>Services</legend>{SERVICES.map(s => <label key={s} className="flex min-h-11 items-center gap-2"><input type="checkbox" className="size-5 accent-(--accent)" checked={services.includes(s)} onChange={e => setServices(x => e.target.checked ? [...x, s] : x.filter(y => y !== s))} />{SVC[s]}</label>)}</fieldset>
        {field('lanes', 'Lanes (separate with ;  e.g. Shenzhen to Pasir Gudang)')}{field('handles', 'What you handle (plain text, no links)')}{field('licences', 'Licences you hold (separate with ;)')}{field('languages', 'Languages (en, zh, ms)')}{field('min_shipment', 'Typical minimum shipment')}
        <button className="btn btn-primary justify-self-start">{t(S.send)}</button>
        {state !== 'idle' && <p role="alert" className="text-sm">{state}</p>}
      </form>
      <Footer />
    </main>
  )
}
