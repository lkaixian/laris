import { api } from './api'
import { useEffect } from 'react'
import { can } from './api'
import { Async, PageSetup, msg, useFetch } from './ui'
import { fill } from './Finance'
import { waNumber } from './shopLogic'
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
  stops: { en: '{0} to deliver', ms: '{0} untuk dihantar', zh: '{0} 个待送', ta: '{0} வழங்க வேண்டும்' },
  call: { en: 'Call', ms: 'Telefon', zh: '致电', ta: 'அழை' },
  onWay: { en: 'WhatsApp: on the way', ms: 'WhatsApp: dalam perjalanan', zh: 'WhatsApp：已在路上', ta: 'WhatsApp: வந்துகொண்டிருக்கிறோம்' },
  onWayText: { en: 'Hi {0}, your order {1} is on the way.', ms: 'Salam {0}, pesanan anda {1} dalam perjalanan.', zh: '{0} 您好，您的订单 {1} 正在送货途中。', ta: 'வணக்கம் {0}, உங்கள் ஆர்டர் {1} வந்துகொண்டிருக்கிறது.' },
  sign: { en: 'Customer signs here: {0}', ms: 'Pelanggan tandatangan di sini: {0}', zh: '客户在此签收：{0}', ta: 'வாடிக்கையாளர் இங்கே கையெழுத்திட: {0}' },
  popup: { en: 'The browser blocked the new tab. Allow pop-ups for this site and try again.', ms: 'Pelayar menyekat tab baharu. Benarkan tetingkap timbul untuk laman ini dan cuba lagi.', zh: '浏览器阻止了新标签页。请允许此网站弹出窗口后重试。', ta: 'உலாவி புதிய தாவலைத் தடுத்தது. இந்தத் தளத்திற்கு பாப்-அப்களை அனுமதித்து மீண்டும் முயற்சிக்கவும்.' },
} satisfies Record<string, Text>

interface Stop { job_id: string; label: string; customer: string | null; phone: string | null; address: string | null; delivery_orders: string; docs?: { id: string; doc_no: string }[] }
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
  const { reload } = s
  useEffect(() => { const f = () => reload(); addEventListener('focus', f); return () => removeEventListener('focus', f) }, [reload])
  if (s.data && !stops.length) return null
  const move = (i: number, by: number) => {
    const ids = stops.map(x => x.job_id)
    ;[ids[i], ids[i + by]] = [ids[i + by], ids[i]]
    void api('PUT', '/route', { job_ids: ids }).then(s.reload).catch(e => toast.error(msg(e)))
  }
  // The sign page opens in its own tab, on the phone the driver hands over. Coming back here refreshes the list.
  const sign = async (id: string) => {
    const w = window.open('', '_blank')  // inside the click, or the browser blocks it
    try {
      if (!w) throw new Error(t(S.popup))
      const { url } = await api<{ url: string }>('POST', `/deal-docs/${id}/delivery-link`)
      w.opener = null; w.location.href = `${location.origin}${location.pathname}#/d/${url.split('/').pop()}`
    } catch (e) { w?.close(); toast.error(msg(e)) }
  }
  const all = wholeRoute(stops)
  return (
    <div className="mb-4"><PageSetup title={t(S.h)} hint={fill(S.stops, String(stops.length))} icon="jobs" open={!can('record_payments')}>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <Async s={s}>
        {all && <div><a className="btn" href={all} target="_blank" rel="noreferrer">{t(S.whole)}</a></div>}
        <ol className="grid">{stops.map((x, i) => <li key={x.job_id} className="grid gap-2 border-t border-soft py-3 text-sm">
          <div className="flex items-start gap-2">
            <p className="min-w-0 flex-1"><b>{i + 1}. {x.customer ?? x.label}</b><span className="block break-words text-muted">{x.address ?? t(S.noAddress)}</span></p>
            <button type="button" className="btn size-11 shrink-0 p-0" aria-label={`${t(S.up)} ${i + 1}`} disabled={i === 0} onClick={() => move(i, -1)}>↑</button>
            <button type="button" className="btn size-11 shrink-0 p-0" aria-label={`${t(S.down)} ${i + 1}`} disabled={i === stops.length - 1} onClick={() => move(i, 1)}>↓</button>
          </div>
          <div className="flex flex-wrap gap-2">
            {x.address && <a className="btn" href={`https://www.google.com/maps/search/?api=1&query=${q(x.address)}`} target="_blank" rel="noreferrer">{t(S.map)}</a>}
            {x.phone && /\d{7}/.test(x.phone.replace(/\D/g, '')) && <>
              <a className="btn" href={`tel:${x.phone.replace(/[^\d+]/g, '')}`}>{t(S.call)}</a>
              <a className="btn" href={`https://wa.me/${waNumber(x.phone)}?text=${q(fill(S.onWayText, x.customer ?? '', x.label))}`} target="_blank" rel="noreferrer">{t(S.onWay)}</a></>}
            {x.docs?.map(d => <button key={d.id} type="button" className="btn btn-primary" onClick={() => void sign(d.id)}>{fill(S.sign, d.doc_no)}</button>)}
          </div>
        </li>)}</ol>
      </Async>
    </PageSetup></div>
  )
}
