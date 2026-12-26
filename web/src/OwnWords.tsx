// The shop's own words in the emails and messages that carry its papers (src/api/mail_own.py), with the email shown as the customer gets it.
import { useEffect, useState } from 'react'
import { api } from './api'
import { t, useLang } from './i18n'
import { useToast } from './Toast'
import { ActionError, Async, PageSetup, useAction, useFetch } from './ui'

type Kind = 'quote' | 'proforma' | 'invoice' | 'receipt' | 'delivery_order'
const S = {
  h: { en: 'Your words in customer emails', ms: 'Kata-kata anda dalam e-mel pelanggan', zh: '客户邮件中的自定义文字', ta: 'வாடிக்கையாளர் மின்னஞ்சல்களில் உங்கள் சொற்கள்' },
  hint: { en: 'Add a line of your own to each paper you send, and see the email first.', ms: 'Tambah ayat anda sendiri pada setiap dokumen yang dihantar, dan lihat e-melnya dahulu.', zh: '为您发送的每种单据添加自己的文字，并可先预览邮件。', ta: 'நீங்கள் அனுப்பும் ஒவ்வொரு ஆவணத்திலும் உங்கள் வரியைச் சேர்த்து, மின்னஞ்சலை முதலில் பார்க்கவும்.' },
  kind: { en: 'Goes with', ms: 'Bersama', zh: '适用于', ta: 'இதனுடன் செல்லும்' },
  yours: { en: 'your words added', ms: 'kata-kata anda ditambah', zh: '已添加您的文字', ta: 'உங்கள் சொற்கள் சேர்க்கப்பட்டன' },
  text: { en: 'Your words', ms: 'Kata-kata anda', zh: '您的文字', ta: 'உங்கள் சொற்கள்' },
  textHint: { en: 'Shown under the first line, also in Telegram and WhatsApp messages. Leave it empty for the standard email. Write it in the language of your documents: LARIS does not translate it.', ms: 'Dipaparkan di bawah baris pertama, juga dalam mesej Telegram dan WhatsApp. Biarkan kosong untuk e-mel biasa. Tulis dalam bahasa dokumen anda: LARIS tidak menterjemahkannya.', zh: '显示在第一行下方，也会出现在 Telegram 和 WhatsApp 消息中。留空则使用标准邮件。请使用您单据的语言书写，LARIS 不会翻译。', ta: 'முதல் வரிக்குக் கீழே காட்டப்படும், Telegram மற்றும் WhatsApp செய்திகளிலும் வரும். வழக்கமான மின்னஞ்சலுக்குக் காலியாக விடவும். உங்கள் ஆவணங்களின் மொழியில் எழுதவும்: LARIS மொழிபெயர்ப்பதில்லை.' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' },
  saved: { en: 'Saved.', ms: 'Disimpan.', zh: '已保存。', ta: 'சேமிக்கப்பட்டது.' },
  see: { en: 'What the customer sees', ms: 'Yang dilihat oleh pelanggan', zh: '客户看到的内容', ta: 'வாடிக்கையாளர் பார்ப்பது' },
  sample: { en: 'The customer and the amounts are made up.', ms: 'Pelanggan dan jumlah ini hanya contoh.', zh: '客户和金额仅为示例。', ta: 'வாடிக்கையாளரும் தொகைகளும் மாதிரி மட்டுமே.' },
  loading: { en: 'Preparing the email', ms: 'Menyediakan e-mel', zh: '正在准备邮件', ta: 'மின்னஞ்சல் தயாராகிறது' },
  retry: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயலவும்' },
}
const KINDS: [Kind, { en: string; ms: string; zh: string; ta: string }][] = [
  ['quote', { en: 'Quotation', ms: 'Sebut harga', zh: '报价单', ta: 'விலைப்புள்ளி' }], ['proforma', { en: 'Proforma (deposit)', ms: 'Proforma (deposit)', zh: '形式发票（订金）', ta: 'ப்ரோஃபார்மா (முன்பணம்)' }],
  ['delivery_order', { en: 'Delivery order', ms: 'Pesanan penghantaran', zh: '送货单', ta: 'டெலிவரி ஆணை' }], ['invoice', { en: 'Invoice', ms: 'Invois', zh: '发票', ta: 'விலைப்பட்டியல்' }],
  ['receipt', { en: 'Receipt', ms: 'Resit', zh: '收据', ta: 'ரசீது' }],
]

export function OwnWordsCard() {
  useLang()
  return <PageSetup title={t(S.h)} hint={t(S.hint)} icon="pencil"><Editor /></PageSetup>
}

function Editor() {
  const s = useFetch<{ words: Partial<Record<Kind, string>>; language: string }>('/settings/mail-words')
  const [kind, setKind] = useState<Kind>('quote'), [draft, setDraft] = useState<Partial<Record<Kind, string>>>({})
  const [seen, setSeen] = useState<{ subject: string; html: string } | null>(null)
  const a = useAction(), look = useAction(), toast = useToast()
  const saved = s.data?.words[kind] ?? '', text = draft[kind] ?? saved
  const show = () => look.run(async () => setSeen(await api('POST', '/settings/mail-words/preview', { kind, text })))
  useEffect(() => { if (!s.data) return; const i = setTimeout(() => void show(), seen ? 600 : 0); return () => clearTimeout(i) }, [kind, text, !s.data])
  const save = () => void a.run(async () => { await api('PUT', '/settings/mail-words', { kind, text }); toast(t(S.saved)); setDraft(d => ({ ...d, [kind]: undefined })); s.reload() })
  return (
    <Async s={s}>{s.data && <div className="grid gap-4 lg:grid-cols-2">
      <div className="grid content-start gap-3">
        <label className="grid gap-1 text-sm font-semibold">{t(S.kind)}<select className="input min-h-11 font-normal" value={kind} onChange={e => setKind(e.target.value as Kind)}>{KINDS.map(([k, name]) => <option key={k} value={k}>{t(name)}{s.data!.words[k] ? ` (${t(S.yours)})` : ''}</option>)}</select></label>
        <label className="grid gap-1 text-sm font-semibold">{t(S.text)}<textarea className="input min-h-28 font-normal" maxLength={500} lang={s.data.language} aria-describedby="own-hint" value={text} onChange={e => setDraft(d => ({ ...d, [kind]: e.target.value }))} /></label>
        <p id="own-hint" className="text-sm text-muted">{t(S.textHint)}</p>
        <ActionError err={a.err} onRetry={save} label={t(S.retry)} />
        <div><button type="button" className="btn btn-primary min-h-11" disabled={a.busy || text === saved} onClick={save}>{t(S.save)}</button></div>
      </div>
      <section aria-label={t(S.see)} className="grid min-w-0 content-start gap-2">
        <h3 className="text-sm font-semibold">{t(S.see)}</h3>
        <ActionError err={look.err} onRetry={() => void show()} label={t(S.retry)} />
        {seen ? <><p className="break-words text-sm">{seen.subject}</p>
          <iframe title={t(S.see)} sandbox="" srcDoc={seen.html} className="h-[30rem] w-full rounded-lg border border-line bg-white" />
          <p className="text-sm text-muted">{t(S.sample)}</p></> : !look.err && <p role="status" className="text-sm text-muted">{t(S.loading)}</p>}
      </section>
    </div>}</Async>)
}
