import { MOCK, api } from './api'
import { Async, msg, useFetch } from './ui'
import { useState } from 'react'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The owner's daily Telegram briefing (src/api/ops.py): off until switched on here.
const S = {
  h: { en: 'Daily briefing on Telegram', ms: 'Taklimat harian di Telegram', zh: 'Telegram 每日简报', ta: 'Telegram தினசரி சுருக்கம்' },
  on: { en: 'Send me this every morning', ms: 'Hantar kepada saya setiap pagi', zh: '每天早上发给我', ta: 'தினமும் காலை அனுப்பு' },
  link: { en: 'Link your Telegram account first (Team page), or there is nowhere to send it.', ms: 'Pautkan akaun Telegram anda dahulu (halaman Pasukan), jika tidak tiada tempat untuk menghantar.', zh: '请先绑定您的 Telegram 账号（团队页面），否则无法发送。', ta: 'முதலில் உங்கள் Telegram கணக்கை இணைக்கவும் (குழு பக்கம்).' },
  lines: { en: 'What it lists', ms: 'Apa yang disenaraikan', zh: '列出的内容', ta: 'பட்டியலிடப்படுபவை' },
  note: { en: 'Your own note, at the top', ms: 'Nota anda sendiri, di bahagian atas', zh: '您自己的备注（显示在开头）', ta: 'மேலே உங்கள் சொந்தக் குறிப்பு' },
  save: { en: 'Save note', ms: 'Simpan nota', zh: '保存备注', ta: 'குறிப்பைச் சேமி' },
} satisfies Record<string, Text>

// the keys of src/briefing.py
const LINES: [string, Text][] = [
  ['due_today', { en: 'Jobs due today', ms: 'Kerja perlu siap hari ini', zh: '今天到期的工作', ta: 'இன்று முடிக்க வேண்டிய வேலைகள்' }],
  ['late', { en: 'Jobs overdue', ms: 'Kerja lewat', zh: '逾期工作', ta: 'தாமதமான வேலைகள்' }],
  ['overdue', { en: 'Invoices overdue', ms: 'Invois tertunggak', zh: '逾期发票', ta: 'நிலுவை விலைப்பட்டியல்கள்' }],
  ['waiting', { en: 'Quotes waiting for the customer', ms: 'Sebut harga menunggu pelanggan', zh: '等待客户回复的报价', ta: 'வாடிக்கையாளருக்காகக் காத்திருக்கும் விலைப்புள்ளிகள்' }],
  ['followups', { en: 'Follow-ups to decide', ms: 'Susulan perlu diputuskan', zh: '待处理的跟进', ta: 'முடிவெடுக்க வேண்டிய பின்தொடர்வுகள்' }],
  ['permits', { en: 'Licences or permits expiring', ms: 'Lesen atau permit hampir tamat', zh: '即将到期的执照或许可证', ta: 'காலாவதியாகும் உரிமங்கள் அல்லது அனுமதிகள்' }],
]

export function BriefingCard() {
  useLang()
  const s = useFetch<{ enabled: boolean; linked: boolean; lines?: string[]; note?: string; preview: string }>('/settings/briefing')
  const toast = useToast()
  const [note, setNote] = useState<string>()
  if (MOCK) return null
  const save = (change: { enabled?: boolean; lines?: string[]; note?: string }) => void api('PUT', '/settings/briefing', { enabled: s.data!.enabled, ...change }).then(s.reload).catch(x => toast.error(msg(x)))
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="brief-h">
      <h2 id="brief-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <Async s={s} empty={false}>{s.data && <>
        <label className="flex min-h-11 items-center gap-2 text-sm font-semibold"><input type="checkbox" className="size-5 accent-(--accent)" checked={s.data.enabled}
          onChange={e => save({ enabled: e.target.checked })} />{t(S.on)}</label>
        {!s.data.linked && <p className="text-sm text-warn">{t(S.link)}</p>}
        {s.data.lines && <>
          <fieldset className="grid gap-1 sm:grid-cols-2">
            <legend className="text-sm font-semibold">{t(S.lines)}</legend>
            {LINES.map(([key, name]) => <label key={key} className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 accent-(--accent)" checked={s.data!.lines!.includes(key)}
              onChange={e => save({ lines: e.target.checked ? [...s.data!.lines!, key] : s.data!.lines!.filter(x => x !== key) })} />{t(name)}</label>)}
          </fieldset>
          <label className="grid gap-1 text-sm font-semibold">{t(S.note)}<textarea className="input font-normal" rows={2} maxLength={500} value={note ?? s.data.note ?? ''} onChange={e => setNote(e.target.value)} /></label>
          <div><button type="button" className="btn" disabled={note === undefined || note === s.data.note} onClick={() => save({ note })}>{t(S.save)}</button></div>
        </>}
        <pre className="whitespace-pre-wrap text-sm text-muted">{s.data.preview}</pre>
      </>}</Async>
    </section>
  )
}
