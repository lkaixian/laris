import { useState } from 'react'
import { STATES, joinAddress, joinBank, parseAddress, parseBank } from './addressText'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Settings > Business: address and bank details as their own boxes (web/src/addressText.ts).
type Props = { value: string; onChange: (v: string) => void }

function Box({ label, value, onChange, wide, ...rest }: { label: Text; value: string; onChange: (v: string) => void; wide?: boolean } & Omit<React.InputHTMLAttributes<HTMLInputElement>, 'onChange'>) {
  return <label className={`grid gap-1 text-sm font-semibold ${wide ? 'sm:col-span-2' : ''}`}>{t(label)}<input className="input font-normal" value={value} onChange={e => onChange(e.target.value)} {...rest} /></label>
}

function Panel({ title, guide, children }: { title: Text; guide: string; children: React.ReactNode }) {
  return <fieldset className="grid gap-3 rounded-ui border border-soft p-3 sm:grid-cols-2" data-guide={guide}><legend className="px-1 text-sm font-semibold">{t(title)}</legend>{children}</fieldset>
}

export function AddressFields({ value, onChange }: Props) {
  useLang()
  const [a, setA] = useState(() => parseAddress(value))  // kept here so half-typed text is not reshaped on every key
  const set = (p: Partial<typeof a>) => { const n = { ...a, ...p }; setA(n); onChange(joinAddress(n)) }
  return (
    <Panel title={{ en: 'Business address', ms: 'Alamat perniagaan', zh: '营业地址', ta: 'வணிக முகவரி' }} guide="st-address">
      <Box wide label={{ en: 'Street and area', ms: 'Jalan dan kawasan', zh: '街道与区域', ta: 'தெரு மற்றும் பகுதி' }} value={a.street} onChange={v => set({ street: v })} autoComplete="street-address" maxLength={220} />
      <Box label={{ en: 'Postcode', ms: 'Poskod', zh: '邮编', ta: 'அஞ்சல் குறியீடு' }} value={a.postcode} onChange={v => set({ postcode: v.replace(/\D/g, '') })} inputMode="numeric" autoComplete="postal-code" maxLength={6} />
      <Box label={{ en: 'City', ms: 'Bandar', zh: '城市', ta: 'நகரம்' }} value={a.city} onChange={v => set({ city: v })} autoComplete="address-level2" maxLength={60} />
      <label className="grid gap-1 text-sm font-semibold">{t({ en: 'State', ms: 'Negeri', zh: '州属', ta: 'மாநிலம்' })}
        <select className="input font-normal" value={a.state} onChange={e => set({ state: e.target.value })}><option value="">-</option>{STATES.map(x => <option key={x}>{x}</option>)}</select></label>
    </Panel>
  )
}

export function BankFields({ value, onChange, supplier }: Props & { supplier?: boolean }) {
  useLang()
  const [b, setB] = useState(() => parseBank(value))
  const set = (p: Partial<typeof b>) => { const n = { ...b, ...p }; setB(n); onChange(joinBank(n)) }
  return (
    <Panel title={supplier ? { en: 'Supplier\'s bank account', ms: 'Akaun bank pembekal', zh: '供应商银行账户', ta: 'சப்ளையரின் வங்கிக் கணக்கு' } : { en: 'Bank account for payments', ms: 'Akaun bank untuk bayaran', zh: '收款银行账户', ta: 'பணம் பெறும் வங்கிக் கணக்கு' }} guide="st-bank">
      <Box wide label={{ en: 'Bank', ms: 'Bank', zh: '银行', ta: 'வங்கி' }} value={b.bank} onChange={v => set({ bank: v })} placeholder="Maybank" maxLength={120} />
      <Box label={{ en: 'Account holder name', ms: 'Nama pemegang akaun', zh: '户名', ta: 'கணக்கு வைத்திருப்பவர் பெயர்' }} value={b.holder} onChange={v => set({ holder: v })} maxLength={120} />
      <Box label={{ en: 'Account number', ms: 'Nombor akaun', zh: '账号', ta: 'கணக்கு எண்' }} value={b.account} onChange={v => set({ account: v })} inputMode="numeric" maxLength={40} />
    </Panel>
  )
}
