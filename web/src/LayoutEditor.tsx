import { useEffect, useState } from 'react'
import { MOCK, api, download } from './api'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The owner's layout per document (src/api/chain.py doc-layout, validated by src/doc_layout.py). Documents already issued keep their own.
const S = {
  h: { en: 'Layout editor', ms: 'Editor susun atur', zh: '版面编辑器', ta: 'தளவமைப்புத் திருத்தி' },
  lead: { en: 'Choose what each PDF shows and in what order. Documents already issued do not change. A Word template above takes the place of this layout.', ms: 'Pilih apa yang dipaparkan setiap PDF dan susunannya. Dokumen yang sudah dikeluarkan tidak berubah. Templat Word di atas menggantikan susun atur ini.', zh: '选择每种 PDF 显示的内容和顺序。已开具的单据不会改变。上方的 Word 模板会取代此版面。', ta: 'ஒவ்வொரு PDF இல் எதைக் காட்டுவது, எந்த வரிசையில் என்பதைத் தேர்ந்தெடுக்கவும். வழங்கிய ஆவணங்கள் மாறாது.' },
  doc: { en: 'Document', ms: 'Dokumen', zh: '单据', ta: 'ஆவணம்' }, blocks: { en: 'Parts, top to bottom', ms: 'Bahagian, atas ke bawah', zh: '版块（从上到下）', ta: 'பகுதிகள், மேலிருந்து கீழ்' },
  cols: { en: 'Item columns', ms: 'Lajur item', zh: '明细列', ta: 'பொருள் நெடுவரிசைகள்' }, style: { en: 'Header style', ms: 'Gaya pengepala', zh: '页眉样式', ta: 'தலைப்பு பாணி' },
  size: { en: 'Text size', ms: 'Saiz teks', zh: '字号', ta: 'எழுத்து அளவு' }, prices: { en: 'Show prices', ms: 'Papar harga', zh: '显示价格', ta: 'விலைகளைக் காட்டு' },
  footer: { en: 'Footer text', ms: 'Teks kaki', zh: '页脚文字', ta: 'அடிக்குறிப்பு' }, up: { en: 'Move up', ms: 'Naikkan', zh: '上移', ta: 'மேலே' }, down: { en: 'Move down', ms: 'Turunkan', zh: '下移', ta: 'கீழே' },
  save: { en: 'Save layout', ms: 'Simpan susun atur', zh: '保存版面', ta: 'தளவமைப்பைச் சேமி' }, reset: { en: 'Back to standard', ms: 'Kembali ke standard', zh: '恢复默认', ta: 'இயல்புக்குத் திரும்பு' },
  sample: { en: 'Open sample PDF (saved layout)', ms: 'Buka PDF contoh (susun atur disimpan)', zh: '下载示例 PDF（已保存版面）', ta: 'மாதிரி PDF (சேமித்த தளவமைப்பு)' },
  match: { en: 'Match my paper (AI): upload a photo of your current document. It fills in the choices below; check them, then save. The photo goes to the AI service, so use a blank or old copy.', ms: 'Padankan kertas saya (AI): muat naik foto dokumen semasa anda. Pilihan di bawah diisi; semak, kemudian simpan. Foto dihantar ke perkhidmatan AI, jadi gunakan salinan kosong atau lama.', zh: '匹配我的纸张（AI）：上传现有单据的照片，下面的选项会自动填好；检查后保存。照片会发送给 AI 服务，请使用空白或旧单据。', ta: 'என் காகிதத்தைப் பொருத்து (AI): தற்போதைய ஆவணத்தின் புகைப்படத்தைப் பதிவேற்றவும். கீழுள்ள தேர்வுகள் நிரப்பப்படும்; சரிபார்த்துச் சேமிக்கவும். புகைப்படம் AI சேவைக்குச் செல்லும்; வெற்று அல்லது பழைய நகலைப் பயன்படுத்தவும்.' },
  matched: { en: 'Filled in from your photo. Check, then save.', ms: 'Diisi daripada foto anda. Semak, kemudian simpan.', zh: '已根据照片填写。请检查后保存。', ta: 'புகைப்படத்திலிருந்து நிரப்பப்பட்டது. சரிபார்த்துச் சேமிக்கவும்.' },
  saved: { en: 'Saved.', ms: 'Disimpan.', zh: '已保存。', ta: 'சேமிக்கப்பட்டது.' },
} satisfies Record<string, Text>
const KINDS: [string, Text][] = [
  ['quotation', { en: 'Quotation', ms: 'Sebut harga', zh: '报价单', ta: 'விலைப்புள்ளி' }], ['proforma', { en: 'Proforma', ms: 'Proforma', zh: '形式发票', ta: 'ப்ரோஃபார்மா' }],
  ['delivery_order', { en: 'Delivery order', ms: 'Order penghantaran', zh: '送货单', ta: 'டெலிவரி ஆர்டர்' }], ['invoice', { en: 'Invoice', ms: 'Invois', zh: '发票', ta: 'இன்வாய்ஸ்' }],
  ['receipt', { en: 'Receipt', ms: 'Resit', zh: '收据', ta: 'ரசீது' }], ['credit_note', { en: 'Credit note', ms: 'Nota kredit', zh: '贷项通知单', ta: 'கிரெடிட் நோட்' }],
]
const BLOCKS: Record<string, Text> = {
  header: { en: 'Your business header', ms: 'Pengepala perniagaan', zh: '商家页眉', ta: 'வணிகத் தலைப்பு' }, meta: { en: 'Title, number and dates', ms: 'Tajuk, nombor dan tarikh', zh: '标题、编号和日期', ta: 'தலைப்பு, எண், தேதி' },
  parties: { en: 'Customer', ms: 'Pelanggan', zh: '客户', ta: 'வாடிக்கையாளர்' }, lines: { en: 'Items', ms: 'Item', zh: '明细', ta: 'பொருட்கள்' }, totals: { en: 'Totals', ms: 'Jumlah', zh: '合计', ta: 'மொத்தம்' },
  deposit: { en: 'Deposit and balance', ms: 'Deposit dan baki', zh: '订金和余额', ta: 'முன்பணம், மீதம்' }, terms: { en: 'Terms', ms: 'Terma', zh: '条款', ta: 'விதிமுறைகள்' }, bank: { en: 'Bank details', ms: 'Butiran bank', zh: '银行资料', ta: 'வங்கி விவரம்' },
  signature: { en: 'Signature', ms: 'Tandatangan', zh: '签名', ta: 'கையொப்பம்' }, chop: { en: 'Company chop', ms: 'Cop syarikat', zh: '公司印章', ta: 'முத்திரை' }, footer: { en: 'Footer', ms: 'Kaki', zh: '页脚', ta: 'அடிக்குறிப்பு' },
}
const COLS: Record<string, Text> = {
  no: { en: '#', ms: '#', zh: '#', ta: '#' }, description: { en: 'Description', ms: 'Perihal', zh: '品名', ta: 'விவரம்' }, qty: { en: 'Qty', ms: 'Kuantiti', zh: '数量', ta: 'அளவு' }, uom: { en: 'Unit', ms: 'Unit', zh: '单位', ta: 'அலகு' },
  unit_price: { en: 'Unit price', ms: 'Harga seunit', zh: '单价', ta: 'அலகு விலை' }, discount: { en: 'Discount', ms: 'Diskaun', zh: '折扣', ta: 'தள்ளுபடி' }, amount: { en: 'Amount', ms: 'Jumlah', zh: '金额', ta: 'தொகை' },
}
interface Spec { kind: string; blocks: string[]; columns: string[]; style: string; font_size: number; show_prices: boolean; footer_text?: string; [k: string]: unknown }

export function LayoutEditor() {
  useLang()
  const toast = useToast()
  const [kind, setKind] = useState('quotation')
  const s = useFetch<Spec>(MOCK ? null : `/settings/doc-layout/${kind}`)
  const [f, setF] = useState<Spec>()
  const [busy, setBusy] = useState(false)
  useEffect(() => { setF(s.data) }, [s.data])
  if (MOCK) return null
  const save = async (body: object) => {
    setBusy(true)
    try { await api('PUT', `/settings/doc-layout/${kind}`, body); toast(t(S.saved)); s.reload() }
    catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  const match = async (file: File) => {
    setBusy(true)
    try { const body = new FormData(); body.append('image', file); setF(await api<Spec>('POST', `/settings/doc-layout/${kind}/match`, body)); toast(t(S.matched)) }
    catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  const move = (i: number, d: number) => f && setF({ ...f, blocks: f.blocks.map((b, j) => j === i ? f.blocks[i + d] : j === i + d ? f.blocks[i] : b) })
  const flip = (list: string[], x: string, order: string[]) => list.includes(x) ? list.filter(y => y !== x) : order.filter(y => y === x || list.includes(y))
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="layout-h">
      <h2 id="layout-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.lead)}</p>
      <label className="grid gap-1 text-sm font-semibold">{t(S.doc)}<select className="input max-w-xs" value={kind} onChange={e => { setF(undefined); setKind(e.target.value) }}>{KINDS.map(([k, n]) => <option key={k} value={k}>{t(n)}</option>)}</select></label>
      <label className="grid gap-1 text-sm">{t(S.match)}<input type="file" accept="image/png,image/jpeg,image/webp" className="input py-2" disabled={busy || !f}
        onChange={e => { const file = e.target.files?.[0]; e.target.value = ''; if (file) void match(file) }} /></label>
      {f && f.kind === kind && <form className="grid gap-3" onSubmit={e => { e.preventDefault(); const { kind: _, footer_text, ...rest } = f; void save(footer_text?.trim() ? { ...rest, footer_text } : rest) }}>
        <fieldset className="grid gap-1"><legend className="text-sm font-semibold">{t(S.blocks)}</legend>
          {/* shown parts first, in print order, then the hidden ones */}
          {[...f.blocks, ...Object.keys(BLOCKS).filter(b => !f.blocks.includes(b))].map(b => { const i = f.blocks.indexOf(b); return (
            <div key={b} className="flex items-center gap-2">
              <label className="flex min-h-11 flex-1 items-center gap-2 text-sm"><input type="checkbox" className="size-5 accent-(--accent)" checked={i >= 0} onChange={() => setF({ ...f, blocks: i >= 0 ? f.blocks.filter(x => x !== b) : [...f.blocks, b] })} />{t(BLOCKS[b])}</label>
              <button type="button" className="btn btn-sm" aria-label={`${t(S.up)}: ${t(BLOCKS[b])}`} disabled={i <= 0} onClick={() => move(i, -1)}>↑</button>
              <button type="button" className="btn btn-sm" aria-label={`${t(S.down)}: ${t(BLOCKS[b])}`} disabled={i < 0 || i === f.blocks.length - 1} onClick={() => move(i, 1)}>↓</button>
            </div>) })}
        </fieldset>
        <fieldset className="flex flex-wrap gap-x-4"><legend className="text-sm font-semibold">{t(S.cols)}</legend>
          {Object.keys(COLS).map(c => <label key={c} className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 accent-(--accent)" checked={f.columns.includes(c)} onChange={() => setF({ ...f, columns: flip(f.columns, c, Object.keys(COLS)) })} />{t(COLS[c])}</label>)}
        </fieldset>
        <div className="flex flex-wrap items-end gap-3">
          <label className="grid gap-1 text-sm">{t(S.style)}<select className="input" value={f.style} onChange={e => setF({ ...f, style: e.target.value })}>{['simple', 'classic', 'band'].map(x => <option key={x}>{x}</option>)}</select></label>
          <label className="grid gap-1 text-sm">{t(S.size)}<input className="input w-24" type="number" min={7} max={14} step={0.5} required value={f.font_size} onChange={e => setF({ ...f, font_size: Number(e.target.value) })} /></label>
          <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 accent-(--accent)" checked={f.show_prices} onChange={e => setF({ ...f, show_prices: e.target.checked })} />{t(S.prices)}</label>
        </div>
        <label className="grid gap-1 text-sm">{t(S.footer)}<textarea className="input py-2" rows={2} maxLength={300} value={f.footer_text ?? ''} onChange={e => setF({ ...f, footer_text: e.target.value })} /></label>
        <div className="flex flex-wrap gap-2">
          <button type="submit" className="btn btn-primary" disabled={busy}>{t(S.save)}</button>
          <button type="button" className="btn" disabled={busy} onClick={() => void save({})}>{t(S.reset)}</button>
          <button type="button" className="btn" onClick={() => void download(`/settings/doc-layout/${kind}/preview`, `${kind}-sample.pdf`).catch(e => toast.error(msg(e)))}>{t(S.sample)}</button>
        </div>
      </form>}
    </section>
  )
}
