import { useEffect, useRef, useState } from 'react'
import { api } from './api'
import { ActionError, Async, useAction, useFetch } from './ui'
import { useToast } from './Toast'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'
import { tz } from './zone'

// A calendar-app address for job due dates and permit expiries (src/api/ops.py, owner). The address is shown once; the state always.
const S = {
  h: { en: 'Calendar feed', ms: 'Suapan kalendar', zh: '日历订阅', ta: 'நாட்காட்டி ஊட்டம்' },
  hint: { en: 'See job due dates and permit expiries in Google Calendar, Outlook or your phone. LARIS makes a secret address for it; anyone who has the address can read those dates.', ms: 'Lihat tarikh siap kerja dan tarikh tamat permit dalam Google Calendar, Outlook atau telefon anda. LARIS mencipta alamat rahsia untuknya; sesiapa yang ada alamat itu boleh membaca tarikh tersebut.', zh: '在 Google 日历、Outlook 或手机上查看工作到期日和许可证到期日。LARIS 会生成一个保密地址；任何拿到地址的人都能看到这些日期。', ta: 'பணி முடிவு தேதிகளையும் அனுமதி காலாவதிகளையும் Google Calendar, Outlook அல்லது தொலைபேசியில் காணலாம். LARIS ஒரு இரகசிய முகவரியை உருவாக்கும்; முகவரி உள்ள எவரும் அத்தேதிகளைப் படிக்கலாம்.' },
  on: { en: 'On', ms: 'Hidup', zh: '已开启', ta: 'இயக்கத்தில்' }, off: { en: 'Off', ms: 'Mati', zh: '已关闭', ta: 'நிறுத்தத்தில்' },
  start: { en: 'Switch on', ms: 'Hidupkan', zh: '开启', ta: 'இயக்கு' }, stop: { en: 'Switch off', ms: 'Matikan', zh: '关闭', ta: 'நிறுத்து' },
  again: { en: 'Make a new address', ms: 'Cipta alamat baharu', zh: '生成新地址', ta: 'புதிய முகவரி உருவாக்கு' },
  againP: { en: 'Lost the address, or somebody has it who should not? A new one stops the old one.', ms: 'Hilang alamat, atau orang yang tidak sepatutnya memilikinya? Alamat baharu menghentikan yang lama.', zh: '地址丢失，或被不该有的人拿到？生成新地址后旧地址即失效。', ta: 'முகவரி தொலைந்ததா, அல்லது தவறானவரிடம் உள்ளதா? புதியது பழையதை நிறுத்தும்.' },
  once: { en: 'Your address. Copy it now: it is shown only this once.', ms: 'Alamat anda. Salin sekarang: ia dipaparkan sekali ini sahaja.', zh: '您的地址。请立即复制：仅显示这一次。', ta: 'உங்கள் முகவரி. இப்போதே நகலெடுக்கவும்: இம்முறை மட்டுமே காட்டப்படும்.' },
  onceP: { en: 'In your calendar app choose "From URL" or "Subscribe" and paste it there. Opening it in the browser only downloads the dates as they are now, once.', ms: 'Dalam aplikasi kalendar pilih "From URL" atau "Subscribe" dan tampal di situ. Membukanya dalam pelayar hanya memuat turun tarikh hari ini, sekali sahaja.', zh: '在日历应用中选择“From URL”或“订阅”并粘贴。在浏览器中打开只会下载一次当前的日期。', ta: 'நாட்காட்டி செயலியில் "From URL" அல்லது "Subscribe" தேர்ந்து அங்கே ஒட்டவும். உலாவியில் திறந்தால் தற்போதைய தேதிகள் ஒருமுறை மட்டும் பதிவிறங்கும்.' },
  copy: { en: 'Copy', ms: 'Salin', zh: '复制', ta: 'நகலெடு' }, copied: { en: 'Address copied.', ms: 'Alamat disalin.', zh: '地址已复制。', ta: 'முகவரி நகலெடுக்கப்பட்டது.' },
  noCopy: { en: 'Could not copy. Select the address and copy it yourself.', ms: 'Tidak dapat menyalin. Pilih alamat dan salin sendiri.', zh: '无法复制，请手动选择并复制。', ta: 'நகலெடுக்க முடியவில்லை. நீங்களே தேர்ந்து நகலெடுக்கவும்.' },
  made: { en: 'Address made', ms: 'Alamat dicipta', zh: '地址生成于', ta: 'முகவரி உருவாக்கியது' }, read: { en: 'Last downloaded', ms: 'Kali terakhir dimuat turun', zh: '最近下载', ta: 'கடைசியாகப் பதிவிறக்கியது' },
  never: { en: 'not yet', ms: 'belum lagi', zh: '尚未', ta: 'இன்னும் இல்லை' }, stopped: { en: 'The feed is off. The address no longer works.', ms: 'Suapan dimatikan. Alamat itu tidak lagi berfungsi.', zh: '订阅已关闭，地址已失效。', ta: 'ஊட்டம் நிறுத்தப்பட்டது. முகவரி இனி வேலை செய்யாது.' },
  retry: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயல்' },
} satisfies Record<string, Text>

export function CalendarFeed() {
  useLang()
  const s = useFetch<{ on: boolean; made_at: string | null; read_at: string | null }>('/settings/calendar-feed'), d = s.data
  const [url, setUrl] = useState('')
  const a = useAction(), toast = useToast(), load = s.reload
  // back from the calendar app, or watching the first download arrive
  useEffect(() => { addEventListener('focus', load); const i = url ? setInterval(load, 10_000) : 0; return () => { removeEventListener('focus', load); clearInterval(i) } }, [url])  // eslint-disable-line react-hooks/exhaustive-deps
  const again = useRef<() => void>(() => {})
  const make = () => void (again.current = make, a.run(async () => { setUrl(location.origin + (await api<{ path: string }>('POST', '/settings/calendar-feed')).path); load() }))
  const stop = () => void (again.current = stop, a.run(async () => { await api('DELETE', '/settings/calendar-feed'); setUrl(''); toast(t(S.stopped)); load() }))
  const at = (v: string) => new Date(v).toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short', timeZone: tz() })
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="cal-h">
      <h2 id="cal-h" className="flex flex-wrap items-center gap-3 text-lg font-semibold">{t(S.h)}{d && <span className="badge">{t(d.on ? S.on : S.off)}</span>}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <Async s={d ? { ...s, loading: false, error: undefined } : s}>{d && <>
        {url && d.on && <div className="grid gap-1">
          <label htmlFor="cal-url" className="text-sm font-semibold">{t(S.once)}</label>
          <div className="flex gap-2"><input id="cal-url" className="input min-h-11 min-w-0 flex-1" readOnly value={url} aria-describedby="cal-p" onFocus={e => e.target.select()} />
            <button type="button" className="btn btn-primary min-h-11" onClick={() => navigator.clipboard.writeText(url).then(() => toast(t(S.copied)), () => toast.error(t(S.noCopy)))}>{t(S.copy)}</button></div>
          <p id="cal-p" className="text-sm text-muted">{t(S.onceP)}</p>
        </div>}
        {d.on && <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1 text-sm">
          {d.made_at && <><dt className="text-muted">{t(S.made)}</dt><dd>{at(d.made_at)}</dd></>}
          <dt className="text-muted">{t(S.read)}</dt><dd aria-live="polite">{d.read_at ? at(d.read_at) : t(S.never)}</dd>
        </dl>}
        <ActionError err={a.err} onRetry={() => again.current()} label={t(S.retry)} />
        <div className="flex flex-wrap gap-2">{d.on ? <>
          <button type="button" className="btn min-h-11" disabled={a.busy} onClick={stop}>{t(S.stop)}</button>
          <button type="button" className="btn min-h-11" disabled={a.busy} aria-describedby="cal-again" onClick={make}>{t(S.again)}</button></>
          : <button type="button" className="btn btn-primary min-h-11" disabled={a.busy} onClick={make}>{t(S.start)}</button>}</div>
        {d.on && <p id="cal-again" className="text-sm text-muted">{t(S.againP)}</p>}
      </>}</Async>
    </section>
  )
}
