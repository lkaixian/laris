import { useEffect, useState } from 'react'
import { api } from './api'
import { ActionError, rm, useAction, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Pay-by-QR (src/api/payment_qr.py): the owner's DuitNow ID (Settings > Channels) and the QR shown on an order. LARIS never receives the money.
interface Conf { configured: boolean; proxy_type?: string; proxy_value?: string; city?: string | null; mcc?: string | null; proxy_types?: string[] }
interface Qr { svg: string; amount: string; reference: string; merchant: string }
const S = {
  h: { en: 'DuitNow QR', ms: 'QR DuitNow', zh: 'DuitNow 二维码', ta: 'DuitNow QR' },
  lead: { en: 'Save your business DuitNow ID once, and each order can show a QR with the amount and invoice number filled in. The money goes to your own account; record the payment on the order when it arrives.', ms: 'Simpan ID DuitNow perniagaan anda sekali, dan setiap pesanan boleh memaparkan QR dengan jumlah dan nombor invois. Wang masuk ke akaun anda sendiri; rekod bayaran pada pesanan apabila ia diterima.', zh: '保存一次企业的 DuitNow ID，每个订单即可显示带金额和发票号的二维码。款项进入您自己的账户；到账后请在订单上记录付款。', ta: 'வணிகத்தின் DuitNow ID ஐ ஒருமுறை சேமித்தால், ஒவ்வொரு ஆர்டரும் தொகை மற்றும் இன்வாய்ஸ் எண்ணுடன் QR காட்டும். பணம் உங்கள் கணக்கிற்கே செல்லும்.' },
  testFirst: { en: 'Before you give a code to a customer, scan one with your own banking app and check the name and amount.', ms: 'Sebelum memberi kod kepada pelanggan, imbas satu dengan aplikasi bank anda dan semak nama serta jumlah.', zh: '给客户之前，请先用您自己的银行应用扫描一次，核对名称和金额。', ta: 'வாடிக்கையாளருக்குக் கொடுக்கும் முன், உங்கள் வங்கிச் செயலியில் ஸ்கேன் செய்து பெயரையும் தொகையையும் சரிபார்க்கவும்.' },
  type: { en: 'ID type', ms: 'Jenis ID', zh: 'ID 类型', ta: 'ID வகை' },
  mobile: { en: 'Mobile number', ms: 'Nombor telefon bimbit', zh: '手机号码', ta: 'கைபேசி எண்' }, nric: { en: 'NRIC', ms: 'No. kad pengenalan', zh: '身份证号', ta: 'அடையாள அட்டை எண்' },
  passport: { en: 'Passport', ms: 'Pasport', zh: '护照号', ta: 'கடவுச்சீட்டு' }, brn: { en: 'Business registration number', ms: 'Nombor pendaftaran perniagaan', zh: '商业注册号', ta: 'வணிகப் பதிவு எண்' },
  id: { en: 'DuitNow ID', ms: 'ID DuitNow', zh: 'DuitNow ID', ta: 'DuitNow ID' },
  city: { en: 'City (optional)', ms: 'Bandar (pilihan)', zh: '城市（可选）', ta: 'நகரம் (விருப்பம்)' },
  mcc: { en: 'Merchant category code (optional, 4 digits)', ms: 'Kod kategori peniaga (pilihan, 4 digit)', zh: '商户类别码（可选，4 位）', ta: 'வணிக வகைக் குறியீடு (விருப்பம், 4 இலக்கம்)' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, saved: { en: 'DuitNow ID saved.', ms: 'ID DuitNow disimpan.', zh: 'DuitNow ID 已保存。', ta: 'DuitNow ID சேமிக்கப்பட்டது.' },
  amount: { en: 'Amount (RM), blank for the whole balance', ms: 'Jumlah (RM), kosongkan untuk seluruh baki', zh: '金额（RM），留空为全部余额', ta: 'தொகை (RM), காலியெனில் முழு மீதி' },
  show: { en: 'Show pay QR', ms: 'Tunjuk QR bayaran', zh: '显示付款二维码', ta: 'கட்டண QR காட்டு' },
  ref: { en: 'Reference', ms: 'Rujukan', zh: '参考号', ta: 'குறிப்பு எண்' },
  alt: { en: 'DuitNow payment QR code', ms: 'Kod QR bayaran DuitNow', zh: 'DuitNow 付款二维码', ta: 'DuitNow கட்டண QR' },
  off: { en: 'DuitNow is not set up yet.', ms: 'DuitNow belum disediakan.', zh: '尚未设置 DuitNow。', ta: 'DuitNow இன்னும் அமைக்கப்படவில்லை.' },
  setup: { en: 'Add the DuitNow ID', ms: 'Tambah ID DuitNow', zh: '添加 DuitNow ID', ta: 'DuitNow ID சேர்' },
  again: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சி' },
} satisfies Record<string, Text>
const TYPES = ['mobile', 'nric', 'passport', 'brn'] as const

export function DuitNowCard() {
  useLang()
  const s = useFetch<Conf>('/settings/duitnow')
  const toast = useToast()
  const a = useAction()
  const [f, setF] = useState({ proxy_type: 'mobile', proxy_value: '', city: '', mcc: '' })
  useEffect(() => { const d = s.data; if (d?.configured) setF({ proxy_type: d.proxy_type!, proxy_value: d.proxy_value!, city: d.city ?? '', mcc: d.mcc ?? '' }) }, [s.data])
  const save = () => a.run(async () => { await api('PUT', '/settings/duitnow', { proxy_type: f.proxy_type, proxy_value: f.proxy_value.trim(), city: f.city.trim() || null, mcc: f.mcc.trim() || null }); s.reload(); toast(t(S.saved)) })
  return (
    <section className="card mt-8 max-w-xl" aria-labelledby="duitnow-h">
      <h2 id="duitnow-h" className="text-md font-semibold">{t(S.h)}</h2>
      <p className="mb-3 text-sm text-muted">{t(S.lead)}</p>
      {s.error ? <p role="alert" className="text-sm text-warn">{s.error}</p> : s.data && (
        <form className="grid gap-3" onSubmit={e => { e.preventDefault(); void save() }}>
          <label className="grid gap-1 text-sm font-semibold">{t(S.type)}
            <select className="input font-normal" value={f.proxy_type} onChange={e => setF({ ...f, proxy_type: e.target.value })}>{TYPES.map(k => <option key={k} value={k}>{t(S[k])}</option>)}</select></label>
          <label className="grid gap-1 text-sm font-semibold">{t(S.id)}
            <input className="input font-normal" maxLength={30} value={f.proxy_value} onChange={e => setF({ ...f, proxy_value: e.target.value })} /></label>
          <label className="grid gap-1 text-sm font-semibold">{t(S.city)}
            <input className="input font-normal" maxLength={15} value={f.city} onChange={e => setF({ ...f, city: e.target.value })} /></label>
          <label className="grid gap-1 text-sm font-semibold">{t(S.mcc)}
            <input className="input w-28 font-normal" inputMode="numeric" maxLength={4} value={f.mcc} onChange={e => setF({ ...f, mcc: e.target.value })} /></label>
          <div><button type="submit" className="btn btn-primary" disabled={a.busy || f.proxy_value.trim().length < 3}>{t(S.save)}</button></div>
          <ActionError err={a.err} onRetry={save} label={t(S.again)} />
          <p className="text-sm text-muted">{t(S.testFirst)}</p>
        </form>
      )}
    </section>
  )
}

export function PayQrCard({ jobId, balance, owner }: { jobId: string; balance: string; owner: boolean }) {
  useLang()
  const s = useFetch<Conf>('/settings/duitnow')
  const a = useAction()
  const [amount, setAmount] = useState('')
  const [qr, setQr] = useState<Qr>()
  useEffect(() => setQr(undefined), [balance])  // a payment was recorded: the old code asks for too much
  const show = () => a.run(async () => { setQr(undefined); setQr(await api<Qr>('GET', `/jobs/${jobId}/pay-qr${amount.trim() ? `?amount=${encodeURIComponent(amount.trim())}` : ''}`)) })
  if (!s.data) return null
  return (
    <section className="card mb-4 grid gap-3" aria-labelledby="payqr-h">
      <h2 id="payqr-h" className="text-lg font-semibold">{t(S.h)}</h2>
      {!s.data.configured ? <p className="flex flex-wrap items-center gap-3 text-sm text-muted">{t(S.off)}{owner && <a className="btn" href="#/settings/channels">{t(S.setup)}</a>}</p> : <>
        <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void show() }}>
          <label className="grid gap-1 text-sm"><span>{t(S.amount)}</span><input className="input w-40" inputMode="decimal" value={amount} onChange={e => { setAmount(e.target.value); setQr(undefined) }} /></label>
          <button type="submit" className="btn" disabled={a.busy}>{t(S.show)}</button>
        </form>
        {qr && <figure className="grid justify-items-start gap-1">
          <img className="size-60 bg-white p-2" alt={t(S.alt)} src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(qr.svg)}`} />
          <figcaption className="text-sm"><b>{rm(qr.amount)}</b> · {qr.merchant} · {t(S.ref)} {qr.reference}</figcaption>
        </figure>}
        <ActionError err={a.err} onRetry={show} label={t(S.again)} />
      </>}
    </section>
  )
}
