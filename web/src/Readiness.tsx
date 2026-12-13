import { MOCK, api } from './api'
import { Async, PageHeader, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { PassportCard } from './Passport'
import { EsgCard } from './Esg'
import { Icon } from './icons'
import { t, useLang } from './i18n'
import { linePoints, since, type Snap } from './readinessHistory'
import { jump } from './jump'
import type { Text } from './i18n'

// JS-SEZ readiness (src/readiness.py): the server applies fixed rules to the business's records; this page only words them. No AI.
export interface Check { key: string; state: 'ok' | 'todo' | 'no_data' | 'info'; data: Record<string, unknown> }
interface Report { score: number; done: number; total: number; days: number; checks: Check[] }

const S = {
  title: { en: 'JS-SEZ readiness', ms: 'Kesediaan JS-SEZ' },
  desc: { en: 'What a Singapore or JS-SEZ buyer is likely to ask for, checked against your own records by fixed rules. No AI scores this.', ms: 'Perkara yang mungkin diminta pembeli Singapura atau JS-SEZ, disemak pada rekod anda sendiri dengan peraturan tetap. Tiada AI memberi markah.' },
  ready: { en: 'of the checks done', ms: 'semakan selesai' },
  why: { en: 'Why it matters', ms: 'Sebab ia penting' }, source: { en: 'From your records', ms: 'Daripada rekod anda' }, fix: { en: 'Fix it', ms: 'Baiki' },
  ok: { en: 'Done', ms: 'Selesai' }, todo: { en: 'To do', ms: 'Perlu dibuat' }, no_data: { en: 'No records yet', ms: 'Belum ada rekod' }, info: { en: 'Check if it applies', ms: 'Semak jika berkenaan' },
  demo: { en: 'Not available in the demo.', ms: 'Tidak tersedia dalam demo.' },
  hist: { en: 'Your score over time', ms: 'Skor anda dari semasa ke semasa' },
  histHint: { en: 'One snapshot a week, kept as saved. Nothing is edited afterwards.', ms: 'Satu rekod seminggu, disimpan seperti asal. Tiada yang diubah kemudian.' },
  snap: { en: 'Save snapshot now', ms: 'Simpan rekod sekarang' }, snapDone: { en: 'Snapshot saved for this week', ms: 'Rekod minggu ini disimpan' },
  none: { en: 'No snapshot yet. The first one is saved this week, or save one now.', ms: 'Belum ada rekod. Yang pertama disimpan minggu ini, atau simpan sekarang.' },
  sinceHead: { en: 'Since you started', ms: 'Sejak anda bermula' }, score: { en: 'Readiness score', ms: 'Skor kesediaan' },
  quote: { en: 'Quote turnaround', ms: 'Masa siapkan sebut harga' }, onTime: { en: 'On-time delivery', ms: 'Penghantaran tepat masa' },
  packFor: { en: 'Ready for {0}: {1} of {2}', ms: 'Sedia untuk {0}: {1} daripada {2}' }, packNone: { en: 'Pick up to three target sectors in Settings, Business tab, to see how ready you are for each.', ms: 'Pilih sehingga tiga sektor sasaran di Tetapan, tab Perniagaan, untuk melihat tahap kesediaan anda bagi setiap satu.' },
  packSrc: { en: 'Source', ms: 'Sumber' }, packSelf: { en: 'Self-declared, answered', ms: 'Dinyatakan sendiri, dijawab' }, yes: { en: 'Yes', ms: 'Ya' }, no: { en: 'No', ms: 'Tidak' },
  packDoc: { en: 'Add this document in Settings, Business tab', ms: 'Tambah dokumen ini di Tetapan, tab Perniagaan' }, packAns: { en: 'Do you meet this?', ms: 'Adakah anda memenuhinya?' },
  week: { en: 'Week of', ms: 'Minggu' }, noFig: { en: 'no records', ms: 'tiada rekod' },
} satisfies Record<string, Text>

const hours = (m: number) => m < 60 ? `${m} min` : m < 2880 ? `${Math.round(m / 60)} h` : `${Math.round(m / 1440)} days`
type Item = { name: Text; why: Text; action: Text; href: string; at?: string; source: (d: any, days: number) => Text }  // eslint-disable-line @typescript-eslint/no-explicit-any
const ITEMS: Record<string, Item> = {
  sst: { name: { en: 'SST registration', ms: 'Pendaftaran SST' }, why: { en: 'Buyers check that your tax documents are correct before they add you as a supplier.', ms: 'Pembeli menyemak dokumen cukai anda betul sebelum menerima anda sebagai pembekal.' },
    action: { en: 'Add your SST number (only if you must register)', ms: 'Tambah nombor SST anda (hanya jika anda wajib daftar)' }, href: '#/settings/business', at: '[data-guide=st-sst]',
    source: d => d.number ? { en: `SST number ${d.number}`, ms: `Nombor SST ${d.number}` } : { en: 'Not marked as SST registered', ms: 'Tidak ditandakan sebagai berdaftar SST' } },
  einvoice: { name: { en: 'E-invoice details', ms: 'Butiran e-invois' }, why: { en: 'Large buyers need suppliers whose invoices can go through MyInvois.', ms: 'Pembeli besar memerlukan pembekal yang invoisnya boleh melalui MyInvois.' },
    action: { en: 'Fill in the e-invoice settings, then check your TIN with LHDN', ms: 'Isi tetapan e-invois, kemudian semak TIN anda dengan LHDN' }, href: '#/settings/business',
    source: d => d.missing.length ? { en: `Missing: ${d.missing.join(', ')}`, ms: `Tiada: ${d.missing.join(', ')}` }
      : d.reason === 'not_verified' ? { en: 'Not verified with LHDN. Your TIN and SSM number are filled in; press "Check with LHDN" next to your TIN. A check counts for 180 days, and only one made against LHDN production.', ms: 'Belum disahkan dengan LHDN. TIN dan nombor SSM sudah diisi; tekan "Semak dengan LHDN" di sebelah TIN anda. Satu semakan sah selama 180 hari, dan hanya yang dibuat pada persekitaran sebenar LHDN.' }
      : { en: `TIN and SSM number verified with LHDN on ${d.verified_on}.`, ms: `TIN dan nombor SSM disahkan dengan LHDN pada ${d.verified_on}.` } },
  quote_speed: { name: { en: 'Quote turnaround', ms: 'Masa siapkan sebut harga' }, why: { en: 'A buyer comparing suppliers often takes the first complete quote.', ms: 'Pembeli yang membandingkan pembekal selalunya mengambil sebut harga lengkap yang pertama.' },
    action: { en: 'Answer open enquiries', ms: 'Jawab pertanyaan yang belum dijawab' }, href: '#/inbox',
    source: (d, days) => d.median_minutes == null ? { en: `No quote sent from an enquiry in ${days} days`, ms: `Tiada sebut harga daripada pertanyaan dalam ${days} hari` } : { en: `Median ${hours(d.median_minutes)} over ${d.quotes} quotes in ${days} days (target: within 24 h)`, ms: `Median ${hours(d.median_minutes)} bagi ${d.quotes} sebut harga dalam ${days} hari (sasaran: dalam 24 jam)` } },
  on_time: { name: { en: 'On-time delivery', ms: 'Penghantaran tepat masa' }, why: { en: 'Delivery record is one of the first things a supply-chain team asks for.', ms: 'Rekod penghantaran antara perkara pertama yang ditanya pasukan rantaian bekalan.' },
    action: { en: 'Set a due date on each job and close it when delivered', ms: 'Tetapkan tarikh siap bagi setiap kerja dan tutup apabila dihantar' }, href: '#/jobs',
    source: (d, days) => d.total ? { en: `${d.good} of ${d.total} finished jobs on time in ${days} days, ${d.pct}% (target: ${d.need}%)`, ms: `${d.good} daripada ${d.total} kerja siap tepat masa dalam ${days} hari, ${d.pct}% (sasaran: ${d.need}%)` } : { en: `No finished job with a due date in ${days} days`, ms: `Tiada kerja siap bertarikh dalam ${days} hari` } },
  chain: { name: { en: 'Complete paperwork', ms: 'Dokumen lengkap' }, why: { en: 'Buyers audit the trail: quote, order, delivery order, invoice and receipt.', ms: 'Pembeli mengaudit jejak: sebut harga, pesanan, nota hantar, invois dan resit.' },
    action: { en: 'Issue the missing documents on finished orders', ms: 'Keluarkan dokumen yang tertinggal pada pesanan siap' }, href: '#/jobs',
    source: (d, days) => d.total ? { en: `${d.good} of ${d.total} finished jobs have every document, ${d.pct}% (target: ${d.need}%, last ${days} days)`, ms: `${d.good} daripada ${d.total} kerja siap mempunyai semua dokumen, ${d.pct}% (sasaran: ${d.need}%, ${days} hari lepas)` } : { en: `No finished job in ${days} days`, ms: `Tiada kerja siap dalam ${days} hari` } },
  terms: { name: { en: 'Payment terms', ms: 'Terma bayaran' }, why: { en: 'A buyer needs your terms in writing before raising a purchase order.', ms: 'Pembeli perlukan terma bertulis sebelum mengeluarkan pesanan belian.' },
    action: { en: 'Write your payment terms', ms: 'Tulis terma bayaran anda' }, href: '#/settings/quotes', at: '[data-guide=st-quotes]', source: d => d.terms ? { en: String(d.terms), ms: String(d.terms) } : { en: 'No payment terms on your quotes', ms: 'Tiada terma bayaran pada sebut harga' } },
  pdpa: { name: { en: 'Data protection contact', ms: 'Hubungan perlindungan data' }, why: { en: 'Multinationals ask who handles personal data.', ms: 'Syarikat multinasional bertanya siapa mengurus data peribadi.' },
    action: { en: 'Name a contact', ms: 'Namakan pegawai' }, href: '#/privacy', source: () => ({ en: 'Privacy and data settings', ms: 'Tetapan privasi dan data' }) },
  waste: { name: { en: 'Waste log', ms: 'Log sisa' }, why: { en: 'Buyers with ESG reporting ask suppliers for basic waste figures.', ms: 'Pembeli yang membuat laporan ESG meminta angka sisa asas daripada pembekal.' },
    action: { en: 'Log your waste', ms: 'Rekodkan sisa' }, href: '#/performance', source: (d, days) => ({ en: `${d.entries} entries in ${days} days`, ms: `${d.entries} catatan dalam ${days} hari` }) },
  esg: { name: { en: 'ESG records', ms: 'Rekod ESG' }, why: { en: 'Buyers with ESG reporting ask suppliers for electricity use and waste, month by month.', ms: 'Pembeli yang membuat laporan ESG meminta penggunaan elektrik dan sisa daripada pembekal, bulan demi bulan.' },
    action: { en: 'Add electricity for 3 months and log your waste', ms: 'Tambah elektrik untuk 3 bulan dan rekodkan sisa anda' }, href: '#/performance', source: d => ({ en: `${d.months} of the last 12 months have electricity; ${d.waste_entries} waste entries`, ms: `${d.months} daripada 12 bulan lepas ada elektrik; ${d.waste_entries} catatan sisa` }) },
  sgd: { name: { en: 'Quoting in SGD', ms: 'Sebut harga dalam SGD' }, why: { en: 'Singapore buyers compare prices in their own currency.', ms: 'Pembeli Singapura membandingkan harga dalam mata wang mereka.' },
    action: { en: 'Set SGD and your exchange rate', ms: 'Tetapkan SGD dan kadar pertukaran anda' }, href: '#/settings/quotes', at: '[data-guide=st-currency]',
    source: d => d.rate ? { en: `1 SGD = RM ${Number(d.rate)}, your own rate`, ms: `1 SGD = RM ${Number(d.rate)}, kadar anda sendiri` } : { en: 'No SGD rate set', ms: 'Kadar SGD belum ditetapkan' } },
}

interface PackCheck { key: string; label: { en: string; ms: string }; why: { en: string; ms: string }; source: { ref: string; retrieved: string }; kind: 'readiness' | 'document' | 'declared'; state: Check['state']; ref: string | null; answered_at: string | null; answer: boolean | null }
interface Pack { id: string; name: { en: string; ms: string }; done: number; total: number; checks: PackCheck[] }

// One card per target sector (config/sector_packs.yaml): the same fix-it pattern as the checks above. A self-declared answer is stored with its time and shown to buyers as SELF-DECLARED.
function PacksCard() {
  const [lang] = useLang()
  const s = useFetch<Pack[]>('/readiness/packs')
  const toast = useToast()
  const L = lang === 'ms' ? 'ms' : 'en'
  const answer = (p: Pack, c: PackCheck, a: boolean) => void api('PUT', `/readiness/packs/${p.id}/${c.key}`, { answer: a }).then(() => s.reload(), x => toast.error(msg(x)))
  return (
    <Async s={s} empty={false}>{s.data && (s.data.length === 0 ? <p className="card mt-4 text-sm text-muted">{t(S.packNone)}</p> : s.data.map(p => (
      <section key={p.id} className="card mt-4 grid gap-2" aria-labelledby={`pack-${p.id}`}>
        <h2 id={`pack-${p.id}`} className="text-lg font-semibold">{t(S.packFor).replace('{0}', p.name[L]).replace('{1}', String(p.done)).replace('{2}', String(p.total))}</h2>
        <ul className="grid gap-3">{p.checks.filter(c => c.state !== 'info').map(c => {
          const it = c.kind === 'readiness' && c.ref ? ITEMS[c.ref] : undefined
          return <li key={c.key} className="grid gap-1 border-t border-hairline pt-2 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2"><b>{c.label[L]}</b><span className={c.state === 'ok' ? 'chip' : 'chip chip-warn'}>{t(S[c.state])}</span></div>
            <p><span className="text-muted">{t(S.why)}: </span>{c.why[L]}</p>
            <p className="text-xs text-muted">{t(S.packSrc)}: {c.source.ref} ({c.source.retrieved})</p>
            {c.kind === 'declared' && <p className="flex flex-wrap items-center gap-2"><span>{t(S.packAns)}</span>
              <button type="button" className="btn" aria-pressed={c.answer === true} onClick={() => answer(p, c, true)}>{t(S.yes)}</button><button type="button" className="btn" aria-pressed={c.answer === false} onClick={() => answer(p, c, false)}>{t(S.no)}</button>
              {c.answered_at && <span className="text-xs text-muted">{t(S.packSelf)} {c.answered_at.slice(0, 10)}</span>}</p>}
            {c.state !== 'ok' && it && <p><a className="btn" href={it.href}>{t(S.fix)}: {t(it.action)}</a></p>}
            {c.state !== 'ok' && c.kind === 'document' && <p><a className="btn" href="#/settings/business">{t(S.fix)}: {t(S.packDoc)}</a></p>}
          </li>
        })}</ul>
      </section>)))}</Async>
  )
}

const W = 520, H = 140

// The weekly snapshots (src/snapshots.py): a line of the score and the first-against-latest figures. Plain SVG, no chart library.
function History() {
  useLang()
  const s = useFetch<Snap[]>('/insights/readiness/history')
  const toast = useToast()
  const rows = s.data ?? []
  const pts = linePoints(rows, W, H)
  const d = since(rows)
  const fig = (a: number | null, f: (v: number) => string) => a == null ? t(S.noFig) : f(a)
  const mins = (v: number) => hours(v), pct = (v: number) => `${v}%`
  const save = () => void api('POST', '/insights/readiness/snapshot').then(() => { toast(t(S.snapDone)); s.reload() }, x => toast.error(msg(x)))
  return (
    <section className="card mb-3 grid gap-2" aria-labelledby="hist-h">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="hist-h" className="text-md font-semibold">{t(S.hist)}</h2>
        <button type="button" className="btn" onClick={save}>{t(S.snap)}</button>
      </div>
      <p className="text-sm text-muted">{t(S.histHint)}</p>
      {rows.length === 0 ? <p className="text-sm">{t(S.none)}</p> : <>
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full max-w-xl" role="img"
             aria-label={`${t(S.score)}: ${rows.map(r => `${t(S.week)} ${r.week_of} ${r.score}%`).join(', ')}`}>
          {[0, 50, 100].map(v => <g key={v}><line x1="0" x2={W} y1={H - 6 - (v / 100) * (H - 12)} y2={H - 6 - (v / 100) * (H - 12)} stroke="var(--soft)" strokeWidth="1" />
            <text x="2" y={H - 8 - (v / 100) * (H - 12)} fontSize="10" fill="var(--muted)">{v}</text></g>)}
          {pts.length > 1 && <polyline points={pts.map(p => `${p.x},${p.y}`).join(' ')} fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinejoin="round" />}
          {pts.map((p, i) => <circle key={rows[i].week_of} cx={p.x} cy={p.y} r="3.5" fill="var(--accent)"><title>{`${rows[i].week_of}: ${rows[i].score}%`}</title></circle>)}
        </svg>
        {d && <div className="grid gap-1 text-sm">
          <h3 className="font-semibold">{t(S.sinceHead)}</h3>
          <p>{t(S.score)}: <b className="tabular-nums">{d.first.score}% → {d.last.score}%</b></p>
          <p>{t(S.quote)}: <b>{fig(d.first.median_quote_minutes, mins)} → {fig(d.last.median_quote_minutes, mins)}</b></p>
          <p>{t(S.onTime)}: <b>{fig(d.first.on_time_pct, pct)} → {fig(d.last.on_time_pct, pct)}</b></p>
        </div>}
      </>}
    </section>
  )
}

export function ReadinessView() {
  useLang()
  const s = useFetch<Report>(MOCK ? null : '/insights/readiness')
  return (
    <>
      <PageHeader title={t(S.title)} description={t(S.desc)} />
      {MOCK ? <p className="card text-muted">{t(S.demo)}</p> : <Async s={s}>{s.data && <>
        <p className="card mb-3 text-3xl font-semibold tabular-nums">{s.data.score}% <span className="text-base font-normal text-muted">{s.data.done}/{s.data.total} {t(S.ready)}</span></p>
        <History />
        <ul className="grid gap-3">
          {s.data.checks.map(c => {
            const it = ITEMS[c.key]
            return it && <li key={c.key} className="card grid gap-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-2 text-md font-semibold"><Icon name={c.state === 'ok' ? 'check' : 'warn'} className="size-4 shrink-0 text-accent" />{t(it.name)}</h2>
                <span className={c.state === 'ok' ? 'chip' : 'chip chip-warn'}>{t(S[c.state])}</span>
              </div>
              <p className="text-sm"><span className="text-muted">{t(S.source)}: </span>{t(it.source(c.data, s.data!.days))}</p>
              <p className="text-sm"><span className="text-muted">{t(S.why)}: </span>{t(it.why)}</p>
              {c.state !== 'ok' && <p><a className="btn" href={it.href} onClick={e => { if (it.at) { e.preventDefault(); jump(it.href, it.at) } }}>{t(S.fix)}: {t(it.action)}</a></p>}
            </li>
          })}
        </ul>
      </>}</Async>}
      {!MOCK && <><PacksCard /><EsgCard /><PassportCard /></>}
    </>
  )
}
