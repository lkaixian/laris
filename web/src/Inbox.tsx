import { useState } from 'react'
import { MOCK, api } from './api'
import { Async, EmptyState, PageHeader, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang, locale } from './i18n'
import type { Text } from './i18n'

// Enquiry inbox and the owner's public web enquiry form settings (src/api/inbox.py).
const S = {
  title: { en: 'Enquiries', ms: 'Pertanyaan', zh: '询价', ta: 'விசாரணைகள்' },
  none: { en: 'No open enquiries.', ms: 'Tiada pertanyaan terbuka.', zh: '没有待处理的询问。', ta: 'திறந்த விசாரணைகள் இல்லை.' },
  open: { en: 'Open quote', ms: 'Buka sebut harga', zh: '打开报价', ta: 'மேற்கோளைத் திற' },
  formH: { en: 'Web enquiry form and shop QR', ms: 'Borang pertanyaan web dan QR kedai', zh: '网页询价表和店铺二维码', ta: 'இணைய விசாரணைப் படிவம், கடை QR' },
  formHint: { en: 'Anyone with the address can send you an enquiry. It appears under Enquiries. Nothing is sent back automatically.', ms: 'Sesiapa yang ada alamat ini boleh menghantar pertanyaan. Ia muncul di Pertanyaan. Tiada balasan dihantar secara automatik.', zh: '任何拿到地址的人都可以向您提交询问，会显示在“询价”页面。系统不会自动回复。', ta: 'முகவரி உள்ளவர் எவரும் விசாரணை அனுப்பலாம். தானாக பதில் அனுப்பப்படாது.' },
  on: { en: 'Switch on', ms: 'Hidupkan', zh: '开启', ta: 'இயக்கு' }, off: { en: 'Switch off (the address and QR stop working)', ms: 'Matikan (alamat dan QR berhenti berfungsi)', zh: '关闭（地址和二维码失效）', ta: 'அணை (முகவரியும் QR-உம் செயலிழக்கும்)' },
  link: { en: 'Form address', ms: 'Alamat borang', zh: '表单地址', ta: 'படிவ முகவரி' }, embed: { en: 'Code to put on your website', ms: 'Kod untuk laman web anda', zh: '嵌入网站的代码', ta: 'உங்கள் இணையதளக் குறியீடு' },
  qr: { en: 'Download the QR to print', ms: 'Muat turun QR untuk dicetak', zh: '下载二维码打印', ta: 'அச்சிட QR பதிவிறக்கு' },
} satisfies Record<string, Text>

interface Enquiry { id: string; channel: string; status: string; created_at: string; customer: string; phone: string | null; email: string | null; text: string | null; doc_id: string | null; doc_no: string | null }

export function InboxView() {
  useLang()
  const s = useFetch<{ enquiries: Enquiry[] }>('/inbox')
  return (
    <>
      <PageHeader title={t(S.title)} />
      <Async s={s}>{s.data && (s.data.enquiries.length === 0 ? <EmptyState title={t(S.none)} /> : (
        <ul className="grid gap-3">{s.data.enquiries.map(x => (
          <li key={x.id} className="card grid gap-1">
            <p className="flex flex-wrap items-center gap-2"><span className="font-semibold">{x.customer}</span><span className="chip">{x.channel}</span>
              <span className="text-sm text-muted">{new Date(x.created_at).toLocaleString(locale())}</span></p>
            {(x.phone || x.email) && <p className="text-sm">{[x.phone, x.email].filter(Boolean).join(' · ')}</p>}
            <p className="whitespace-pre-wrap break-words">{x.text}</p>
            {x.doc_id && <a className="link" href={`#/doc/${x.doc_id}`}>{t(S.open)} {x.doc_no}</a>}
          </li>))}</ul>))}</Async>
    </>
  )
}

interface WebForm { enabled: boolean; url: string | null; embed: string | null; qr_svg: string | null }

export function WebFormCard() {
  useLang()
  const toast = useToast()
  const s = useFetch<WebForm>(MOCK ? null : '/settings/web-form')
  const [busy, setBusy] = useState(false)
  if (MOCK || !s.data) return null
  const d = s.data
  const qr = d.qr_svg ? 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(d.qr_svg) : ''
  const set = (enabled: boolean) => { setBusy(true); void api('PUT', '/settings/web-form', { enabled }).then(s.reload).catch(e => toast(msg(e))).finally(() => setBusy(false)) }
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="wf-h">
      <h2 id="wf-h" className="text-lg font-semibold">{t(S.formH)}</h2>
      <p className="text-sm text-muted">{t(S.formHint)}</p>
      {d.url && <>
        <label className="grid gap-1 text-sm"><span>{t(S.link)}</span><input className="input" readOnly value={d.url} onFocus={e => e.target.select()} /></label>
        <label className="grid gap-1 text-sm"><span>{t(S.embed)}</span><textarea className="input font-mono" readOnly rows={3} value={d.embed ?? ''} onFocus={e => e.target.select()} /></label>
        <img src={qr} alt="QR" width={160} height={160} className="bg-white" />
        <a className="link" href={qr} download="shop-enquiry-qr.svg">{t(S.qr)}</a>
      </>}
      <div><button type="button" className="btn" disabled={busy} onClick={() => set(!d.enabled)}>{t(d.enabled ? S.off : S.on)}</button></div>
    </section>
  )
}
