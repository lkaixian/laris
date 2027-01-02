import { FormAnswer } from './FormAnswer'
import { QuoteOptions } from './QuoteOptions'
import { DiscountPanel } from './Discount'
import { Revisions } from './Revisions'
import { PriceHints } from './PriceHints'
import { QuoteCurrency } from './Currency'
import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { api, download, NEXT, MOCK, can, needs, why, ApiError } from './api'
import { QuotePanel, LostMail, Messages } from './QuoteDoc'
import { Timeline } from './Timeline'
import { useToast } from './Toast'
import { PageSetup, rm, stageLabel, msg, REVIEWABLE, focusTop, useFetch, Async, PageHeader, TableRegion, Status } from './ui'
import type { DocDetail, Line, Field, Provenance } from './api'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'
import { tx } from './strings'

// Decision-box button labels from NEXT (api.ts), by their English text.
const ACT: Record<string, Text> = {
  'Mark supplier quote parsed': { en: '', ms: 'Tandakan sebut harga pembekal telah diurai', zh: '标记供应商报价已解析', ta: 'சப்ளையர் விலைப்புள்ளி பகுப்பாய்வு செய்யப்பட்டதாகக் குறி' },
  'Reject supplier quote': { en: '', ms: 'Tolak sebut harga pembekal', zh: '拒绝供应商报价', ta: 'சப்ளையர் விலைப்புள்ளியை நிராகரி' },
  'Mark supplier quote reviewed': { en: '', ms: 'Tandakan sebut harga pembekal telah disemak', zh: '标记供应商报价已审核', ta: 'சப்ளையர் விலைப்புள்ளி மதிப்பாய்வு செய்யப்பட்டதாகக் குறி' },
  'Approve supplier quote': { en: '', ms: 'Lulus sebut harga pembekal', zh: '批准供应商报价', ta: 'சப்ளையர் விலைப்புள்ளியை அங்கீகரி' },
  'Add prices to cost book': { en: '', ms: 'Tambah harga ke buku kos', zh: '把价格加入成本册', ta: 'விலைகளை செலவுப் புத்தகத்தில் சேர்' },
  'Approve quote': { en: '', ms: 'Lulus sebut harga', zh: '批准报价', ta: 'விலைப்புள்ளியை அங்கீகரி' },
  'Cancel quote': { en: '', ms: 'Batalkan sebut harga', zh: '取消报价', ta: 'விலைப்புள்ளியை ரத்து செய்' },
  'Send quote to customer': { en: '', ms: 'Hantar sebut harga kepada pelanggan', zh: '把报价发给客户', ta: 'விலைப்புள்ளியை வாடிக்கையாளருக்கு அனுப்பு' },
  'Record customer accepted': { en: '', ms: 'Rekod pelanggan menerima', zh: '记录客户已接受', ta: 'வாடிக்கையாளர் ஏற்றதாகப் பதிவு செய்' },
  'Record customer rejected': { en: '', ms: 'Rekod pelanggan menolak', zh: '记录客户已拒绝', ta: 'வாடிக்கையாளர் நிராகரித்ததாகப் பதிவு செய்' },
  'Create job from quote': { en: '', ms: 'Cipta kerja daripada sebut harga', zh: '根据报价创建工单', ta: 'விலைப்புள்ளியிலிருந்து வேலையை உருவாக்கு' },
}
const S = {
  notSet: { en: 'Not set', ms: 'Belum ditetapkan', zh: '未设置', ta: 'அமைக்கப்படவில்லை' },
  yes: { en: 'Yes', ms: 'Ya', zh: '是', ta: 'ஆம்' },
  no: { en: 'No', ms: 'Tidak', zh: '否', ta: 'இல்லை' },
  needsReview: { en: 'Needs review', ms: 'Perlu semakan', zh: '需审核', ta: 'மதிப்பாய்வு தேவை' },
  unmapped: { en: 'Unmapped field: ', ms: 'Medan tidak dipetakan: ', zh: '未映射字段：', ta: 'வரைபடமிடப்படாத புலம்: ' },
  hidden: { en: 'Hidden for staff', ms: 'Disembunyikan untuk kakitangan', zh: '对员工隐藏', ta: 'ஊழியர்களுக்கு மறைக்கப்பட்டது' },
  saving: { en: 'Saving...', ms: 'Menyimpan...', zh: '保存中...', ta: 'சேமிக்கிறது...' },
  document: { en: 'Document', ms: 'Dokumen', zh: '文档', ta: 'ஆவணம்' },
  noDocNo: { en: 'No document number', ms: 'Tiada nombor dokumen', zh: '无文档编号', ta: 'ஆவண எண் இல்லை' },
  stale: { en: 'Cost is stale', ms: 'Kos sudah lapuk', zh: '成本已过时', ta: 'செலவு பழையது' },
  total: { en: 'Total', ms: 'Jumlah', zh: '合计', ta: 'மொத்தம்' },
  bom: { en: 'Download BOM (xlsx)', ms: 'Muat turun BOM (xlsx)', zh: '下载物料清单 BOM (xlsx)', ta: 'BOM ஐப் பதிவிறக்கு (xlsx)' },
  po: { en: 'Download purchase list (csv)', ms: 'Muat turun senarai pembelian (csv)', zh: '下载采购清单 (csv)', ta: 'கொள்முதல் பட்டியலைப் பதிவிறக்கு (csv)' },
  lines: { en: 'Lines', ms: 'Baris', zh: '明细行', ta: 'வரிகள்' },
  editNeeds: { en: ' to edit these lines. You can read them here.', ms: ' untuk mengedit baris ini. Anda boleh membacanya di sini.', zh: ' 才能编辑这些行。您可以在此查看。', ta: ' இந்த வரிகளைத் திருத்த. இங்கே படிக்கலாம்.' },
  reviewStep: { en: 'Review step: set the item key and quantity for each line, then save the line. The item key is a short code that links the line to your cost book, for example acrylic_3mm_sheet. Lines marked Needs review are unclear on the source document.', ms: 'Langkah semakan: tetapkan kunci item dan kuantiti bagi setiap baris, kemudian simpan baris. Kunci item ialah kod pendek yang memautkan baris kepada buku kos anda, contohnya acrylic_3mm_sheet. Baris bertanda Perlu semakan tidak jelas pada dokumen sumber.', zh: '审核步骤：为每一行设置物料代码和数量，然后保存该行。物料代码是一个简短的代码，用来把该行与您的成本簿关联，例如 acrylic_3mm_sheet。标有“需审核”的行在源文档中不够清晰。', ta: 'மதிப்பாய்வு படி: ஒவ்வொரு வரிக்கும் பொருள் குறியீடு மற்றும் அளவை அமைத்து, பின் வரியைச் சேமிக்கவும். பொருள் குறியீடு என்பது வரியை உங்கள் செலவுப் புத்தகத்துடன் இணைக்கும் குறுகிய குறியீடு, எடுத்துக்காட்டாக acrylic_3mm_sheet. "மதிப்பாய்வு தேவை" எனக் குறிக்கப்பட்ட வரிகள் மூல ஆவணத்தில் தெளிவாக இல்லை.' },
  noLines: { en: 'This document has no lines.', ms: 'Dokumen ini tiada baris.', zh: '此文档没有明细行。', ta: 'இந்த ஆவணத்தில் வரிகள் இல்லை.' },
  thNo: { en: 'No.', ms: 'No.', zh: '序号', ta: 'எண்' },
  thDesc: { en: 'Description', ms: 'Perihalan', zh: '描述', ta: 'விவரம்' },
  thKey: { en: 'Item key', ms: 'Kunci item', zh: '物料代码', ta: 'பொருள் குறியீடு' },
  thQty: { en: 'Qty', ms: 'Kuantiti', zh: '数量', ta: 'அளவு' },
  thUnit: { en: 'Unit', ms: 'Unit', zh: '单位', ta: 'அலகு' },
  thTotal: { en: 'Line total', ms: 'Jumlah baris', zh: '行合计', ta: 'வரி மொத்தம்' },
  perUnit: { en: 'per', ms: 'setiap', zh: '每', ta: 'ஒவ்வொரு' },
  thCost: { en: 'Unit cost', ms: 'Kos seunit', zh: '单位成本', ta: 'அலகு செலவு' },
  thPrice: { en: 'Unit price', ms: 'Harga seunit', zh: '单价', ta: 'அலகு விலை' },
  thAction: { en: 'Action', ms: 'Tindakan', zh: '操作', ta: 'செயல்' },
  next: { en: 'Next step', ms: 'Langkah seterusnya', zh: '下一步', ta: 'அடுத்த படி' },
  addReason: { en: 'Add a reason', ms: 'Tambah sebab', zh: '添加原因', ta: 'காரணத்தைச் சேர்' },
  change: { en: 'Change this quote', ms: 'Ubah sebut harga ini', zh: '修改此报价', ta: 'இந்த மேற்கோளை மாற்று' },
  changeHint: { en: 'Discount, currency, options for the customer, a new version', ms: 'Diskaun, mata wang, pilihan untuk pelanggan, versi baharu', zh: '折扣、货币、客户可选项、新版本', ta: 'தள்ளுபடி, நாணயம், வாடிக்கையாளர் தேர்வுகள், புதிய பதிப்பு' },
  isOrder: { en: 'The customer accepted, and this quote is now an order.', ms: 'Pelanggan telah menerima, dan sebut harga ini kini menjadi pesanan.', zh: '客户已接受，此报价现已成为订单。', ta: 'வாடிக்கையாளர் ஏற்றுக்கொண்டார், இந்த மேற்கோள் இப்போது ஒரு ஆர்டர்.' },
  openOrder: { en: 'Open the order', ms: 'Buka pesanan', zh: '打开订单', ta: 'ஆர்டரைத் திற' },
  decision: { en: 'Decision', ms: 'Keputusan', zh: '决定', ta: 'முடிவு' },
  linkWaiting: { en: 'The customer answers on the link we sent, and their answer is recorded here by itself. There is nothing to record by hand.', ms: 'Pelanggan menjawab melalui pautan yang kami hantar, dan jawapan mereka direkodkan di sini secara automatik. Tiada apa perlu direkod secara manual.', zh: '客户在我们发出的链接上作答，答复会自动记录在这里，无需手动记录。', ta: 'நாங்கள் அனுப்பிய இணைப்பில் வாடிக்கையாளர் பதிலளிக்கிறார்; அவர் பதில் இங்கே தானாகப் பதிவாகும். கையால் பதிவு செய்ய எதுவும் இல்லை.' },
  linkSent: { en: 'Link sent', ms: 'Pautan dihantar', zh: '链接已发出', ta: 'இணைப்பு அனுப்பப்பட்டது' }, linkOpened: { en: 'opened by the customer', ms: 'dibuka oleh pelanggan', zh: '客户已打开', ta: 'வாடிக்கையாளர் திறந்தார்' }, linkNotOpened: { en: 'not opened yet', ms: 'belum dibuka', zh: '尚未打开', ta: 'இன்னும் திறக்கப்படவில்லை' }, linkEnds: { en: 'Works until', ms: 'Sah sehingga', zh: '有效期至', ta: 'செல்லுபடியாகும் வரை' },
  ownerDecides: { en: 'You can see this document, but not decide on it. The owner chooses who can, under Roles.', ms: 'Anda boleh melihat dokumen ini, tetapi tidak membuat keputusan. Pemilik menentukan siapa yang boleh, di bawah Peranan.', zh: '您可以查看此文档，但不能作决定。由店主在“角色”中指定谁可以。', ta: 'இந்த ஆவணத்தைப் பார்க்கலாம், ஆனால் முடிவு செய்ய முடியாது. யார் செய்யலாம் என்பதை உரிமையாளர் “பங்குகள்” பகுதியில் தேர்வு செய்வார்.' },
  reason: { en: 'Reason (optional, saved to the activity log)', ms: 'Sebab (pilihan, disimpan dalam log audit)', zh: '原因（可选，将保存到审计日志）', ta: 'காரணம் (விருப்பம், தணிக்கைப் பதிவில் சேமிக்கப்படும்)' },
  working: { en: 'Working...', ms: 'Memproses...', zh: '处理中...', ta: 'செயல்படுகிறது...' },
  prov: { en: 'Cost provenance', ms: 'Asal usul kos', zh: '成本来源', ta: 'செலவு மூலம்' },
  ownerOnly: { en: '(owner only)', ms: '(pemilik sahaja)', zh: '（仅限所有者）', ta: '(உரிமையாளர் மட்டும்)' },
  noProv: { en: 'No supplier cost is linked to this document.', ms: 'Tiada kos pembekal dipautkan pada dokumen ini.', zh: '此文档未关联任何供应商成本。', ta: 'இந்த ஆவணத்துடன் சப்ளையர் செலவு எதுவும் இணைக்கப்படவில்லை.' },
  costItem: { en: 'Cost item', ms: 'Item kos', zh: '成本项', ta: 'செலவு உருப்படி' },
  supplier: { en: 'Supplier', ms: 'Pembekal', zh: '供应商', ta: 'சப்ளையர்' },
  source: { en: 'Source document', ms: 'Dokumen sumber', zh: '来源文档', ta: 'மூல ஆவணம்' },
  costDate: { en: 'Cost date', ms: 'Tarikh kos', zh: '成本日期', ta: 'செலவு தேதி' },
  costUsed: { en: 'Cost used in quote', ms: 'Kos digunakan dalam sebut harga', zh: '报价所用成本', ta: 'மேற்கோளில் பயன்படுத்திய செலவு' },
  costNow: { en: 'Current cost', ms: 'Kos semasa', zh: '当前成本', ta: 'தற்போதைய செலவு' },
  lineMargin: { en: 'Line margin', ms: 'Margin baris', zh: '行利润', ta: 'வரி மார்ஜின்' },
  noCosts: { en: 'Cost and margin are not available to your role.', ms: 'Kos dan margin tidak tersedia untuk peranan anda.', zh: '您的角色无法查看成本和利润。', ta: 'உங்கள் பங்கிற்கு செலவும் மார்ஜினும் கிடைக்காது.' },
} satisfies Record<string, Text>

// ---------- Document detail ----------
function cell(f: Field, v: unknown): ReactNode {
  if (v === undefined || v === null || v === '') return <span className="text-muted">{t(S.notSet)}</span>
  if (f.type === 'boolean') return v ? t(S.yes) : t(S.no)
  return `${String(v)}${f.unit ? ' ' + f.unit : ''}`
}

function LineRow({ docId, l, cols, edit, showPrice, onSaved, docOut = false, docStatus = '', isOwner = false }: { docId: string; l: Line; cols: Field[]; edit: boolean; showPrice: boolean; onSaved: (n: number) => void; docOut?: boolean; docStatus?: string; isOwner?: boolean }) {
  useLang()
  // `edit` = the document is still reviewable; the permission only decides whether the inputs are there (the server stays the authority).
  const final = !edit && docOut && docStatus === 'draft' && isOwner && l.unit_price !== null  // a draft customer quote: the owner types the final price
  const editable = edit && can('upload_documents')
  const priceEdit = (editable && can('view_costs') && l.unit_price !== null) || final
  const [key, setKey] = useState(l.item_key ?? '')
  const [qty, setQty] = useState(l.qty ? String(Number(l.qty)) : '')
  const [price, setPrice] = useState(l.unit_price !== null ? String(Number(l.unit_price)) : '')
  const [uom, setUom] = useState(l.uom ?? '')
  // The total follows what is typed, so a price per 100g with a quantity in kg shows up at once (5 x RM8.00 per 100g is RM40.00, not 5 kg of it).
  const nQty = Number(qty), nPrice = Number(priceEdit ? price : l.unit_price ?? ''), disc = Number(l.discount_pct ?? 0)
  const total = qty !== '' && Number.isFinite(nQty) && l.unit_price !== null && Number.isFinite(nPrice) ? nQty * nPrice * (1 - disc / 100) : null
  const [draft, setDraft] = useState<string | null>(null)  // the line total while it is being typed
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const errId = `line-err-${l.id}`
  const bad = err ? { 'aria-invalid': true, 'aria-describedby': errId } : {}
  const save = async () => {
    if (busy) return
    setBusy(true); setErr('')
    try {
      const changed = priceEdit && price !== '' && Number(price) !== Number(l.unit_price)
      const unitChanged = !final && priceEdit && uom.trim() !== '' && uom.trim() !== (l.uom ?? '')
      await api('POST', `/documents/${docId}/lines/${l.id}`, final ? { unit_price: price } : { item_key: key.trim() || undefined, qty: qty === '' ? undefined : qty, ...(changed ? { unit_price: price } : {}), ...(unitChanged ? { uom: uom.trim() } : {}) })
      onSaved(l.line_no)
    } catch (e) { setErr(msg(e)) } finally { setBusy(false) }
  }
  const slim = docOut ? 'max-sm:hidden' : ''
  if (l.is_header) return <tr><th colSpan={docOut ? 6 : 7 + cols.length} scope="colgroup" className="bg-soft text-ink">{l.description}</th></tr>
  const unmapped = Object.entries(l.attrs_unmapped)
  return (
    <tr>
      <td className={slim}>{l.line_no}</td>
      <td>
        {l.description}
        {docOut && cols.filter(f => l.attrs[f.key] != null && l.attrs[f.key] !== '').map(f => <span key={f.key} className="block text-sm">{f.label}: {cell(f, l.attrs[f.key])}</span>)}
        {docOut && l.item_key && <span className="block text-xs text-muted">{l.item_key}</span>}
        {l.needs_review && <span className="badge badge-warn ml-2">{t(S.needsReview)}{l.ocr_confidence !== null ? `, OCR ${Math.round(Number(l.ocr_confidence) * 100)}%` : ''}</span>}
        {l.needs_review && l.review_reason && <p className="text-xs text-warn">{l.review_reason}</p>}
        {unmapped.length > 0 && <p className="text-xs text-muted">{t(S.unmapped)}{unmapped.map(([k, v]) => `${k} = ${String(v)}`).join(', ')}</p>}
        {err && <p id={errId} role="alert" className="text-xs text-warn">{err}</p>}
      </td>
      {!docOut && <td>
        {editable ? <input className="input w-36" aria-label={t({ en: `Item key for line ${l.line_no}`, ms: `Kunci item untuk baris ${l.line_no}`, zh: `第 ${l.line_no} 行的物料代码`, ta: `வரி ${l.line_no} இன் பொருள் குறியீடு` })} value={key} onChange={e => setKey(e.target.value)} {...bad} /> : l.item_key ?? <span className="text-muted">{t(S.notSet)}</span>}
      </td>}
      <td className={`num ${slim}`}>
        {editable ? <input className="input w-24" type="number" min="0" step="any" inputMode="decimal" aria-label={t({ en: `Quantity for line ${l.line_no}`, ms: `Kuantiti untuk baris ${l.line_no}`, zh: `第 ${l.line_no} 行的数量`, ta: `வரி ${l.line_no} இன் அளவு` })} value={qty} onChange={e => setQty(e.target.value)} {...bad} /> : l.qty ? Number(l.qty) : <span className="text-muted">{t(S.notSet)}</span>}
      </td>
      <td className={slim}>{priceEdit && !final ? <input className="input w-24" maxLength={20} value={uom} onChange={e => setUom(e.target.value)} aria-label={t({ en: `Unit for line ${l.line_no}, the unit the cost is per`, ms: `Unit untuk baris ${l.line_no}, unit yang dikenakan kos`, zh: `第 ${l.line_no} 行的单位（成本所对应的单位）`, ta: `வரி ${l.line_no} இன் அலகு (செலவு எந்த அலகுக்கானது)` })} /> : l.uom}</td>
      <td className="num">{!showPrice ? <span className="text-muted">{t(S.hidden)}</span>
        : priceEdit ? <input className="input w-28 max-sm:w-20" type="number" min="0" step="any" inputMode="decimal" aria-label={t({ en: `Unit cost for line ${l.line_no}`, ms: `Kos seunit untuk baris ${l.line_no}`, zh: `第 ${l.line_no} 行的单位成本`, ta: `வரி ${l.line_no} இன் அலகு செலவு` })} value={price} onChange={e => setPrice(e.target.value)} {...bad} />
        : <span className="whitespace-nowrap">{rm(l.unit_price)}</span>}</td>
      <td className="num">{showPrice && total !== null ? <>{priceEdit && nQty > 0
          ? <input className="input w-28 font-semibold max-sm:w-24" type="number" min="0" step="any" inputMode="decimal" aria-label={t({ en: `Line total for line ${l.line_no}: sets the unit price from the quantity`, ms: `Jumlah baris ${l.line_no}: menetapkan harga seunit daripada kuantiti`, zh: `第 ${l.line_no} 行小计：按数量反推单价`, ta: `வரி ${l.line_no} மொத்தம்: அளவிலிருந்து அலகு விலையை அமைக்கும்` })} value={draft ?? total.toFixed(2)}
              onChange={e => { setDraft(e.target.value); const v = Number(e.target.value); if (e.target.value !== '' && Number.isFinite(v)) setPrice(String(+(v / (nQty * (1 - disc / 100))).toFixed(6))) }} onBlur={() => setDraft(null)} />
          : <span className="whitespace-nowrap font-semibold tabular-nums">{rm(total.toFixed(2))}</span>}<span className="block text-xs text-muted tabular-nums">{nQty} × {rm(nPrice.toFixed(2))} {t(S.perUnit)} {uom || l.uom}</span></> : <span className="text-muted">–</span>}
        {final && <button className="btn btn-sm mt-1" aria-disabled={busy || undefined} onClick={save}>{busy ? t(S.saving) : t({ en: `Save line ${l.line_no}`, ms: `Simpan baris ${l.line_no}`, zh: `保存第 ${l.line_no} 行`, ta: `வரி ${l.line_no} ஐச் சேமி` })}</button>}</td>
      {!docOut && cols.map(f => <td key={f.key}>{cell(f, l.attrs[f.key])}</td>)}
      {editable && <td><button className="btn" aria-disabled={busy || undefined} onClick={save}>{busy ? t(S.saving) : t({ en: `Save line ${l.line_no}`, ms: `Simpan baris ${l.line_no}`, zh: `保存第 ${l.line_no} 行`, ta: `வரி ${l.line_no} ஐச் சேமி` })}</button></td>}
    </tr>
  )
}

const HINT: Record<string, Text> = {
  draft: { en: 'Check the prices, then approve the quote. After that it can go to the customer.', ms: 'Semak harga, kemudian luluskan sebut harga. Selepas itu ia boleh dihantar kepada pelanggan.', zh: '请核对价格，然后批准报价。之后即可发送给客户。', ta: 'விலைகளைச் சரிபார்த்து, மேற்கோளை அங்கீகரிக்கவும். அதன் பிறகு வாடிக்கையாளருக்கு அனுப்பலாம்.' },
  approved: { en: 'The quote is ready. Send it by email, WhatsApp or Telegram.', ms: 'Sebut harga sudah sedia. Hantar melalui e-mel, WhatsApp atau Telegram.', zh: '报价已就绪。可通过电子邮件、WhatsApp 或 Telegram 发送。', ta: 'மேற்கோள் தயார். மின்னஞ்சல், WhatsApp அல்லது Telegram மூலம் அனுப்பவும்.' },
  sent: { en: 'Record what the customer answered.', ms: 'Rekod jawapan pelanggan.', zh: '记录客户的答复。', ta: 'வாடிக்கையாளரின் பதிலைப் பதிவு செய்யவும்.' },
  read: { en: 'Record what the customer answered.', ms: 'Rekod jawapan pelanggan.', zh: '记录客户的答复。', ta: 'வாடிக்கையாளரின் பதிலைப் பதிவு செய்யவும்.' },
  accepted: { en: 'The customer said yes. Start the order.', ms: 'Pelanggan bersetuju. Mulakan pesanan.', zh: '客户已接受。开始处理订单。', ta: 'வாடிக்கையாளர் ஏற்றுக்கொண்டார். ஆர்டரைத் தொடங்கவும்.' },
}

export function DetailView({ id, owner }: { id: string; owner: boolean }) {
  useLang()
  const costs = can('view_costs')  // cost, margin and provenance follow the permission; deciding on a quote is an owner power
  const s = useFetch<DocDetail>(`/documents/${id}`)
  const f = useFetch<Field[]>('/fields')
  const [reason, setReason] = useState('')
  const [err, setErr] = useState('')
  const [sending, setSending] = useState(false)
  const [busy, setBusy] = useState('')  // the status being moved to, shown on that button while it runs
  const toast = useToast()
  const d = s.data
  const decide = !!d && can(d.doc.direction === 'out' ? 'approve_quotes' : 'promote_to_cost_book')
  const cols = (f.data ?? []).filter(x => x.show_in_grid).sort((a, b) => a.sort_order - b.sort_order)
  const link = d?.doc.accept_link ?? null
  // While the customer's link is live it records their answer, so the buttons that record it by hand are not offered (they come back if the link ends unused).
  const waitingOnLink = !!d && !!link && d.doc.direction === 'out' && ['sent', 'read'].includes(d.doc.status)
  useEffect(() => { if (!waitingOnLink || MOCK) return; const i = setInterval(() => { if (!document.hidden) s.reload() }, 8000); return () => clearInterval(i) }, [waitingOnLink, s.reload])  // the page follows the customer's answer by itself
  const actions = (d ? NEXT[d.doc.direction][d.doc.status] ?? [] : []).filter(a => !(waitingOnLink && ['accepted', 'rejected'].includes(a.to)) && !(d?.job_id && a.to === 'job_created'))  // accepting on the link already made the order
  const edit = !!d && d.doc.direction === 'in' && REVIEWABLE.includes(d.doc.status)
  const docNo = d?.doc.id === id ? d.doc.doc_no ?? t(S.document) : undefined
  // Arrived by navigation (focus is parked on main): move it to the heading once the document is there.
  useEffect(() => { if (docNo && document.activeElement === document.getElementById('main')) focusTop() }, [docNo])
  const move = async (to: string) => {
    if (busy) return
    if (to === 'sent') return setSending(true)  // how it goes out is a choice: the send box also takes "I sent it myself"
    setBusy(to); setErr('')
    try {
      await api('POST', `/documents/${id}/transition`, { to, reason: reason.trim() || undefined })
      setReason(''); s.reload(); focusTop()
      const st = stageLabel(to), moved = t({ en: `${docNo} moved to ${st}.`, ms: `${docNo} dipindahkan ke ${st}.`, zh: `${docNo} 已转为${st}。`, ta: `${docNo} ${st} நிலைக்கு மாற்றப்பட்டது.` })
      toast(moved)
    } catch (e) { setErr(msg(e)); if (e instanceof ApiError && e.status === 409) s.reload() } finally { setBusy('') }  // 409: the document changed under us, show its real state
  }
  const save = async (path: string, name: string) => {
    setErr('')
    try { await download(path, name); toast(t({ en: `${name} downloaded.`, ms: `${name} dimuat turun.`, zh: `已下载 ${name}。`, ta: `${name} பதிவிறக்கப்பட்டது.` })) } catch (e) { setErr(msg(e)) }
  }
  const lineOf = (lineId?: string) => d?.lines.find(l => l.id === lineId)
  const out = d?.doc.direction === 'out', slim = out ? 'max-sm:hidden' : ''
  const main = d && (
            <div className="grid min-w-0 grid-cols-[minmax(0,1fr)] content-start gap-4 lg:col-start-1">
            <h2 className="mb-2 text-md font-semibold">{t(S.lines)}</h2>
            {edit && !can('upload_documents') && <p className="mb-2 text-sm text-muted">{why('upload_documents')}{t(S.editNeeds)}</p>}
            {edit && can('upload_documents') && <p className="mb-2 text-sm text-muted">{t(S.reviewStep)}</p>}
            {f.error && <p role="alert" className="mb-2 text-sm text-warn">{t({ en: 'Could not load extra columns: ', ms: 'Tidak dapat memuatkan lajur tambahan: ', zh: '无法加载额外列：', ta: 'கூடுதல் நெடுவரிசைகளை ஏற்ற முடியவில்லை: ' })}{f.error}</p>}
            {d.lines.length === 0 ? <p className="card text-muted">{t(S.noLines)}</p> : (
              <TableRegion label={t(S.lines)}>
                <table className={`w-full ${out ? '' : 'min-w-max'}`}>
                  <caption className="sr-only">{t({ en: `Lines of ${d.doc.doc_no ?? 'this document'}`, ms: `Baris bagi ${d.doc.doc_no ?? 'dokumen ini'}`, zh: `${d.doc.doc_no ?? '此文档'} 的明细行`, ta: `${d.doc.doc_no ?? 'இந்த ஆவணம்'} இன் வரிகள்` })}</caption>
                  <thead><tr>
                    <th scope="col" className={slim}>{t(S.thNo)}</th><th scope="col">{t(S.thDesc)}</th>{!out && <th scope="col">{t(S.thKey)}</th>}<th scope="col" className={`text-right ${slim}`}>{t(S.thQty)}</th><th scope="col" className={slim}>{t(S.thUnit)}</th>
                    <th scope="col" className="text-right">{t(d.doc.direction === 'in' ? S.thCost : S.thPrice)}</th>
                    <th scope="col" className="text-right">{t(S.thTotal)}</th>
                    {!out && cols.map(c => <th key={c.key} scope="col">{c.label}</th>)}
                    {edit && can('upload_documents') && <th scope="col">{t(S.thAction)}</th>}
                  </tr></thead>
                  <tbody>{d.lines.map(l => <LineRow key={l.id} docId={id} l={l} cols={cols} edit={edit} docOut={d.doc.direction === 'out'} docStatus={d.doc.status} isOwner={owner} showPrice={costs || d.doc.direction === 'out' || REVIEWABLE.includes(d.doc.status)} onSaved={n => { toast(t({ en: `Line ${n} saved.`, ms: `Baris ${n} disimpan.`, zh: `第 ${n} 行已保存。`, ta: `வரி ${n} சேமிக்கப்பட்டது.` })); s.reload() }} />)}</tbody>
                </table>
              </TableRegion>
            )}
            {out && !MOCK && !d.job_id && <PageSetup title={t(S.change)} hint={t(S.changeHint)} icon="pencil">
            {d.doc.direction === 'out' && d.doc.status === 'draft' && can('manage_contacts') && !MOCK && <DiscountPanel key={`dsc-${id}`} id={id} owner={owner} onChanged={s.reload} />}
            {d.doc.direction === 'out' && d.doc.status === 'draft' && owner && !MOCK && <PriceHints key={`ph-${id}`} id={id} onApplied={s.reload} />}
            {d.doc.direction === 'out' && !MOCK && <QuoteCurrency key={`fx-${id}`} id={id} editable={owner && d.doc.status === 'draft'} currency={d.doc.fx_currency ?? ''} rate={d.doc.fx_rate ?? ''} onSaved={s.reload} />}
            {d.doc.direction === 'out' && !MOCK && <Revisions key={`rev-${id}-${d.doc.status}`} id={id} status={d.doc.status} owner={owner} lines={d.lines} />}
            {d.doc.direction === 'out' && !MOCK && <QuoteOptions key={`opt-${id}`} id={id} editable={owner && d.doc.status === 'draft'} saved={d.doc.options ?? []} onSaved={s.reload} />}
            </PageSetup>}
            <FormAnswer x={d} />
            <Messages list={d.messages} />
            </div>
  )
  const why_ = decide && <label className="flex flex-col gap-1 text-sm font-semibold">{t(S.reason)}
                    <input className="input max-w-md font-normal" value={reason} onChange={e => setReason(e.target.value)} />
                  </label>
  const next = d && (
            <section className="card" aria-labelledby="actions">
              <h2 id="actions" className="text-md font-semibold">{t(out ? S.next : S.decision)}</h2>
              {out && !waitingOnLink && HINT[d.doc.status] && actions.length > 0 && <p className="mt-1 text-sm text-muted">{t(HINT[d.doc.status])}</p>}
              {waitingOnLink && link && <div className="mt-2 grid gap-1 text-sm"><p>{t(S.linkWaiting)}</p>
                <p className="text-muted">{t(S.linkSent)} {new Date(link.created_at).toLocaleDateString(locale())}, {t(link.first_viewed_at ? S.linkOpened : S.linkNotOpened)}. {t(S.linkEnds)} {new Date(link.expires_at).toLocaleDateString(locale())}.</p></div>}
              {out && d.job_id && <p className="mt-2 flex flex-wrap items-center gap-3"><span>{t(S.isOrder)}</span><a className="btn btn-primary" href={`#/deals/${d.job_id}`}>{t(S.openOrder)}</a></p>}
              {!actions.length && !waitingOnLink && !(out && d.job_id) && <p className="text-sm text-muted">{t({ en: `This document is ${stageLabel(d.doc.status)}. No further actions.`, ms: `Dokumen ini ${stageLabel(d.doc.status)}. Tiada tindakan lanjut.`, zh: `此文档状态为${stageLabel(d.doc.status)}。无需进一步操作。`, ta: `இந்த ஆவணம் ${stageLabel(d.doc.status)}. மேலும் செயல்கள் இல்லை.` })}</p>}
              {actions.length > 0 && !decide && !actions.some(a => !a.owner) && <p className="text-sm text-muted">{t(S.ownerDecides)}</p>}
              {actions.some(a => !a.owner || decide) && (
                <>
                  {!out && why_}
                  <div className="mt-3 flex flex-wrap gap-2">
                    {actions.filter(a => !a.owner || decide).map(a => (
                      <button key={a.to} aria-disabled={!!busy || undefined} {...(a.owner ? { onClick: () => move(a.to) } : needs('upload_documents', () => move(a.to)))} className={`btn ${a.primary ? 'btn-primary' : ''} ${a.danger ? 'btn-danger' : ''}`}>{busy === a.to ? t(S.working) : (ACT[a.label] && t(ACT[a.label])) || a.label}</button>
                    ))}
                  </div>
                  {out && decide && <details className="mt-2"><summary className="min-h-11 cursor-pointer py-2 text-sm">{t(S.addReason)}</summary>{why_}</details>}
                </>
              )}
              {err && <p role="alert" className="mt-2 text-sm text-warn">{err}</p>}
            </section>
  )
  const side = d && (
            <aside className="grid gap-6 lg:col-start-2 lg:row-start-1 lg:row-span-2">
            {!out && next}
            <Timeline key={id} id={id} status={d.doc.status} />

            {costs && d.provenance && (
              <section aria-labelledby="prov">
                <h2 id="prov" className="text-md font-semibold">{t(S.prov)} <span className="text-sm font-normal text-muted">{t(S.ownerOnly)}</span></h2>
                {d.provenance.length === 0 ? <p className="card mt-2 text-muted">{t(S.noProv)}</p> : (
                  <ul className="mt-2 grid gap-2">
                    {(() => {
                      // One card per quote line. A line built from several cost items (sheet + vinyl, say) lists each item inside it, and the line margin shows once.
                      const lines: Provenance[][] = []
                      for (const p of d.provenance) { const g = lines.find(x => x[0].line_id === p.line_id); if (g) g.push(p); else lines.push([p]) }
                      return lines.map(rows => {
                        const ln = lineOf(rows[0].line_id)
                        return (
                          <li key={rows[0].line_id} className="card">
                            <p className="font-semibold">{ln ? t({ en: `Line ${ln.line_no}: ${ln.description}`, ms: `Baris ${ln.line_no}: ${ln.description}`, zh: `第 ${ln.line_no} 行：${ln.description}`, ta: `வரி ${ln.line_no}: ${ln.description}` }) : `${t(S.costItem)} ${rows[0].cost_item_id}`}</p>
                            <p className="mt-1 text-sm"><span className="text-muted">{t(S.lineMargin)}: </span><strong>{rm(rows[0].line_margin)}</strong>
                              {rows.length > 1 && <span className="text-muted"> {t({ en: `· from ${rows.length} cost items`, ms: `· daripada ${rows.length} item kos`, zh: `· 由 ${rows.length} 项成本组成`, ta: `· ${rows.length} செலவு உருப்படிகளிலிருந்து` })}</span>}</p>
                            <ul className="mt-2 grid gap-2">
                              {rows.map((p, k) => {
                                const perUnit = Number(p.cost_snapshot) - Number(p.current_unit_cost)
                                // margin impact = cost change x qty of the cost item per unit sold x units sold
                                const total = ln?.qty ? perUnit * Number(p.qty_consumed ?? 1) * Number(ln.qty) : null
                                const name = (p.item_key ?? '').replace(/[_-]+/g, ' ').trim() || `${t(S.costItem)} ${k + 1}`
                                return (
                                  <li key={p.cost_item_id + p.source_line_id} className={rows.length > 1 ? 'rounded-ui border border-soft p-2' : ''}>
                                    {rows.length > 1 && <p className="text-sm font-semibold capitalize">{name}</p>}
                                    <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-3 text-sm">
                                      <dt className="text-muted">{t(S.supplier)}</dt><dd>{p.supplier}</dd>
                                      <dt className="text-muted">{t(S.source)}</dt><dd><a className="link" href={`#/doc/${p.source_doc_id}`}>{p.source_doc_no}</a></dd>
                                      <dt className="text-muted">{t(S.costDate)}</dt><dd>{p.cost_date}</dd>
                                      <dt className="text-muted">{t(S.costUsed)}</dt><dd>{rm(p.cost_snapshot)}</dd>
                                      <dt className="text-muted">{t(S.costNow)}</dt><dd>{rm(p.current_unit_cost)}</dd>
                                    </dl>
                                    {p.cost_is_stale && (
                                      <p className="badge badge-warn mt-2">{(() => { const v = rm(String(Math.abs(total ?? perUnit))), u = total === null; return t({ en: `Cost is stale: margin down ${v}${u ? ' per unit' : ''}`, ms: `Kos lapuk: margin turun ${v}${u ? ' seunit' : ''}`, zh: `成本已过时：利润减少 ${v}${u ? ' /单位' : ''}`, ta: `செலவு பழையது: மார்ஜின் குறைவு ${v}${u ? ' / அலகு' : ''}` }) })()}</p>
                                    )}
                                  </li>
                                )
                              })}
                            </ul>
                          </li>
                        )
                      })
                    })()}
                  </ul>
                )}
              </section>
            )}
            {!costs && <p className="text-sm text-muted">{t(S.noCosts)}</p>}
            </aside>
  )
  return (
    <>
      {!d && <PageHeader crumbs={[{ href: '#/tracker', label: tx('nav.tracker') }]} />}
      <Async s={s} empty={false} rows={5}>
        {d && (
          <>
            <PageHeader crumbs={[{ href: '#/tracker', label: tx('nav.tracker') }, { label: d.doc.doc_no ?? t(S.noDocNo) }]} title={d.doc.doc_no ?? t(S.noDocNo)} status={<Status v={d.doc.status} />}
              meta={<>
                <span>{d.doc.direction === 'in' ? t({ en: `Supplier quote from ${d.doc.party.name}`, ms: `Sebut harga pembekal daripada ${d.doc.party.name}`, zh: `来自 ${d.doc.party.name} 的供应商报价`, ta: `${d.doc.party.name} இடமிருந்து சப்ளையர் மேற்கோள்` }) : t({ en: `Customer quote for ${d.doc.party.name}`, ms: `Sebut harga pelanggan untuk ${d.doc.party.name}`, zh: `给 ${d.doc.party.name} 的客户报价`, ta: `${d.doc.party.name} க்கான வாடிக்கையாளர் மேற்கோள்` })}</span>
                {costs && d.doc.flags.cost_is_stale && <span className="badge badge-warn">{t(S.stale)}</span>}
                <span className="text-muted">{t(S.total)} {rm(d.doc.total)}</span>
              </>}
              actions={d.doc.direction === 'out' && !MOCK && <>
                {can('export_documents') && costs && ['accepted', 'sent', 'read', 'job_created'].includes(d.doc.status) && <>
                  <button type="button" className="btn" onClick={() => save(`/export/bom.xlsx?quote_id=${id}`, `bom-${d.doc.doc_no}.xlsx`)}>{t(S.bom)}</button>
                  <button type="button" className="btn" onClick={() => save(`/export/po.csv?quote_id=${id}`, `po-${d.doc.doc_no}.csv`)}>{t(S.po)}</button>
                </>}
              </>} />

            {out && <div className="mt-4 grid gap-4"><LostMail list={d.messages} />{next}</div>}
            <div className="mt-4 grid gap-6 lg:grid-cols-[minmax(0,1fr)_19rem] lg:grid-rows-[auto_1fr] lg:items-start">
            {out && <div className="min-w-0"><QuotePanel key={id} id={id} status={d.doc.status} may={decide} onChanged={s.reload} send={sending} setSend={setSending} /></div>}
            {main}{side}
            </div>
          </>
        )}
      </Async>
    </>
  )
}
