import { useEffect, useState } from 'react'
import { MOCK, api } from './api'
import { Async, PageHeader, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { LinkCard } from './PortalCards'
import { EsgCard } from './Esg'
import { Icon } from './icons'
import { t, useLang } from './i18n'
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
  profile: { en: 'Buyer profile link', ms: 'Pautan profil untuk pembeli' },
  profileHint: { en: 'A read-only page in English you can send to a Singapore or JS-SEZ buyer. It never shows costs, prices or customer names. Copy the link and send it yourself; it is shown once.', ms: 'Halaman baca sahaja dalam bahasa Inggeris untuk dihantar kepada pembeli Singapura atau JS-SEZ. Kos, harga dan nama pelanggan tidak ditunjukkan. Salin pautan dan hantar sendiri; ia ditunjukkan sekali.' },
  about: { en: 'What your business does, in English', ms: 'Perniagaan anda buat apa, dalam bahasa Inggeris' }, save: { en: 'Save', ms: 'Simpan' }, saved: { en: 'Saved', ms: 'Disimpan' },
  demo: { en: 'Not available in the demo.', ms: 'Tidak tersedia dalam demo.' },
} satisfies Record<string, Text>

const hours = (m: number) => m < 60 ? `${m} min` : m < 2880 ? `${Math.round(m / 60)} h` : `${Math.round(m / 1440)} days`
type Item = { name: Text; why: Text; action: Text; href: string; source: (d: any, days: number) => Text }  // eslint-disable-line @typescript-eslint/no-explicit-any
const ITEMS: Record<string, Item> = {
  sst: { name: { en: 'SST registration', ms: 'Pendaftaran SST' }, why: { en: 'Buyers check that your tax documents are correct before they add you as a supplier.', ms: 'Pembeli menyemak dokumen cukai anda betul sebelum menerima anda sebagai pembekal.' },
    action: { en: 'Add your SST number (only if you must register)', ms: 'Tambah nombor SST anda (hanya jika anda wajib daftar)' }, href: '#/settings',
    source: d => d.number ? { en: `SST number ${d.number}`, ms: `Nombor SST ${d.number}` } : { en: 'Not marked as SST registered', ms: 'Tidak ditandakan sebagai berdaftar SST' } },
  einvoice: { name: { en: 'E-invoice details', ms: 'Butiran e-invois' }, why: { en: 'Large buyers need suppliers whose invoices can go through MyInvois.', ms: 'Pembeli besar memerlukan pembekal yang invoisnya boleh melalui MyInvois.' },
    action: { en: 'Fill in the e-invoice settings', ms: 'Isi tetapan e-invois' }, href: '#/settings',
    source: d => d.missing.length ? { en: `Missing: ${d.missing.join(', ')}`, ms: `Tiada: ${d.missing.join(', ')}` } : { en: 'TIN, MSIC, state and postcode are filled in. Sending to LHDN needs your own credentials.', ms: 'TIN, MSIC, negeri dan poskod sudah diisi. Penghantaran ke LHDN memerlukan kelayakan anda sendiri.' } },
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
    action: { en: 'Write your payment terms', ms: 'Tulis terma bayaran anda' }, href: '#/settings', source: d => d.terms ? { en: String(d.terms), ms: String(d.terms) } : { en: 'No payment terms on your quotes', ms: 'Tiada terma bayaran pada sebut harga' } },
  pdpa: { name: { en: 'Data protection contact', ms: 'Hubungan perlindungan data' }, why: { en: 'Multinationals ask who handles personal data.', ms: 'Syarikat multinasional bertanya siapa mengurus data peribadi.' },
    action: { en: 'Name a contact', ms: 'Namakan pegawai' }, href: '#/privacy', source: () => ({ en: 'Privacy and data settings', ms: 'Tetapan privasi dan data' }) },
  waste: { name: { en: 'Waste log', ms: 'Log sisa' }, why: { en: 'Buyers with ESG reporting ask suppliers for basic waste figures.', ms: 'Pembeli yang membuat laporan ESG meminta angka sisa asas daripada pembekal.' },
    action: { en: 'Log your waste', ms: 'Rekodkan sisa' }, href: '#/performance', source: (d, days) => ({ en: `${d.entries} entries in ${days} days`, ms: `${d.entries} catatan dalam ${days} hari` }) },
  sgd: { name: { en: 'Quoting in SGD', ms: 'Sebut harga dalam SGD' }, why: { en: 'Singapore buyers compare prices in their own currency.', ms: 'Pembeli Singapura membandingkan harga dalam mata wang mereka.' },
    action: { en: 'Set SGD and your exchange rate', ms: 'Tetapkan SGD dan kadar pertukaran anda' }, href: '#/settings',
    source: d => d.rate ? { en: `1 SGD = RM ${Number(d.rate)}, your own rate`, ms: `1 SGD = RM ${Number(d.rate)}, kadar anda sendiri` } : { en: 'No SGD rate set', ms: 'Kadar SGD belum ditetapkan' } },
}

function About() {
  useLang()
  const s = useFetch<{ about: string | null }>('/settings/buyer-link')
  const toast = useToast()
  const [v, setV] = useState('')
  useEffect(() => { setV(s.data?.about ?? '') }, [s.data])
  return (
    <form className="card mt-4 grid gap-2" onSubmit={e => { e.preventDefault(); void api('PUT', '/settings/buyer-link/about', { about: v }).then(() => toast(t(S.saved)), x => toast.error(msg(x))) }}>
      <label className="grid gap-1 text-sm"><span>{t(S.about)}</span><textarea className="input min-h-24" maxLength={1000} value={v} onChange={e => setV(e.target.value)} /></label>
      <p><button type="submit" className="btn">{t(S.save)}</button></p>
    </form>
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
              {c.state !== 'ok' && <p><a className="btn" href={it.href}>{t(S.fix)}: {t(it.action)}</a></p>}
            </li>
          })}
        </ul>
      </>}</Async>}
      {!MOCK && <><EsgCard /><About /><LinkCard path="/settings/buyer-link" title={S.profile} hint={S.profileHint} /></>}
    </>
  )
}
