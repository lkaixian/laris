import type { BotSettingsView } from './api'
import { Icon } from './icons'
import { t } from './i18n'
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
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` }

export function OpeningHours({ v, set }: { v: Hours; set: (p: Partial<Hours>) => void }) {
  const day = (i: number, d: Span[]) => set({ week: v.week.map((x, j) => (j === i ? d : x)) })
  const off = (i: number, p: Partial<Hours['holidays'][number]>) => set({ holidays: v.holidays.map((x, j) => (j === i ? { ...x, ...p } : x)) })
  const firstOpen = v.week.findIndex(d => d.length)
  return (
    <>
      <fieldset><legend className="text-sm font-semibold">{t(S.when)}</legend>
        {([[false, S.always], [true, S.these]] as const).map(([on, l]) => (
          <label key={l.en} className="flex min-h-11 items-center gap-2 text-sm"><input type="radio" name="oh-mode" className="size-5" checked={v.enabled === on} onChange={() => set({ enabled: on })} />{t(l)}</label>))}
      </fieldset>
      {v.enabled && <ul>
        {v.week.map((d, i) => (
          <li key={i} className="grid gap-x-4 border-t border-hairline py-1.5 sm:grid-cols-[8.5rem_minmax(0,1fr)]">
            <label className="flex min-h-11 items-center gap-2 self-start text-sm font-semibold"><input type="checkbox" className="size-5" checked={d.length > 0} onChange={e => day(i, e.target.checked ? v.week[firstOpen] ?? [['09:00', '18:00']] : [])} />{t(DAYS[i])}</label>
            {!d.length ? <p className="flex min-h-11 items-center text-sm text-muted max-sm:hidden">{t(S.shut)}</p> : <div className="grid gap-1.5">
              {d.map((x, k) => (
                <div key={k} className="flex flex-wrap items-center gap-2 text-sm">
                  {([S.opens, S.closes] as const).map((l, n) => (
                    <input key={l.en} type="time" required className="input min-h-11 w-32 !px-2" aria-label={`${t(DAYS[i])}, ${t(l)}${d.length > 1 ? ` (${k + 1})` : ''}`} value={x[n]} onChange={e => day(i, d.map((y, j) => (j === k ? (n ? [y[0], e.target.value] : [e.target.value, y[1]]) : y)))} />))}
                  {x[0] && x[1] && x[1] <= x[0] && <span className="text-muted">{t(x[0] === x[1] ? S.all : S.next)}</span>}
                  {k > 0 && <button type="button" className="btn min-h-11" aria-label={`${t(S.rem)}: ${t(DAYS[i])} ${x[0]} ${x[1]}`} onClick={() => day(i, d.filter((_, j) => j !== k))}><Icon name="close" className="size-4" /></button>}
                  {k === d.length - 1 && d.length < 3 && x[0] !== x[1] && <button type="button" className="link min-h-11" onClick={() => day(i, withBreak(d))}>{t(S.brk)}<span className="sr-only">: {t(DAYS[i])}</span></button>}
                </div>))}
              {i === firstOpen && <button type="button" className="link min-h-11 justify-self-start text-sm" onClick={() => set({ week: v.week.map(y => (y.length ? d : y)) })}>{t(S.copy)}</button>}
            </div>}
          </li>))}
      </ul>}
      <fieldset className="grid gap-3"><legend className="text-sm font-semibold">{t(S.away)}</legend>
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
      </fieldset>
    </>
  )
}
