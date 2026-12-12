import { useState } from 'react'
import { MOCK, api, can, download } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Production stages of one order, with quality checks and a photo (src/api/production.py).
const S = {
  h: { en: 'Production stages', ms: 'Peringkat pengeluaran', zh: '生产工序', ta: 'உற்பத்தி நிலைகள்' },
  standard: { en: 'Add the usual stages', ms: 'Tambah peringkat biasa', zh: '添加常用工序', ta: 'வழக்கமான நிலைகளைச் சேர்' },
  prep: { en: 'Preparation', ms: 'Persediaan', zh: '备料', ta: 'தயாரிப்பு' }, make: { en: 'Production', ms: 'Pengeluaran', zh: '制作', ta: 'உற்பத்தி' },
  check: { en: 'Quality check', ms: 'Pemeriksaan kualiti', zh: '质检', ta: 'தரச் சோதனை' }, pack: { en: 'Packing', ms: 'Pembungkusan', zh: '包装', ta: 'பொதியிடல்' },
  name: { en: 'New stage', ms: 'Peringkat baharu', zh: '新工序', ta: 'புதிய நிலை' }, qc: { en: 'Quality check needed', ms: 'Perlu pemeriksaan kualiti', zh: '需要质检', ta: 'தரச் சோதனை தேவை' },
  add: { en: 'Add', ms: 'Tambah', zh: '添加', ta: 'சேர்' }, start: { en: 'Start', ms: 'Mula', zh: '开始', ta: 'தொடங்கு' }, done: { en: 'Finish', ms: 'Selesai', zh: '完成', ta: 'முடி' },
  pass: { en: 'Pass', ms: 'Lulus', zh: '合格', ta: 'தேர்ச்சி' }, fail: { en: 'Fail: redo', ms: 'Gagal: buat semula', zh: '不合格：返工', ta: 'தோல்வி: மறுசெய்' },
  failed: { en: 'Failed, being redone', ms: 'Gagal, sedang dibuat semula', zh: '不合格，返工中', ta: 'தோல்வி, மறுசெய்யப்படுகிறது' },
  todo: { en: 'Not started', ms: 'Belum mula', zh: '未开始', ta: 'தொடங்கவில்லை' }, doing: { en: 'In progress', ms: 'Sedang dibuat', zh: '进行中', ta: 'நடப்பில்' },
  finished: { en: 'Finished', ms: 'Selesai', zh: '已完成', ta: 'முடிந்தது' }, note: { en: 'Note', ms: 'Nota', zh: '备注', ta: 'குறிப்பு' },
  photo: { en: 'Photo (optional)', ms: 'Foto (pilihan)', zh: '照片（可选）', ta: 'படம் (விருப்பம்)' }, see: { en: 'Download photo', ms: 'Muat turun foto', zh: '下载照片', ta: 'படத்தைப் பதிவிறக்கு' },
  remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' },
} satisfies Record<string, Text>

interface Stage { id: string; name: string; needs_qc: boolean; status: 'todo' | 'doing' | 'done'; qc_result: 'pass' | 'fail' | null; qc_note: string | null; has_photo: boolean; by: string | null }

export function JobStages({ jobId }: { jobId: string }) {
  useLang()
  const s = useFetch<Stage[]>(MOCK ? null : `/jobs/${jobId}/stages`)
  const toast = useToast()
  const [name, setName] = useState('')
  const [qc, setQc] = useState(false)
  const go = (p: Promise<unknown>) => p.then(s.reload).catch(e => toast.error(msg(e)))
  const add = (stages: { name: string; needs_qc: boolean }[]) => go(api('POST', `/jobs/${jobId}/stages`, { stages }))
  const act = (id: string, form: HTMLFormElement | null, action: 'start' | 'done', qc_result?: 'pass' | 'fail') => {
    const body = form ? new FormData(form) : new FormData()
    if (!(body.get('photo') as File | null)?.size) body.delete('photo')
    body.set('action', action)
    if (qc_result) body.set('qc_result', qc_result)
    void go(api('POST', `/stages/${id}`, body))
  }
  if (MOCK) return null
  const write = can('manage_contacts')
  return (
    <section className="card mb-4 grid gap-2" aria-label={t(S.h)}>
      <h2 className="text-lg font-semibold">{t(S.h)}</h2>
      <Async s={s} empty={false}><ol className="grid gap-2">{s.data?.map(x => <li key={x.id} className="grid gap-1 border-t pt-2">
        <p className="flex flex-wrap gap-2"><span className="font-semibold">{x.name}</span>{x.needs_qc && <span className="badge">{t(S.check)}</span>}
          <span className="text-muted text-sm">{x.status === 'done' ? `${t(S.finished)} ${x.by ?? ''}` : x.qc_result === 'fail' ? t(S.failed) : t(S[x.status])}</span></p>
        {x.qc_note && <p className="text-sm">{x.qc_note}</p>}
        {x.has_photo && <div><button type="button" className="btn" onClick={() => void download(`/stages/${x.id}/photo`, `${x.name}.jpg`).catch(e => toast.error(msg(e)))}>{t(S.see)}</button></div>}
        {write && x.status !== 'done' && <form className="flex flex-wrap items-end gap-2" onSubmit={e => e.preventDefault()}>
          {x.status === 'todo' && <button type="button" className="btn" onClick={e => act(x.id, e.currentTarget.form, 'start')}>{t(S.start)}</button>}
          <label className="grid gap-1 text-sm"><span>{t(S.note)}</span><input className="input" name="note" maxLength={500} /></label>
          <label className="grid gap-1 text-sm"><span>{t(S.photo)}</span><input type="file" name="photo" accept="image/jpeg,image/png" capture="environment" /></label>
          {x.needs_qc ? <>
            <button type="button" className="btn" onClick={e => act(x.id, e.currentTarget.form, 'done', 'pass')}>{t(S.pass)}</button>
            <button type="button" className="btn" onClick={e => act(x.id, e.currentTarget.form, 'done', 'fail')}>{t(S.fail)}</button>
          </> : <button type="button" className="btn" onClick={e => act(x.id, e.currentTarget.form, 'done')}>{t(S.done)}</button>}
          {x.status === 'todo' && <button type="button" className="btn" aria-label={`${t(S.remove)} ${x.name}`} onClick={() => void go(api('DELETE', `/stages/${x.id}`))}>{t(S.remove)}</button>}
        </form>}
      </li>)}</ol></Async>
      {write && <div className="flex flex-wrap items-end gap-2">
        {s.data?.length === 0 && <button type="button" className="btn" onClick={() => void add([{ name: t(S.prep), needs_qc: false }, { name: t(S.make), needs_qc: false }, { name: t(S.check), needs_qc: true }, { name: t(S.pack), needs_qc: false }])}>{t(S.standard)}</button>}
        <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void add([{ name, needs_qc: qc }]).then(() => { setName(''); setQc(false) }) }}>
          <label className="grid gap-1 text-sm"><span>{t(S.name)}</span><input className="input" required maxLength={80} value={name} onChange={e => setName(e.target.value)} /></label>
          <label className="flex items-center gap-1 text-sm"><input type="checkbox" checked={qc} onChange={e => setQc(e.target.checked)} />{t(S.qc)}</label>
          <button type="submit" className="btn">{t(S.add)}</button>
        </form>
      </div>}
    </section>
  )
}
