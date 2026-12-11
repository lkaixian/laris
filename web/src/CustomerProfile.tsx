import { MOCK, can, getRole } from './api'
import { CustomerPricing } from './CustomerPricing'
import { rm, useFetch } from './ui'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// One customer's history in figures (GET /contacts/{id}/profile). Payment behaviour is only sent to people who may record payments.
const S = {
  h: { en: 'Customer profile', ms: 'Profil pelanggan', zh: '客户档案', ta: 'வாடிக்கையாளர் விவரம்' },
  orders: { en: 'Orders', ms: 'Pesanan', zh: '订单数', ta: 'ஆர்டர்கள்' }, value: { en: 'Sales value', ms: 'Nilai jualan', zh: '销售额', ta: 'விற்பனை மதிப்பு' },
  every: { en: 'Orders about every', ms: 'Memesan kira-kira setiap', zh: '大约下单间隔', ta: 'சராசரி ஆர்டர் இடைவெளி' }, since: { en: 'Since last order', ms: 'Sejak pesanan terakhir', zh: '距上次订单', ta: 'கடைசி ஆர்டரிலிருந்து' },
  days: { en: '{0} days', ms: '{0} hari', zh: '{0} 天', ta: '{0} நாள்' }, owed: { en: 'Still owing', ms: 'Masih terhutang', zh: '未付款', ta: 'நிலுவை' },
  late: { en: 'Invoices paid late or overdue', ms: 'Invois lewat dibayar atau tertunggak', zh: '迟付或逾期发票', ta: 'தாமதமான இன்வாய்ஸ்கள்' },
  avgLate: { en: 'Average lateness', ms: 'Purata kelewatan', zh: '平均逾期', ta: 'சராசரி தாமதம்' },
  upsell: { en: 'Others who order the same also order', ms: 'Pelanggan lain dengan pesanan sama turut memesan', zh: '订购相同产品的客户还订购', ta: 'இதேபோல் ஆர்டர் செய்பவர்கள் இவற்றையும் வாங்குகிறார்கள்' },
} satisfies Record<string, Text>
interface Profile { orders: number; value: string; days_between: number | null; days_since_last: number | null; payments?: { outstanding: string; late: number; with_due_date: number; avg_days_late: number } }

export function CustomerProfile({ id }: { id: string }) {
  useLang()
  const s = useFetch<Profile>(`/contacts/${id}/profile`)
  const u = useFetch<{ item: string }[]>(`/contacts/${id}/upsell`)
  const d = s.data
  if (MOCK || !can('manage_contacts') || !d) return null
  const days = (n: number | null) => n === null ? '-' : t(S.days).replace('{0}', String(n))
  const rows: [Text, React.ReactNode][] = [[S.orders, d.orders], [S.value, rm(d.value)], [S.every, days(d.days_between)], [S.since, days(d.days_since_last)]]
  if (d.payments) rows.push([S.owed, rm(d.payments.outstanding)], [S.late, `${d.payments.late}/${d.payments.with_due_date}`], [S.avgLate, days(d.payments.avg_days_late)])
  return (
    <section className="card mt-3" aria-label={t(S.h)}>
      <h2 className="mb-2 text-md font-semibold">{t(S.h)}</h2>
      <dl className="grid gap-3 sm:grid-cols-4">{rows.map(([k, v]) => <div key={k.en}><dt className="text-sm text-muted">{t(k)}</dt><dd className="tabular-nums">{v}</dd></div>)}</dl>
      {!!u.data?.length && <p className="mt-3 text-sm">{t(S.upsell)}: {u.data.map(x => x.item).join(', ')}</p>}
      {getRole() === 'owner' && <CustomerPricing id={id} />}
    </section>
  )
}
