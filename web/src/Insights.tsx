import { MOCK } from './api'
import { Async, PageHeader, useFetch } from './ui'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Performance (src/api/insights.py): figures worked out from the records by fixed rules. Each section asks the server, which checks the permission again.
const S = {
  title: { en: 'Performance', ms: 'Prestasi', zh: '经营表现', ta: 'செயல்திறன்' },
  desc: { en: 'Worked out from your records by fixed rules.', ms: 'Dikira daripada rekod anda dengan peraturan tetap.', zh: '按固定规则从您的记录计算。', ta: 'உங்கள் பதிவுகளிலிருந்து நிலையான விதிகளால் கணக்கிடப்பட்டது.' },
  demo: { en: 'Not available in the demo.', ms: 'Tiada dalam demo.', zh: '演示版不提供。', ta: 'டெமோவில் இல்லை.' },
  staff: { en: 'Staff, last 30 days', ms: 'Kakitangan, 30 hari lepas', zh: '员工（最近 30 天）', ta: 'ஊழியர்கள், கடந்த 30 நாள்' },
  person: { en: 'Person', ms: 'Orang', zh: '人员', ta: 'நபர்' }, done: { en: 'Jobs done', ms: 'Kerja siap', zh: '完成工作', ta: 'முடித்த வேலை' },
  onTime: { en: 'On time', ms: 'Tepat masa', zh: '按时', ta: 'நேரத்தில்' }, open: { en: 'Open', ms: 'Belum siap', zh: '未完成', ta: 'நிலுவை' }, overdue: { en: 'Overdue', ms: 'Lewat', zh: '逾期', ta: 'தாமதம்' },
} satisfies Record<string, Text>

export function Table({ label, head, rows }: { label: string; head: string[]; rows: React.ReactNode[][] }) {
  return (
    <div className="overflow-x-auto"><table className="w-full text-sm tabular-nums" aria-label={label}>
      <thead><tr>{head.map(h => <th key={h} scope="col" className="p-1 text-left">{h}</th>)}</tr></thead>
      <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className="p-1">{c}</td>)}</tr>)}</tbody>
    </table></div>
  )
}

function Staff() {
  const s = useFetch<{ people: { id: string; name: string; done: number; done_with_due: number; on_time: number; open: number; overdue: number }[] }>('/insights/staff')
  return (
    <section className="card mb-4 grid gap-3" aria-label={t(S.staff)}>
      <h2 className="text-lg font-semibold">{t(S.staff)}</h2>
      <Async s={s} shape="table">{s.data && <Table label={t(S.staff)} head={[t(S.person), t(S.done), t(S.onTime), t(S.open), t(S.overdue)]}
        rows={s.data.people.map(p => [p.name, p.done, p.done_with_due ? `${p.on_time}/${p.done_with_due}` : '-', p.open, p.overdue])} />}</Async>
    </section>
  )
}

export function InsightsView({ owner }: { owner: boolean }) {
  useLang()
  return (
    <>
      <PageHeader title={t(S.title)} description={t(S.desc)} />
      {MOCK ? <p className="card text-muted">{t(S.demo)}</p> : <>
        {owner && <Staff />}
      </>}
    </>
  )
}
