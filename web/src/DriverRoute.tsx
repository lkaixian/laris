import { api } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The in-house driver's route (src/api/delivery.py): stops in a hand-set order. The map links are plain addresses, no maps API or key.
const S = {
  h: { en: 'Delivery route', ms: 'Laluan penghantaran', zh: '送货路线', ta: 'விநியோகப் பாதை' },
  hint: { en: 'Delivery orders waiting to be signed. Move stops into the order you will drive.', ms: 'Pesanan hantar yang belum ditandatangani. Susun hentian mengikut turutan pemanduan.', zh: '尚未签收的送货单。请按行车顺序排列。', ta: 'இன்னும் கையெழுத்தாகாத விநியோக ஆர்டர்கள். ஓட்டும் வரிசையில் நிறுத்தங்களை அடுக்குங்கள்.' },
  up: { en: 'Move up', ms: 'Naik', zh: '上移', ta: 'மேலே' }, down: { en: 'Move down', ms: 'Turun', zh: '下移', ta: 'கீழே' },
  map: { en: 'Open in maps', ms: 'Buka dalam peta', zh: '在地图中打开', ta: 'வரைபடத்தில் திற' }, whole: { en: 'Open the whole route (first 10 stops)', ms: 'Buka seluruh laluan (10 hentian pertama)', zh: '打开整条路线（前 10 站）', ta: 'முழுப் பாதையைத் திற (முதல் 10 நிறுத்தங்கள்)' },
  noAddress: { en: 'No address saved on this customer.', ms: 'Tiada alamat disimpan untuk pelanggan ini.', zh: '此客户未保存地址。', ta: 'இந்த வாடிக்கையாளருக்கு முகவரி இல்லை.' },
} satisfies Record<string, Text>

interface Stop { job_id: string; label: string; customer: string | null; phone: string | null; address: string | null; delivery_orders: string }
const q = encodeURIComponent

function wholeRoute(stops: Stop[]) {
  const a = stops.flatMap(s => (s.address ? [s.address] : [])).slice(0, 10)
  return a.length < 2 ? null : `https://www.google.com/maps/dir/?api=1&destination=${q(a[a.length - 1])}&waypoints=${q(a.slice(0, -1).join('|'))}`
}

export function DriverRoute() {
  useLang()
  const s = useFetch<Stop[]>('/route')
  const toast = useToast()
  const stops = s.data ?? []
  if (s.data && !stops.length) return null
  const move = (i: number, by: number) => {
    const ids = stops.map(x => x.job_id)
    ;[ids[i], ids[i + by]] = [ids[i + by], ids[i]]
    void api('PUT', '/route', { job_ids: ids }).then(s.reload).catch(e => toast.error(msg(e)))
  }
  const all = wholeRoute(stops)
  return (
    <section className="card mb-4 grid gap-2" aria-label={t(S.h)}>
      <h2 className="text-lg font-semibold">{t(S.h)}</h2><p className="text-muted text-sm">{t(S.hint)}</p>
      <Async s={s}>
        {all && <div><a className="btn" href={all} target="_blank" rel="noreferrer">{t(S.whole)}</a></div>}
        <ol className="grid gap-3">{stops.map((x, i) => <li key={x.job_id} className="flex flex-wrap items-center gap-2 text-sm">
          <span className="min-w-0 flex-1 basis-60"><b>{i + 1}. {x.customer ?? x.label}</b> · {x.delivery_orders}{x.phone && <> · {x.phone}</>}<br /><span className="text-muted">{x.address ?? t(S.noAddress)}</span></span>
          {x.address && <a className="btn btn-sm" href={`https://www.google.com/maps/search/?api=1&query=${q(x.address)}`} target="_blank" rel="noreferrer">{t(S.map)}</a>}
          <button type="button" className="btn btn-sm" aria-label={`${t(S.up)} ${i + 1}`} disabled={i === 0} onClick={() => move(i, -1)}>↑</button>
          <button type="button" className="btn btn-sm" aria-label={`${t(S.down)} ${i + 1}`} disabled={i === stops.length - 1} onClick={() => move(i, 1)}>↓</button>
        </li>)}</ol>
      </Async>
    </section>
  )
}
