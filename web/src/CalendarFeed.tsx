import { useState } from 'react'
import { MOCK, api } from './api'
import { msg } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// A calendar-app address for job due dates and permit expiries (src/api/ops.py, owner). Shown once.
const S = {
  h: { en: 'Calendar feed', ms: 'Suapan kalendar', zh: '日历订阅', ta: 'நாட்காட்டி ஊட்டம்' },
  hint: { en: 'Add this address in Google Calendar, Outlook or your phone to see job due dates and permit expiries. Anyone with the address can read them.', ms: 'Tambah alamat ini dalam Google Calendar, Outlook atau telefon untuk melihat tarikh kerja dan tamat permit. Sesiapa yang ada alamat ini boleh membacanya.', zh: '把此地址添加到 Google 日历、Outlook 或手机，即可查看工作到期日和许可证到期日。任何拿到地址的人都能读取。', ta: 'இந்த முகவரியை Google Calendar, Outlook அல்லது கைப்பேசியில் சேர்க்கவும். முகவரி உள்ளவர் எவரும் படிக்கலாம்.' },
  make: { en: 'Create a new address', ms: 'Cipta alamat baharu', zh: '生成新地址', ta: 'புதிய முகவரி உருவாக்கு' }, off: { en: 'Switch off', ms: 'Matikan', zh: '关闭', ta: 'அணை' },
  once: { en: 'Copy it now: it is shown once.', ms: 'Salin sekarang: ia dipaparkan sekali sahaja.', zh: '请立即复制：只显示一次。', ta: 'இப்போதே நகலெடுக்கவும்: ஒருமுறை மட்டுமே காட்டப்படும்.' },
  stopped: { en: 'The feed is off.', ms: 'Suapan dimatikan.', zh: '订阅已关闭。', ta: 'ஊட்டம் அணைக்கப்பட்டது.' },
} satisfies Record<string, Text>

export function CalendarFeed() {
  useLang()
  const toast = useToast()
  const [url, setUrl] = useState('')
  if (MOCK) return null
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="cal-h">
      <h2 id="cal-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      {url && <label className="grid gap-1 text-sm"><span>{t(S.once)}</span><input className="input" readOnly value={url} onFocus={e => e.target.select()} /></label>}
      <div className="flex flex-wrap gap-2">
        <button type="button" className="btn" onClick={() => void api<{ path: string }>('POST', '/settings/calendar-feed').then(r => setUrl(location.origin + r.path)).catch(e => toast.error(msg(e)))}>{t(S.make)}</button>
        <button type="button" className="btn" onClick={() => void api('DELETE', '/settings/calendar-feed').then(() => { setUrl(''); toast(t(S.stopped)) }).catch(e => toast.error(msg(e)))}>{t(S.off)}</button>
      </div>
    </section>
  )
}
