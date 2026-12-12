import { MOCK, api } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The owner's daily Telegram briefing (src/api/ops.py): off until switched on here.
const S = {
  h: { en: 'Daily briefing on Telegram', ms: 'Taklimat harian di Telegram', zh: 'Telegram 每日简报', ta: 'Telegram தினசரி சுருக்கம்' },
  on: { en: 'Send me this every morning', ms: 'Hantar kepada saya setiap pagi', zh: '每天早上发给我', ta: 'தினமும் காலை அனுப்பு' },
  link: { en: 'Link your Telegram account first (Team page), or there is nowhere to send it.', ms: 'Pautkan akaun Telegram anda dahulu (halaman Pasukan), jika tidak tiada tempat untuk menghantar.', zh: '请先绑定您的 Telegram 账号（团队页面），否则无法发送。', ta: 'முதலில் உங்கள் Telegram கணக்கை இணைக்கவும் (குழு பக்கம்).' },
} satisfies Record<string, Text>

export function BriefingCard() {
  useLang()
  const s = useFetch<{ enabled: boolean; linked: boolean; preview: string }>('/settings/briefing')
  const toast = useToast()
  if (MOCK) return null
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="brief-h">
      <h2 id="brief-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <Async s={s} empty={false}>{s.data && <>
        <label className="flex min-h-11 items-center gap-2 text-sm font-semibold"><input type="checkbox" className="size-5 accent-(--accent)" checked={s.data.enabled}
          onChange={e => void api('PUT', '/settings/briefing', { enabled: e.target.checked }).then(s.reload).catch(x => toast.error(msg(x)))} />{t(S.on)}</label>
        {!s.data.linked && <p className="text-sm text-warn">{t(S.link)}</p>}
        <pre className="whitespace-pre-wrap text-sm text-muted">{s.data.preview}</pre>
      </>}</Async>
    </section>
  )
}
