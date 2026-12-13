import { useState } from 'react'
import { api } from './api'
import { getLang, t, useLang } from './i18n'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { Footer } from './Overseas'

// "What to declare and pay" for one overseas supplier PO. Guidance only: every statement is a rule card from the server (status and source shown),
// every rate and the HS code are typed by the person, and nothing is sent to customs. Nothing is sent to LHDN except on the owner's own press.
type L = Record<string, string>
interface RuleCard { id: string; authority: string; source_url: string; text: L; status: string; stale: boolean; stale_note: L | null; last_checked: string | null }
interface Step { key: string; title: L; done: boolean; cards: RuleCard[]; estimate?: Record<string, string> | null; missing?: string[]; label?: L; comparison?: Record<string, string> | null; due_on?: string | null; lookup_links?: { label: string; url: string }[] }
interface Guide { po: { doc_no: string; currency: string }; variant: string; steps: Step[]; file: Record<string, string | boolean | null> | null; incoterm_warning: L | string | null; footer: L }
const say = (v: L | string | null | undefined) => (v == null ? '' : typeof v === 'string' ? v : (v[getLang()] ?? v.en))
const U = {
  title: { en: 'What to declare and pay', ms: 'Apa yang perlu diisytihar dan dibayar', zh: '需申报与缴纳的事项', ta: 'அறிவிக்க வேண்டியவை, செலுத்த வேண்டியவை' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, saved: { en: 'Saved.', ms: 'Disimpan.', zh: '已保存。', ta: 'சேமிக்கப்பட்டது.' },
  hs: { en: 'HS code (10 digits, typed by you)', ms: 'Kod HS (10 digit, anda taip)', zh: 'HS 编码（10 位，由您输入）', ta: 'HS குறியீடு (10 இலக்கம், நீங்கள் உள்ளிடவும்)' },
  checked: { en: 'I checked prohibited / restricted goods', ms: 'Saya telah semak barang larangan / terkawal', zh: '我已核对禁止/限制进口货物', ta: 'தடை/கட்டுப்பாட்டுப் பொருட்களைச் சரிபார்த்தேன்' },
  asked: { en: 'I asked for the invoice, packing list and origin certificate', ms: 'Saya telah minta invois, senarai pembungkusan dan sijil asal', zh: '我已索取发票、装箱单和原产地证', ta: 'விலைப்பட்டியல், பொதிப் பட்டியல், தோற்றச் சான்றிதழ் கேட்டேன்' },
  rates: { en: 'Rates and amounts you type (never guessed by LARIS)', ms: 'Kadar dan jumlah yang anda taip (LARIS tidak meneka)', zh: '由您输入的税率和金额（LARIS 不会猜测）', ta: 'நீங்கள் உள்ளிடும் விகிதங்கள் (LARIS ஊகிக்காது)' },
  est: { en: 'Estimate; customs assesses the final amount.', ms: 'Anggaran; kastam menentukan jumlah akhir.', zh: '仅为估算；最终金额由海关核定。', ta: 'மதிப்பீடு; இறுதித் தொகையை சுங்கம் நிர்ணயிக்கும்.' },
  missing: { en: 'Still needed for the estimate', ms: 'Masih diperlukan untuk anggaran', zh: '估算还需要', ta: 'மதிப்பீட்டிற்கு இன்னும் தேவை' },
  tv: { en: 'TO VERIFY', ms: 'PERLU DISAHKAN', zh: '待核实', ta: 'சரிபார்க்க வேண்டும்' }, ok: { en: 'VERIFIED', ms: 'DISAHKAN', zh: '已核实', ta: 'சரிபார்க்கப்பட்டது' },
  csv: { en: 'Download declaration worksheet (CSV)', ms: 'Muat turun lembaran pengisytiharan (CSV)', zh: '下载申报工作表 (CSV)', ta: 'அறிவிப்பு பணித்தாள் (CSV)' },
  sb: { en: 'Preview self-billed e-invoice', ms: 'Pratonton e-invois layan-bil sendiri', zh: '预览自开发票 (self-billed)', ta: 'சுய-பில் மின்-விலைப்பட்டியல் முன்னோட்டம்' },
  send: { en: 'Send to LHDN (owner)', ms: 'Hantar ke LHDN (pemilik)', zh: '发送至 LHDN（负责人）', ta: 'LHDN-க்கு அனுப்பு (உரிமையாளர்)' },
  due: { en: 'Due by', ms: 'Tarikh akhir', zh: '截止', ta: 'கடைசி நாள்' },
}
const FIELDS: [string, L, string][] = [
  ['goods_amount', { en: 'Goods amount (blank = PO total)', ms: 'Jumlah barang (kosong = jumlah PO)', zh: '货款（空白=采购单总额）', ta: 'பொருள் தொகை' }, 'number'],
  ['insurance_amount', { en: 'Insurance (0 if none)', ms: 'Insurans (0 jika tiada)', zh: '保险（无则 0）', ta: 'காப்பீடு' }, 'number'], ['freight_amount', { en: 'Freight (0 if none)', ms: 'Tambang (0 jika tiada)', zh: '运费（无则 0）', ta: 'சரக்குக் கட்டணம்' }, 'number'],
  ['fx_rate', { en: 'MYR per 1 unit of currency', ms: 'MYR bagi 1 unit mata wang', zh: '1 单位外币兑 MYR', ta: '1 அலகிற்கு MYR' }, 'number'], ['fx_on', { en: 'Rate date', ms: 'Tarikh kadar', zh: '汇率日期', ta: 'விகித தேதி' }, 'date'],
  ['fx_source', { en: 'Rate source', ms: 'Sumber kadar', zh: '汇率来源', ta: 'விகித ஆதாரம்' }, 'text'],
  ['duty_pct', { en: 'Import duty %', ms: 'Duti import %', zh: '进口税 %', ta: 'இறக்குமதி வரி %' }, 'number'], ['excise_pct', { en: 'Excise %', ms: 'Eksais %', zh: '消费税 %', ta: 'உற்பத்தி வரி %' }, 'number'],
  ['sales_pct', { en: 'Sales tax %', ms: 'Cukai jualan %', zh: '销售税 %', ta: 'விற்பனை வரி %' }, 'number'], ['rate_source', { en: 'Where you found the rates', ms: 'Sumber kadar', zh: '税率来源', ta: 'விகிதங்களின் ஆதாரம்' }, 'text'],
  ['fees_myr', { en: 'Agent / port fees (MYR)', ms: 'Yuran ejen / pelabuhan (MYR)', zh: '代理/港口费用 (MYR)', ta: 'முகவர்/துறைமுகக் கட்டணம்' }, 'number'], ['delivery_myr', { en: 'Local delivery (MYR)', ms: 'Penghantaran tempatan (MYR)', zh: '本地配送 (MYR)', ta: 'உள்ளூர் விநியோகம்' }, 'number'],
  ['est_ship_on', { en: 'Estimated ship date', ms: 'Anggaran tarikh hantar', zh: '预计发货日', ta: 'கப்பல் தேதி' }, 'date'], ['est_arrival_on', { en: 'Expected arrival', ms: 'Jangkaan tiba', zh: '预计到达', ta: 'எதிர்பார்க்கும் வருகை' }, 'date'],
  ['form_e_received_on', { en: 'Origin certificate received on', ms: 'Sijil asal diterima pada', zh: '原产地证收到日', ta: 'சான்றிதழ் பெற்ற நாள்' }, 'date'],
  ['k1_ref', { en: 'K1 reference (after clearance)', ms: 'Rujukan K1 (selepas pelepasan)', zh: 'K1 编号（清关后）', ta: 'K1 குறிப்பு' }, 'text'], ['cleared_on', { en: 'Cleared customs on', ms: 'Tarikh lepas kastam', zh: '清关日', ta: 'சுங்கம் முடிந்த நாள்' }, 'date'],
  ['actual_duty', { en: 'Actual duty paid (MYR)', ms: 'Duti sebenar dibayar (MYR)', zh: '实付关税 (MYR)', ta: 'செலுத்திய வரி' }, 'number'], ['actual_tax', { en: 'Actual tax paid (MYR)', ms: 'Cukai sebenar dibayar (MYR)', zh: '实付税款 (MYR)', ta: 'செலுத்திய வரி' }, 'number'],
]

function Card({ c }: { c: RuleCard }) {
  return (
    <li className="rounded border border-(--soft) p-2 text-sm">
      <p>{say(c.text)}</p>
      <p className="mt-1 text-xs text-muted">{c.authority} · <b>{c.status === 'VERIFIED' ? t(U.ok) : t(U.tv)}</b>{c.last_checked ? ` · ${c.last_checked}` : ''} · <a href={c.source_url} target="_blank" rel="noreferrer noopener">source</a>{c.stale && c.stale_note ? ` · ${say(c.stale_note)}` : ''}</p>
    </li>
  )
}

export function ImportGuide({ id, owner }: { id: string; owner: boolean }) {
  useLang()
  const toast = useToast()
  const g = useFetch<Guide>(`/chain/${id}/import-guide`)
  const [f, setF] = useState<Record<string, string>>({})
  const d = g.data
  if (!d) return null  // a local supplier's order answers 404: no guide
  const val = (k: string) => f[k] ?? String(d.file?.[k] ?? '')
  const save = async (extra: Record<string, unknown> = {}) => {
    const body: Record<string, unknown> = { ...extra }
    for (const [k] of FIELDS) if (k in f) body[k] = f[k] === '' ? null : f[k]
    if ('hs_code' in f) body.hs_code = f.hs_code || null
    try { await api('PUT', `/chain/${id}/import-file`, body); toast(t(U.saved)); setF({}); g.reload() } catch (e) { toast.error(msg(e)) }
  }
  const est = d.steps[1].estimate
  return (
    <section className="card mt-4 grid gap-3" aria-label={t(U.title)}>
      <h2 className="text-lg font-semibold">{t(U.title)} · {d.po.doc_no}</h2>
      {d.incoterm_warning && <p role="note" className="font-semibold">{say(d.incoterm_warning)}</p>}
      {d.steps.map(s => (
        <div key={s.key} className="grid gap-2">
          <h3 className="font-semibold">{say(s.title)}{s.done ? ' ✓' : ''}</h3>
          <ul className="grid gap-2">{s.cards.map(c => <Card key={c.id} c={c} />)}</ul>
          {s.lookup_links && <p className="text-sm">{s.lookup_links.map(l => <a key={l.url} className="mr-3" href={l.url} target="_blank" rel="noreferrer noopener">{l.label}</a>)}</p>}
          {s.key === 'before' && <div className="grid gap-2">
            <label className="grid gap-1 text-sm"><span>{t(U.hs)}</span><input className="input" inputMode="numeric" maxLength={10} value={val('hs_code')} onChange={e => setF(x => ({ ...x, hs_code: e.target.value }))} /></label>
            <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 accent-(--accent)" checked={Boolean(d.file?.prohibited_checked)} onChange={e => void save({ prohibited_checked: e.target.checked })} />{t(U.checked)}</label>
            <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 accent-(--accent)" checked={Boolean(d.file?.asked_docs)} onChange={e => void save({ asked_docs: e.target.checked })} />{t(U.asked)}</label></div>}
          {s.key === 'cost' && <>
            <p className="text-sm font-medium">{t(U.rates)}</p>
            <div className="grid gap-2 sm:grid-cols-3">{FIELDS.map(([k, label, type]) => <label key={k} className="grid gap-1 text-sm"><span>{say(label)}</span>
              <input className="input" type={type} step={type === 'number' ? '0.01' : undefined} value={val(k).slice(0, 40)} onChange={e => setF(x => ({ ...x, [k]: e.target.value }))} /></label>)}</div>
            <button type="button" className="btn btn-primary justify-self-start" onClick={() => void save()}>{t(U.save)}</button>
            {s.missing && s.missing.length > 0 && <p className="text-sm text-muted">{t(U.missing)}: {s.missing.join(', ')}</p>}
            {est && <table className="text-sm tabular-nums"><caption className="sr-only">{say(s.label)}</caption><tbody>
              {(['goods_myr', 'insurance_myr', 'freight_myr', 'cif', 'duty', 'excise', 'sales_tax', 'fees', 'delivery', 'landed', 'per_unit'] as const).map(k => est[k] != null && <tr key={k}><th scope="row" className="pr-4 text-left font-normal text-muted">{k}</th><td className="text-right">MYR {est[k]}</td></tr>)}</tbody></table>}
            <p className="text-xs text-muted">{t(U.est)}</p></>}
          {s.key === 'declare' && <a className="btn btn-sm justify-self-start" href={`/api/chain/${id}/declaration-pack`}>{t(U.csv)}</a>}
          {s.key === 'after' && s.comparison && <p className="text-sm tabular-nums">{Object.entries(s.comparison).map(([k, v]) => `${k}: MYR ${v}`).join(' · ')}</p>}
          {s.key === 'einvoice' && <SelfBilled id={id} owner={owner} due={s.due_on ?? null} />}
        </div>
      ))}
      <Footer />
    </section>
  )
}

function SelfBilled({ id, owner, due }: { id: string; owner: boolean; due: string | null }) {
  const toast = useToast()
  const [p, setP] = useState<{ ready: boolean; problems: string[] } | null>(null)
  if (!owner) return null
  return (
    <div className="grid gap-2 text-sm">
      {due && <p>{t(U.due)}: <b>{due}</b></p>}
      <button type="button" className="btn btn-sm justify-self-start" onClick={() => void api<{ ready: boolean; problems: string[] }>('GET', `/chain/${id}/self-billed`).then(setP, e => toast.error(msg(e)))}>{t(U.sb)}</button>
      {p && <ul className="list-disc pl-5">{p.problems.map(x => <li key={x}>{x}</li>)}</ul>}
      {p?.ready && <button type="button" className="btn btn-primary justify-self-start"
        onClick={() => { if (confirm(t(U.send))) void api('POST', `/chain/${id}/self-billed/submit`).then(() => toast(t(U.saved)), e => toast.error(msg(e))) }}>{t(U.send)}</button>}
    </div>
  )
}
