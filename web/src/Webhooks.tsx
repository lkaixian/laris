import { useState } from 'react'
import { MOCK, api } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Outbound webhooks (src/api/ops.py, owner): tell the business's own system about events. The signing secret is shown once.
const S = {
  h: { en: 'Webhooks to your own system', ms: 'Webhook ke sistem anda', zh: '发送到您系统的 Webhook', ta: 'உங்கள் அமைப்புக்கான Webhook' },
  hint: { en: 'A public https address is told about new jobs, documents, payments and delivery signatures. Each message is signed with the secret.', ms: 'Alamat https awam akan dimaklumkan tentang kerja, dokumen, bayaran dan tandatangan penghantaran baharu. Setiap mesej ditandatangani dengan rahsia.', zh: '公开的 https 地址会收到新工作、单据、付款和签收通知。每条消息都用密钥签名。', ta: 'புதிய வேலை, ஆவணம், கட்டணம், கையொப்பம் பற்றி பொது https முகவரிக்குத் தெரிவிக்கப்படும்.' },
  url: { en: 'Address (https)', ms: 'Alamat (https)', zh: '地址（https）', ta: 'முகவரி (https)' }, add: { en: 'Add', ms: 'Tambah', zh: '添加', ta: 'சேர்' }, remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' },
  once: { en: 'Signing secret. Copy it now: it is shown once.', ms: 'Rahsia tandatangan. Salin sekarang: dipaparkan sekali sahaja.', zh: '签名密钥。请立即复制：只显示一次。', ta: 'கையொப்ப ரகசியம். இப்போதே நகலெடுக்கவும்.' },
} satisfies Record<string, Text>

export function WebhooksCard() {
  useLang()
  const s = useFetch<{ id: string; url: string; failures: number; last_error: string | null }[]>('/webhooks-out')
  const toast = useToast()
  const [url, setUrl] = useState('')
  const [secret, setSecret] = useState('')
  if (MOCK) return null
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="hook-h">
      <h2 id="hook-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <Async s={s} empty={false}><ul className="grid gap-2 text-sm">{s.data?.map(h => <li key={h.id} className="flex flex-wrap items-center gap-2"><span className="break-all">{h.url}</span>
        {h.last_error && <span className="text-warn">{h.last_error} ({h.failures})</span>}
        <button type="button" className="btn btn-sm" aria-label={`${t(S.remove)} ${h.url}`} onClick={() => void api('DELETE', `/webhooks-out/${h.id}`).then(s.reload).catch(e => toast.error(msg(e)))}>{t(S.remove)}</button></li>)}</ul></Async>
      {secret && <label className="grid gap-1 text-sm"><span>{t(S.once)}</span><input className="input" readOnly value={secret} onFocus={e => e.target.select()} /></label>}
      <form className="flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); void api<{ secret: string }>('POST', '/webhooks-out', { url }).then(r => { setSecret(r.secret); setUrl(''); s.reload() }).catch(x => toast.error(msg(x))) }}>
        <input type="url" className="input min-w-0 flex-1" required pattern="https://.*" maxLength={500} aria-label={t(S.url)} placeholder={t(S.url)} value={url} onChange={e => setUrl(e.target.value)} />
        <button type="submit" className="btn">{t(S.add)}</button>
      </form>
    </section>
  )
}
