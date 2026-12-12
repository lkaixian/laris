import { api } from './api'
import { msg, rm, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Price suggestion on a draft from won and lost quotes (src/api/quoting.py, owner). Rules only; the owner decides.
const S = {
  h: { en: 'Price suggestion from your past quotes', ms: 'Cadangan harga daripada sebut harga lalu', zh: '根据以往报价的价格建议', ta: 'முந்தைய மேற்கோள்களின் விலைப் பரிந்துரை' },
  hint: { en: 'Worked out from quotes won and lost in the last year. No AI. Nothing changes until you press the button.', ms: 'Dikira daripada sebut harga menang dan kalah setahun lepas. Tanpa AI. Tiada perubahan sehingga anda tekan butang.', zh: '依据近一年中标与未中标的报价计算，不使用 AI。按下按钮前不会改变任何内容。', ta: 'கடந்த ஆண்டு வென்ற, இழந்த மேற்கோள்களிலிருந்து. AI இல்லை.' },
  record: { en: 'At this price or cheaper: won {0} of {1}.', ms: 'Pada harga ini atau lebih murah: menang {0} daripada {1}.', zh: '按当前价格或更低：{1} 单中标 {0} 单。', ta: 'இந்த விலை அல்லது குறைவாக: {1} இல் {0} வெற்றி.' },
  few: { en: 'Not enough history yet ({0} decided quotes, {1} needed).', ms: 'Sejarah belum cukup ({0} sebut harga diputuskan, perlu {1}).', zh: '历史数据不足（已有结果 {0} 单，需 {1} 单）。', ta: 'போதுமான வரலாறு இல்லை ({0}/{1}).' },
  suggest: { en: 'Suggested unit price: {0}', ms: 'Harga seunit dicadangkan: {0}', zh: '建议单价：{0}', ta: 'பரிந்துரைக்கப்பட்ட விலை: {0}' },
  floor: { en: '(raised to your margin floor)', ms: '(dinaikkan ke margin minimum)', zh: '（已提高到最低利润价）', ta: '(குறைந்தபட்ச லாபத்திற்கு உயர்த்தப்பட்டது)' },
  use: { en: 'Use this price', ms: 'Guna harga ini', zh: '使用此价格', ta: 'இந்த விலையைப் பயன்படுத்து' },
} satisfies Record<string, Text>
interface Hint { line_id: string; description: string; current: string; suggested: string | null; floor_applied?: boolean; decided: number; at_or_below_current: { won: number; decided: number } }
const fill = (x: Text, ...v: string[]) => v.reduce((s, a, i) => s.replace(`{${i}}`, a), t(x))

export function PriceHints({ id, onApplied }: { id: string; onApplied: () => void }) {
  useLang()
  const toast = useToast()
  const s = useFetch<{ lines: Hint[]; min_decided: number }>(`/documents/${id}/price-suggestions`)
  const d = s.data
  if (!d || d.lines.length === 0) return null
  const use = (l: Hint) => void api('POST', `/documents/${id}/lines/${l.line_id}`, { unit_price: l.suggested }).then(() => { onApplied(); s.reload() }).catch(e => toast.error(msg(e)))
  return (
    <section className="card grid gap-2" aria-labelledby="ph-h">
      <h2 id="ph-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <ul className="grid gap-2 text-sm">{d.lines.map(l => (
        <li key={l.line_id} className="flex flex-wrap items-center gap-2">
          <span className="font-semibold">{l.description}</span>
          {l.suggested == null ? <span className="text-muted">{fill(S.few, String(l.decided), String(d.min_decided))}</span> : <>
            <span>{fill(S.record, String(l.at_or_below_current.won), String(l.at_or_below_current.decided))}</span>
            <span>{fill(S.suggest, rm(l.suggested))} {l.floor_applied && t(S.floor)}</span>
            {Number(l.suggested) !== Number(l.current) && <button type="button" className="btn" onClick={() => use(l)}>{t(S.use)}</button>}</>}
        </li>))}</ul>
    </section>
  )
}
