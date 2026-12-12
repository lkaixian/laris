import { useState } from 'react'
import { MOCK, api } from './api'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Which networks signed-in people may use LARIS from (src/api/ops.py, owner). Empty means anywhere.
const S = {
  h: { en: 'Allowed network addresses', ms: 'Alamat rangkaian dibenarkan', zh: '允许的网络地址', ta: 'அனுமதிக்கப்பட்ட பிணைய முகவரிகள்' },
  hint: { en: 'One address or range per line. Leave empty to allow anywhere. API and AI tool keys are limited too. Customer links are not affected.', ms: 'Satu alamat atau julat setiap baris. Biarkan kosong untuk membenarkan di mana-mana. Kunci API dan alat AI turut dihadkan. Pautan pelanggan tidak terjejas.', zh: '每行一个地址或网段。留空表示不限制。API 密钥和 AI 工具密钥同样受限。客户链接不受影响。', ta: 'ஒரு வரிக்கு ஒரு முகவரி அல்லது வரம்பு. காலியாக விட்டால் எங்கிருந்தும். API, AI கருவி விசைகளுக்கும் இது பொருந்தும். வாடிக்கையாளர் இணைப்புகள் பாதிக்கப்படாது.' },
  yours: { en: 'Your address now: {0}', ms: 'Alamat anda sekarang: {0}', zh: '您当前的地址：{0}', ta: 'உங்கள் தற்போதைய முகவரி: {0}' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, saved: { en: 'Saved.', ms: 'Disimpan.', zh: '已保存。', ta: 'சேமிக்கப்பட்டது.' },
} satisfies Record<string, Text>
interface Allow { addresses: string[]; your_address: string }

function Form({ init }: { init: Allow }) {
  const toast = useToast()
  const [text, setText] = useState(init.addresses.join('\n'))
  return (
    <form className="grid gap-2" onSubmit={e => { e.preventDefault(); void api('PUT', '/settings/ip-allowlist', { addresses: text.split(/[\s,]+/).filter(Boolean) }).then(() => toast(t(S.saved))).catch(x => toast.error(msg(x))) }}>
      <textarea className="input min-h-20 py-2 font-mono text-sm" aria-label={t(S.h)} value={text} onChange={e => setText(e.target.value)} />
      <p className="text-sm text-muted">{t(S.yours).replace('{0}', init.your_address)}</p>
      <div><button type="submit" className="btn">{t(S.save)}</button></div>
    </form>
  )
}

export function IpAllowlist() {
  useLang()
  const s = useFetch<Allow>('/settings/ip-allowlist')
  if (MOCK || !s.data) return null
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="ip-h">
      <h2 id="ip-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <Form init={s.data} />
    </section>
  )
}
