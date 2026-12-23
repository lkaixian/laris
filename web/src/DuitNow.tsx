import { useEffect, useState } from 'react'
import { api } from './api'
import { ActionError, rm, useAction, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Pay-by-QR (src/api/payment_qr.py): the QR the shop's bank gave it (Settings > Channels), and a copy of it with the amount shown on an order. LARIS never receives the money.
interface Conf { configured: boolean; merchant?: string; bank?: string; as_is?: boolean; fixed?: boolean }
interface Qr { svg: string; amount: string; amount_in_qr: boolean; reference: string; merchant: string; bank: string }
const S = {
  h: { en: 'DuitNow QR', ms: 'QR DuitNow', zh: 'DuitNow 二维码', ta: 'DuitNow QR' },
  lead: { en: 'Upload the DuitNow QR your bank gave your business. Each order can then show it with the amount and invoice number filled in. The money goes to your own account; record the payment on the order when it arrives.', ms: 'Muat naik QR DuitNow yang bank berikan kepada perniagaan anda. Setiap pesanan boleh memaparkannya dengan jumlah dan nombor invois. Wang masuk ke akaun anda sendiri; rekod bayaran pada pesanan apabila ia diterima.', zh: '上传银行给您企业的 DuitNow 二维码。每个订单即可显示带金额和发票号的二维码。款项进入您自己的账户；到账后请在订单上记录付款。', ta: 'உங்கள் வங்கி வணிகத்துக்குக் கொடுத்த DuitNow QR ஐப் பதிவேற்றுங்கள். ஒவ்வொரு ஆர்டரும் அதைத் தொகை மற்றும் இன்வாய்ஸ் எண்ணுடன் காட்டும். பணம் உங்கள் கணக்கிற்கே செல்லும்; வந்ததும் ஆர்டரில் பதிவு செய்யுங்கள்.' },
  where: { en: 'No QR yet? Ask your bank for a DuitNow QR for your business, or save it from your bank or e-wallet business app. Use the lasting one you can print, not a QR made for one payment.', ms: 'Belum ada QR? Minta QR DuitNow perniagaan daripada bank anda, atau simpan dari aplikasi perniagaan bank atau e-dompet. Guna QR kekal yang boleh dicetak, bukan QR untuk satu bayaran.', zh: '还没有二维码？请向银行申请企业 DuitNow 二维码，或从银行或电子钱包的商家应用保存。请使用可打印的长期二维码，不要用单次付款的二维码。', ta: 'இன்னும் QR இல்லையா? வணிகத்துக்கான DuitNow QR ஐ வங்கியிடம் கேளுங்கள், அல்லது வங்கி அல்லது மின்பணப்பை வணிகச் செயலியிலிருந்து சேமியுங்கள். அச்சிடக்கூடிய நிரந்தர QR ஐப் பயன்படுத்துங்கள்.' },
  testFirst: { en: 'Before a customer uses it, open an order, show its QR and pay a small amount with your own banking app. Check the name and the amount.', ms: 'Sebelum pelanggan menggunakannya, buka satu pesanan, tunjuk QR dan bayar jumlah kecil dengan aplikasi bank anda sendiri. Semak nama dan jumlah.', zh: '给客户使用之前，请打开一个订单，显示二维码，用您自己的银行应用付一小笔钱，核对名称和金额。', ta: 'வாடிக்கையாளர் பயன்படுத்தும் முன், ஓர் ஆர்டரின் QR ஐக் காட்டி, உங்கள் வங்கிச் செயலியில் சிறு தொகை செலுத்திப் பெயரையும் தொகையையும் சரிபார்க்கவும்.' },
  file: { en: 'Picture of your DuitNow QR (JPEG, PNG or WebP)', ms: 'Gambar QR DuitNow anda (JPEG, PNG atau WebP)', zh: '您的 DuitNow 二维码图片（JPEG、PNG 或 WebP）', ta: 'உங்கள் DuitNow QR படம் (JPEG, PNG அல்லது WebP)' },
  replace: { en: 'Use another QR', ms: 'Guna QR lain', zh: '更换二维码', ta: 'வேறு QR பயன்படுத்து' },
  reading: { en: 'Reading the QR', ms: 'Membaca QR', zh: '正在读取二维码', ta: 'QR படிக்கப்படுகிறது' },
  paysTo: { en: 'Customers pay', ms: 'Pelanggan bayar kepada', zh: '客户付款给', ta: 'வாடிக்கையாளர் செலுத்துவது' },
  saved: { en: 'DuitNow QR saved.', ms: 'QR DuitNow disimpan.', zh: 'DuitNow 二维码已保存。', ta: 'DuitNow QR சேமிக்கப்பட்டது.' },
  asIs: { en: 'Show my bank\'s QR without the amount. Use this if a banking app refuses the QR on an order; the customer then types the amount.', ms: 'Tunjuk QR bank saya tanpa jumlah. Guna ini jika aplikasi bank menolak QR pada pesanan; pelanggan menaip jumlah sendiri.', zh: '显示不带金额的银行原二维码。如果银行应用拒绝订单上的二维码，请使用此选项；客户需自行输入金额。', ta: 'தொகை இல்லாமல் வங்கியின் QR ஐக் காட்டு. ஆர்டரின் QR ஐ வங்கிச் செயலி மறுத்தால் இதைப் பயன்படுத்துங்கள்; வாடிக்கையாளர் தொகையைத் தட்டச்சு செய்வார்.' },
  sealed: { en: 'Your bank sealed this QR, so LARIS cannot add the amount. The customer types it.', ms: 'Bank anda mengunci QR ini, jadi LARIS tidak boleh menambah jumlah. Pelanggan menaipnya.', zh: '您的银行锁定了此二维码，LARIS 无法加入金额，需由客户输入。', ta: 'வங்கி இந்த QR ஐப் பூட்டியுள்ளது, LARIS தொகையைச் சேர்க்க முடியாது. வாடிக்கையாளர் அதைத் தட்டச்சு செய்வார்.' },
  remove: { en: 'Remove', ms: 'Buang', zh: '移除', ta: 'நீக்கு' }, removed: { en: 'DuitNow QR removed.', ms: 'QR DuitNow dibuang.', zh: 'DuitNow 二维码已移除。', ta: 'DuitNow QR நீக்கப்பட்டது.' },
  amount: { en: 'Amount (RM), blank for the whole balance', ms: 'Jumlah (RM), kosongkan untuk seluruh baki', zh: '金额（RM），留空为全部余额', ta: 'தொகை (RM), காலியெனில் முழு மீதி' },
  show: { en: 'Show pay QR', ms: 'Tunjuk QR bayaran', zh: '显示付款二维码', ta: 'கட்டண QR காட்டு' },
  ref: { en: 'Reference', ms: 'Rujukan', zh: '参考号', ta: 'குறிப்பு எண்' },
  alt: { en: 'DuitNow payment QR code', ms: 'Kod QR bayaran DuitNow', zh: 'DuitNow 付款二维码', ta: 'DuitNow கட்டண QR' },
  typeIt: { en: 'This QR has no amount in it. Ask the customer to type {0}.', ms: 'QR ini tiada jumlah. Minta pelanggan menaip {0}.', zh: '此二维码不含金额。请客户输入 {0}。', ta: 'இந்த QR இல் தொகை இல்லை. {0} என்று தட்டச்சு செய்யச் சொல்லுங்கள்.' },
  png: { en: 'Save as a picture', ms: 'Simpan sebagai gambar', zh: '保存为图片', ta: 'படமாகச் சேமி' },
  off: { en: 'DuitNow is not set up yet.', ms: 'DuitNow belum disediakan.', zh: '尚未设置 DuitNow。', ta: 'DuitNow இன்னும் அமைக்கப்படவில்லை.' },
  setup: { en: 'Upload your DuitNow QR', ms: 'Muat naik QR DuitNow', zh: '上传 DuitNow 二维码', ta: 'DuitNow QR ஐப் பதிவேற்று' },
  again: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சி' },
} satisfies Record<string, Text>
const src = (svg: string) => `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`

export function DuitNowCard() {
  useLang()
  const s = useFetch<Conf>('/settings/duitnow')
  const toast = useToast()
  const a = useAction()
  const act = (fn: () => Promise<unknown>, done: Text) => a.run(async () => { await fn(); s.reload(); toast(t(done)) })
  const upload = (f?: File) => { if (f) void act(() => { const b = new FormData(); b.set('photo', f); return api('POST', '/settings/duitnow', b) }, S.saved) }
  const d = s.data
  return (
    <section className="card mt-8 grid max-w-xl gap-3" aria-labelledby="duitnow-h">
      <h2 id="duitnow-h" className="text-md font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.lead)}</p>
      {s.error ? <p role="alert" className="text-sm text-warn">{s.error}</p> : d && <>
        {d.configured && <>
          <p>{t(S.paysTo)} <b>{d.merchant}</b> · {d.bank}</p>
          {d.fixed ? <p className="text-sm text-muted">{t(S.sealed)}</p>
            : <label className="flex items-start gap-2 text-sm"><input type="checkbox" className="mt-0.5 size-5 shrink-0 accent-(--accent)" checked={!!d.as_is} disabled={a.busy} onChange={e => { const v = e.target.checked; void act(() => api('PUT', '/settings/duitnow', { as_is: v }), S.saved) }} />{t(S.asIs)}</label>}
        </>}
        <label className="grid gap-1 text-sm font-semibold">{t(d.configured ? S.replace : S.file)}
          <input type="file" accept="image/jpeg,image/png,image/webp" className="input py-2 font-normal" disabled={a.busy} onChange={e => { upload(e.target.files?.[0]); e.target.value = '' }} /></label>
        {a.busy && <p role="status" className="text-sm text-muted">{t(S.reading)}</p>}
        {a.err && <p role="alert" className="text-sm text-warn">{a.err.text}</p>}
        <p className="text-sm text-muted">{t(d.configured ? S.testFirst : S.where)}</p>
        {d.configured && <div><button type="button" className="btn" disabled={a.busy} onClick={() => void act(() => api('DELETE', '/settings/duitnow'), S.removed)}>{t(S.remove)}</button></div>}
      </>}
    </section>
  )
}

// WhatsApp and Telegram do not take an SVG: draw it as a PNG with the amount and reference under it, ready to send to the customer.
async function savePng(q: Qr) {
  const im = new Image(); im.src = src(q.svg); await im.decode()
  const c = Object.assign(document.createElement('canvas'), { width: 720, height: 860 }), g = c.getContext('2d')!
  g.fillStyle = '#fff'; g.fillRect(0, 0, 720, 860); g.drawImage(im, 40, 20, 640, 640)
  g.fillStyle = '#000'; g.textAlign = 'center'
  g.font = 'bold 44px sans-serif'; g.fillText(rm(q.amount), 360, 720)
  g.font = '28px sans-serif'; g.fillText(q.merchant, 360, 770); g.fillText(q.reference, 360, 815)
  const url = c.toDataURL('image/png')
  Object.assign(document.createElement('a'), { href: url, download: `duitnow-${q.reference}.png` }).click()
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
          <img className="size-60 bg-white p-2" alt={t(S.alt)} src={src(qr.svg)} />
          <figcaption className="text-sm"><b>{rm(qr.amount)}</b> · {qr.merchant} · {qr.bank} · {t(S.ref)} {qr.reference}</figcaption>
          {!qr.amount_in_qr && <p className="text-sm font-semibold">{t(S.typeIt).replace('{0}', rm(qr.amount))}</p>}
          <button type="button" className="btn mt-1" onClick={() => void savePng(qr)}>{t(S.png)}</button>
        </figure>}
        <ActionError err={a.err} onRetry={show} label={t(S.again)} />
      </>}
    </section>
  )
}
