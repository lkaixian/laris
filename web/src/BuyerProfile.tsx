import { useEffect, useState } from 'react'
import { publicApi } from './api'
import { msg } from './ui'

// Public supplier profile: #/p/<token>, no sign-in. English only: it is read by Singapore and JS-SEZ buyers. Contract: src/api/jssez.py.
interface View {
  business: string; about: string | null; categories: string[]; city: string | null; johor: boolean; sst_no: string | null; einvoice_ready: boolean; tin_verified_on: string | null
  median_minutes: number | null; quotes: number; on_time: number; dated: number; days: number; currencies: string[]; email: string | null; phone: string | null
}

const span = (m: number) => m < 60 ? `${m} minutes` : m < 2880 ? `${Math.round(m / 60)} hours` : `${Math.round(m / 1440)} days`
const Row = ({ k, v }: { k: string; v: string }) => <div className="flex flex-wrap justify-between gap-2 border-t border-hairline py-2 text-sm"><dt className="text-muted">{k}</dt><dd className="font-medium">{v}</dd></div>

export default function BuyerProfile({ token }: { token: string }) {
  const [v, setV] = useState<View | null>(null)
  const [error, setError] = useState('')
  useEffect(() => { publicApi<View>('GET', `/public/profile/${encodeURIComponent(token)}`).then(setV, e => setError(msg(e))) }, [token])
  const place = v && [v.city, v.johor ? 'Johor' : null, v.johor ? 'Malaysia' : null].filter(Boolean).join(', ')
  return (
    <main className="mx-auto grid max-w-2xl gap-4 p-4">
      {error && <p className="card" role="alert">{error}</p>}
      {!v && !error && <p className="card text-muted">Loading...</p>}
      {v && <>
        <section className="card grid gap-2">
          <p className="text-sm uppercase tracking-wide text-muted">Supplier profile</p>
          <h1 className="text-2xl font-semibold">{v.business}</h1>
          {place && <p className="text-muted">{place}</p>}
          {v.about && <p className="whitespace-pre-line">{v.about}</p>}
          {v.categories.length > 0 && <ul className="flex flex-wrap gap-2">{v.categories.map(c => <li key={c} className="chip">{c}</li>)}</ul>}
        </section>
        <section className="card">
          <h2 className="mb-2 text-lg font-semibold">Readiness</h2>
          <dl>
            <Row k="SST registration" v={v.sst_no ? v.sst_no : 'Not registered'} />
            <Row k="E-invoice details (MyInvois)" v={v.einvoice_ready ? 'Filled in' : 'Not yet'} />
            {v.tin_verified_on && <Row k="Tax number" v={`Verified with LHDN (${v.tin_verified_on})`} />}
            <Row k="Currencies quoted" v={v.currencies.join(', ')} />
            {v.median_minutes != null && <Row k="Typical quote turnaround" v={`${span(v.median_minutes)} (median of ${v.quotes}, last ${v.days} days)`} />}
            {v.dated > 0 && <Row k="On-time delivery" v={`${Math.round(100 * v.on_time / v.dated)}% (${v.on_time} of ${v.dated} jobs, last ${v.days} days)`} />}
          </dl>
          <p className="mt-2 text-sm text-muted">Turnaround and delivery figures are calculated from the supplier's own records in LARIS. They are not audited by a third party.</p>
        </section>
        {(v.email || v.phone) && <section className="card text-sm"><h2 className="mb-1 text-lg font-semibold">Contact</h2>{v.email && <p>{v.email}</p>}{v.phone && <p>{v.phone}</p>}</section>}
      </>}
    </main>
  )
}
