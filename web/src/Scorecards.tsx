import { Async, useFetch } from './ui'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Supplier scorecards worked out from purchase orders, goods received and price history (GET /api/suppliers/scorecards). Nothing here is typed in.
const S = {
  h: { en: 'Scorecards from your own records', ms: 'Kad skor daripada rekod anda', zh: '根据记录得出的供应商评分', ta: 'உங்கள் பதிவுகளிலிருந்து மதிப்பெண் அட்டைகள்' },
  none: { en: 'No purchase orders, deliveries or price changes to score yet.', ms: 'Belum ada pesanan belian, penghantaran atau perubahan harga untuk dinilai.', zh: '还没有可评分的采购订单、到货或价格变动。', ta: 'மதிப்பிட இன்னும் கொள்முதல் ஆர்டர், வரவு அல்லது விலை மாற்றம் இல்லை.' },
  supplier: { en: 'Supplier', ms: 'Pembekal', zh: '供应商', ta: 'சப்ளையர்' },
  onTime: { en: 'On time', ms: 'Tepat masa', zh: '准时', ta: 'சரியான நேரத்தில்' },
  changes: { en: 'Price changes (12 months)', ms: 'Perubahan harga (12 bulan)', zh: '价格变动（12 个月）', ta: 'விலை மாற்றங்கள் (12 மாதம்)' },
  defects: { en: 'Delivered lines with damage', ms: 'Baris dihantar yang rosak', zh: '到货中有损坏的行', ta: 'சேதமடைந்த வரவு வரிகள்' },
  how: { en: 'On time: orders with an expected date that arrived complete by it. An order still open after that date counts as late.', ms: 'Tepat masa: pesanan bertarikh jangkaan yang tiba lengkap sebelum atau pada tarikh itu. Pesanan yang masih belum selesai selepasnya dikira lewat.', zh: '准时：有预计日期并在该日期前全部到齐的订单。过期未到齐的订单算作迟到。', ta: 'சரியான நேரம்: எதிர்பார்த்த தேதிக்குள் முழுமையாக வந்த ஆர்டர்கள். அதன் பின்னும் நிலுவையில் உள்ளவை தாமதம்.' },
} satisfies Record<string, Text>

interface Card { id: string; name: string; orders: number; on_time: number; on_time_pct: number | null; price_changes: number; price_change_pct: number | null; lines: number; defective_lines: number }

export function Scorecards() {
  useLang()
  const s = useFetch<Card[]>('/suppliers/scorecards')
  return (
    <section className="card mt-4 grid gap-2" aria-label={t(S.h)}>
      <h2 className="text-lg font-semibold">{t(S.h)}</h2>
      <Async s={s}>{s.data && (s.data.length === 0 ? <p className="text-muted">{t(S.none)}</p> : <>
        <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr className="text-left">{[S.supplier, S.onTime, S.changes, S.defects].map(h => <th key={h.en} className="pr-3">{t(h)}</th>)}</tr></thead>
          <tbody>{s.data.map(c => <tr key={c.id} className="border-t"><td className="py-1 pr-3"><a className="underline" href={`#/supplier/${c.id}`}>{c.name}</a></td>
            <td className="pr-3 tabular-nums">{c.on_time_pct == null ? '-' : `${c.on_time_pct}% (${c.on_time}/${c.orders})`}</td>
            <td className="pr-3 tabular-nums">{c.price_changes}{c.price_change_pct != null && ` (${c.price_change_pct > 0 ? '+' : ''}${c.price_change_pct}%)`}</td>
            <td className="tabular-nums">{c.lines ? `${c.defective_lines}/${c.lines}` : '-'}</td></tr>)}</tbody></table></div>
        <p className="text-muted text-xs">{t(S.how)}</p>
      </>)}</Async>
    </section>
  )
}
