import { useState } from 'react'
import { MOCK, api } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Outbound webhooks (src/api/ops.py, owner): tell the business's own system about events. The signing secret is shown once.
const S = {
  h: { en: 'Webhooks to your own system', ms: 'Webhook ke sistem anda', zh: '发送到您系统的 Webhook', ta: 'உங்கள் அமைப்புக்கான Webhook' },
  n8n: { en: 'Use it with n8n', ms: 'Guna dengan n8n', zh: '配合 n8n 使用', ta: 'n8n உடன் பயன்படுத்து' },
  hint: { en: 'A public https address is told about new enquiries, jobs, documents, payments and delivery signatures. Each message is signed with the secret.', ms: 'Alamat https awam akan dimaklumkan tentang pertanyaan, kerja, dokumen, bayaran dan tandatangan penghantaran baharu. Setiap mesej ditandatangani dengan rahsia.', zh: '公开的 https 地址会收到新询价、工作、单据、付款和签收通知。每条消息都用密钥签名。', ta: 'புதிய விசாரணை, வேலை, ஆவணம், கட்டணம், கையொப்பம் பற்றி பொது https முகவரிக்குத் தெரிவிக்கப்படும்.' },
  url: { en: 'Address (https)', ms: 'Alamat (https)', zh: '地址（https）', ta: 'முகவரி (https)' }, add: { en: 'Add', ms: 'Tambah', zh: '添加', ta: 'சேர்' }, remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' },
  test: { en: 'Send a test', ms: 'Hantar ujian', zh: '发送测试', ta: 'சோதனை அனுப்பு' }, ok: { en: 'Your system answered. The test arrived.', ms: 'Sistem anda menjawab. Ujian telah sampai.', zh: '您的系统已应答，测试消息已送达。', ta: 'உங்கள் அமைப்பு பதிலளித்தது. சோதனை வந்து சேர்ந்தது.' },
  no: { en: 'The test did not arrive: {0}', ms: 'Ujian tidak sampai: {0}', zh: '测试消息未送达：{0}', ta: 'சோதனை வந்து சேரவில்லை: {0}' },
  once: { en: 'Signing secret. Copy it now: it is shown once.', ms: 'Rahsia tandatangan. Salin sekarang: dipaparkan sekali sahaja.', zh: '签名密钥。请立即复制：只显示一次。', ta: 'கையொப்ப ரகசியம். இப்போதே நகலெடுக்கவும்.' },
} satisfies Record<string, Text>

export function WebhooksCard() {
  useLang()
  const s = useFetch<{ id: string; url: string; failures: number; last_error: string | null }[]>('/webhooks-out')
  const toast = useToast()
  const [url, setUrl] = useState('')
  const [secret, setSecret] = useState('')
  const [busy, setBusy] = useState('')
  const test = (id: string) => { setBusy(id); void api<{ ok: boolean; why?: string }>('POST', `/webhooks-out/${id}/test`).then(r => r.ok ? toast(t(S.ok)) : toast.error(t(S.no).replace('{0}', r.why ?? ''))).catch(e => toast.error(msg(e))).finally(() => setBusy('')) }
  if (MOCK) return null
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="hook-h">
      <h2 id="hook-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)} <a className="link" href="#/support/n8n">{t(S.n8n)}</a></p>
      <Async s={s} empty={false}><ul className="grid gap-2 text-sm">{s.data?.map(h => <li key={h.id} className="flex flex-wrap items-center gap-2"><span className="break-all">{h.url}</span>
        {h.last_error && <span className="text-warn">{h.last_error} ({h.failures})</span>}
        <button type="button" className="btn btn-sm" aria-label={`${t(S.test)} ${h.url}`} disabled={busy === h.id} onClick={() => test(h.id)}>{t(S.test)}</button>
        <button type="button" className="btn btn-sm" aria-label={`${t(S.remove)} ${h.url}`} onClick={() => void api('DELETE', `/webhooks-out/${h.id}`).then(s.reload).catch(e => toast.error(msg(e)))}>{t(S.remove)}</button></li>)}</ul></Async>
      {secret && <label className="grid gap-1 text-sm"><span>{t(S.once)}</span><input className="input" readOnly value={secret} onFocus={e => e.target.select()} /></label>}
      <form className="flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); void api<{ secret: string }>('POST', '/webhooks-out', { url }).then(r => { setSecret(r.secret); setUrl(''); s.reload() }).catch(x => toast.error(msg(x))) }}>
        <input type="url" className="input min-w-0 flex-1" required pattern="https://.*" maxLength={500} aria-label={t(S.url)} placeholder={t(S.url)} value={url} onChange={e => setUrl(e.target.value)} />
        <button type="submit" className="btn">{t(S.add)}</button>
      </form>
    </section>
  )
}
