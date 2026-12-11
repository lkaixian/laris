import { useState } from 'react'
import { download } from './api'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { range } from './revenuePeriods'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// CSV for the accountant (src/api/accounting.py): invoices (credit notes as negatives) or payments for a period. A file export only, no live link.
const S = {
  h: { en: 'Files for your accountant', ms: 'Fail untuk akauntan anda', zh: '给会计的文件', ta: 'கணக்காளருக்கான கோப்புகள்' },
  hint: { en: 'Download invoices and payments as CSV and import them into the accounting software. Nothing is sent by itself.', ms: 'Muat turun invois dan bayaran sebagai CSV dan import ke dalam perisian perakaunan. Tiada apa dihantar sendiri.', zh: '把发票和付款下载为 CSV，再导入会计软件。不会自动发送任何内容。', ta: 'இன்வாய்ஸ்கள், கட்டணங்களை CSV ஆகப் பதிவிறக்கி கணக்கியல் மென்பொருளில் இறக்குமதி செய்யவும்.' },
  from: { en: 'From', ms: 'Dari', zh: '从', ta: 'முதல்' }, to: { en: 'To', ms: 'Hingga', zh: '到', ta: 'வரை' },
  format: { en: 'Invoice file format', ms: 'Format fail invois', zh: '发票文件格式', ta: 'இன்வாய்ஸ் கோப்பு வடிவம்' },
  account: { en: 'Sales account code', ms: 'Kod akaun jualan', zh: '销售科目代码', ta: 'விற்பனைக் கணக்குக் குறியீடு' },
  tax: { en: 'Tax label', ms: 'Label cukai', zh: '税项名称', ta: 'வரிப் பெயர்' },
  check: { en: 'Check these two against your accountant’s chart of accounts.', ms: 'Semak kedua-duanya dengan carta akaun akauntan anda.', zh: '请对照会计的科目表核对这两项。', ta: 'இவ்விரண்டையும் கணக்காளரின் கணக்கு அட்டவணையுடன் சரிபார்க்கவும்.' },
  invoices: { en: 'Download invoices', ms: 'Muat turun invois', zh: '下载发票', ta: 'இன்வாய்ஸ்களைப் பதிவிறக்கு' },
  payments: { en: 'Download payments', ms: 'Muat turun bayaran', zh: '下载付款记录', ta: 'கட்டணங்களைப் பதிவிறக்கு' },
} satisfies Record<string, Text>

export function AccountingCard() {
  useLang()
  const toast = useToast()
  const formats = useFetch<{ key: string; label: string }[]>('/accounting/formats')
  const [p, setP] = useState(() => range('last-month', new Date()))
  const [format, setFormat] = useState('generic')
  const [account, setAccount] = useState('200')
  const [tax, setTax] = useState('SST')
  const get = (kind: 'invoices' | 'payments') => {
    const q = new URLSearchParams({ kind, format, from: p.from, to: p.to, account_code: account.trim() || '200', tax_label: tax.trim() || 'SST' })
    void download(`/accounting/export?${q}`, `${kind}-${kind === 'invoices' ? format : 'all'}-${p.from}-${p.to}.csv`).catch(e => toast(msg(e)))
  }
  const ready = !!p.from && !!p.to && p.from <= p.to
  return (
    <section className="card mb-4 grid gap-3" aria-labelledby="acc-h">
      <h2 id="acc-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <div className="flex flex-wrap items-end gap-2">
        <label className="grid gap-1 text-sm"><span>{t(S.from)}</span><input type="date" className="input" value={p.from} onChange={e => setP({ ...p, from: e.target.value })} /></label>
        <label className="grid gap-1 text-sm"><span>{t(S.to)}</span><input type="date" className="input" min={p.from} value={p.to} onChange={e => setP({ ...p, to: e.target.value })} /></label>
        <label className="grid min-w-0 gap-1 text-sm"><span>{t(S.format)}</span>
          <select className="input max-w-full" value={format} onChange={e => setFormat(e.target.value)}>{(formats.data ?? []).map(f => <option key={f.key} value={f.key}>{f.label}</option>)}</select></label>
        {format !== 'generic' && <>
          <label className="grid gap-1 text-sm"><span>{t(S.account)}</span><input className="input w-28" maxLength={20} value={account} onChange={e => setAccount(e.target.value)} /></label>
          <label className="grid gap-1 text-sm"><span>{t(S.tax)}</span><input className="input w-28" maxLength={20} value={tax} onChange={e => setTax(e.target.value)} /></label>
        </>}
      </div>
      {format !== 'generic' && <p className="text-sm text-muted">{t(S.check)}</p>}
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn" disabled={!ready} onClick={() => get('invoices')}>{t(S.invoices)}</button>
        <button type="button" className="btn" disabled={!ready} onClick={() => get('payments')}>{t(S.payments)}</button>
      </div>
    </section>
  )
}
