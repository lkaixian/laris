// "Is this the same person?": two customers with the same phone or email (src/api/same_person.py). On the customer's page and beside a form answer in Builder.
import { useState } from 'react'
import { api } from './api'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'

interface Same { id: string; name: string; maybe: { id: string; name: string; phone: string | null; email: string | null; same_phone: boolean }[]; done: { id: string; joined: boolean; name: string }[] }
const S = {
  h: { en: 'Same person?', ms: 'Orang yang sama?', zh: '是同一个人吗？', ta: 'ஒரே நபரா?' },
  phone: { en: '{0} has the same phone number', ms: '{0} mempunyai nombor telefon yang sama', zh: '{0} 的电话号码相同', ta: '{0} அதே தொலைபேசி எண்ணைக் கொண்டுள்ளார்' },
  email: { en: '{0} has the same email', ms: '{0} mempunyai e-mel yang sama', zh: '{0} 的电邮相同', ta: '{0} அதே மின்னஞ்சலைக் கொண்டுள்ளார்' },
  why: { en: 'Joining puts their enquiries and draft quotes together under one customer. You can undo it.', ms: 'Penggabungan menyatukan pertanyaan dan draf sebut harga di bawah seorang pelanggan. Anda boleh membatalkannya.', zh: '合并后，询价和报价草稿将归入同一位客户。您可以撤销。', ta: 'இணைத்தால் விசாரணைகளும் வரைவு மேற்கோள்களும் ஒரே வாடிக்கையாளரின் கீழ் வரும். இதைச் செயல்தவிர்க்கலாம்.' },
  yes: { en: 'Same person, join', ms: 'Orang sama, gabungkan', zh: '同一个人，合并', ta: 'ஒரே நபர், இணை' },
  no: { en: 'Different people', ms: 'Orang berlainan', zh: '不同的人', ta: 'வெவ்வேறு நபர்கள்' },
  joined: { en: 'Joined with {0}', ms: 'Digabungkan dengan {0}', zh: '已与 {0} 合并', ta: '{0} உடன் இணைக்கப்பட்டது' },
  apart: { en: 'Not the same person as {0}', ms: 'Bukan orang yang sama dengan {0}', zh: '与 {0} 不是同一个人', ta: '{0} உடன் ஒரே நபர் அல்ல' },
  undo: { en: 'Undo', ms: 'Batalkan', zh: '撤销', ta: 'செயல்தவிர்' },
  separated: { en: 'They are two customers again.', ms: 'Mereka kini dua pelanggan semula.', zh: '已恢复为两位客户。', ta: 'அவர்கள் மீண்டும் இரண்டு வாடிக்கையாளர்கள்.' },
}

/** `changed` gets the customer that is left. */
export function SamePerson({ pid, changed }: { pid: string; changed: (keep: string) => void }) {
  useLang()
  const toast = useToast()
  const s = useFetch<Same>(`/contacts/${pid}/same`)
  const [busy, setBusy] = useState(false)
  const act = async (f: () => Promise<Same>, say: string) => {
    if (busy) return
    setBusy(true)
    try { const r = await f(); if (say) toast(say); if (r.id === pid) s.reload(); changed(r.id) } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  if (!s.data || !s.data.maybe.length && !s.data.done.length) return null  // nothing to ask; when it cannot be loaded the page around it still works
  const decide = (o: { id: string; name: string }, same: boolean) => act(() => api('POST', `/contacts/${pid}/same`, { other: o.id, same }), t(same ? S.joined : S.apart).replace('{0}', o.name))
  return (
    <section className="grid gap-3 rounded-ui border border-line p-3 text-sm" aria-label={t(S.h)}>
      {s.data.maybe.map(o => (
        <div key={o.id} className="grid gap-2">
          <p className="font-semibold">{t(S.h)}</p>
          <p className="break-words">{t(o.same_phone ? S.phone : S.email).replace('{0}', o.name)}{` (${[o.phone, o.email].filter(Boolean).join(', ')}). `}<span className="text-muted">{t(S.why)}</span></p>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn btn-primary" aria-disabled={busy || undefined} aria-label={`${t(S.yes)}: ${o.name}`} onClick={() => void decide(o, true)}>{t(S.yes)}</button>
            <button type="button" className="btn" aria-disabled={busy || undefined} aria-label={`${t(S.no)}: ${o.name}`} onClick={() => void decide(o, false)}>{t(S.no)}</button>
          </div>
        </div>
      ))}
      {s.data.done.map(x => (
        <p key={x.id} className="flex flex-wrap items-center gap-2"><span className="break-words">{t(x.joined ? S.joined : S.apart).replace('{0}', x.name)}</span>
          <button type="button" className="btn" aria-disabled={busy || undefined} aria-label={`${t(S.undo)}: ${t(x.joined ? S.joined : S.apart).replace('{0}', x.name)}`} onClick={() => void act(() => api('DELETE', `/contacts/same/${x.id}`), x.joined ? t(S.separated) : '')}>{t(S.undo)}</button></p>
      ))}
    </section>
  )
}
