import { useState } from 'react'
import { MOCK, api, can, download } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// Extra cards on an order page (src/api/ops.py): team comments.
const S = {
  comments: { en: 'Team comments', ms: 'Komen pasukan', zh: '团队备注', ta: 'குழு கருத்துகள்' },
  materials: { en: 'Materials from stock', ms: 'Bahan daripada stok', zh: '库存用料', ta: 'இருப்பிலிருந்து பொருட்கள்' },
  held: { en: 'Reserved', ms: 'Ditempah', zh: '已预留', ta: 'ஒதுக்கப்பட்டது' }, used: { en: 'Taken from stock', ms: 'Dikeluarkan', zh: '已领料', ta: 'எடுக்கப்பட்டது' },
  released: { en: 'Released', ms: 'Dilepaskan', zh: '已释放', ta: 'விடுவிக்கப்பட்டது' }, short: { en: 'Short', ms: 'Kurang', zh: '缺料', ta: 'பற்றாக்குறை' },
  write: { en: 'Add a comment', ms: 'Tambah komen', zh: '添加备注', ta: 'கருத்து சேர்' }, add: { en: 'Add', ms: 'Tambah', zh: '添加', ta: 'சேர்' },
} satisfies Record<string, Text>

export function JobComments({ jobId }: { jobId: string }) {
  useLang()
  const s = useFetch<{ id: string; body: string; by: string | null; created_at: string }[]>(`/jobs/${jobId}/comments`)
  const toast = useToast()
  const [body, setBody] = useState('')
  if (MOCK) return null
  return (
    <section className="card mb-4 grid gap-2" aria-label={t(S.comments)}>
      <h2 className="text-lg font-semibold">{t(S.comments)}</h2>
      <Async s={s} empty={false}><ul className="grid gap-2 text-sm">{s.data?.map(c => <li key={c.id}><span className="font-semibold">{c.by}</span> <span className="text-muted">{new Date(c.created_at).toLocaleString(locale())}</span><p className="whitespace-pre-wrap">{c.body}</p></li>)}</ul></Async>
      {can('manage_contacts') && <form className="flex gap-2" onSubmit={e => { e.preventDefault(); void api('POST', `/jobs/${jobId}/comments`, { body }).then(() => { setBody(''); s.reload() }).catch(x => toast.error(msg(x))) }}>
        <input className="input min-w-0 flex-1" required maxLength={1000} aria-label={t(S.write)} placeholder={t(S.write)} value={body} onChange={e => setBody(e.target.value)} />
        <button type="submit" className="btn">{t(S.add)}</button>
      </form>}
    </section>
  )
}

const P = {
  h: { en: 'Proof of delivery', ms: 'Bukti penghantaran', zh: '送货凭证', ta: 'விநியோகச் சான்று' },
  photo: { en: 'Take or choose a photo for {0}', ms: 'Ambil atau pilih foto untuk {0}', zh: '为 {0} 拍照或选择照片', ta: '{0} க்கான புகைப்படம்' },
  view: { en: 'Photo', ms: 'Foto', zh: '照片', ta: 'புகைப்படம்' }, map: { en: 'Map', ms: 'Peta', zh: '地图', ta: 'வரைபடம்' },
  saved: { en: 'Photo saved.', ms: 'Foto disimpan.', zh: '照片已保存。', ta: 'புகைப்படம் சேமிக்கப்பட்டது.' },
} satisfies Record<string, Text>

// Phone photos are several MB with location tags inside: redraw at 1600 px, which also drops the tags (the place is sent separately).
async function shrink(file: File): Promise<Blob> {
  const img = await createImageBitmap(file)
  const k = Math.min(1, 1600 / Math.max(img.width, img.height))
  const c = Object.assign(document.createElement('canvas'), { width: Math.round(img.width * k), height: Math.round(img.height * k) })
  c.getContext('2d')!.drawImage(img, 0, 0, c.width, c.height)
  return new Promise((ok, no) => c.toBlob(b => b ? ok(b) : no(new Error('photo')), 'image/jpeg', 0.8))
}
// The place is a bonus: refused or unavailable just means a photo without it.
const where = () => new Promise<GeolocationPosition | null>(done => navigator.geolocation ? navigator.geolocation.getCurrentPosition(done, () => done(null), { timeout: 8000 }) : done(null))

export function DeliveryProof({ jobId, orders }: { jobId: string; orders: { id: string; doc_no: string }[] }) {
  useLang()
  const s = useFetch<{ id: string; doc_no: string; lat: string | null; lng: string | null; created_at: string }[]>(`/jobs/${jobId}/proofs`)
  const toast = useToast()
  if (MOCK || !can('issue_delivery') || orders.length === 0) return null
  const send = async (id: string, file: File) => {
    const [photo, pos] = await Promise.all([shrink(file), where()])
    const body = new FormData()
    body.append('photo', photo, 'delivery.jpg')
    if (pos) { body.append('lat', pos.coords.latitude.toFixed(6)); body.append('lng', pos.coords.longitude.toFixed(6)) }
    await api('POST', `/deal-docs/${id}/proof`, body)
    toast(t(P.saved)); s.reload()
  }
  return (
    <section className="card mb-4 grid gap-2" aria-label={t(P.h)}>
      <h2 className="text-lg font-semibold">{t(P.h)}</h2>
      {orders.map(o => <label key={o.id} className="grid gap-1 text-sm"><span>{t(P.photo).replace('{0}', o.doc_no)}</span>
        <input type="file" accept="image/*" capture="environment" onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) void send(o.id, f).catch(x => toast.error(msg(x))) }} /></label>)}
      <ul className="grid gap-1 text-sm">{s.data?.map(p => <li key={p.id} className="flex flex-wrap items-center gap-2"><span>{p.doc_no} · {new Date(p.created_at).toLocaleString(locale())}</span>
        <button type="button" className="btn btn-sm" onClick={() => void download(`/delivery-proofs/${p.id}/photo`, `${p.doc_no}.jpg`).catch(x => toast.error(msg(x)))}>{t(P.view)}</button>
        {p.lat && <a className="link" target="_blank" rel="noreferrer" href={`https://www.openstreetmap.org/?mlat=${p.lat}&mlon=${p.lng}#map=17/${p.lat}/${p.lng}`}>{t(P.map)}</a>}</li>)}</ul>
    </section>
  )
}

const R = {
  h: { en: 'Returns and rework', ms: 'Pulangan dan kerja semula', zh: '退货与返工', ta: 'திருப்பல், மறுவேலை' },
  return: { en: 'Return', ms: 'Pulangan', zh: '退货', ta: 'திருப்பல்' }, rework: { en: 'Rework', ms: 'Kerja semula', zh: '返工', ta: 'மறுவேலை' },
  why: { en: 'What went wrong', ms: 'Apa yang tidak kena', zh: '问题描述', ta: 'என்ன தவறு' }, add: { en: 'Record', ms: 'Rekod', zh: '记录', ta: 'பதிவு செய்' },
  close: { en: 'Close', ms: 'Tutup', zh: '结案', ta: 'மூடு' }, fix: { en: 'What was done about it?', ms: 'Apa tindakan yang diambil?', zh: '如何处理的？', ta: 'என்ன நடவடிக்கை எடுக்கப்பட்டது?' },
  money: { en: 'A refund is still a credit note.', ms: 'Bayaran balik masih melalui nota kredit.', zh: '退款仍需开具贷项通知单。', ta: 'பணத்தைத் திருப்ப கடன் குறிப்பு தேவை.' },
} satisfies Record<string, Text>

export function JobReturns({ jobId }: { jobId: string }) {
  useLang()
  const s = useFetch<{ id: string; kind: 'return' | 'rework'; reason: string; resolution: string | null; closed_at: string | null }[]>(`/jobs/${jobId}/returns`)
  const toast = useToast()
  const [kind, setKind] = useState<'return' | 'rework'>('return')
  const [reason, setReason] = useState('')
  const may = can('manage_contacts')
  if (MOCK) return null
  const go = (p: Promise<unknown>) => p.then(s.reload).catch(x => toast.error(msg(x)))
  return (
    <section className="card mb-4 grid gap-2" aria-label={t(R.h)}>
      <h2 className="text-lg font-semibold">{t(R.h)}</h2>
      <p className="text-sm text-muted">{t(R.money)}</p>
      <ul className="grid gap-1 text-sm">{s.data?.map(x => <li key={x.id} className="flex flex-wrap items-center gap-2"><span className="badge">{t(R[x.kind])}</span><span>{x.reason}</span>
        {x.closed_at ? <span className="text-muted">{x.resolution}</span> : may && <button type="button" className="btn btn-sm" onClick={() => { const resolution = window.prompt(t(R.fix))?.trim(); if (resolution) void go(api('POST', `/returns/${x.id}/close`, { resolution })) }}>{t(R.close)}</button>}</li>)}</ul>
      {may && <form className="flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); void go(api('POST', `/jobs/${jobId}/returns`, { kind, reason }).then(() => setReason(''))) }}>
        <select className="input" aria-label={t(R.h)} value={kind} onChange={e => setKind(e.target.value as 'return' | 'rework')}><option value="return">{t(R.return)}</option><option value="rework">{t(R.rework)}</option></select>
        <input className="input min-w-0 flex-1" required maxLength={500} aria-label={t(R.why)} placeholder={t(R.why)} value={reason} onChange={e => setReason(e.target.value)} />
        <button type="submit" className="btn">{t(R.add)}</button>
      </form>}
    </section>
  )
}

// `stamp` changes with the order's status, so the card reloads when work starts and the materials are taken.
export function JobMaterials({ jobId, stamp }: { jobId: string; stamp: string }) {
  useLang()
  const s = useFetch<{ name: string; uom: string; qty: string; state: 'held' | 'used' | 'released'; short: string }[]>(MOCK ? null : `/stock/jobs/${jobId}?v=${stamp}`)
  if (!s.data?.length) return null
  return (
    <section className="card mb-4 grid gap-2" aria-label={t(S.materials)}>
      <h2 className="text-lg font-semibold">{t(S.materials)}</h2>
      <ul className="grid gap-1 text-sm">{s.data.map(m => <li key={m.name} className="flex flex-wrap gap-2"><span className="font-semibold">{m.name}</span>
        <span className="tabular-nums">{Number(m.qty)} {m.uom}</span><span className="text-muted">{t(S[m.state])}</span>{Number(m.short) > 0 && <span className="font-semibold">{t(S.short)}: {Number(m.short)} {m.uom}</span>}</li>)}</ul>
    </section>
  )
}
