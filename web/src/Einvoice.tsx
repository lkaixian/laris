import { useEffect, useState } from 'react'
import { ApiError, api } from './api'
import { ActionError, msg, rm, useAction, useFetch } from './ui'
import { useToast } from './Toast'
import { GOV, locale, t, useLang } from './i18n'
import { TinVerify } from './TinVerify'
import type { Text } from './i18n'

// LHDN MyInvois screens (src/api/einvoice.py): the business's tax identity and consolidated e-invoice (Settings > Business), a customer's TIN (contact page)
// and check / submit / status / cancel per invoice (order page). Everything but the customer's TIN is owner only. Problems and LHDN errors are shown as the server words them.
const STATES = ['Johor', 'Kedah', 'Kelantan', 'Melaka', 'Negeri Sembilan', 'Pahang', 'Pulau Pinang', 'Perak', 'Perlis', 'Selangor', 'Terengganu', 'Sabah', 'Sarawak', 'Kuala Lumpur', 'Labuan', 'Putrajaya', 'Not applicable']
  .map((name, i) => ({ code: String(i + 1).padStart(2, '0'), name }))
interface Settings { tin: string | null; msic: string | null; msic_desc: string | null; state: string | null; postcode: string | null; city: string | null; tax_type: string | null; production: boolean | null; configured: boolean; connected: boolean }
interface Sub { id: string; kind: string; doc_no: string; period: string | null; status: 'submitted' | 'valid' | 'invalid' | 'cancelled' | 'rejected'; doc_uuid: string | null; link?: string | null; errors: string[] | null; production: boolean; created_at: string }
interface Preview { ready: boolean; problems: string[]; warnings: string[]; submission: Sub | null; environment: 'sandbox' | 'production' }

const S = {
  h: { en: 'e-Invoice (LHDN MyInvois)', ms: 'e-Invois (MyInvois LHDN)', zh: '电子发票（LHDN MyInvois）', ta: 'e-இன்வாய்ஸ் (LHDN MyInvois)' },
  off: { en: 'MyInvois is not connected: this LARIS installation has no LHDN client ID and secret, so nothing can be sent. The administrator sets MYINVOIS_CLIENT_ID and MYINVOIS_CLIENT_SECRET.', ms: 'MyInvois belum disambung: pemasangan LARIS ini tiada ID dan rahsia klien LHDN, jadi tiada apa boleh dihantar. Pentadbir perlu menetapkan MYINVOIS_CLIENT_ID dan MYINVOIS_CLIENT_SECRET.', zh: 'MyInvois 未连接：此 LARIS 系统没有 LHDN 的客户端 ID 和密钥，因此无法发送任何内容。请管理员设置 MYINVOIS_CLIENT_ID 和 MYINVOIS_CLIENT_SECRET。', ta: 'MyInvois இணைக்கப்படவில்லை: LHDN client ID/secret இல்லாததால் எதையும் அனுப்ப முடியாது. நிர்வாகி MYINVOIS_CLIENT_ID, MYINVOIS_CLIENT_SECRET அமைக்க வேண்டும்.' },
  tin: { en: 'Tax identification number (TIN)', ms: 'Nombor pengenalan cukai (TIN)', zh: '税务识别号（TIN）', ta: 'வரி அடையாள எண் (TIN)' },
  msic: { en: 'MSIC code (5 digits)', ms: 'Kod MSIC (5 digit)', zh: 'MSIC 代码（5 位）', ta: 'MSIC குறியீடு (5 இலக்கம்)' },
  msicDesc: { en: 'Business activity (optional)', ms: 'Aktiviti perniagaan (pilihan)', zh: '经营活动（可选）', ta: 'வணிகச் செயல்பாடு (விருப்பம்)' },
  state: { en: 'State', ms: 'Negeri', zh: '州属', ta: 'மாநிலம்' }, postcode: { en: 'Postcode', ms: 'Poskod', zh: '邮政编码', ta: 'அஞ்சல் குறியீடு' }, city: { en: 'City', ms: 'Bandar', zh: '城市', ta: 'நகரம்' },
  taxType: { en: 'Tax charged', ms: 'Cukai dikenakan', zh: '征收税种', ta: 'விதிக்கும் வரி' },
  sales: { en: 'Sales tax', ms: 'Cukai jualan', zh: '销售税', ta: 'விற்பனை வரி' }, service: { en: 'Service tax', ms: 'Cukai perkhidmatan', zh: '服务税', ta: 'சேவை வரி' },
  prod: { en: 'Send to LHDN production (real e-invoices). Leave off until the sandbox has worked.', ms: 'Hantar ke persekitaran sebenar LHDN (e-invois sebenar). Biarkan mati sehingga sandbox berjaya.', zh: '发送到 LHDN 正式环境（真实电子发票）。沙盒测试成功前请不要开启。', ta: 'LHDN உண்மைச் சூழலுக்கு அனுப்பு. sandbox வெற்றிபெறும் வரை அணைத்தே வைக்கவும்.' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, saved: { en: 'Saved.', ms: 'Disimpan.', zh: '已保存。', ta: 'சேமிக்கப்பட்டது.' },
  pick: { en: 'Choose', ms: 'Pilih', zh: '请选择', ta: 'தேர்வு செய்' },
  consH: { en: 'Consolidated e-invoice', ms: 'e-Invois disatukan', zh: '汇总电子发票', ta: 'ஒருங்கிணைந்த e-இன்வாய்ஸ்' },
  consHint: { en: 'One e-invoice for a finished month’s sales to customers who gave no TIN.', ms: 'Satu e-invois bagi jualan bulan yang sudah tamat kepada pelanggan tanpa TIN.', zh: '将已结束月份中未提供 TIN 客户的销售合并为一张电子发票。', ta: 'TIN தராத வாடிக்கையாளர்களுக்கான முடிந்த மாத விற்பனைக்கு ஒரே e-இன்வாய்ஸ்.' },
  month: { en: 'Month', ms: 'Bulan', zh: '月份', ta: 'மாதம்' }, preview: { en: 'Check', ms: 'Semak', zh: '检查', ta: 'சரிபார்' },
  holds: { en: '{0} invoices, {1}', ms: '{0} invois, {1}', zh: '{0} 张发票，{1}', ta: '{0} இன்வாய்ஸ்கள், {1}' },
  send: { en: 'Send to LHDN', ms: 'Hantar ke LHDN', zh: '发送给 LHDN', ta: 'LHDN க்கு அனுப்பு' },
  sentList: { en: 'Sent to LHDN', ms: 'Dihantar ke LHDN', zh: '已发送给 LHDN', ta: 'LHDN க்கு அனுப்பியவை' },
  submitted: { en: 'Submitted, waiting for LHDN', ms: 'Dihantar, menunggu LHDN', zh: '已提交，等待 LHDN', ta: 'அனுப்பப்பட்டது, LHDN காத்திருப்பு' },
  valid: { en: 'Valid', ms: 'Sah', zh: '有效', ta: 'செல்லுபடியானது' }, invalid: { en: 'Invalid', ms: 'Tidak sah', zh: '无效', ta: 'செல்லாதது' },
  cancelled: { en: 'Cancelled', ms: 'Dibatalkan', zh: '已取消', ta: 'ரத்து' }, rejected: { en: 'Rejected', ms: 'Ditolak', zh: '被拒绝', ta: 'நிராகரிக்கப்பட்டது' },
  refused: { en: 'LHDN did not accept it. The reason is shown with the document.', ms: 'LHDN tidak menerimanya. Sebabnya dipaparkan pada dokumen.', zh: 'LHDN 未接受。原因显示在该单据上。', ta: 'LHDN ஏற்கவில்லை. காரணம் ஆவணத்துடன் காட்டப்படும்.' },
  see: { en: 'See it at LHDN', ms: 'Lihat di LHDN', zh: '在 LHDN 查看', ta: 'LHDN இல் பார்' },
  qrNote: { en: 'The invoice PDF now carries LHDN\'s QR.', ms: 'PDF invois kini mempunyai QR LHDN.', zh: '发票 PDF 现已带有 LHDN 二维码。', ta: 'விலைப்பட்டியல் PDF இல் இப்போது LHDN QR உள்ளது.' },
  refresh: { en: 'Check status', ms: 'Semak status', zh: '查询状态', ta: 'நிலையைச் சரிபார்' },
  cancel: { en: 'Cancel at LHDN', ms: 'Batalkan di LHDN', zh: '向 LHDN 取消', ta: 'LHDN இல் ரத்து செய்' },
  reason: { en: 'Reason (sent to LHDN)', ms: 'Sebab (dihantar ke LHDN)', zh: '原因（发送给 LHDN）', ta: 'காரணம் (LHDN க்கு அனுப்பப்படும்)' },
  sandbox: { en: 'sandbox', ms: 'sandbox', zh: '沙盒', ta: 'sandbox' }, production: { en: 'production', ms: 'sebenar', zh: '正式', ta: 'உண்மைச் சூழல்' },
  ready: { en: 'Ready to send.', ms: 'Sedia dihantar.', zh: '可以发送。', ta: 'அனுப்பத் தயார்.' },
  missing: { en: 'Fix these first:', ms: 'Betulkan ini dahulu:', zh: '请先解决：', ta: 'முதலில் இவற்றைச் சரிசெய்யவும்:' },
  setup: { en: 'e-Invoice settings', ms: 'Tetapan e-invois', zh: '电子发票设置', ta: 'e-இன்வாய்ஸ் அமைப்புகள்' },
  buyerH: { en: 'e-Invoice details of this customer', ms: 'Butiran e-invois pelanggan ini', zh: '该客户的电子发票资料', ta: 'வாடிக்கையாளரின் e-இன்வாய்ஸ் விவரங்கள்' },
  again: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சி' },
} satisfies Record<string, Text>

// One action against LHDN: whatever happens, read the state again (a rejection is stored with its reasons and comes back as a 422).
function useLhdn(reload: () => void) {
  const a = useAction()
  const run = (fn: () => Promise<unknown>) => a.run(async () => {
    try { await fn() } catch (e) { if (e instanceof ApiError && e.status === 422 && e.code === 'error') throw new ApiError(422, 'rejected', t(S.refused)); throw e } finally { reload() }
  })
  return { ...a, run }
}

function Submission({ s, reload }: { s: Sub; reload: () => void }) {
  const a = useLhdn(reload)
  const [reason, setReason] = useState('')
  const live = (s.status === 'submitted' || s.status === 'valid') && !!s.doc_uuid
  const refresh = () => a.run(() => api('POST', `/einvoice/${s.id}/refresh`))
  // LHDN answers within seconds of taking a document: ask a few times, then leave it to the button.
  const [asked, setAsked] = useState(0)
  const waiting = s.status === 'submitted' && !!s.doc_uuid && asked < 5
  useEffect(() => { if (!waiting) return; const id = setTimeout(() => { setAsked(n => n + 1); void refresh() }, 5000); return () => clearTimeout(id) }, [waiting, asked])  // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="grid gap-2 text-sm">
      <p className="flex flex-wrap items-center gap-2"><b>{s.doc_no}</b>
        <span className={`chip ${s.status === 'valid' ? 'chip-accepted' : s.status === 'submitted' ? 'chip-sent' : s.status === 'cancelled' ? 'chip-expired' : 'chip-rejected'}`}>{t(S[s.status])}</span>
        <span className="text-muted">{t(S[s.production ? 'production' : 'sandbox'])} · {new Date(s.created_at).toLocaleString(locale())}</span></p>
      {!!s.errors?.length && <ul className="list-disc pl-5 text-warn">{s.errors.map((x, i) => <li key={i}>{x}</li>)}</ul>}
      {live && <div className="flex flex-wrap items-center gap-2">
        {s.link && <a className="btn btn-sm" href={s.link} target="_blank" rel="noreferrer">{t(S.see)}</a>}
        <button type="button" className="btn btn-sm" disabled={a.busy} onClick={() => void refresh()}>{t(S.refresh)}</button>
        <details><summary className="min-h-11 cursor-pointer py-2 font-semibold">{t(S.cancel)}</summary>
          <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void a.run(() => api('POST', `/einvoice/${s.id}/cancel`, { reason: reason.trim() })) }}>
            <label className="grid gap-1"><span>{t(S.reason)}</span><input className="input" maxLength={300} value={reason} onChange={e => setReason(e.target.value)} /></label>
            <button type="submit" className="btn btn-danger" disabled={a.busy || reason.trim().length < 3}>{t(S.cancel)}</button>
          </form></details>
      </div>}
      {s.link && s.production && s.kind !== 'consolidated' && <p className="text-muted">{t(S.qrNote)}</p>}
      <ActionError err={a.err} onRetry={refresh} label={t(S.again)} />
    </div>
  )
}

function Consolidated({ reload }: { reload: () => void }) {
  const a = useLhdn(reload)
  const [month, setMonth] = useState('')
  const [found, setFound] = useState<{ invoices: unknown[]; totals: { payable: string }; problems: string[]; ready: boolean }>()
  const check = () => a.run(async () => { setFound(undefined); setFound(await api('POST', '/einvoice/consolidated', { month, dry_run: true })) })
  return (
    <div className="grid gap-2 border-t border-hairline pt-3">
      <h3 className="text-sm font-semibold">{t(S.consH)}</h3>
      <p className="text-sm text-muted">{t(S.consHint)}</p>
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void check() }}>
        <label className="grid gap-1 text-sm"><span>{t(S.month)}</span><input type="month" className="input" value={month} onChange={e => { setMonth(e.target.value); setFound(undefined) }} /></label>
        <button type="submit" className="btn" disabled={a.busy || !month}>{t(S.preview)}</button>
        {found?.ready && <button type="button" className="btn btn-primary" disabled={a.busy} onClick={() => void a.run(async () => { setFound(undefined); await api('POST', '/einvoice/consolidated', { month }) })}>{t(S.send)}</button>}
      </form>
      {found && <p role="status" className="text-sm">{t(S.holds).replace('{0}', String(found.invoices.length)).replace('{1}', rm(found.totals.payable))}</p>}
      {!!found?.problems.length && <ul className="list-disc pl-5 text-sm text-warn">{found.problems.map((x, i) => <li key={i}>{x}</li>)}</ul>}
      <ActionError err={a.err} onRetry={check} label={t(S.again)} />
    </div>
  )
}

const BLANK = { tin: '', msic: '', msic_desc: '', state: '', postcode: '', city: '', tax_type: '01', production: false }
export function EinvoiceSettings() {
  useLang()
  const s = useFetch<Settings>('/settings/einvoice')
  const list = useFetch<Sub[]>('/einvoice')
  const toast = useToast()
  const a = useAction()
  const [f, setF] = useState(BLANK)
  const [verifyKey, setVerifyKey] = useState(0)
  useEffect(() => { const d = s.data; if (d) setF({ tin: d.tin ?? '', msic: d.msic ?? '', msic_desc: d.msic_desc ?? '', state: d.state ?? '', postcode: d.postcode ?? '', city: d.city ?? '', tax_type: d.tax_type ?? '01', production: !!d.production }) }, [s.data])
  const save = () => a.run(async () => { await api('PUT', '/settings/einvoice', { ...f, tin: f.tin.trim(), city: f.city.trim(), msic_desc: f.msic_desc.trim() || null }); s.reload(); setVerifyKey(k => k + 1); toast(t(S.saved)) })
  const field = (k: 'tin' | 'msic' | 'msic_desc' | 'postcode' | 'city', label: Text, max: number) => (
    <label className="grid gap-1 text-sm font-semibold">{t(label)}<input className="input font-normal" maxLength={max} value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} /></label>)
  return (
    <section className="card mt-8 grid max-w-xl gap-3" aria-labelledby="einv-h">
      <h2 id="einv-h" className="text-md font-semibold">{t(S.h)}</h2>
      {s.error ? <p role="alert" className="text-sm text-warn">{s.error}</p> : s.data && <>
        {!s.data.connected && <p role="status" className="card border-warn bg-warn-bg text-sm text-warn">{t(S.off)}</p>}
        <form className="grid gap-3" onSubmit={e => { e.preventDefault(); void save() }}>
          {field('tin', S.tin, 20)}<TinVerify path="/einvoice/verify/self" reloadKey={verifyKey} />{field('msic', S.msic, 5)}{field('msic_desc', S.msicDesc, 150)}
          <label className="grid gap-1 text-sm font-semibold">{t(S.state)}
            <select className="input font-normal" value={f.state} onChange={e => setF({ ...f, state: e.target.value })}><option value="">{t(S.pick)}</option>{STATES.map(x => <option key={x.code} value={x.code}>{x.name}</option>)}</select></label>
          {field('postcode', S.postcode, 5)}{field('city', S.city, 60)}
          <label className="grid gap-1 text-sm font-semibold">{t(S.taxType)}
            <select className="input font-normal" value={f.tax_type} onChange={e => setF({ ...f, tax_type: e.target.value })}><option value="01">{t(S.sales)}</option><option value="02">{t(S.service)}</option></select></label>
          <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 shrink-0 accent-(--accent)" checked={f.production} onChange={e => setF({ ...f, production: e.target.checked })} />{t(S.prod)}</label>
          <div><button type="submit" className="btn btn-primary" disabled={a.busy || !f.tin.trim() || !f.msic || !f.state || !f.postcode || !f.city.trim()}>{t(S.save)}</button></div>
          <ActionError err={a.err} onRetry={save} label={t(S.again)} />
        </form>
        <Consolidated reload={list.reload} />
        {!!list.data?.length && <div className="grid gap-2 border-t border-hairline pt-3">
          <h3 className="text-sm font-semibold">{t(S.sentList)}</h3>
          <ul className="grid gap-3">{list.data.map(x => <li key={x.id}><Submission s={x} reload={list.reload} /></li>)}</ul>
        </div>}
      </>}
    </section>
  )
}

function OrderDoc({ doc, connected }: { doc: { id: string; doc_no: string }; connected: boolean }) {
  const [p, setP] = useState<Preview>()
  const toast = useToast()
  const load = () => api<Preview>('GET', `/deal-docs/${doc.id}/einvoice`).then(setP, e => toast.error(msg(e)))
  const a = useLhdn(() => void load())
  const submit = () => a.run(() => api('POST', `/deal-docs/${doc.id}/einvoice/submit`))
  const live = p?.submission && (p.submission.status === 'submitted' || p.submission.status === 'valid')
  return (
    <li className="grid gap-2 rounded-ui border border-hairline p-3">
      <p className="flex flex-wrap items-center gap-2"><b>{doc.doc_no}</b><button type="button" className="btn btn-sm" onClick={() => void load()}>{t(S.preview)}</button></p>
      {p?.submission && <Submission s={p.submission} reload={() => void load()} />}
      {p && !live && <>
        {!!p.warnings.length && <div role="status" className="text-sm"><p className="font-semibold">{t(GOV.warn)}</p><ul className="list-disc pl-5">{p.warnings.map((x, i) => <li key={i}>{x}</li>)}</ul></div>}
        {p.problems.length ? <div className="text-sm text-warn"><p>{t(S.missing)}</p><ul className="list-disc pl-5">{p.problems.map((x, i) => <li key={i}>{x}</li>)}</ul></div> : <p role="status" className="text-sm">{t(S.ready)} ({t(S[p.environment])})</p>}
        {p.ready && <div><button type="button" className="btn btn-primary" disabled={a.busy || !connected} onClick={() => void submit()}>{t(S.send)}</button></div>}
      </>}
      <ActionError err={a.err} onRetry={submit} label={t(S.again)} />
    </li>
  )
}

export function EinvoiceOrderCard({ docs }: { docs: { id: string; doc_no: string }[] }) {
  useLang()
  const s = useFetch<Settings>('/settings/einvoice')
  if (!s.data || !docs.length) return null
  return (
    <section className="card mb-4 grid gap-3" aria-labelledby="einvo-h">
      <h2 id="einvo-h" className="text-lg font-semibold">{t(S.h)}</h2>
      {!s.data.connected && <p role="status" className="text-sm text-warn">{t(S.off)}</p>}
      {!s.data.configured && <p><a className="btn" href="#/settings/business">{t(S.setup)}</a></p>}
      <ul className="grid gap-3">{docs.map(d => <OrderDoc key={d.id} doc={d} connected={s.data!.connected} />)}</ul>
    </section>
  )
}

export function BuyerEinvoice({ id, saved }: { id: string; saved: { tin?: string | null; postcode?: string | null; city?: string | null; state_code?: string | null } }) {
  useLang()
  const toast = useToast()
  const a = useAction()
  const [verifyKey, setVerifyKey] = useState(0)
  const [f, setF] = useState({ tin: saved.tin ?? '', postcode: saved.postcode ?? '', city: saved.city ?? '', state_code: saved.state_code ?? '' })
  const save = () => a.run(async () => { await api('PUT', `/contacts/${id}/einvoice`, { tin: f.tin.trim() || null, postcode: f.postcode.trim() || null, city: f.city.trim() || null, state_code: f.state_code || null }); setVerifyKey(k => k + 1); toast(t(S.saved)) })
  const field = (k: 'tin' | 'postcode' | 'city', label: Text, max: number) => (
    <label className="grid gap-1 text-sm"><span>{t(label)}</span><input className="input" maxLength={max} value={f[k]} onChange={e => setF({ ...f, [k]: e.target.value })} /></label>)
  return (
    <section className="card mt-3" aria-labelledby="buyer-einv">
      <h2 id="buyer-einv" className="mb-2 text-md font-semibold">{t(S.buyerH)}</h2>
      <form className="grid gap-3 sm:grid-cols-2" onSubmit={e => { e.preventDefault(); void save() }}>
        {field('tin', S.tin, 20)}{field('postcode', S.postcode, 5)}{field('city', S.city, 60)}
        <label className="grid gap-1 text-sm"><span>{t(S.state)}</span>
          <select className="input" value={f.state_code} onChange={e => setF({ ...f, state_code: e.target.value })}><option value="">{t(S.pick)}</option>{STATES.map(x => <option key={x.code} value={x.code}>{x.name}</option>)}</select></label>
        <div><button type="submit" className="btn" disabled={a.busy}>{t(S.save)}</button></div>
      </form>
      <div className="mt-3"><TinVerify path={`/contacts/${id}/einvoice/verify`} reloadKey={verifyKey} /></div>
      <ActionError err={a.err} onRetry={save} label={t(S.again)} />
    </section>
  )
}
