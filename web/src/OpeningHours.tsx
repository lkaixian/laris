import { useState } from 'react'
import type { BotSettingsView } from './api'
import { Icon } from './icons'
import { locale, t } from './i18n'
import type { Text } from './i18n'
import { Hint } from './ui'

// Each shop's own hours: always open, or a week of its own (breaks and nights included), and the dates it is away. src/worktime.py reads the same shape.
type Hours = BotSettingsView['after_hours']
type Span = Hours['week'][number][number]
const DAYS: Text[] = [
  { en: 'Monday', ms: 'Isnin', zh: '星期一', ta: 'திங்கள்' }, { en: 'Tuesday', ms: 'Selasa', zh: '星期二', ta: 'செவ்வாய்' },
  { en: 'Wednesday', ms: 'Rabu', zh: '星期三', ta: 'புதன்' }, { en: 'Thursday', ms: 'Khamis', zh: '星期四', ta: 'வியாழன்' },
  { en: 'Friday', ms: 'Jumaat', zh: '星期五', ta: 'வெள்ளி' }, { en: 'Saturday', ms: 'Sabtu', zh: '星期六', ta: 'சனி' },
  { en: 'Sunday', ms: 'Ahad', zh: '星期日', ta: 'ஞாயிறு' },
]
const S = {
  when: { en: 'When are you open?', ms: 'Bilakah anda buka?', zh: '您什么时候营业？', ta: 'எப்போது திறந்திருக்கும்?' },
  always: { en: '24 hours, every day', ms: '24 jam, setiap hari', zh: '每天 24 小时', ta: '24 மணி நேரமும், தினமும்' },
  these: { en: 'At these times', ms: 'Pada waktu ini', zh: '按以下时间', ta: 'இந்த நேரங்களில்' },
  opens: { en: 'Opens', ms: 'Buka', zh: '开门', ta: 'திறக்கும்' }, closes: { en: 'Closes', ms: 'Tutup', zh: '关门', ta: 'மூடும்' },
  shut: { en: 'Closed', ms: 'Tutup', zh: '休息', ta: 'மூடியிருக்கும்' },
  all: { en: '24 hours', ms: '24 jam', zh: '24 小时', ta: '24 மணி நேரம்' }, next: { en: 'the next day', ms: 'hari berikutnya', zh: '次日', ta: 'அடுத்த நாள்' },
  brk: { en: 'Add a break', ms: 'Tambah rehat', zh: '添加休息时段', ta: 'இடைவேளை சேர்' }, rem: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'அகற்று' },
  to: { en: 'to', ms: 'hingga', zh: '至', ta: 'முதல்' }, change: { en: 'Change', ms: 'Ubah', zh: '更改', ta: 'மாற்று' }, done: { en: 'Done', ms: 'Selesai', zh: '完成', ta: 'முடிந்தது' },
  isOpen: { en: 'Open on this day', ms: 'Buka pada hari ini', zh: '当天营业', ta: 'இந்த நாளில் திறந்திருக்கும்' },
  copy: { en: 'Use these times on every open day', ms: 'Guna waktu ini pada setiap hari buka', zh: '应用到所有营业日', ta: 'திறந்திருக்கும் எல்லா நாட்களுக்கும் பயன்படுத்து' },
  away: { en: 'Holidays and days off', ms: 'Cuti dan hari tutup', zh: '假期与休息日', ta: 'விடுமுறை நாட்கள்' },
  awayP: { en: 'You are closed on these dates, the first and the last included. Old ones disappear by themselves. LARIS does not add public holidays: they differ by state, so add the ones you take.', ms: 'Anda tutup pada tarikh ini, termasuk hari pertama dan terakhir. Yang lama hilang sendiri. LARIS tidak menambah cuti umum: ia berbeza mengikut negeri, jadi tambah yang anda ambil.', zh: '这些日期休息，包括第一天和最后一天。过期的会自动消失。LARIS 不会自动添加公共假期，因为各州不同，请自行添加。', ta: 'இந்தத் தேதிகளில் மூடியிருக்கும், முதல் மற்றும் கடைசி நாளும் சேர்த்து. பழையவை தானாக மறையும். பொது விடுமுறைகள் மாநிலத்திற்கு மாநிலம் வேறுபடுவதால் LARIS சேர்க்காது: நீங்கள் எடுப்பவற்றைச் சேர்க்கவும்.' },
  first: { en: 'First day', ms: 'Hari pertama', zh: '第一天', ta: 'முதல் நாள்' }, last: { en: 'Last day', ms: 'Hari terakhir', zh: '最后一天', ta: 'கடைசி நாள்' },
  own: { en: 'Your own message (optional)', ms: 'Mesej anda sendiri (pilihan)', zh: '自定义消息（可选）', ta: 'உங்கள் சொந்தச் செய்தி (விருப்பம்)' },
  ph: { en: 'We are closed until the last day, and will reply when we are back.', ms: 'Kami tutup hingga hari terakhir, dan akan balas apabila kembali.', zh: '我们休息至最后一天，回来后会回复您。', ta: 'கடைசி நாள் வரை மூடியிருப்போம், திரும்பியதும் பதிலளிப்போம்.' },
  add: { en: 'Add a holiday', ms: 'Tambah cuti', zh: '添加假期', ta: 'விடுமுறை சேர்' },
} satisfies Record<string, Text>

// Lunch in the middle of the day when it fits, else one more opening after the last one.
const withBreak = (d: Span[]): Span[] => {
  const [o, c] = d[d.length - 1]
  return [...d.slice(0, -1), ...(o < '13:00' && (c > '14:00' || c <= o) ? [[o, '13:00'], ['14:00', c]] as Span[] : [[o, c], [c, o]] as Span[])]
}
/** 9:00 am, the way people of this language write it. */
const clock = (v: string) => new Date(2000, 0, 1, +v.slice(0, 2), +v.slice(3)).toLocaleTimeString(locale(), { hour: 'numeric', minute: '2-digit' }).replace(/\s/g, '\u00a0')
const said = ([o, c]: Span) => (o === c ? t(S.all) : `${clock(o)} – ${clock(c)}${c < o ? ` (${t(S.next)})` : ''}`)
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }

export function OpeningHours({ v, set }: { v: Hours; set: (p: Partial<Hours>) => void }) {
  const day = (i: number, d: Span[]) => set({ week: v.week.map((x, j) => (j === i ? d : x)) })
  const off = (i: number, p: Partial<Hours['holidays'][number]>) => set({ holidays: v.holidays.map((x, j) => (j === i ? { ...x, ...p } : x)) })
  const [edit, setEdit] = useState(-1)
  return (
    <>
      <div role="radiogroup" aria-label={t(S.when)} className="grid gap-1">
        <p className="text-sm font-semibold" aria-hidden="true">{t(S.when)}</p>
        <div className="flex flex-wrap gap-x-6">{([[false, S.always], [true, S.these]] as const).map(([on, l]) => (
          <label key={l.en} className="flex min-h-11 items-center gap-2 text-sm"><input type="radio" name="oh-mode" className="size-5" checked={v.enabled === on} onChange={() => set({ enabled: on })} />{t(l)}</label>))}</div>
      </div>
      {v.enabled && <ul className="border-b border-hairline">
        {v.week.map((d, i) => {
          const name = t(DAYS[i]), open = edit === i || d.some(x => !x[0] || !x[1])  // an unfinished time stays in sight
          return (
          <li key={i} className="border-t border-hairline">
            <div className="grid min-h-12 grid-cols-[5.25rem_minmax(0,1fr)_auto] items-center gap-x-2 py-1 sm:grid-cols-[6.5rem_minmax(0,1fr)_auto] sm:gap-x-3 text-sm">
              <span className="font-semibold">{name}</span>
              <span className={d.length ? 'tabular-nums' : 'text-muted'}>{d.length ? d.filter(x => x[0] && x[1]).map((x, k) => <span key={k} className="block">{said(x)}</span>) : t(S.shut)}</span>
              <button type="button" className="link min-h-11 px-2" aria-expanded={open} onClick={() => setEdit(open ? -1 : i)}>{t(open ? S.done : S.change)}<span className="sr-only">: {name}</span></button>
            </div>
            {open && <div className="mb-3 grid gap-3 rounded-lg bg-black/5 p-3 text-sm">
              <label className="flex min-h-11 items-center gap-2"><input type="checkbox" role="switch" className="size-5" checked={d.length > 0} onChange={e => day(i, e.target.checked ? v.week.find(x => x.length) ?? [['09:00', '18:00']] : [])} />{t(S.isOpen)}</label>
              {d.map((x, k) => (
                <div key={k} className="grid items-end gap-2 sm:max-w-md sm:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)_2.75rem]">
                  {([S.opens, S.closes] as const).map((l, n) => [
                    n > 0 && <span key="to" className="hidden min-h-11 items-center text-muted sm:flex" aria-hidden="true">{t(S.to)}</span>,
                    <label key={l.en} className="grid gap-1 font-semibold">{t(l)}<input type="time" required className="input min-h-11 w-full min-w-0 !px-2 font-normal" aria-label={`${name}, ${t(l)}${d.length > 1 ? ` (${k + 1})` : ''}`} value={x[n]} onChange={e => day(i, d.map((y, j) => (j === k ? (n ? [y[0], e.target.value] : [e.target.value, y[1]]) : y)))} /></label>])}
                  {k > 0 && <button type="button" className="btn min-h-11 justify-self-start sm:!px-0" aria-label={`${t(S.rem)}: ${name} ${x[0]} ${x[1]}`} onClick={() => day(i, d.filter((_, j) => j !== k))}><Icon name="close" className="size-4" /><span className="sm:sr-only">{t(S.rem)}</span></button>}
                </div>))}
              {d.length > 0 && <div className="flex flex-wrap gap-2">
                {d.length < 3 && d.every(x => x[0] && x[1] && x[0] !== x[1]) && <button type="button" className="btn min-h-11" onClick={() => day(i, withBreak(d))}>{t(S.brk)}</button>}
                <button type="button" className="btn min-h-11" onClick={() => { set({ week: v.week.map(y => (y.length ? d : y)) }); setEdit(-1) }}>{t(S.copy)}</button>
              </div>}
            </div>}
          </li>)})}
      </ul>}
      <div role="group" aria-labelledby="oh-away-h" className="grid gap-3"><h3 id="oh-away-h" className="text-sm font-semibold">{t(S.away)}</h3>
        <Hint id="oh-away">{t(S.awayP)}</Hint>
        {v.holidays.map((h, i) => (
          <div key={i} className="grid gap-2 border-t border-hairline pt-3">
            <div className="flex flex-wrap items-end gap-3">
              <label className="grid gap-1 text-sm font-semibold">{t(S.first)}<input type="date" required className="input min-h-11 font-normal" value={h.from} onChange={e => off(i, { from: e.target.value, ...(h.to < e.target.value ? { to: e.target.value } : {}) })} /></label>
              <label className="grid gap-1 text-sm font-semibold">{t(S.last)}<input type="date" required min={h.from} className="input min-h-11 font-normal" value={h.to} onChange={e => off(i, { to: e.target.value })} /></label>
              <button type="button" className="btn min-h-11" onClick={() => set({ holidays: v.holidays.filter((_, j) => j !== i) })}>{t(S.rem)}<span className="sr-only"> {h.from}</span></button>
            </div>
            <label className="grid gap-1 text-sm font-semibold">{t(S.own)}<input className="input min-h-11 w-full font-normal" maxLength={300} placeholder={t(S.ph)} value={h.message} onChange={e => off(i, { message: e.target.value })} /></label>
          </div>))}
        {v.holidays.length < 30 && <div><button type="button" className="btn min-h-11" onClick={() => set({ holidays: [...v.holidays, { from: today(), to: today(), message: '' }] })}>{t(S.add)}</button></div>}
      </div>
    </>
  )
}
