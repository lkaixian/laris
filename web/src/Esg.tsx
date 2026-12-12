import { useState } from 'react'
import { api, download } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// ESG starter report (src/api/jssez.py): recorded waste plus typed electricity and material use. The carbon figure uses the owner's own factor.
const S = {
  h: { en: 'ESG starter report', ms: 'Laporan permulaan ESG' },
  hint: { en: 'Last 12 months. Carbon figures are estimates: your quantity times the emission factor you type. LARIS supplies no factors.', ms: '12 bulan lepas. Angka karbon ialah anggaran: kuantiti anda darab faktor pelepasan yang anda taip. LARIS tidak membekalkan faktor.' },
  month: { en: 'Month', ms: 'Bulan' }, kind: { en: 'Type', ms: 'Jenis' }, electricity: { en: 'Electricity', ms: 'Elektrik' }, material: { en: 'Material', ms: 'Bahan' },
  label: { en: 'What', ms: 'Perkara' }, qty: { en: 'Quantity', ms: 'Kuantiti' }, unit: { en: 'Unit', ms: 'Unit' },
  factor: { en: 'kg CO2e per unit (optional)', ms: 'kg CO2e seunit (pilihan)' }, add: { en: 'Add', ms: 'Tambah' }, remove: { en: 'Remove', ms: 'Buang' },
  estimate: { en: 'estimate', ms: 'anggaran' }, total: { en: 'Carbon estimate', ms: 'Anggaran karbon' }, noFactor: { en: 'rows have no factor', ms: 'baris tiada faktor' },
  useOfficial: { en: 'Use this factor', ms: 'Guna faktor ini' }, offered: { en: 'Offered, not applied until you tick it', ms: 'Ditawarkan, tidak digunakan sehingga anda tanda' },
  sedg: { en: 'SEDG Basic items (codes TO VERIFY)', ms: 'Item SEDG Asas (kod PERLU DISEMAK)' }, answered: { en: 'answered', ms: 'dijawab' }, empty: { en: 'empty', ms: 'kosong' },
  official: { en: 'official factor', ms: 'faktor rasmi' },
  waste: { en: 'Waste logged', ms: 'Sisa direkodkan' }, none: { en: 'Nothing typed yet.', ms: 'Belum ada catatan.' },
} satisfies Record<string, Text>

interface Report {
  entries: { id: string; month: string; kind: 'electricity' | 'material'; label: string; qty: string; unit: string; factor: string | null; estimate_kg: string | null; factor_source?: string | null }[]
  suggested_factor: { factor: string; unit: string; year: number; region: string; source: string; status: string }; sedg: { key: string; label: string; answered: boolean }[]
  waste: { reason: string; uom: string; qty: string; entries: number }[]; estimate_kg: string | null; without_factor: number
}

export function EsgCard() {
  useLang()
  const s = useFetch<Report>('/esg')
  const toast = useToast()
  const blank = { month: new Date().toISOString().slice(0, 7), kind: 'electricity', label: '', qty: '', unit: 'kWh', factor: '' }
  const [f, setF] = useState(blank)
  const [official, setOfficial] = useState(false)
  const canOfficial = f.kind === 'electricity' && f.unit.trim().toLowerCase() === 'kwh'
  const set = (k: keyof typeof blank) => (e: { target: { value: string } }) => setF(x => ({ ...x, [k]: e.target.value }))
  const go = (p: Promise<unknown>) => p.then(s.reload).catch(e => toast.error(msg(e)))
  const field = (k: keyof typeof blank, label: Text, props: object) => <label className="grid gap-1 text-sm"><span>{t(label)}</span><input className="input" value={f[k]} onChange={set(k)} {...props} /></label>
  return (
    <section className="card mt-4 grid gap-3" aria-label={t(S.h)}>
      <h2 className="text-lg font-semibold">{t(S.h)}</h2><p className="text-sm text-muted">{t(S.hint)}</p>
      <form className="grid gap-2 sm:grid-cols-3" onSubmit={e => { e.preventDefault(); void go(api('POST', '/esg', { ...f, factor: official && canOfficial ? null : f.factor || null, use_official_factor: official && canOfficial }).then(() => { setF(blank); setOfficial(false) })) }}>
        {field('month', S.month, { type: 'month', required: true })}
        <label className="grid gap-1 text-sm"><span>{t(S.kind)}</span><select className="input" value={f.kind} onChange={e => setF(x => ({ ...x, kind: e.target.value, unit: e.target.value === 'electricity' ? 'kWh' : 'kg' }))}><option value="electricity">{t(S.electricity)}</option><option value="material">{t(S.material)}</option></select></label>
        {field('label', S.label, { required: true, maxLength: 80 })}
        {field('qty', S.qty, { type: 'number', min: 0.001, step: '0.001', required: true })}
        {field('unit', S.unit, { required: true, maxLength: 12 })}
        {field('factor', S.factor, { type: 'number', min: 0, step: '0.000001' })}
        {s.data && canOfficial && <label className="flex items-start gap-2 text-sm sm:col-span-3"><input type="checkbox" checked={official} onChange={e => setOfficial(e.target.checked)} className="mt-1" />
          <span><b>{t(S.useOfficial)}</b>: {s.data.suggested_factor.factor} {s.data.suggested_factor.unit} ({s.data.suggested_factor.region} {s.data.suggested_factor.year}, {s.data.suggested_factor.status}). {s.data.suggested_factor.source}. <span className="text-muted">{t(S.offered)}</span></span></label>}
        <p><button type="submit" className="btn">{t(S.add)}</button></p>
      </form>
      <Async s={s}>{s.data && <>
        {s.data.entries.length === 0 ? <p className="text-sm text-muted">{t(S.none)}</p> : <ul className="grid gap-2">{s.data.entries.map(x => <li key={x.id} className="flex flex-wrap items-center justify-between gap-2 rounded-ui border border-hairline px-3 py-2 text-sm">
          <span>{x.month} · {t(S[x.kind])} · {x.label}: <b className="tabular-nums">{Number(x.qty)} {x.unit}</b>{x.estimate_kg != null && <> · {Number(x.estimate_kg)} kg CO2e ({t(S.estimate)}{x.factor_source ? `, ${t(S.official)}` : ''})</>}</span>
          <button type="button" className="btn" onClick={() => void go(api('DELETE', `/esg/${x.id}`))}>{t(S.remove)}</button></li>)}</ul>}
        <p className="text-sm"><span className="text-muted">{t(S.sedg)}: </span>{s.data.sedg.map(x => `${x.label}: ${t(x.answered ? S.answered : S.empty)}`).join(' · ')}</p>
        {s.data.waste.length > 0 && <p className="text-sm"><span className="text-muted">{t(S.waste)}: </span>{s.data.waste.map(w => `${Number(w.qty)} ${w.uom} (${w.reason})`).join(', ')}</p>}
        {s.data.estimate_kg != null && <p className="text-sm font-semibold">{t(S.total)}: {Number(s.data.estimate_kg)} kg CO2e ({t(S.estimate)}){s.data.without_factor > 0 && <span className="font-normal text-muted"> · {s.data.without_factor} {t(S.noFactor)}</span>}</p>}
      </>}</Async>
      <div className="flex gap-2">
        {(['csv', 'pdf'] as const).map(x => <button key={x} type="button" className="btn" onClick={() => void download(`/esg/export?format=${x}`, `esg-report.${x}`).catch(e => toast.error(msg(e)))}>{x.toUpperCase()}</button>)}
      </div>
    </section>
  )
}
