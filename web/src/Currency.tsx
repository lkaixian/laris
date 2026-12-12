import { useEffect, useState } from 'react'
import { MOCK, api } from './api'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Show a quote to the customer in another currency at a rate the owner types. No live exchange rates (src/api/quoting.py).
const S = {
  h: { en: 'Quote currency', ms: 'Mata wang sebut harga', zh: '报价货币', ta: 'மேற்கோள் நாணயம்' },
  hint: { en: 'The customer sees prices in this currency at your rate. Your books, invoices and payments stay in your own currency. No live exchange rate is used.', ms: 'Pelanggan melihat harga dalam mata wang ini pada kadar anda. Rekod, invois dan bayaran kekal dalam mata wang anda. Tiada kadar pertukaran langsung.', zh: '客户按您设定的汇率看到该货币价格。账目、发票和收款仍用您的本币。不使用实时汇率。', ta: 'உங்கள் விகிதத்தில் வாடிக்கையாளர் இந்த நாணயத்தில் விலையைப் பார்ப்பார். நேரடி விகிதம் இல்லை.' },
  own: { en: 'MYR, Ringgit (your own)', ms: 'MYR, Ringgit (mata wang anda)', zh: 'MYR 马币（本币）', ta: 'MYR ரிங்கிட்' }, cur: { en: 'Currency', ms: 'Mata wang', zh: '货币', ta: 'நாணயம்' },
  rate: { en: 'RM for 1 unit', ms: 'RM bagi 1 unit', zh: '1 单位等于多少 RM', ta: '1 அலகுக்கு RM' },
  def: { en: 'Default for new quotes', ms: 'Lalai untuk sebut harga baharu', zh: '新报价默认值', ta: 'புதிய மேற்கோள்களுக்கான இயல்பு' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, saved: { en: 'Saved', ms: 'Disimpan', zh: '已保存', ta: 'சேமிக்கப்பட்டது' },
} satisfies Record<string, Text>
const CODES = ['SGD', 'USD', 'EUR', 'GBP', 'AUD', 'NZD', 'CNY', 'JPY', 'KRW', 'TWD', 'HKD', 'THB', 'IDR', 'BND', 'VND', 'PHP', 'INR', 'AED', 'SAR', 'CHF', 'CAD']  // src/api/quoting.py Code

function Form({ path, currency, rate, title, onSaved }: { path: string; currency: string; rate: string; title: Text; onSaved?: () => void }) {
  useLang()
  const toast = useToast()
  const [c, setC] = useState(currency)
  const [r, setR] = useState(rate ? String(Number(rate)) : '')
  useEffect(() => { setC(currency); setR(rate ? String(Number(rate)) : '') }, [currency, rate])
  const save = () => void api('PUT', path, { currency: c || null, rate: c ? r : null }).then(() => { toast(t(S.saved)); onSaved?.() }).catch(e => toast.error(msg(e)))
  return (
    <form className="card grid gap-2" onSubmit={e => { e.preventDefault(); save() }} aria-label={t(title)}>
      <h2 className="text-lg font-semibold">{t(title)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <div className="flex flex-wrap items-end gap-2">
        <label className="grid gap-1 text-sm"><span>{t(S.cur)}</span><select className="input" value={c} onChange={e => setC(e.target.value)}><option value="">{t(S.own)}</option>{CODES.map(x => <option key={x}>{x}</option>)}</select></label>
        {c && <label className="grid gap-1 text-sm"><span>{t(S.rate)}</span><input className="input w-32" type="number" min={0.000001} step="0.000001" required value={r} onChange={e => setR(e.target.value)} /></label>}
        <button type="submit" className="btn">{t(S.save)}</button>
      </div>
    </form>
  )
}

export function QuoteCurrency({ id, editable, currency, rate, onSaved }: { id: string; editable: boolean; currency: string; rate: string; onSaved: () => void }) {
  useLang()
  if (!editable) return currency ? <p className="card text-sm">{t(S.h)}: {currency}, 1 {currency} = RM {Number(rate)}</p> : null
  return <Form path={`/documents/${id}/currency`} currency={currency} rate={rate} title={S.h} onSaved={onSaved} />
}

export function CurrencySettings() {
  const s = useFetch<{ currency: string | null; rate: string | null }>(MOCK ? null : '/settings/quote-currency')
  if (MOCK || !s.data) return null
  return <div className="mt-4" data-guide="st-currency"><Form path="/settings/quote-currency" currency={s.data.currency ?? ''} rate={s.data.rate ?? ''} title={S.def} /></div>
}
