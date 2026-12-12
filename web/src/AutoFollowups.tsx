import { useState } from 'react'
import { MOCK, api } from './api'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The owner's switch and limits for sending quote follow-ups automatically (src/api/ops.py). Off by default.
const S = {
  h: { en: 'Send follow-ups automatically', ms: 'Hantar susulan secara automatik', zh: '自动发送跟进消息', ta: 'தொடர் நினைவூட்டல்களைத் தானாக அனுப்பு' },
  hint: { en: 'Only the fixed message, 9am to 6pm, to customers who have not replied, within these limits.', ms: 'Hanya mesej tetap, 9 pagi hingga 6 petang, kepada pelanggan yang belum membalas, dalam had ini.', zh: '仅发送固定内容，上午 9 点至下午 6 点，只发给未回复的客户，并受以下限制。', ta: 'நிலையான செய்தி மட்டும், காலை 9 - மாலை 6, பதிலளிக்காதவர்களுக்கு, இந்த வரம்புகளுக்குள்.' },
  on: { en: 'On', ms: 'Hidup', zh: '开启', ta: 'இயக்கு' }, daily: { en: 'Most per day', ms: 'Maksimum sehari', zh: '每天最多', ta: 'நாளொன்றுக்கு அதிகபட்சம்' },
  value: { en: 'Quotes up to (RM)', ms: 'Sebut harga sehingga (RM)', zh: '报价金额上限 (RM)', ta: 'விலைப்புள்ளி வரம்பு (RM)' }, save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' },
  saved: { en: 'Saved.', ms: 'Disimpan.', zh: '已保存。', ta: 'சேமிக்கப்பட்டது.' },
} satisfies Record<string, Text>
interface Auto { enabled: boolean; daily_max: number; max_value: string }

function Form({ init }: { init: Auto }) {
  const toast = useToast()
  const [f, setF] = useState(init)
  const save = () => void api('PUT', '/settings/followup-auto', f).then(() => toast(t(S.saved))).catch(e => toast.error(msg(e)))
  return (
    <form className="flex flex-wrap items-end gap-3" onSubmit={e => { e.preventDefault(); save() }}>
      <label className="flex min-h-11 items-center gap-2 text-sm font-semibold"><input type="checkbox" className="size-5 accent-(--accent)" checked={f.enabled} onChange={e => setF({ ...f, enabled: e.target.checked })} />{t(S.on)}</label>
      <label className="grid gap-1 text-sm"><span>{t(S.daily)}</span><input type="number" min={1} max={50} required className="input w-24" value={f.daily_max} onChange={e => setF({ ...f, daily_max: Number(e.target.value) })} /></label>
      <label className="grid gap-1 text-sm"><span>{t(S.value)}</span><input type="number" min={1} step="0.01" required className="input w-32" value={f.max_value} onChange={e => setF({ ...f, max_value: e.target.value })} /></label>
      <button type="submit" className="btn">{t(S.save)}</button>
    </form>
  )
}

export function AutoFollowups() {
  useLang()
  const s = useFetch<Auto>('/settings/followup-auto')
  if (MOCK || !s.data) return null
  return (
    <section className="card mb-4 grid gap-3" aria-labelledby="auto-fu-h">
      <h2 id="auto-fu-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <Form init={s.data} />
    </section>
  )
}
