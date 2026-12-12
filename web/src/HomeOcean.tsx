import { useState } from 'react'
import type { ReactNode } from 'react'
import type { Me } from './api'
import { can, canUpload } from './api'
import { Icon } from './icons'
import type { IconName } from './icons'
import { locale, t } from './i18n'
import type { Text } from './i18n'
import { rm } from './ui'

// The Home dashboard in the ocean glass look: a greeting, two chart cards, stat tiles, quick actions and three lower cards. Every number comes from
// /dashboard (the same data the old tiles used) and links to the list it counts.
export interface OceanData {
  contacts: { customers: number; suppliers: number; contractors: number }
  needs_review: number; readiness_open?: number; open_quotes: number; jobs: { todo: number; doing: number; done: number }
  recent_documents: { id: string; doc_no: string | null; total: string | null; party: { name: string } }[]
  customer_replies: unknown[]
  waiting_for_info?: { party_id: string; customer: string; text: string }[]
  followups_pending?: number; jobs_overdue?: number | null
  quote_speed?: { median_minutes: number | null; quotes: number; days: number }
  recent_contacts: { id: string; name: string; role: string }[]
}

const X = {
  morning: { en: 'Good morning', ms: 'Selamat pagi', zh: '早上好', ta: 'காலை வணக்கம்' }, afternoon: { en: 'Good afternoon', ms: 'Selamat tengah hari', zh: '下午好', ta: 'மதிய வணக்கம்' },
  evening: { en: 'Good evening', ms: 'Selamat petang', zh: '晚上好', ta: 'மாலை வணக்கம்' }, night: { en: 'Good night', ms: 'Selamat malam', zh: '晚安', ta: 'இனிய இரவு' },
  need: { en: (n: number) => `${n} ${n === 1 ? 'thing needs' : 'things need'} your attention`, ms: (n: number) => `${n} perkara perlu perhatian anda`, zh: (n: number) => `${n} 件事需要您处理`, ta: (n: number) => `${n} விஷயங்களுக்கு உங்கள் கவனம் தேவை` },
  clear: { en: 'Nothing needs your attention', ms: 'Tiada yang perlukan perhatian anda', zh: '没有需要处理的事项', ta: 'கவனம் தேவையான எதுவும் இல்லை' },
  activity: { en: 'Activity log', ms: 'Log aktiviti', zh: '活动记录', ta: 'செயல்பாட்டுப் பதிவு' }, upload: { en: 'Upload quote', ms: 'Muat naik sebut harga', zh: '上传报价', ta: 'மேற்கோளைப் பதிவேற்று' },
  quotesN: { en: 'quotes', ms: 'sebut harga', zh: '份报价', ta: 'மேற்கோள்கள்' },
  jobsDone: { en: 'jobs done', ms: 'kerja siap', zh: '工作完成', ta: 'முடிந்த வேலைகள்' }, ofAll: { en: 'of all jobs', ms: 'daripada semua kerja', zh: '占全部工作', ta: 'அனைத்து வேலைகளில்' },
  recentQuotes: { en: 'Recent quotes', ms: 'Sebut harga terkini', zh: '最近的报价', ta: 'சமீபத்திய மேற்கோள்கள்' }, recentNote: { en: 'The latest documents and what each is worth', ms: 'Dokumen terkini dan nilainya', zh: '最新单据及其金额', ta: 'சமீபத்திய ஆவணங்களும் அவற்றின் மதிப்பும்' },
  noQuotes: { en: 'No quotes yet. Upload one or ask a customer to send an enquiry.', ms: 'Belum ada sebut harga. Muat naik satu atau minta pelanggan menghantar pertanyaan.', zh: '暂无报价。上传一份，或请客户发来询价。', ta: 'இன்னும் மேற்கோள்கள் இல்லை.' },
  contactsT: { en: 'Contacts', ms: 'Kenalan', zh: '联系人', ta: 'தொடர்புகள்' }, contactsNote: { en: 'Who you deal with', ms: 'Siapa yang anda berurusan', zh: '您的往来对象', ta: 'நீங்கள் யாருடன் தொடர்பு' },
  customers: { en: 'Customers', ms: 'Pelanggan', zh: '客户', ta: 'வாடிக்கையாளர்கள்' }, suppliers: { en: 'Suppliers', ms: 'Pembekal', zh: '供应商', ta: 'சப்ளையர்கள்' }, contractors: { en: 'Contractors', ms: 'Kontraktor', zh: '承包商', ta: 'ஒப்பந்ததாரர்கள்' },
  total: { en: 'total', ms: 'jumlah', zh: '合计', ta: 'மொத்தம்' },
  review: { en: 'Waiting for review', ms: 'Menunggu semakan', zh: '待审核', ta: 'மதிப்பாய்வுக்காக' }, reviewH: { en: 'documents to check', ms: 'dokumen untuk disemak', zh: '份单据待检查', ta: 'சரிபார்க்க ஆவணங்கள்' },
  open: { en: 'Open quotes', ms: 'Sebut harga terbuka', zh: '进行中的报价', ta: 'திறந்த மேற்கோள்கள்' }, openH: { en: 'sent or waiting to be sent', ms: 'dihantar atau menunggu dihantar', zh: '已发送或待发送', ta: 'அனுப்பியவை அல்லது காத்திருப்பவை' },
  overdue: { en: 'Jobs overdue', ms: 'Kerja lewat', zh: '逾期工作', ta: 'தாமதமான வேலைகள்' }, overdueH: { en: 'past their due date', ms: 'melepasi tarikh akhir', zh: '已过期限', ta: 'காலக்கெடு கடந்தவை' },
  todo: { en: 'Jobs to do', ms: 'Kerja untuk dibuat', zh: '待办工作', ta: 'செய்ய வேண்டிய வேலைகள்' }, doing: { en: 'In progress', ms: 'Sedang dibuat', zh: '进行中', ta: 'நடப்பில்' }, done: { en: 'Jobs done', ms: 'Kerja siap', zh: '已完成', ta: 'முடிந்த வேலைகள்' },
  follow: { en: 'Follow-ups', ms: 'Susulan', zh: '跟进', ta: 'பின்தொடர்தல்' }, followH: { en: 'waiting to be sent', ms: 'menunggu dihantar', zh: '待发送', ta: 'அனுப்ப காத்திருக்கின்றன' },
  speed: { en: 'Time to first quote', ms: 'Masa sebut harga pertama', zh: '首次报价用时', ta: 'முதல் மேற்கோள் நேரம்' }, speedH: { en: 'median, last 30 days', ms: 'median, 30 hari lepas', zh: '中位数，近 30 天', ta: 'இடைநிலை, 30 நாட்கள்' },
  replies: { en: 'Customer replies', ms: 'Balasan pelanggan', zh: '客户回复', ta: 'வாடிக்கையாளர் பதில்கள்' }, repliesH: { en: 'to record', ms: 'untuk direkod', zh: '待记录', ta: 'பதிவு செய்ய' },
  qApprove: { en: 'Review quotes', ms: 'Semak sebut harga', zh: '审核报价', ta: 'மேற்கோள்களைப் பார்' }, qEnq: { en: 'Answer enquiries', ms: 'Jawab pertanyaan', zh: '回复询价', ta: 'விசாரணைகளுக்குப் பதில்' },
  qJobs: { en: 'Open the jobs board', ms: 'Buka papan kerja', zh: '打开工作看板', ta: 'வேலை பலகை' }, qCust: { en: 'See customers', ms: 'Lihat pelanggan', zh: '查看客户', ta: 'வாடிக்கையாளர்கள்' },
  qFollow: { en: 'Send follow-ups', ms: 'Hantar susulan', zh: '发送跟进', ta: 'பின்தொடர்தல்' }, qAsk: { en: 'Ask LARIS', ms: 'Tanya LARIS', zh: '询问 LARIS', ta: 'LARIS ஐக் கேள்' },
  pipeline: { en: 'Jobs pipeline', ms: 'Saluran kerja', zh: '工作进度', ta: 'வேலை நிலை' }, pipelineN: { en: 'Where every job stands', ms: 'Status setiap kerja', zh: '每项工作的进度', ta: 'ஒவ்வொரு வேலையும்' },
  needsT: { en: 'Needs you', ms: 'Perlukan anda', zh: '需要您', ta: 'உங்களுக்காக' }, needsN: { en: 'Things waiting on a person', ms: 'Perkara menunggu seseorang', zh: '等待处理的事项', ta: 'ஒருவருக்காகக் காத்திருப்பவை' },
  items: { en: 'items', ms: 'perkara', zh: '项', ta: 'உருப்படிகள்' },
  askedT: { en: 'Waiting for details', ms: 'Menunggu butiran', zh: '等待详情', ta: 'விவரங்களுக்காக' }, askedN: { en: 'Customers we asked, no answer yet', ms: 'Pelanggan yang kami tanya, belum menjawab', zh: '已询问、尚未回复的客户', ta: 'கேட்டோம், பதில் இல்லை' },
  none: { en: 'Nothing here right now', ms: 'Tiada buat masa ini', zh: '目前没有', ta: 'இப்போது எதுவும் இல்லை' },
  recentC: { en: 'Recently active', ms: 'Aktif baru-baru ini', zh: '最近活跃', ta: 'சமீபத்தில் செயலில்' },
} satisfies Record<string, Text | Record<string, unknown>>

const hello = (): Text => { const h = new Date().getHours(); return h < 12 ? X.morning : h < 17 ? X.afternoon : h < 21 ? X.evening : X.night }
const pick = <A extends unknown[]>(o: Record<string, (...a: A) => string>, ...a: A) => { const f = o[document.documentElement.lang] ?? o.en; return f(...a) }
const BLUE = '#2f7be0', ORANGE = '#ee6c3a', GREEN = '#2fb36a', GOLD = '#f2a516', VIOLET = '#7b61e8'

function Donut({ parts, size = 136, stroke = 17, center, sub }: { parts: { v: number; c: string }[]; size?: number; stroke?: number; center: string; sub: string }) {
  const sum = parts.reduce((a, p) => a + p.v, 0), r = (size - stroke) / 2, C = 2 * Math.PI * r
  let off = 0
  return (
    <div className="oc-donut" style={{ width: size, height: size }} role="img" aria-label={`${center} ${sub}`}>
      <svg viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgb(0 40 70 / 0.12)" strokeWidth={stroke} />
        {sum > 0 && parts.filter(p => p.v > 0).map((p, i) => {
          const len = (p.v / sum) * C, el = <circle key={i} cx={size / 2} cy={size / 2} r={r} fill="none" stroke={p.c} strokeWidth={stroke} strokeDasharray={`${Math.max(len - 3, 0.5)} ${C}`} strokeDashoffset={-off} strokeLinecap="butt" />
          off += len; return el
        })}
      </svg>
      <div><strong>{center}</strong><small>{sub}</small></div>
    </div>
  )
}

function Stat({ href, icon, value, label, hint, delta, bad }: { href: string; icon: IconName; value: string | number; label: string; hint: string; delta?: string; bad?: boolean }) {
  return (
    <a href={href} className="oc-card oc-stat">
      <span className="oc-chip" aria-hidden="true"><Icon name={icon} className="size-4" /></span>
      {delta && <span className={`oc-delta ${bad ? 'oc-delta-bad' : ''}`}>{delta}</span>}
      <span className="oc-num">{value}</span><span className="oc-lab">{label}</span><span className="oc-hint">{hint}</span>
    </a>
  )
}

function Quick({ href, icon, title, sub }: { href: string; icon: IconName; title: string; sub: string }) {
  return <a href={href} className="oc-q"><span className="oc-chip" aria-hidden="true"><Icon name={icon} className="size-4" /></span><span><strong>{title}</strong><small>{sub}</small></span></a>
}

function Ring({ fraction, size = 126, center, sub }: { fraction: number; size?: number; center: string; sub: string }) {
  const stroke = 13, r = (size - stroke) / 2, C = 2 * Math.PI * r, f = Math.min(1, Math.max(0, fraction))
  return (
    <div className="oc-ring" style={{ width: size, height: size }} role="img" aria-label={`${center} ${sub}`}>
      <svg viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgb(0 40 70 / 0.14)" strokeWidth={stroke} />
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#1ebfeb" strokeWidth={stroke} strokeLinecap="round" strokeDasharray={C} strokeDashoffset={C * (1 - f)} />
      </svg>
      <div><strong>{center}</strong><small>{sub}</small></div>
    </div>
  )
}

export function HomeOcean({ d, me, children }: { d: OceanData; me: Me; children?: ReactNode }) {
  const l = locale()
  const [range, setRange] = useState(6)
  const need = d.needs_review + d.customer_replies.length + (d.followups_pending ?? 0) + (d.jobs_overdue ?? 0)
  const first = (me.name || '').split(' ')[0]
  const today = new Date().toLocaleDateString(l, { weekday: 'long', month: 'long', day: 'numeric' })
  const docs = d.recent_documents.slice(0, range).reverse().map(x => ({ id: x.id, label: x.doc_no ?? x.party.name, v: Number(x.total ?? 0) || 0 }))
  const top = Math.max(1, ...docs.map(x => x.v))
  const nice = (v: number) => (v >= 1000 ? `${Math.round(v / 100) / 10}K` : String(Math.round(v)))
  const jobsAll = d.jobs.todo + d.jobs.doing + d.jobs.done
  const asked = d.waiting_for_info ?? []
  const speed = d.quote_speed?.median_minutes
  const speedText = speed == null ? '-' : speed < 60 ? `${Math.round(speed)}m` : `${Math.round(speed / 6) / 10}h`
  const contactsTotal = d.contacts.customers + d.contacts.suppliers + d.contacts.contractors
  return (
    <div className="oc">
      <div className="oc-head">
        <div><h1>{t(hello())}{first ? `, ${first}` : ''}</h1><p>{today} · {need > 0 ? pick(X.need, need) : t(X.clear)}</p></div>
        <div className="flex flex-wrap gap-2">
          <a href="#/activity" className="oc-pill oc-pill-soft"><Icon name="clock" className="size-4" />{t(X.activity)}</a>
          {canUpload(me) || can('upload_documents') ? <a href="#/tracker/upload" className="oc-pill oc-pill-dark"><Icon name="plus" className="size-4" />{t(X.upload)}</a> : null}
        </div>
      </div>

      <div className="oc-row-2">
        <section className="oc-card" aria-label={t(X.recentQuotes)}>
          <div className="oc-card-top"><div><h2>{t(X.recentQuotes)}</h2><p className="oc-sub">{t(X.recentNote)}</p></div>
            <div className="oc-tools">
              <div className="oc-seg" role="group" aria-label={t(X.recentQuotes)}>{[3, 6, 8].map(n => <button key={n} type="button" aria-pressed={range === n} onClick={() => setRange(n)}>{n} {t(X.quotesN)}</button>)}</div>
              <a href="#/tracker" className="oc-pill oc-pill-dark"><Icon name="plus" className="size-3.5" />{t({ en: 'See all', ms: 'Lihat semua', zh: '查看全部', ta: 'அனைத்தும்' })}</a>
            </div></div>
          {docs.length === 0 ? <p className="oc-empty">{t(X.noQuotes)}</p> : (
            <div className="oc-bars" role="group" aria-label={t(X.recentQuotes)}>
              <div className="oc-yaxis" aria-hidden="true"><span>{nice(top)}</span><span>{nice(top / 2)}</span><span>0</span></div>
              {docs.map(x => (
                <a key={x.id} href={`#/doc/${x.id}`} className="oc-bar" aria-label={`${x.label} ${rm(String(x.v))}`}>
                  <b>{nice(x.v)}</b><i style={{ height: `${Math.max(4, (x.v / top) * 100 * 0.78)}%` }} /><span>{x.label}</span>
                </a>))}
            </div>)}
        </section>
        <section className="oc-card" aria-label={t(X.contactsT)}>
          <h2>{t(X.contactsT)}</h2><p className="oc-sub">{t(X.contactsNote)}</p>
          <Donut parts={[{ v: d.contacts.customers, c: BLUE }, { v: d.contacts.suppliers, c: ORANGE }, { v: d.contacts.contractors, c: GREEN }]} center={String(contactsTotal)} sub={t(X.total)} />
          <div className="oc-legend">
            <span style={{ ['--c' as string]: BLUE }}>{t(X.customers)}<b>{d.contacts.customers}</b></span>
            <span style={{ ['--c' as string]: ORANGE }}>{t(X.suppliers)}<b>{d.contacts.suppliers}</b></span>
            <span style={{ ['--c' as string]: GREEN }}>{t(X.contractors)}<b>{d.contacts.contractors}</b></span>
          </div>
        </section>
      </div>

      <div className="oc-stats">
        <Stat href="#/contacts" icon="contacts" value={d.contacts.customers} label={t(X.customers)} hint={`${d.contacts.suppliers} ${t(X.suppliers).toLowerCase()}`} />
        <Stat href="#/tracker/review" icon="check" value={d.needs_review} label={t(X.review)} hint={t(X.reviewH)} />
        <Stat href="#/tracker/open" icon="tracker" value={d.open_quotes} label={t(X.open)} hint={t(X.openH)} />
        <Stat href="#/jobs?overdue" icon="alerts" value={d.jobs_overdue ?? 0} label={t(X.overdue)} hint={t(X.overdueH)} delta={(d.jobs_overdue ?? 0) > 0 ? '!' : undefined} bad />
        <Stat href="#/jobs" icon="jobs" value={d.jobs.todo} label={t(X.todo)} hint={`${d.jobs.doing} ${t(X.doing).toLowerCase()}`} />
        <Stat href="#/jobs" icon="pipeline" value={d.jobs.done} label={t(X.done)} hint={`${jobsAll} ${t(X.items)}`} />
        <Stat href="#/followups" icon="inbox" value={d.followups_pending ?? 0} label={t(X.follow)} hint={t(X.followH)} />
        <Stat href="#/tracker" icon="clock" value={speedText} label={t(X.speed)} hint={t(X.speedH)} />
      </div>

      <div className="oc-quick">
        <Quick href="#/approvals" icon="check" title={t(X.qApprove)} sub={`${d.needs_review} ${t(X.reviewH)}`} />
        <Quick href="#/inbox" icon="inbox" title={t(X.qEnq)} sub={`${asked.length} ${t(X.askedT).toLowerCase()}`} />
        <Quick href="#/jobs" icon="jobs" title={t(X.qJobs)} sub={`${d.jobs.todo + d.jobs.doing} ${t(X.items)}`} />
        <Quick href="#/contacts" icon="contacts" title={t(X.qCust)} sub={`${d.contacts.customers}`} />
        <Quick href="#/followups" icon="alerts" title={t(X.qFollow)} sub={`${d.followups_pending ?? 0} ${t(X.followH)}`} />
        <Quick href="#/ask" icon="ask" title={t(X.qAsk)} sub={t({ en: 'Questions in plain words', ms: 'Soalan dalam bahasa biasa', zh: '用日常语言提问', ta: 'எளிய சொற்களில் கேள்விகள்' })} />
      </div>

      <div className="oc-row-3">
        <section className="oc-card" aria-label={t(X.pipeline)}>
          <h2>{t(X.pipeline)}</h2><p className="oc-sub">{t(X.pipelineN)}</p>
          <div style={{ marginTop: 6 }}>
            {([[t(X.todo), d.jobs.todo, VIOLET], [t(X.doing), d.jobs.doing, GOLD], [t(X.done), d.jobs.done, GREEN]] as const).map(([n, v, c]) => (
              <a key={n} href="#/jobs" className="oc-prog" style={{ ['--c' as string]: c, ['--w' as string]: `${jobsAll ? Math.max(4, (v / jobsAll) * 100) : 0}%` }}><i /><span>{n}</span><em /><b>{v}</b></a>))}
          </div>
        </section>
        <section className="oc-card" aria-label={t(X.needsT)}>
          <h2>{t(X.needsT)}</h2><p className="oc-sub">{t(X.needsN)}</p>
          <Ring fraction={jobsAll ? d.jobs.done / jobsAll : 0} center={`${jobsAll ? Math.round((d.jobs.done / jobsAll) * 100) : 0}%`} sub={t(X.ofAll)} />
          <div className="oc-minis">
            <a href="#/tracker/review" className="oc-mini" style={{ textDecoration: 'none', color: 'inherit' }}><strong>{d.needs_review}</strong><small>{t(X.review)}</small></a>
            <a href="#/followups" className="oc-mini" style={{ textDecoration: 'none', color: 'inherit' }}><strong>{d.followups_pending ?? 0}</strong><small>{t(X.follow)}</small></a>
            <a href="#/jobs?overdue" className="oc-mini" style={{ textDecoration: 'none', color: 'inherit' }}><strong>{d.jobs_overdue ?? 0}</strong><small>{t(X.overdue)}</small></a>
          </div>
          {!!d.readiness_open && <p className="mt-2 text-sm"><a className="link" href="#/readiness">{d.readiness_open} {t({ en: 'JS-SEZ readiness checks still open', ms: 'semakan kesediaan JS-SEZ belum selesai' })}</a></p>}
        </section>
        <section className="oc-card" aria-label={t(X.askedT)}>
          <h2>{t(X.askedT)}</h2><p className="oc-sub">{t(X.askedN)}</p>
          {asked.length === 0 ? <p className="oc-empty">{t(X.none)}</p>
            : <ul className="oc-list">{asked.slice(0, 4).map(a => <li key={a.party_id}><a href={`#/contacts/${a.party_id}`}><strong>{a.customer}</strong><span className="truncate" style={{ maxWidth: '55%' }}>{a.text}</span></a></li>)}</ul>}
          <h2 style={{ marginTop: 14 }}>{t(X.recentC)}</h2>
          <ul className="oc-list">{d.recent_contacts.slice(0, 3).map(c => <li key={c.id}><a href={`#/contacts/${c.id}`}><strong>{c.name}</strong><span>{c.role}</span></a></li>)}</ul>
        </section>
      </div>
      {children}
    </div>
  )
}
