import { useEffect, useState } from 'react'
import { MOCK } from './api'
import { CHECK_NAME, LANGS, locale, setLang, t, useLang } from './i18n'
import type { Text } from './i18n'
import { applyTheme } from './skin'

// The programme-partner screen (#/partner, #/partner-invite?token=): a separate sign-in and token (sessionStorage, this tab only), no business menus.
// It reads GET /api/partner/*: group figures only (db/migrations/0016_cohorts.sql). Tamil wording is a first draft for a native reader to check.
const S = {
  title: { en: 'Partner view', ms: 'Paparan rakan kongsi', zh: '合作伙伴视图', ta: 'கூட்டாளர் பார்வை' },
  lead: { en: 'Group figures from businesses that chose to share them. No prices, costs, customers or quotes are ever shown here.', ms: 'Angka kumpulan daripada perniagaan yang memilih untuk berkongsi. Harga, kos, pelanggan atau sebut harga tidak pernah ditunjukkan di sini.', zh: '来自自愿分享的企业的群体数据。这里绝不会显示价格、成本、客户或报价。', ta: 'பகிர முடிவு செய்த வணிகங்களின் குழு எண்கள். விலை, செலவு, வாடிக்கையாளர், விலைப்புள்ளி எதுவும் இங்கே காட்டப்படாது.' },
  signIn: { en: 'Sign in', ms: 'Log masuk', zh: '登录', ta: 'உள்நுழை' }, signOut: { en: 'Sign out', ms: 'Log keluar', zh: '退出登录', ta: 'வெளியேறு' },
  email: { en: 'Email', ms: 'E-mel', zh: '邮箱', ta: 'மின்னஞ்சல்' }, password: { en: 'Password', ms: 'Kata laluan', zh: '密码', ta: 'கடவுச்சொல்' },
  name: { en: 'Your name', ms: 'Nama anda', zh: '您的姓名', ta: 'உங்கள் பெயர்' }, confirm: { en: 'Confirm password', ms: 'Sahkan kata laluan', zh: '确认密码', ta: 'கடவுச்சொல்லை உறுதிப்படுத்து' },
  mismatch: { en: 'The two passwords do not match.', ms: 'Kedua-dua kata laluan tidak sepadan.', zh: '两次输入的密码不一致。', ta: 'இரண்டு கடவுச்சொற்களும் பொருந்தவில்லை.' },
  loading: { en: 'Loading', ms: 'Memuatkan', zh: '加载中', ta: 'ஏற்றுகிறது' },
  create: { en: 'Create your account', ms: 'Cipta akaun anda', zh: '创建您的账户', ta: 'உங்கள் கணக்கை உருவாக்கு' },
  invited: { en: 'You are invited to follow a group for', ms: 'Anda dijemput mengikuti satu kumpulan untuk', zh: '您受邀关注一个群组，所属机构：', ta: 'நீங்கள் பின்தொடர அழைக்கப்பட்டுள்ளீர்கள், அமைப்பு:' },
  gone: { en: 'This invitation is no longer valid.', ms: 'Jemputan ini tidak lagi sah.', zh: '此邀请已失效。', ta: 'இந்த அழைப்பு இனி செல்லுபடியாகாது.' },
  made: { en: 'Your account is ready. Sign in to continue.', ms: 'Akaun anda sudah sedia. Log masuk untuk teruskan.', zh: '您的账户已就绪。请登录以继续。', ta: 'உங்கள் கணக்கு தயார். தொடர உள்நுழையவும்.' },
  none: { en: 'No cohort is set up for your organisation yet.', ms: 'Belum ada kohort disediakan untuk organisasi anda.', zh: '您的机构尚未设置队列。', ta: 'உங்கள் அமைப்புக்கு இன்னும் குழு அமைக்கப்படவில்லை.' },
  cohort: { en: 'Cohort', ms: 'Kohort', zh: '队列', ta: 'குழு' },
  synthetic: { en: 'Synthetic demo data: these are not real businesses.', ms: 'Data demo sintetik: ini bukan perniagaan sebenar.', zh: '合成演示数据：并非真实企业。', ta: 'செயற்கை டெமோ தரவு: இவை உண்மையான வணிகங்கள் அல்ல.' },
  smes: { en: 'Businesses', ms: 'Perniagaan', zh: '企业数', ta: 'வணிகங்கள்' }, avg: { en: 'Average score now', ms: 'Skor purata kini', zh: '当前平均分', ta: 'தற்போதைய சராசரி' },
  median: { en: 'Median score now', ms: 'Skor median kini', zh: '当前中位分', ta: 'தற்போதைய இடைநிலை' }, ba: { en: 'Average, from joining to now', ms: 'Purata, sejak menyertai hingga kini', zh: '平均分：加入时至今', ta: 'சராசரி: சேர்ந்தது முதல் இன்று வரை' },
  few: { en: 'Group figures appear once at least {n} businesses have joined and saved a snapshot. Until then only the head count is shown.', ms: 'Angka kumpulan muncul apabila sekurang-kurangnya {n} perniagaan telah menyertai dan menyimpan rekod. Sehingga itu hanya jumlah ahli ditunjukkan.', zh: '至少 {n} 家企业加入并保存快照后，才会显示群体数据。在此之前只显示企业数量。', ta: 'குறைந்தது {n} வணிகங்கள் சேர்ந்து பதிவு சேமித்த பிறகே குழு எண்கள் தோன்றும். அதுவரை உறுப்பினர் எண்ணிக்கை மட்டுமே.' },
  chart: { en: 'Readiness score by week', ms: 'Skor kesediaan mengikut minggu', zh: '每周就绪度分数', ta: 'வாரந்தோறும் தயார்நிலை மதிப்பெண்' },
  line: { en: 'Solid line: average', ms: 'Garis penuh: purata', zh: '实线：平均分', ta: 'நேர்கோடு: சராசரி' }, dash: { en: 'Dashed line: median', ms: 'Garis putus-putus: median', zh: '虚线：中位分', ta: 'கோடிட்ட கோடு: இடைநிலை' },
  week: { en: 'Week of', ms: 'Minggu', zh: '周起始', ta: 'வாரம்' },
  checks: { en: 'Businesses passing each check', ms: 'Perniagaan lulus setiap semakan', zh: '各项检查的通过比例', ta: 'ஒவ்வொரு சரிபார்ப்பிலும் தேர்ச்சி' },
  gaps: { en: 'Top 3 gaps across the cohort', ms: '3 jurang teratas dalam kohort', zh: '队列最大的三项差距', ta: 'குழுவின் முதல் 3 இடைவெளிகள்' },
  notPassing: { en: 'not passing', ms: 'belum lulus', zh: '未通过', ta: 'தேர்ச்சி இல்லை' }, nogaps: { en: 'No gaps to show.', ms: 'Tiada jurang untuk ditunjukkan.', zh: '没有需要显示的差距。', ta: 'காட்ட இடைவெளி இல்லை.' },
  rows: { en: 'Businesses', ms: 'Perniagaan', zh: '企业', ta: 'வணிகங்கள்' }, sme: { en: 'SME', ms: 'PKS', zh: '企业', ta: 'நிறுவனம்' },
  district: { en: 'District', ms: 'Daerah', zh: '地区', ta: 'மாவட்டம்' }, score: { en: 'Score', ms: 'Skor', zh: '分数', ta: 'மதிப்பெண்' }, passed: { en: 'Checks passed', ms: 'Semakan lulus', zh: '通过项数', ta: 'தேர்ச்சி பெற்றவை' },
  rowsNote: { en: 'A name and district show only for businesses whose owner chose to show them. The others appear as SME 1, SME 2 and so on.', ms: 'Nama dan daerah hanya ditunjukkan bagi perniagaan yang pemiliknya memilih berbuat demikian. Yang lain dipaparkan sebagai PKS 1, PKS 2 dan seterusnya.', zh: '只有企业主选择公开姓名的企业才会显示名称和地区，其余显示为“企业 1”“企业 2”等。', ta: 'உரிமையாளர் தேர்ந்தெடுத்த வணிகங்களுக்கு மட்டுமே பெயரும் மாவட்டமும் காட்டப்படும். மற்றவை நிறுவனம் 1, நிறுவனம் 2 என தோன்றும்.' },
  pdf: { en: 'Download the one-page report (PDF)', ms: 'Muat turun laporan satu halaman (PDF)', zh: '下载一页报告（PDF）', ta: 'ஒரு பக்க அறிக்கையைப் பதிவிறக்கு (PDF)' },
  note: { en: "Figures come from each business's own LARIS records. Not audited.", ms: 'Angka datang daripada rekod LARIS setiap perniagaan sendiri. Tidak diaudit.', zh: '数字来自各企业自己的 LARIS 记录，未经审计。', ta: 'எண்கள் ஒவ்வொரு வணிகத்தின் சொந்த LARIS பதிவுகளிலிருந்து வருகின்றன. தணிக்கை செய்யப்படவில்லை.' },
  theme: { en: 'Dark mode', ms: 'Mod gelap', zh: '深色模式', ta: 'இருண்ட பயன்முறை' }, lang: { en: 'Language', ms: 'Bahasa', zh: '语言', ta: 'மொழி' },
  demo: { en: 'Not available in practice mode.', ms: 'Tidak tersedia dalam mod latihan.', zh: '练习模式下不可用。', ta: 'பயிற்சி முறையில் கிடைக்காது.' },
} satisfies Record<string, Text>

const KEY = 'laris.partner'
const tok = () => { try { return sessionStorage.getItem(KEY) ?? '' } catch { return '' } }
class PErr extends Error { constructor(public status: number, m: string) { super(m) } }
async function pcall<T>(method: 'GET' | 'POST', path: string, body?: unknown, as: 'json' | 'blob' = 'json'): Promise<T> {
  const r = await fetch('/api/partner' + path, { method, headers: { ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}), ...(tok() ? { Authorization: 'Bearer ' + tok() } : {}) }, body: body === undefined ? undefined : JSON.stringify(body) })
  if (!r.ok) { const j = await r.json().catch(() => null) as { error?: { message?: string } } | null; throw new PErr(r.status, j?.error?.message ?? r.statusText) }
  return (as === 'blob' ? r.blob() : r.json()) as Promise<T>
}

interface Series { week_of: string; n: number; avg: number; median: number }
interface Check { key: string; passing: number; total: number; pct: number | null }
interface Sme { ref: number; name: string | null; district: string | null; score: number | null; done: number | null; total: number | null }
interface Report {
  cohort: { id: string; name: string; partner: string; synthetic: boolean }; members: number; min_group: number; enough: boolean
  series: Series[]; checks: Check[]; gaps: { key: string; missing: number; total: number }[]; smes: Sme[]
  before_after: { n: number; before: number; after: number } | null; now: { avg: number; median: number } | null
}
interface Me { name: string; org: string; cohorts: { id: string; name: string; members: number; synthetic: boolean }[] }

const W = 520, H = 190, L = 30, B = 22, T = 8
const day = (s: string) => Date.parse(s + 'T00:00:00Z')
const fmt = (n: number) => n.toLocaleString(locale(), { maximumFractionDigits: 1 })

// Plain SVG, no chart library: fixed 0..100 scale, the average solid and the median dashed (shape and words, not colour alone), a table for screen readers.
function Chart({ rows }: { rows: Series[] }) {
  const t0 = day(rows[0].week_of), span = day(rows[rows.length - 1].week_of) - t0
  const x = (r: Series) => L + (span ? ((day(r.week_of) - t0) / span) * (W - L - 8) : (W - L - 8) / 2)
  const y = (v: number) => H - B - (v / 100) * (H - B - T)
  const pts = (k: 'avg' | 'median') => rows.map(r => `${x(r)},${y(r[k])}`).join(' ')
  return (
    <figure className="grid gap-1">
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full max-w-2xl" role="img" aria-label={`${t(S.chart)}: ${rows.map(r => `${r.week_of} ${fmt(r.avg)}%`).join(', ')}`}>
        {[0, 50, 100].map(v => <g key={v}><line x1={L} x2={W - 8} y1={y(v)} y2={y(v)} stroke="var(--soft)" /><text x={L - 4} y={y(v) + 3} fontSize="10" textAnchor="end" fill="var(--muted)">{v}</text></g>)}
        <polyline points={pts('median')} fill="none" stroke="var(--muted)" strokeWidth="1.5" strokeDasharray="5 4" />
        <polyline points={pts('avg')} fill="none" stroke="var(--accent)" strokeWidth="2.5" strokeLinejoin="round" />
        {rows.map(r => <circle key={r.week_of} cx={x(r)} cy={y(r.avg)} r="3" fill="var(--accent)"><title>{`${r.week_of}: ${fmt(r.avg)}%`}</title></circle>)}
        <text x={L} y={H - 6} fontSize="10" fill="var(--muted)">{rows[0].week_of}</text>
        <text x={W - 8} y={H - 6} fontSize="10" textAnchor="end" fill="var(--muted)">{rows[rows.length - 1].week_of}</text>
      </svg>
      <figcaption className="text-sm text-muted">{t(S.line)} · {t(S.dash)}</figcaption>
      <table className="sr-only"><caption>{t(S.chart)}</caption><thead><tr><th>{t(S.week)}</th><th>{t(S.avg)}</th><th>{t(S.median)}</th></tr></thead>
        <tbody>{rows.map(r => <tr key={r.week_of}><td>{r.week_of}</td><td>{fmt(r.avg)}%</td><td>{fmt(r.median)}%</td></tr>)}</tbody></table>
    </figure>
  )
}

const Kpi = ({ label, value }: { label: Text; value: string }) => <div className="card"><p className="text-sm text-muted">{t(label)}</p><p className="text-2xl font-semibold tabular-nums">{value}</p></div>
const checkName = (k: string) => CHECK_NAME[k] ? t(CHECK_NAME[k]) : k

function Dashboard({ me }: { me: Me }) {
  useLang()
  const [id, setId] = useState(me.cohorts[0]?.id ?? '')
  const [rep, setRep] = useState<Report>()
  const [err, setErr] = useState('')
  useEffect(() => {
    if (!id) return
    let live = true
    setRep(undefined); setErr('')
    pcall<Report>('GET', `/cohorts/${id}`).then(r => live && setRep(r), e => live && setErr((e as Error).message))
    return () => { live = false }
  }, [id])
  const pdf = async () => {
    try {
      const url = URL.createObjectURL(await pcall<Blob>('GET', `/cohorts/${id}/report.pdf?lang=${document.documentElement.lang.slice(0, 2)}`, undefined, 'blob'))
      const a = document.createElement('a'); a.href = url; a.download = 'cohort-impact-report.pdf'; a.click(); URL.revokeObjectURL(url)
    } catch (e) { setErr((e as Error).message) }
  }
  if (!me.cohorts.length) return <p className="card">{t(S.none)}</p>
  return (
    <div className="grid gap-4">
      {me.cohorts.length > 1 && <label className="grid max-w-sm gap-1 text-sm font-semibold">{t(S.cohort)}
        <select className="input" value={id} onChange={e => setId(e.target.value)}>{me.cohorts.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>}
      {err && <p role="alert" className="card text-warn">{err}</p>}
      {!rep && !err && <p role="status" className="card">{t(S.loading)}…</p>}
      {rep && <>
        <h2 className="text-xl font-semibold">{rep.cohort.name}</h2>
        {rep.cohort.synthetic && <p role="note" className="rounded-lg border border-line bg-tint p-3 text-sm font-semibold">{t(S.synthetic)}</p>}
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Kpi label={S.smes} value={String(rep.members)} />
          <Kpi label={S.avg} value={rep.now ? `${fmt(rep.now.avg)}%` : '-'} />
          <Kpi label={S.median} value={rep.now ? `${fmt(rep.now.median)}%` : '-'} />
          <Kpi label={S.ba} value={rep.before_after ? `${fmt(rep.before_after.before)}% → ${fmt(rep.before_after.after)}%` : '-'} />
        </div>
        {!rep.enough ? <p className="card">{t(S.few).replace('{n}', String(rep.min_group))}</p> : <>
          <section className="card grid gap-2" aria-labelledby="p-chart"><h3 id="p-chart" className="font-semibold">{t(S.chart)}</h3>{rep.series.length ? <Chart rows={rep.series} /> : null}</section>
          <div className="grid gap-4 md:grid-cols-2">
            <section className="card grid gap-2" aria-labelledby="p-checks"><h3 id="p-checks" className="font-semibold">{t(S.checks)}</h3>
              <ul className="grid gap-2">{rep.checks.filter(c => c.total > 0).map(c => <li key={c.key} className="grid gap-1 text-sm">
                <span className="flex justify-between gap-2"><span>{checkName(c.key)}</span><b className="tabular-nums">{c.pct}% ({c.passing}/{c.total})</b></span>
                <span className="block h-2 rounded bg-soft" aria-hidden="true"><span className="block h-2 rounded bg-accent" style={{ width: `${c.pct ?? 0}%` }} /></span></li>)}</ul></section>
            <section className="card grid content-start gap-2" aria-labelledby="p-gaps"><h3 id="p-gaps" className="font-semibold">{t(S.gaps)}</h3>
              {rep.gaps.length ? <ol className="list-decimal pl-5">{rep.gaps.map(g => <li key={g.key}>{checkName(g.key)}: {g.missing}/{g.total} {t(S.notPassing)}</li>)}</ol> : <p className="text-sm">{t(S.nogaps)}</p>}</section>
          </div>
        </>}
        {rep.smes.length > 0 && <section className="card grid gap-2" aria-labelledby="p-rows"><h3 id="p-rows" className="font-semibold">{t(S.rows)}</h3>
          <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="text-muted"><th scope="col" className="py-1 pr-3">{t(S.sme)}</th><th scope="col" className="pr-3">{t(S.district)}</th><th scope="col" className="pr-3">{t(S.score)}</th><th scope="col">{t(S.passed)}</th></tr></thead>
            <tbody>{rep.smes.map(s => <tr key={s.ref} className="border-t border-soft"><th scope="row" className="py-1 pr-3 font-normal">{s.name ?? `${t(S.sme)} ${s.ref}`}</th><td className="pr-3">{s.district ? s.district.replace(/_/g, ' ') : '-'}</td>
              <td className="pr-3 tabular-nums">{s.score == null ? '-' : `${s.score}%`}</td><td className="tabular-nums">{s.done == null ? '-' : `${s.done}/${s.total}`}</td></tr>)}</tbody></table></div>
          <p className="text-sm text-muted">{t(S.rowsNote)}</p></section>}
        <p><button type="button" className="btn btn-primary" onClick={() => void pdf()}>{t(S.pdf)}</button></p>
        <p className="text-sm text-muted">{t(S.note)}</p>
      </>}
    </div>
  )
}

function Form({ title, lead, onSubmit, children }: { title: string; lead?: string; onSubmit: () => void; children: React.ReactNode }) {
  return <form className="card mx-auto grid max-w-md gap-3" onSubmit={e => { e.preventDefault(); onSubmit() }}><h2 className="text-lg font-semibold">{title}</h2>{lead && <p className="text-sm text-muted">{lead}</p>}{children}</form>
}
const Input = ({ label, ...p }: { label: string } & React.InputHTMLAttributes<HTMLInputElement>) => <label className="grid gap-1 text-sm font-semibold">{label}<input className="input" {...p} /></label>

function Login({ onIn }: { onIn: () => void }) {
  const [f, setF] = useState({ email: '', password: '' })
  const [err, setErr] = useState('')
  const go = () => pcall<{ token: string }>('POST', '/login', { email: f.email.trim(), password: f.password }).then(r => { try { sessionStorage.setItem(KEY, r.token) } catch { /* storage blocked */ } onIn() }, e => setErr((e as Error).message))
  return <Form title={t(S.signIn)} onSubmit={go}>
    <Input label={t(S.email)} type="email" autoComplete="username" value={f.email} onChange={e => setF({ ...f, email: e.target.value })} required />
    <Input label={t(S.password)} type="password" autoComplete="current-password" value={f.password} onChange={e => setF({ ...f, password: e.target.value })} required />
    {err && <p role="alert" className="text-sm text-warn">{err}</p>}
    <button type="submit" className="btn btn-primary">{t(S.signIn)}</button></Form>
}

let kept = ''
function Invite() {
  useLang()
  const [token] = useState(() => { const m = location.hash.match(/[?&]token=([^&]*)/); if (m) { try { kept = decodeURIComponent(m[1]) } catch { kept = m[1] } history.replaceState(null, '', location.pathname + location.search + '#/partner-invite') } return kept })
  const [pv, setPv] = useState<{ partner: string; email: string } | null | undefined>()
  const [f, setF] = useState({ name: '', password: '', confirm: '' })
  const [err, setErr] = useState('')
  useEffect(() => { if (!token) { setPv(null); return } pcall<{ partner: string; email: string }>('POST', '/invite/preview', { token }).then(setPv, () => setPv(null)) }, [token])
  if (pv === undefined) return <p role="status" className="card">{t(S.loading)}…</p>
  if (pv === null) return <p role="alert" className="card mx-auto max-w-md">{t(S.gone)}</p>
  const go = () => f.password !== f.confirm ? setErr(t(S.mismatch)) : pcall('POST', '/invite/accept', { token, name: f.name.trim(), password: f.password }).then(() => { kept = ''; location.hash = '#/partner?made=1' }, e => setErr((e as Error).message))
  return <Form title={t(S.create)} lead={`${t(S.invited)} ${pv.partner}`} onSubmit={go}>
    <Input label={t(S.email)} value={pv.email} readOnly />
    <Input label={t(S.name)} autoComplete="name" maxLength={80} value={f.name} onChange={e => setF({ ...f, name: e.target.value })} required />
    <Input label={t(S.password)} type="password" autoComplete="new-password" minLength={10} value={f.password} onChange={e => setF({ ...f, password: e.target.value })} required />
    <Input label={t(S.confirm)} type="password" autoComplete="new-password" value={f.confirm} onChange={e => setF({ ...f, confirm: e.target.value })} required />
    {err && <p role="alert" className="text-sm text-warn">{err}</p>}
    <button type="submit" className="btn btn-primary">{t(S.create)}</button></Form>
}

// One light or dark choice for this screen only; the staff app keeps its single light look (skin.ts).
function usePartnerTheme() {
  const [dark, setDark] = useState(false)
  useEffect(() => { document.documentElement.dataset.theme = dark ? 'dark' : 'light'; return () => { applyTheme() } }, [dark])
  return [dark, setDark] as const
}

export function PartnerRoute({ hash }: { hash: string }) {
  const [lang] = useLang()
  const [dark, setDark] = usePartnerTheme()
  const [me, setMe] = useState<Me | null | undefined>()
  const [n, setN] = useState(0)
  const invite = hash.startsWith('#/partner-invite')
  useEffect(() => {
    if (invite || MOCK) return
    if (!tok()) { setMe(null); return }
    pcall<Me>('GET', '/me').then(setMe, () => { try { sessionStorage.removeItem(KEY) } catch { /* ignore */ } setMe(null) })
  }, [n, invite])
  const out = () => { void pcall('POST', '/logout').catch(() => undefined); try { sessionStorage.removeItem(KEY) } catch { /* ignore */ } setMe(null) }
  return (
    <div className="min-h-screen">
      <header className="border-b border-soft bg-surface"><div className="mx-auto flex max-w-5xl flex-wrap items-center gap-3 px-4 py-2">
        <span className="font-semibold">LARIS · {t(S.title)}</span><span className="flex-1" />
        <label className="flex items-center gap-1 text-sm">{t(S.lang)}<select className="input" value={lang} onChange={e => setLang(e.target.value as typeof lang)}>{LANGS.map(([k, name]) => <option key={k} value={k}>{name}</option>)}</select></label>
        <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={dark} onChange={e => setDark(e.target.checked)} />{t(S.theme)}</label>
        {me && <button type="button" className="btn" onClick={out}>{t(S.signOut)}</button>}
      </div></header>
      <main id="main" tabIndex={-1} className="mx-auto grid max-w-5xl gap-4 px-4 py-6">
        <h1 className="text-2xl font-semibold">{me ? `${me.org}` : t(S.title)}</h1>
        <p className="text-muted">{t(S.lead)}</p>
        {MOCK ? <p className="card">{t(S.demo)}</p> : invite ? <Invite /> : me === undefined ? <p role="status" className="card">{t(S.loading)}…</p> : me ? <Dashboard me={me} key={n} />
          : <>{location.hash.includes('made=1') && <p role="status" className="card">{t(S.made)}</p>}<Login onIn={() => setN(x => x + 1)} /></>}
      </main>
    </div>
  )
}
