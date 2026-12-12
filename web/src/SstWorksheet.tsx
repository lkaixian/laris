import { useState } from 'react'
import { api, download } from './api'
import { Async, ActionError, msg, useAction, useFetch } from './ui'
import { useToast } from './Toast'
import { GOV, locale, t, useLang } from './i18n'

// SST return worksheet (src/api/gov.py, src/sst_return.py): figures from the invoices, to file on MySST by hand. Nothing is sent to JKDM. No AI.
interface Period { start: string; end: string; deadline: string; ended: boolean }
interface State { registered: boolean; parity: 1 | 2 | null; periods: Period[]; next_deadline: { deadline: string } | null; last_prepared: string | null }
interface Doc { doc_no: string; issued_on: string; customer: string; net: string; tax: string; against?: string }
interface Sheet { sections: { rate: string; net: string; tax: string; documents: Doc[] }[]; not_taxed: { net: string; documents: Doc[] }; credit_notes: { documents: Doc[] }
  totals: Record<'taxable_sales' | 'tax_charged' | 'not_taxed_sales' | 'taxable_after_credit' | 'tax_payable' | 'credit_notes_taxed' | 'credit_notes_tax', string> }

const rm = (v: string) => Number(v).toLocaleString(locale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const day = (d: string) => new Date(d + 'T00:00:00').toLocaleDateString(locale())

function Docs({ docs }: { docs: Doc[] }) {
  return <details className="text-sm"><summary className="cursor-pointer text-muted">{t(GOV.sstDocs)} ({docs.length})</summary>
    <ul className="mt-1 grid gap-0.5">{docs.map(d => <li key={d.doc_no} className="flex flex-wrap justify-between gap-2"><span>{d.doc_no} · {day(d.issued_on)}{d.customer ? ` · ${d.customer}` : ''}{d.against ? ` → ${d.against}` : ''}</span><span>{rm(d.net)} + {rm(d.tax)}</span></li>)}</ul></details>
}

function Sheet({ start }: { start: string }) {
  const s = useFetch<Sheet>(`/gov/sst/worksheet?start=${start}`)
  return <Async s={s}>{s.data && <div className="grid gap-3">
    {s.data.sections.length === 0 && s.data.not_taxed.documents.length === 0 && <p className="text-muted">{t(GOV.sstEmpty)}</p>}
    {s.data.sections.map(g => <div key={g.rate} className="grid gap-1"><p className="flex justify-between font-medium"><span>{t(GOV.sstTaxable)}, {t(GOV.sstRate)} {g.rate}%</span><span>RM {rm(g.net)} · SST RM {rm(g.tax)}</span></p><Docs docs={g.documents} /></div>)}
    {s.data.not_taxed.documents.length > 0 && <div className="grid gap-1"><p className="flex justify-between font-medium"><span>{t(GOV.sstNotTaxed)}</span><span>RM {rm(s.data.not_taxed.net)}</span></p><Docs docs={s.data.not_taxed.documents} /></div>}
    {s.data.credit_notes.documents.length > 0 && <div className="grid gap-1"><p className="flex justify-between font-medium"><span>{t(GOV.sstCredit)}</span><span>− RM {rm(s.data.totals.credit_notes_taxed)} · − SST RM {rm(s.data.totals.credit_notes_tax)}</span></p><Docs docs={s.data.credit_notes.documents} /></div>}
    <p className="flex justify-between border-t pt-2 text-lg font-semibold"><span>{t(GOV.sstPayable)}</span><span>RM {rm(s.data.totals.tax_payable)}</span></p>
  </div>}</Async>
}

export function SstWorksheet() {
  useLang()
  const toast = useToast()
  const st = useFetch<State>('/gov/sst')
  const [pick, setPick] = useState('')
  const a = useAction()
  const d = st.data
  const choose = (parity: 1 | 2) => a.run(async () => { await api('PUT', '/gov/sst', { parity }); st.reload() })
  const start = pick || d?.periods.find(p => p.ended)?.start || ''
  const get = (kind: 'csv' | 'pdf') => void download(`/gov/sst/worksheet.${kind}?start=${start}&lang=${locale().slice(0, 2)}`, `sst-worksheet-${start}.${kind}`).then(st.reload).catch(e => toast.error(msg(e)))
  return <section className="card grid gap-3"><h2 className="text-lg font-semibold">{t(GOV.sstTitle)}</h2>
    <Async s={st}>{d && (!d.registered ? <p className="text-muted">{t(GOV.sstNo)}</p> : <>
      <p className="text-sm text-muted">{t(GOV.sstLabel)}</p>
      {!d.parity ? <div className="grid gap-2"><p>{t(GOV.sstCycle)}</p>
        <div className="flex flex-wrap gap-2"><button className="btn" disabled={a.busy} onClick={() => void choose(1)}>{t(GOV.sstCycle1)}</button><button className="btn" disabled={a.busy} onClick={() => void choose(2)}>{t(GOV.sstCycle2)}</button></div>
        <ActionError err={a.err} onRetry={() => void choose(1)} label={t(GOV.again)} /></div> : <>
        {d.next_deadline && <p>{t(GOV.sstNext).replace('{0}', day(d.next_deadline.deadline))}</p>}
        <label className="grid gap-1 text-sm">{t(GOV.sstPeriod)}
          <select className="input" value={start} onChange={e => setPick(e.target.value)}>{d.periods.map(p => <option key={p.start} value={p.start}>{day(p.start)} – {day(p.end)} ({t(GOV.sstDue).replace('{0}', day(p.deadline))})</option>)}</select></label>
        {start && <Sheet key={start} start={start} />}
        <div className="flex flex-wrap items-center gap-2"><button className="btn" onClick={() => get('csv')}>{t(GOV.sstCsv)}</button><button className="btn" onClick={() => get('pdf')}>{t(GOV.sstPdf)}</button>
          {d.last_prepared && <span className="text-sm text-muted">{t(GOV.sstLast).replace('{0}', new Date(d.last_prepared).toLocaleDateString(locale()))}</span>}</div>
        <p className="text-xs text-muted">{t(GOV.sstLayout)}</p></>}
    </>)}</Async></section>
}
