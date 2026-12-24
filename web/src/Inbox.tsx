import { useState } from 'react'
import { MOCK, api, can, getRole } from './api'
import { Async, EmptyState, PageHeader, PageSetup, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang, locale } from './i18n'
import type { Text } from './i18n'

// Enquiry inbox and the owner's public web enquiry form settings (src/api/inbox.py).
const S = {
  title: { en: 'Enquiries', ms: 'Pertanyaan', zh: '询价', ta: 'விசாரணைகள்' },
  none: { en: 'No open enquiries.', ms: 'Tiada pertanyaan terbuka.', zh: '没有待处理的询问。', ta: 'திறந்த விசாரணைகள் இல்லை.' },
  desc: { en: 'What customers asked for, waiting for an answer.', ms: 'Apa yang pelanggan minta, menunggu jawapan.', zh: '客户的询问，等待回复。', ta: 'வாடிக்கையாளர்கள் கேட்டவை, பதிலுக்காகக் காத்திருக்கின்றன.' },
  newQuote: { en: 'New quote', ms: 'Sebut harga baharu', zh: '新建报价', ta: 'புதிய மேற்கோள்' },
  noneHint: { en: 'Messages from your WhatsApp, Telegram and web form land here by themselves. For someone who phoned or walked in, press New quote.', ms: 'Mesej daripada WhatsApp, Telegram dan borang web anda masuk ke sini dengan sendirinya. Untuk pelanggan yang menelefon atau datang sendiri, tekan New quote.', zh: '来自您的 WhatsApp、Telegram 和网页表单的消息会自动出现在这里。对于来电或到店的客户，请点击“新建报价”。', ta: 'உங்கள் WhatsApp, Telegram, இணையப் படிவச் செய்திகள் தானாகவே இங்கு வரும். தொலைபேசியில் அழைத்தவர் அல்லது நேரில் வந்தவருக்கு "புதிய மேற்கோள்" அழுத்தவும்.' },
  connect: { en: 'Connect WhatsApp or Telegram', ms: 'Sambung WhatsApp atau Telegram', zh: '连接 WhatsApp 或 Telegram', ta: 'WhatsApp அல்லது Telegram ஐ இணை' },
  open: { en: 'Open quote', ms: 'Buka sebut harga', zh: '打开报价', ta: 'மேற்கோளைத் திற' },
  formH: { en: 'Web enquiry form and shop QR', ms: 'Borang pertanyaan web dan QR kedai', zh: '网页询价表和店铺二维码', ta: 'இணைய விசாரணைப் படிவம், கடை QR' },
  formHint: { en: 'Anyone with the address can send you an enquiry. It appears under Enquiries. Nothing is sent back automatically.', ms: 'Sesiapa yang ada alamat ini boleh menghantar pertanyaan. Ia muncul di Pertanyaan. Tiada balasan dihantar secara automatik.', zh: '任何拿到地址的人都可以向您提交询问，会显示在“询价”页面。系统不会自动回复。', ta: 'முகவரி உள்ளவர் எவரும் விசாரணை அனுப்பலாம். தானாக பதில் அனுப்பப்படாது.' },
  on: { en: 'Switch on', ms: 'Hidupkan', zh: '开启', ta: 'இயக்கு' }, off: { en: 'Switch off (the address and QR stop working)', ms: 'Matikan (alamat dan QR berhenti berfungsi)', zh: '关闭（地址和二维码失效）', ta: 'அணை (முகவரியும் QR-உம் செயலிழக்கும்)' },
  link: { en: 'Form address', ms: 'Alamat borang', zh: '表单地址', ta: 'படிவ முகவரி' }, embed: { en: 'Code to put on your website', ms: 'Kod untuk laman web anda', zh: '嵌入网站的代码', ta: 'உங்கள் இணையதளக் குறியீடு' },
  qr: { en: 'Download the QR to print', ms: 'Muat turun QR untuk dicetak', zh: '下载二维码打印', ta: 'அச்சிட QR பதிவிறக்கு' },
  nobody: { en: 'Nobody', ms: 'Tiada', zh: '无人', ta: 'யாருமில்லை' }, who: { en: 'Looked after by', ms: 'Dijaga oleh', zh: '负责人', ta: 'பொறுப்பாளர்' },
  mine: { en: 'Only mine', ms: 'Milik saya sahaja', zh: '只看我的', ta: 'என்னுடையவை மட்டும்' },
  waiting: { en: 'Waiting {0}', ms: 'Menunggu {0}', zh: '已等待 {0}', ta: '{0} காத்திருக்கிறது' }, answered: { en: 'Answered after {0}', ms: 'Dijawab selepas {0}', zh: '{0}后回复', ta: '{0} பின் பதில்' },
  avg: { en: 'Average first answer, last 30 days: {0}', ms: 'Purata jawapan pertama, 30 hari lepas: {0}', zh: '近 30 天平均首次回复时间：{0}', ta: '30 நாள் சராசரி முதல் பதில்: {0}' },
  replied: { en: 'I have answered', ms: 'Sudah dijawab', zh: '已回复', ta: 'பதிலளித்தேன்' }, close: { en: 'Close', ms: 'Tutup', zh: '关闭', ta: 'மூடு' },
  draft: { en: 'Draft a quote', ms: 'Draf sebut harga', zh: '生成报价草稿', ta: 'மேற்கோள் வரைவு' },
  readH: { en: 'Quote from a customer photo or file', ms: 'Sebut harga daripada gambar atau fail pelanggan', zh: '从客户照片或文件生成报价', ta: 'வாடிக்கையாளர் படம் அல்லது கோப்பிலிருந்து' },
  readHint: { en: 'Reads printed text from a photo, PDF or spreadsheet. Handwriting is not read reliably: type those in yourself. Check the text before drafting.', ms: 'Membaca teks bercetak daripada gambar, PDF atau hamparan. Tulisan tangan tidak dibaca dengan tepat: taip sendiri. Semak teks sebelum draf.', zh: '读取照片、PDF 或表格中的印刷文字。手写内容无法可靠识别，请自行输入。生成前请核对文字。', ta: 'அச்சு எழுத்தை மட்டுமே படிக்கும். கையெழுத்து நம்பகமாகப் படிக்கப்படாது. வரைவுக்கு முன் சரிபார்க்கவும்.' },
  choose: { en: 'Photo or document', ms: 'Gambar atau dokumen', zh: '照片或文件', ta: 'படம் அல்லது ஆவணம்' }, cust: { en: 'Customer name', ms: 'Nama pelanggan', zh: '客户名称', ta: 'வாடிக்கையாளர் பெயர்' },
  readText: { en: 'Text read (correct it if needed)', ms: 'Teks dibaca (betulkan jika perlu)', zh: '识别出的文字（可修改）', ta: 'படித்த உரை (திருத்தலாம்)' },
  unsure: { en: 'The reading is unsure. Compare it carefully with the original.', ms: 'Bacaan tidak pasti. Bandingkan dengan asal.', zh: '识别结果不确定，请仔细对照原件。', ta: 'வாசிப்பு உறுதியற்றது. மூலத்துடன் ஒப்பிடவும்.' },
  draftFrom: { en: 'Draft a quote from this text', ms: 'Draf sebut harga daripada teks ini', zh: '用此文字生成报价草稿', ta: 'இந்த உரையிலிருந்து வரைவு' },
} satisfies Record<string, Text>

const CHANNEL: Record<string, Text> = {
  upload: { en: 'Typed in here', ms: 'Ditaip di sini', zh: '在此输入', ta: 'இங்கே உள்ளிடப்பட்டது' }, web: { en: 'Web form', ms: 'Borang web', zh: '网页表单', ta: 'இணையப் படிவம்' },
  whatsapp: { en: 'WhatsApp', ms: 'WhatsApp', zh: 'WhatsApp', ta: 'WhatsApp' }, telegram: { en: 'Telegram', ms: 'Telegram', zh: 'Telegram', ta: 'Telegram' },
  email: { en: 'Email', ms: 'E-mel', zh: '电子邮件', ta: 'மின்னஞ்சல்' }, phone: { en: 'Phone', ms: 'Telefon', zh: '电话', ta: 'தொலைபேசி' }, wechat: { en: 'WeChat', ms: 'WeChat', zh: '微信', ta: 'WeChat' },
}

interface Enquiry {
  id: string; channel: string; status: string; created_at: string; customer: string; phone: string | null; email: string | null; text: string | null
  doc_id: string | null; doc_no: string | null; assigned_to: string | null; responded_at: string | null; waiting_minutes: number; late: boolean
}
interface Box { enquiries: Enquiry[]; people: { id: string; name: string }[]; me: string; average_response_minutes_30d: number | null }
const dur = (m: number) => (m < 60 ? `${m}m` : m < 1440 ? `${Math.floor(m / 60)}h ${m % 60}m` : `${Math.floor(m / 1440)}d ${Math.floor((m % 1440) / 60)}h`)
const say = (x: Text, v: string) => t(x).replace('{0}', v)

export function InboxView() {
  useLang()
  const toast = useToast()
  const s = useFetch<Box>('/inbox')
  const [mine, setMine] = useState(false)
  const [busy, setBusy] = useState('')
  const go = (id: string, p: () => Promise<unknown>) => { setBusy(id); void p().then(s.reload).catch(e => toast.error(msg(e))).finally(() => setBusy('')) }
  const rows = (s.data?.enquiries ?? []).filter(x => !mine || x.assigned_to === s.data?.me)
  return (
    <>
      <PageHeader title={t(S.title)} description={t(S.desc)} actions={can('manage_contacts') && <a className="btn btn-primary md:hidden" href="#/tracker/new">{t(S.newQuote)}</a>} />
      <Async s={s}>{s.data && <>
        {(s.data.enquiries.length > 0 || s.data.average_response_minutes_30d != null) && <p className="mb-3 flex flex-wrap items-center gap-3 text-sm">
          <label className="flex items-center gap-2"><input type="checkbox" checked={mine} onChange={e => setMine(e.target.checked)} />{t(S.mine)}</label>
          {s.data.average_response_minutes_30d != null && <span className="text-muted">{say(S.avg, dur(s.data.average_response_minutes_30d))}</span>}
        </p>}
        {rows.length === 0 ? <EmptyState title={t(S.none)} hint={t(S.noneHint)} more={getRole() === 'owner' ? { label: t(S.connect), href: '#/settings/channels' } : undefined} /> : <ul className="grid gap-3">{rows.map(x => (
          <li key={x.id} className="card grid gap-2">
            <p className="flex flex-wrap items-center gap-2"><span className="font-semibold">{x.customer}</span><span className="badge">{CHANNEL[x.channel] ? t(CHANNEL[x.channel]) : x.channel}</span>
              <span className={x.late ? 'chip chip-warn' : x.responded_at ? 'chip chip-accepted' : 'chip chip-draft'}>{say(x.responded_at ? S.answered : S.waiting, dur(x.waiting_minutes))}</span>
              <span className="text-sm text-muted">{new Date(x.created_at).toLocaleString(locale())}</span></p>
            {(x.phone || x.email) && <p className="text-sm">{[x.phone, x.email].filter(Boolean).join(' · ')}</p>}
            <p className="whitespace-pre-wrap break-words">{x.text}</p>
            <div className="flex flex-wrap items-end gap-2">
              <label className="grid gap-1 text-sm"><span>{t(S.who)}</span>
                <select className="input" value={x.assigned_to ?? ''} disabled={busy === x.id} onChange={e => go(x.id, () => api('POST', `/inbox/${x.id}`, { assigned_to: e.target.value || null }))}>
                  <option value="">{t(S.nobody)}</option>{s.data!.people.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select></label>
              {x.doc_id ? <a className="btn" href={`#/doc/${x.doc_id}`}>{t(S.open)} {x.doc_no}</a>
                : <button type="button" className="btn" disabled={busy === x.id} onClick={() => go(x.id, () => api<{ doc_id: string }>('POST', `/inbox/${x.id}/draft`).then(r => { location.hash = `#/doc/${r.doc_id}` }))}>{t(S.draft)}</button>}
              {!x.responded_at && <button type="button" className="btn" disabled={busy === x.id} onClick={() => go(x.id, () => api('POST', `/inbox/${x.id}`, { action: 'replied' }))}>{t(S.replied)}</button>}
              <button type="button" className="btn" disabled={busy === x.id} onClick={() => go(x.id, () => api('POST', `/inbox/${x.id}`, { action: 'close' }))}>{t(S.close)}</button>
            </div>
          </li>))}</ul>}
      </>}</Async>
      <ReadFile />
    </>
  )
}

function ReadFile() {
  const toast = useToast()
  const [text, setText] = useState<string>()
  const [unsure, setUnsure] = useState(false)
  const [customer, setCustomer] = useState('')
  const [busy, setBusy] = useState(false)
  const run = (p: () => Promise<unknown>) => { setBusy(true); void p().catch(e => toast.error(msg(e))).finally(() => setBusy(false)) }
  const read = (file?: File) => {
    if (!file) return
    const f = new FormData()
    f.append('file', file)
    setText(undefined)
    run(() => api<{ text: string; unsure: boolean }>('POST', '/enquiries/read', f).then(r => { setText(r.text); setUnsure(r.unsure) }))
  }
  return (
    <PageSetup title={t(S.readH)} hint={t(S.readHint)} icon="camera">
        <label className="grid gap-1 text-sm"><span>{t(S.choose)}</span><input className="input py-2" type="file" accept="image/*,.pdf,.xlsx,.docx,.csv" disabled={busy} onChange={e => read(e.target.files?.[0])} /></label>
        {text !== undefined && <form className="grid gap-2" onSubmit={e => { e.preventDefault(); run(() => api<{ id: string }>('POST', '/enquiries/simulate', { channel: 'upload', text, customer }).then(d => { location.hash = `#/doc/${d.id}` })) }}>
          {unsure && <p className="chip chip-warn w-fit" role="alert">{t(S.unsure)}</p>}
          <label className="grid gap-1 text-sm"><span>{t(S.readText)}</span><textarea className="input min-h-32 py-2" required maxLength={4000} value={text} onChange={e => setText(e.target.value)} /></label>
          <label className="grid gap-1 text-sm"><span>{t(S.cust)}</span><input className="input" required maxLength={120} value={customer} onChange={e => setCustomer(e.target.value)} /></label>
          <div><button type="submit" className="btn btn-primary" disabled={busy}>{t(S.draftFrom)}</button></div>
        </form>}
    </PageSetup>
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
  const set = (enabled: boolean) => { setBusy(true); void api('PUT', '/settings/web-form', { enabled }).then(s.reload).catch(e => toast.error(msg(e))).finally(() => setBusy(false)) }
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
