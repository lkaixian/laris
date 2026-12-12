import { useState } from 'react'
import { api } from './api'
import { ConfirmDialog } from './kit'
import { Async, msg, rm, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Open quotes whose supplier cost changed (src/api/quoting.py). The button makes a new DRAFT version through the quote revision feature; nothing is sent.
const S = {
  h: { en: 'Re-price open quotes', ms: 'Harga semula sebut harga terbuka', zh: '重新定价未结报价', ta: 'நிலுவை மேற்கோள்களை மறுவிலையிடு' },
  hint: { en: 'A supplier cost under these has changed. The new draft keeps each line’s margin. Nothing is sent: check it and approve it as usual.', ms: 'Kos pembekal di bawahnya telah berubah. Draf baharu mengekalkan margin setiap baris. Tiada apa dihantar: semak dan luluskan seperti biasa.', zh: '这些报价依据的供应商成本已变动。新草稿保持各行利润率。不会自动发送：请照常检查并批准。', ta: 'இவற்றின் சப்ளையர் செலவு மாறியுள்ளது. புதிய வரைவு ஒவ்வொரு வரியின் இலாப விகிதத்தையும் காக்கும். எதுவும் அனுப்பப்படாது: வழக்கம்போல் சரிபார்த்து ஒப்புக்கொள்ளுங்கள்.' },
  go: { en: 'Draft new price', ms: 'Draf harga baharu', zh: '生成新价格草稿', ta: 'புதிய விலை வரைவு' },
  retire: { en: 'The current version is replaced and its customer link stops working. Continue?', ms: 'Versi semasa akan diganti dan pautan pelanggannya berhenti berfungsi. Teruskan?', zh: '当前版本将被替换，其客户链接会失效。继续？', ta: 'தற்போதைய பதிப்பு மாற்றப்படும்; அதன் வாடிக்கையாளர் இணைப்பு செயலிழக்கும். தொடரவா?' },
  made: { en: 'Draft made', ms: 'Draf dibuat', zh: '草稿已生成', ta: 'வரைவு உருவானது' },
} satisfies Record<string, Text>

interface Quote { quote_id: string; doc_no: string; status: string; customer: string | null; lines: { description: string; price: string; new_price: string }[] }

export function Reprice({ owner }: { owner: boolean }) {
  useLang()
  const s = useFetch<Quote[]>('/quotes/outdated')
  const toast = useToast()
  const [ask, setAsk] = useState<Quote>()  // a sent quote: its customer link dies, so ask first
  const make = (q: Quote) => {
    setAsk(undefined)
    void api<{ id: string; doc_no: string }>('POST', `/documents/${q.quote_id}/reprice`).then(d => { toast(`${t(S.made)}: ${d.doc_no}`); location.hash = `#/doc/${d.id}` }).catch(e => toast.error(msg(e)))
  }
  const go = (q: Quote) => (q.status === 'draft' ? make(q) : setAsk(q))
  if (s.data && s.data.length === 0) return null
  return (
    <section className="card mb-4 grid gap-2" aria-label={t(S.h)}>
      <h2 className="text-lg font-semibold">{t(S.h)}</h2><p className="text-muted text-sm">{t(S.hint)}</p>
      <Async s={s}><ul className="grid gap-2">{s.data?.map(q => <li key={q.quote_id} className="flex flex-wrap items-center gap-3 border-t pt-2">
        <a className="link font-semibold" href={`#/doc/${q.quote_id}`}>{q.doc_no}</a><span>{q.customer}</span>
        <span className="text-sm">{q.lines.map(l => `${l.description}: ${rm(l.price)} → ${rm(l.new_price)}`).join(' · ')}</span>
        {owner && <button type="button" className="btn" aria-label={`${t(S.go)} ${q.doc_no}`} onClick={() => go(q)}>{t(S.go)}</button>}</li>)}</ul></Async>
      <ConfirmDialog open={!!ask} title={`${t(S.go)} ${ask?.doc_no ?? ''}`} body={t(S.retire)} confirmLabel={t(S.go)} onCancel={() => setAsk(undefined)} onConfirm={() => ask && make(ask)} />
    </section>
  )
}
