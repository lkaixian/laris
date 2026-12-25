import { Async, PageHeader, useFetch } from './ui'
import { GOV, locale, t, useLang } from './i18n'
import { SstWorksheet } from './SstWorksheet'
import { FinancingPack } from './FinancingPack'
import { useFlags } from './flags'

// The "Government" page (GET /api/gov/status): every official connection in one list, in plain words. Read-only; no AI.
interface Status { myinvois: { state: 'not_connected' | 'sandbox' | 'connected' }; tin_verified_on: string | null; sst: { registered: boolean; last_prepared: string | null }
  duitnow_set: boolean; pdpa_dpo_named: boolean }
const day = (d: string) => new Date(d.slice(0, 10) + 'T00:00:00').toLocaleDateString(locale())
const WHY = [GOV.stSsm, GOV.stKwsp, GOV.stPerkeso, GOV.stMyid]

export function GovernmentView() {
  useLang()
  const flags = useFlags()
  const s = useFetch<Status>('/gov/status')
  const d = s.data
  const rows = d ? [
    { name: GOV.stMyinvois, ok: d.myinvois.state !== 'not_connected', text: t(d.myinvois.state === 'connected' ? GOV.stLive : d.myinvois.state === 'sandbox' ? GOV.stSandbox : GOV.stNot), href: '#/settings/business' },
    { name: GOV.stTin, ok: !!d.tin_verified_on, text: d.tin_verified_on ? t(GOV.verified).replace('{0}', day(d.tin_verified_on)) : t(GOV.stTinNo), href: '#/settings/business' },
    { name: GOV.stSst, ok: !!d.sst.last_prepared, text: !d.sst.registered ? t(GOV.stSstOff) : d.sst.last_prepared ? t(GOV.sstLast).replace('{0}', day(d.sst.last_prepared)) : t(GOV.stSstNever), href: '' },
    { name: GOV.stDuit, ok: d.duitnow_set, text: t(d.duitnow_set ? GOV.stSet : GOV.stNotSet), href: '#/settings/payments' },
    { name: GOV.stPdpa, ok: d.pdpa_dpo_named, text: t(d.pdpa_dpo_named ? GOV.stNamed : GOV.stNotNamed), href: '#/privacy' },
  ] : []
  return <div className="grid gap-4"><PageHeader title={t(GOV.govTitle)} description={t(GOV.govDesc)} />
    <Async s={s}>{d && <section className="card grid gap-2">
      {rows.map(r => <p key={r.name.en} className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-medium">{t(r.name)}</span>
        <span className="flex items-center gap-2"><span className={`chip ${r.ok ? 'chip-accepted' : 'chip-sent'}`}>{r.ok ? '✓ ' : ''}{r.text}</span>{r.href && !r.ok && <a className="link text-sm" href={r.href}>{t(GOV.fix)}</a>}</span></p>)}
      <details className="mt-2 text-sm"><summary className="cursor-pointer font-medium">{t(GOV.stOff)}</summary>
        <p className="mt-1 text-muted">{t(GOV.stOffWhy)}</p><ul className="mt-1 grid list-disc gap-1 pl-5">{WHY.map(w => <li key={w.en}>{t(w)}</li>)}</ul></details>
    </section>}</Async>
    <SstWorksheet />{flags.finpack && <FinancingPack />}{flags.opportunities && <p><a className="underline" href="#/opportunities">Opportunities / Peluang</a></p>}{flags.crossborder_shipping && <p><a className="underline" href="#/shipping">Shipping companies / Syarikat penghantaran</a></p>}</div>
}
