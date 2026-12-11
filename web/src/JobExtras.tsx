import { useState } from 'react'
import { MOCK, api, can } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// Extra cards on an order page (src/api/ops.py): team comments.
const S = {
  comments: { en: 'Team comments', ms: 'Komen pasukan', zh: '团队备注', ta: 'குழு கருத்துகள்' },
  write: { en: 'Add a comment', ms: 'Tambah komen', zh: '添加备注', ta: 'கருத்து சேர்' }, add: { en: 'Add', ms: 'Tambah', zh: '添加', ta: 'சேர்' },
} satisfies Record<string, Text>

export function JobComments({ jobId }: { jobId: string }) {
  useLang()
  const s = useFetch<{ id: string; body: string; by: string | null; created_at: string }[]>(`/jobs/${jobId}/comments`)
  const toast = useToast()
  const [body, setBody] = useState('')
  if (MOCK) return null
  return (
    <section className="card mb-4 grid gap-2" aria-label={t(S.comments)}>
      <h2 className="text-lg font-semibold">{t(S.comments)}</h2>
      <Async s={s} empty={false}><ul className="grid gap-2 text-sm">{s.data?.map(c => <li key={c.id}><span className="font-semibold">{c.by}</span> <span className="text-muted">{new Date(c.created_at).toLocaleString(locale())}</span><p className="whitespace-pre-wrap">{c.body}</p></li>)}</ul></Async>
      {can('manage_contacts') && <form className="flex gap-2" onSubmit={e => { e.preventDefault(); void api('POST', `/jobs/${jobId}/comments`, { body }).then(() => { setBody(''); s.reload() }).catch(x => toast(msg(x))) }}>
        <input className="input min-w-0 flex-1" required maxLength={1000} aria-label={t(S.write)} placeholder={t(S.write)} value={body} onChange={e => setBody(e.target.value)} />
        <button type="submit" className="btn">{t(S.add)}</button>
      </form>}
    </section>
  )
}
