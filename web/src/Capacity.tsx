import { useState } from 'react'
import { api } from './api'
import { Async, PageHeader, msg, useFetch, EmptyState, PageSetup } from './ui'
import { useToast } from './Toast'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// Seven days of machine and staff hours (src/api/production.py). The server refuses a booking past a day's hours.
const S = {
  desc: { en: 'Which machine and person is booked on which day.', ms: 'Mesin dan orang mana ditempah pada hari mana.', zh: '哪台机器和哪个人在哪天有安排。', ta: 'எந்த இயந்திரம், எந்த நபர் எந்த நாளில் பதிவு செய்யப்பட்டுள்ளனர்.' },
  empty: { en: 'No machine or person to plan yet', ms: 'Belum ada mesin atau orang untuk dirancang', zh: '还没有可安排的机器或人员', ta: 'திட்டமிட இயந்திரம் அல்லது நபர் இன்னும் இல்லை' },
  title: { en: 'Bookings', ms: 'Tempahan', zh: '预约排班', ta: 'முன்பதிவுகள்' },
  howT: { en: 'How bookings work', ms: 'Cara tempahan berfungsi', zh: '排班怎么用', ta: 'முன்பதிவு எப்படி வேலை செய்கிறது' },
  how1: { en: 'Add each machine or person, with the hours they work in a day.', ms: 'Tambah setiap mesin atau orang, dengan jam bekerja sehari.', zh: '添加每台机器或每位人员及其每天工时。', ta: 'ஒவ்வொரு இயந்திரத்தையும் அல்லது நபரையும், ஒரு நாளில் வேலை செய்யும் மணிநேரத்துடன் சேர்க்கவும்.' },
  how2: { en: 'Book hours for an order on a day. A day cannot be booked past its hours.', ms: 'Tempah jam untuk pesanan pada sesuatu hari. Jam tidak boleh melebihi had sehari.', zh: '为订单按天预约工时，每天不能超过上限。', ta: 'ஒரு ஆர்டருக்கு ஒரு நாளில் மணிநேரத்தை முன்பதிவு செய்யவும். ஒரு நாளின் மணிநேரத்தைத் தாண்டி முன்பதிவு செய்ய முடியாது.' },
  how3: { en: 'Read the week across to see who is full and who is free. Press a booking to remove it.', ms: 'Lihat seminggu untuk tahu siapa penuh dan siapa lapang. Tekan tempahan untuk membuangnya.', zh: '按周查看谁已排满、谁有空。点击预约即可删除。', ta: 'யார் நிரம்பியுள்ளார், யார் காலியாக உள்ளார் என வாரம் முழுவதும் பார்க்கவும். ஒரு முன்பதிவை நீக்க அதை அழுத்தவும்.' },
  earlier: { en: 'Earlier week', ms: 'Minggu sebelumnya', zh: '上一周', ta: 'முந்தைய வாரம்' }, later: { en: 'Next week', ms: 'Minggu depan', zh: '下一周', ta: 'அடுத்த வாரம்' },
  who: { en: 'Machine or person', ms: 'Mesin atau orang', zh: '机器或人员', ta: 'இயந்திரம் அல்லது நபர்' }, none: { en: 'Add a machine or a person to start planning.', ms: 'Tambah mesin atau orang untuk mula merancang.', zh: '添加机器或人员后即可排班。', ta: 'திட்டமிட இயந்திரம் அல்லது நபரைச் சேர்க்கவும்.' },
  book: { en: 'Book time', ms: 'Tempah masa', zh: '排工', ta: 'நேரம் ஒதுக்கு' }, job: { en: 'Order', ms: 'Pesanan', zh: '订单', ta: 'ஆர்டர்' },
  day: { en: 'Day', ms: 'Hari', zh: '日期', ta: 'நாள்' }, hours: { en: 'Hours', ms: 'Jam', zh: '小时', ta: 'மணி நேரம்' },
  due: { en: 'due', ms: 'perlu siap', zh: '到期', ta: 'காலக்கெடு' },
  add: { en: 'Add machine or person', ms: 'Tambah mesin atau orang', zh: '添加机器或人员', ta: 'இயந்திரம் அல்லது நபர் சேர்' }, name: { en: 'Name', ms: 'Nama', zh: '名称', ta: 'பெயர்' },
  kind: { en: 'Type', ms: 'Jenis', zh: '类型', ta: 'வகை' }, machine: { en: 'Machine', ms: 'Mesin', zh: '机器', ta: 'இயந்திரம்' }, staff: { en: 'Staff', ms: 'Kakitangan', zh: '员工', ta: 'ஊழியர்' },
  perDay: { en: 'Hours a day', ms: 'Jam sehari', zh: '每天小时数', ta: 'ஒரு நாளுக்கு மணி' }, save: { en: 'Add', ms: 'Tambah', zh: '添加', ta: 'சேர்' },
  remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' },
} satisfies Record<string, Text>

interface Plan {
  days: string[]
  resources: { id: string; name: string; kind: 'machine' | 'staff'; hours_per_day: string }[]
  bookings: { id: string; resource_id: string; day: string; hours: string; job: string }[]
  jobs: { id: string; label: string; due_on: string | null }[]
}
const shift = (day: string, n: number) => new Date(Date.parse(day) + n * 86_400_000).toISOString().slice(0, 10)

export function CapacityView({ owner }: { owner: boolean }) {
  useLang()
  const [start, setStart] = useState('')
  const s = useFetch<Plan>('/capacity' + (start ? `?start=${start}` : ''))
  const toast = useToast()
  const go = (p: Promise<unknown>) => p.then(s.reload).catch(e => toast.error(msg(e)))
  const [b, setB] = useState({ resource_id: '', job_id: '', day: '', hours: '' })
  const [r, setR] = useState({ name: '', kind: 'machine', hours_per_day: '8' })
  const d = s.data
  const label = (day: string) => new Date(day + 'T00:00:00').toLocaleDateString(locale(), { weekday: 'short', day: 'numeric', month: 'short' })
  return (
    <>
      <PageHeader title={t(S.title)} description={t(S.desc)} />
      <Async s={s}>{d && <>
        {d.resources.length > 0 && <div className="mb-3 flex gap-2"><button type="button" className="btn" onClick={() => setStart(shift(d.days[0], -7))}>{t(S.earlier)}</button><button type="button" className="btn" onClick={() => setStart(shift(d.days[0], 7))}>{t(S.later)}</button></div>}
        {d.resources.length === 0 ? <EmptyState title={t(S.empty)} hint={t(S.none)} /> :
          <div className="card mb-4 overflow-x-auto"><table className="w-full text-sm"><thead><tr className="text-left"><th className="pr-3">{t(S.who)}</th>{d.days.map(x => <th key={x} className="min-w-24 pr-2">{label(x)}</th>)}</tr></thead>
            <tbody>{d.resources.map(x => <tr key={x.id} className="border-t align-top">
              <th className="py-2 pr-3 text-left"><span className="block">{x.name}</span><span className="text-muted font-normal">{t(S[x.kind])}, {Number(x.hours_per_day)} h</span>
                {owner && <button type="button" className="btn mt-1" aria-label={`${t(S.remove)} ${x.name}`} onClick={() => void go(api('DELETE', `/capacity/resources/${x.id}`))}>{t(S.remove)}</button>}</th>
              {d.days.map(day => {
                const mine = d.bookings.filter(k => k.resource_id === x.id && k.day === day)
                const used = mine.reduce((a, k) => a + Number(k.hours), 0)
                return <td key={day} className="py-2 pr-2"><span className={`tabular-nums ${used >= Number(x.hours_per_day) ? 'font-semibold' : 'text-muted'}`}>{used}/{Number(x.hours_per_day)}</span>
                  {mine.map(k => <button key={k.id} type="button" className="badge mt-1 block" title={t(S.remove)} aria-label={`${t(S.remove)} ${k.job} ${label(day)}`} onClick={() => void go(api('DELETE', `/capacity/bookings/${k.id}`))}>{k.job} · {Number(k.hours)} h ×</button>)}</td>
              })}
            </tr>)}</tbody></table></div>}
        {d.resources.length > 0 && <form className="card mb-4 flex flex-wrap items-end gap-2" aria-label={t(S.book)} onSubmit={e => { e.preventDefault(); void go(api('POST', '/capacity/bookings', b).then(() => setB({ ...b, hours: '' }))) }}>
          <label className="grid gap-1 text-sm"><span>{t(S.who)}</span><select className="input" required value={b.resource_id} onChange={e => setB({ ...b, resource_id: e.target.value })}><option value="">-</option>{d.resources.map(x => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
          <label className="grid gap-1 text-sm"><span>{t(S.job)}</span><select className="input" required value={b.job_id} onChange={e => setB({ ...b, job_id: e.target.value })}><option value="">-</option>{d.jobs.map(x => <option key={x.id} value={x.id}>{x.label}{x.due_on ? ` (${t(S.due)} ${x.due_on})` : ''}</option>)}</select></label>
          <label className="grid gap-1 text-sm"><span>{t(S.day)}</span><input className="input" type="date" required value={b.day} onChange={e => setB({ ...b, day: e.target.value })} /></label>
          <label className="grid gap-1 text-sm"><span>{t(S.hours)}</span><input className="input w-24" type="number" required min={0.25} max={24} step={0.25} value={b.hours} onChange={e => setB({ ...b, hours: e.target.value })} /></label>
          <button type="submit" className="btn">{t(S.book)}</button>
        </form>}
      </>}</Async>
      {d && <PageSetup key={String(d.resources.length === 0)} title={t(S.add)} icon="plus" open={d.resources.length === 0}><form className="flex flex-wrap items-end gap-2" aria-label={t(S.add)} onSubmit={e => { e.preventDefault(); void go(api('POST', '/capacity/resources', r).then(() => setR({ ...r, name: '' }))) }}>
        <label className="grid gap-1 text-sm"><span>{t(S.name)}</span><input className="input" required maxLength={60} value={r.name} onChange={e => setR({ ...r, name: e.target.value })} /></label>
        <label className="grid gap-1 text-sm"><span>{t(S.kind)}</span><select className="input" value={r.kind} onChange={e => setR({ ...r, kind: e.target.value })}><option value="machine">{t(S.machine)}</option><option value="staff">{t(S.staff)}</option></select></label>
        <label className="grid gap-1 text-sm"><span>{t(S.perDay)}</span><input className="input w-24" type="number" required min={0.25} max={24} step={0.25} value={r.hours_per_day} onChange={e => setR({ ...r, hours_per_day: e.target.value })} /></label>
        <button type="submit" className="btn">{t(S.save)}</button>
      </form></PageSetup>}
      <PageSetup title={t(S.howT)} icon="info"><ol className="grid list-decimal gap-1 pl-5 text-sm">{[S.how1, S.how2, S.how3].map(x => <li key={x.en}>{t(x)}</li>)}</ol></PageSetup>
    </>
  )
}
