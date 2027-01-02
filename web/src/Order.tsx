import { TrackLink } from './CustomerPages'
import { STAGE_NAME, workStage } from './orderStage'
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { api, blobUrl, can, download } from './api'
import { MethodPick, methodName } from './PayMethod'
import { dayThere as today } from './zone'
import type { Method } from './PayMethod'
import { Async, PageHeader, Status, msg, rm, useFetch, PageSetup } from './ui'
import { useToast } from './Toast'
import { BuyLane } from './BuyLane'
import { PayQrCard } from './DuitNow'
import { EinvoiceOrderCard } from './Einvoice'
import { DeliveryProof, JobComments, JobMaterials, JobReturns } from './JobExtras'
import { CreditHold, fill } from './Finance'
import { waNumber } from './shopLogic'
import { JobStages } from './Stages'
import { t, useLang, locale } from './i18n'
import type { Text } from './i18n'

// One order's page: the timeline Quote, Order, Proforma, Delivery, Invoice, Receipt and the single next action. It talks to the order chain only
// (src/api/chain.py, src/api/delivery.py): GET /jobs/{id}/chain, POST /jobs/{id}/proforma, /payments, /delivery-orders, /invoice,
// POST /deal-docs/{id}/delivery-link, GET /deal-docs/{id}/pdf, POST /payments/propose-from-slip. Every rule is enforced by the server; the
// buttons only offer what the stage allows. LARIS records payments, it never takes money. Demo / synthetic data only in mock mode.
type Stage = 'awaiting_deposit' | 'in_production' | 'delivered' | 'awaiting_payment' | 'paid'
interface Doc { id: string; kind: 'proforma' | 'delivery_order' | 'invoice' | 'receipt' | 'credit_note'; doc_no: string; status: string; total: string; extra: Record<string, unknown>; issued_at: string; payment_id: string | null }
interface Pay { id: string; amount: string; method: string; reference: string | null; paid_on: string; purpose: string; reverses_payment_id: string | null; is_refund?: boolean; reversed: boolean }
interface Sig { name: string; at: string; problems: string | null; has_mark: boolean }
interface DO { id: string; doc_no: string; status: string; issued_at: string; override_reason: string | null; signature: Sig | null }
interface DepLink { status: 'open' | 'paid' | 'expired' | 'failed'; amount: string; url: string; created_at: string; paid_at: string | null }
interface Sent { status: 'sent' | 'failed' | 'skipped' | 'open'; detail: string | null; at: string }
interface Claim { id: string; what: 'deposit' | 'balance'; amount: string; method: Method; reference: string | null; paid_on: string; has_slip: boolean; created_at: string }
interface Chain {
  claim?: Claim | null
  deposit_link?: DepLink | null; online_pay?: boolean; sent?: Record<string, Sent>; reach?: { email: boolean; telegram: boolean; phone: boolean }
  job: { id: string; title: string | null; quote_id: string | null; status: string; customer: string | null; customer_id?: string | null; quote_no?: string | null; quote_deposit_pct: string | null }
  total: string | null; paid: string; balance: string | null; credited?: string; deposit: { pct: string; amount: string; paid: string } | null; stage: Stage; overdue: string | null
  delivery: { lines: { no: number; ordered: string; issued: string; signed: string; description?: string | null; uom?: string | null }[]; complete: boolean }
  delivery_orders: DO[]; problems: { doc_no: string; note: string; at: string }[]
  invoice: { id: string; doc_no: string; due_on: string | null } | null; documents: Doc[]; payments: Pay[]
}
interface Linked { id: string; kind: string; doc_no: string; status: string; total: string; job_id: string | null; lines: { description: string; qty: string; uom: string; unit_price: string }[] }
interface Slip { amount: string | null; paid_on: string | null; reference: string | null; payer: string | null; confidence: number | null; notice: string }

const O = {
  deals: { en: 'Customers', ms: 'Pelanggan', zh: '客户', ta: 'வாடிக்கையாளர்கள்' },
  deal: { en: 'Order', ms: 'Pesanan', zh: '订单', ta: 'ஆர்டர்' },
  trail: { en: 'Document trail', ms: 'Jejak dokumen', zh: '单据轨迹', ta: 'ஆவணத் தடம்' },
  quote: { en: 'Quote', ms: 'Sebut harga', zh: '报价', ta: 'மேற்கோள்' }, order: { en: 'Order', ms: 'Pesanan', zh: '订单', ta: 'ஆர்டர்' },
  proforma: { en: 'Proforma', ms: 'Proforma', zh: '形式发票', ta: 'புரோஃபார்மா' }, delivery: { en: 'Delivery', ms: 'Penghantaran', zh: '送货', ta: 'டெலிவரி' },
  invoice: { en: 'Invoice', ms: 'Invois', zh: '发票', ta: 'இன்வாய்ஸ்' }, receipt: { en: 'Receipt', ms: 'Resit', zh: '收据', ta: 'ரசீது' },
  credit_note: { en: 'Credit note', ms: 'Nota kredit', zh: '贷项通知单', ta: 'கிரெடிட் நோட்' },
  credited: { en: 'Credited', ms: 'Dikreditkan', zh: '已抵减', ta: 'குறைக்கப்பட்டது' },
  crH: { en: 'Give a credit (wrong, damaged or returned goods)', ms: 'Beri kredit (barang salah, rosak atau dipulangkan)', zh: '开具贷项通知单（错货、损坏或退货）', ta: 'கிரெடிட் கொடு (தவறான, சேதமான அல்லது திரும்பிய பொருள்)' },
  more: { en: 'More for this order', ms: 'Lagi untuk pesanan ini', zh: '此订单的更多操作', ta: 'இந்த ஆர்டருக்கு மேலும்' },
  items: { en: 'What was ordered', ms: 'Apa yang dipesan', zh: '订购内容', ta: 'என்ன ஆர்டர் செய்யப்பட்டது' },
  outOf: { en: '{0} of {1} delivered', ms: '{0} daripada {1} dihantar', zh: '已送 {0}，共 {1}', ta: '{1} இல் {0} டெலிவரி ஆனது' },
  paidOf: { en: '{0} of {1} paid', ms: '{0} daripada {1} dibayar', zh: '已付 {0}，共 {1}', ta: '{1} இல் {0} செலுத்தப்பட்டது' },
  crHint: { en: 'A credit note lowers what the order is worth. If the customer has already paid more than that, the difference goes back to them: you pay it, LARIS records it.', ms: 'Nota kredit mengurangkan nilai pesanan. Jika pelanggan sudah membayar lebih daripada itu, bezanya dipulangkan kepada mereka: anda yang membayar, LARIS merekodkannya.', zh: '贷项通知单会减少订单金额。如果客户已付的款超过该金额，差额须退还客户：由您付款，LARIS 负责记录。', ta: 'கிரெடிட் நோட் ஆர்டரின் மதிப்பைக் குறைக்கும். வாடிக்கையாளர் அதைவிட அதிகம் செலுத்தியிருந்தால், வித்தியாசம் அவருக்குத் திரும்பும்: நீங்கள் செலுத்துங்கள், LARIS பதிவு செய்யும்.' },
  crBack: { en: '{0} goes back to the customer. How did you pay it?', ms: '{0} dipulangkan kepada pelanggan. Bagaimana anda membayarnya?', zh: '须退还客户 {0}。您用什么方式退款？', ta: '{0} வாடிக்கையாளருக்குத் திரும்பும். எப்படிச் செலுத்தினீர்கள்?' },
  crOn: { en: 'Paid back on', ms: 'Dipulangkan pada', zh: '退款日期', ta: 'திருப்பிச் செலுத்திய நாள்' },
  refund: { en: 'refund', ms: 'bayaran balik', zh: '退款', ta: 'திருப்பிச் செலுத்தியது' },
  crAmount: { en: 'Credit amount (RM)', ms: 'Jumlah kredit (RM)', zh: '抵减金额（RM）', ta: 'கிரெடிட் தொகை (RM)' },
  crWhy: { en: 'What went wrong? (printed on the note)', ms: 'Apa yang tidak kena? (dicetak pada nota)', zh: '出了什么问题？（印在单据上）', ta: 'என்ன தவறு? (நோட்டில் அச்சிடப்படும்)' },
  crMake: { en: 'Issue credit note', ms: 'Keluarkan nota kredit', zh: '开具贷项通知单', ta: 'கிரெடிட் நோட் வழங்கு' },
  crDone: { en: 'Credit note issued', ms: 'Nota kredit dikeluarkan', zh: '已开具贷项通知单', ta: 'கிரெடிட் நோட் வழங்கப்பட்டது' },
  delivery_order: { en: 'Delivery order', ms: 'Pesanan penghantaran', zh: '送货单', ta: 'டெலிவரி ஆணை' },
  done: { en: 'done', ms: 'siap', zh: '已完成', ta: 'முடிந்தது' }, now: { en: 'now', ms: 'sekarang', zh: '进行中', ta: 'இப்போது' }, todo: { en: 'not yet', ms: 'belum', zh: '尚未', ta: 'இன்னும் இல்லை' },
  none: { en: 'none (made by hand)', ms: 'tiada (dibuat sendiri)', zh: '无（手动创建）', ta: 'இல்லை (கைமுறையாக)' },
  ...STAGE_NAME,
  late: { en: 'Late', ms: 'Lewat', zh: '逾期', ta: 'தாமதம்' },
  total: { en: 'Order total', ms: 'Jumlah pesanan', zh: '订单总额', ta: 'ஆர்டர் மொத்தம்' }, paidL: { en: 'Paid', ms: 'Dibayar', zh: '已付', ta: 'செலுத்தியது' },
  balance: { en: 'Balance', ms: 'Baki', zh: '余额', ta: 'மீதி' }, deposit: { en: 'Deposit', ms: 'Deposit', zh: '订金', ta: 'முன்பணம்' },
  next: { en: 'Next step', ms: 'Langkah seterusnya', zh: '下一步', ta: 'அடுத்த படி' },
  noPerm: { en: 'You do not have permission for this step. Ask the owner.', ms: 'Anda tiada kebenaran untuk langkah ini. Tanya pemilik.', zh: '您没有此步骤的权限，请询问老板。', ta: 'இந்தப் படிக்கு உங்களுக்கு அனுமதி இல்லை. உரிமையாளரிடம் கேளுங்கள்.' },
  pctL: { en: 'Deposit %', ms: 'Deposit %', zh: '订金 %', ta: 'முன்பண %' },
  pctHint: { en: 'Filled in from the quote. Change it if you agreed something else.', ms: 'Diisi daripada sebut harga. Ubah jika anda bersetuju lain.', zh: '取自报价，如另有约定请修改。', ta: 'மேற்கோளிலிருந்து நிரப்பப்பட்டது. வேறு ஒப்புக்கொண்டிருந்தால் மாற்றவும்.' },
  pctNone: { en: 'The quote has no deposit percentage, so 50% is suggested. Change it if you agreed something else.', ms: 'Sebut harga tiada peratus deposit, jadi 50% dicadangkan. Ubah jika anda bersetuju sebaliknya.', zh: '报价没有订金百分比，因此建议 50%。如有其他约定，请修改。', ta: 'மேற்கோளில் முன்பண சதவீதம் இல்லை, எனவே 50% பரிந்துரைக்கப்படுகிறது. வேறு ஒப்பந்தம் இருந்தால் மாற்றுங்கள்.' },
  issuePf: { en: 'Issue proforma', ms: 'Keluarkan proforma', zh: '开具形式发票', ta: 'புரோஃபார்மா வழங்கு' },
  pfDone: { en: 'Proforma issued', ms: 'Proforma dikeluarkan', zh: '已开具形式发票', ta: 'புரோஃபார்மா வழங்கப்பட்டது' },
  payDep: { en: 'Record the deposit', ms: 'Rekod deposit', zh: '记录订金', ta: 'முன்பணத்தைப் பதிவு செய்' }, payBal: { en: 'Record a payment', ms: 'Rekod bayaran', zh: '记录付款', ta: 'பணத்தைப் பதிவு செய்' },
  amount: { en: 'Amount (RM)', ms: 'Jumlah (RM)', zh: '金额（RM）', ta: 'தொகை (RM)' }, method: { en: 'Method', ms: 'Kaedah', zh: '方式', ta: 'முறை' },
  ref: { en: 'Reference (optional)', ms: 'Rujukan (pilihan)', zh: '参考号（可选）', ta: 'குறிப்பு எண் (விருப்பம்)' }, date: { en: 'Date received', ms: 'Tarikh diterima', zh: '收款日期', ta: 'பெற்ற தேதி' },
  chequeNo: { en: 'Cheque number', ms: 'Nombor cek', zh: '支票号码', ta: 'காசோலை எண்' },
  chequeHint: { en: 'Record a cheque once your bank has cleared it.', ms: 'Rekod cek selepas bank anda menjelaskannya.', zh: '支票兑现后再登记。', ta: 'உங்கள் வங்கி காசோலையைத் தீர்த்த பிறகு பதிவு செய்யவும்.' },
  payAny: { en: 'Record a payment (cash, QR, e-wallet, bank, cheque)', ms: 'Rekod bayaran (tunai, QR, e-dompet, bank, cek)', zh: '登记付款（现金、二维码、电子钱包、银行、支票）', ta: 'பணத்தைப் பதிவு செய் (ரொக்கம், QR, மின்-பணப்பை, வங்கி, காசோலை)' },
  clH: { en: 'The customer says they paid {0}', ms: 'Pelanggan berkata mereka telah membayar {0}', zh: '客户表示已付款 {0}', ta: 'வாடிக்கையாளர் {0} செலுத்தியதாகக் கூறுகிறார்' },
  clDo: { en: 'Look in your bank or e-wallet first, or count the cash. Then record it below, or say it did not arrive.', ms: 'Semak bank atau e-dompet anda dahulu, atau kira tunai. Kemudian rekod di bawah, atau nyatakan ia belum diterima.', zh: '请先核对银行或电子钱包，或清点现金，然后在下方登记，或说明未收到。', ta: 'முதலில் உங்கள் வங்கி அல்லது மின்-பணப்பையைப் பாருங்கள், அல்லது ரொக்கத்தை எண்ணுங்கள். பிறகு கீழே பதிவு செய்யுங்கள், அல்லது வரவில்லை எனக் கூறுங்கள்.' },
  clSlip: { en: 'The slip the customer sent', ms: 'Slip yang dihantar pelanggan', zh: '客户发来的付款凭证', ta: 'வாடிக்கையாளர் அனுப்பிய சீட்டு' },
  clNo: { en: 'It did not arrive', ms: 'Ia belum diterima', zh: '未收到', ta: 'வரவில்லை' },
  clWhy: { en: 'Tell the customer why (they see this on their order page)', ms: 'Beritahu pelanggan sebabnya (dipaparkan di halaman pesanan mereka)', zh: '告诉客户原因（会显示在客户的订单页）', ta: 'காரணத்தைக் கூறுங்கள் (வாடிக்கையாளர் தமது ஆர்டர் பக்கத்தில் காண்பார்)' },
  clWhyD: { en: 'We do not see this payment in our account yet. Please check it and send it again.', ms: 'Kami belum nampak bayaran ini dalam akaun kami. Sila semak dan hantar semula.', zh: '我们的账户中尚未看到这笔付款，请核对后重新提交。', ta: 'இந்தப் பணம் எங்கள் கணக்கில் இன்னும் வரவில்லை. சரிபார்த்து மீண்டும் அனுப்பவும்.' },
  clTell: { en: 'Tell the customer', ms: 'Beritahu pelanggan', zh: '告知客户', ta: 'வாடிக்கையாளரிடம் கூறு' }, clTold: { en: 'The customer can see this now', ms: 'Pelanggan boleh melihatnya sekarang', zh: '客户现在可以看到', ta: 'வாடிக்கையாளர் இப்போது இதைப் பார்க்கலாம்' },
  clRec: { en: 'It arrived: record it', ms: 'Sudah diterima: rekodkan', zh: '已收到：登记', ta: 'வந்துவிட்டது: பதிவு செய்' },
  record: { en: 'Record payment', ms: 'Rekod bayaran', zh: '记录付款', ta: 'பணத்தைப் பதிவு செய்' },
  recorded: { en: 'Payment recorded, receipt', ms: 'Bayaran direkodkan, resit', zh: '付款已记录，收据', ta: 'பணம் பதிவானது, ரசீது' },
  slip: { en: 'Read a payment slip (optional)', ms: 'Baca slip bayaran (pilihan)', zh: '读取付款单据（可选）', ta: 'பணச் சீட்டைப் படி (விருப்பம்)' },
  slipRead: { en: 'Reading the slip...', ms: 'Membaca slip...', zh: '正在读取单据...', ta: 'சீட்டைப் படிக்கிறது...' },
  slipFrom: { en: 'Filled in from the slip. Sender:', ms: 'Diisi daripada slip. Penghantar:', zh: '已根据单据填写。付款人：', ta: 'சீட்டிலிருந்து நிரப்பப்பட்டது. அனுப்பியவர்:' },
  slipNote: { en: 'A slip is not proof of money received: check your bank before confirming.', ms: 'Slip bukan bukti wang diterima: semak bank anda sebelum mengesahkan.', zh: '单据不能证明款项已到账：确认前请先查看您的银行账户。', ta: 'சீட்டு பணம் வந்ததற்கான சான்று அல்ல: உறுதிப்படுத்தும் முன் உங்கள் வங்கியைச் சரிபார்க்கவும்.' },
  mkDo: { en: 'Create delivery order', ms: 'Buat pesanan penghantaran', zh: '创建送货单', ta: 'டெலிவரி ஆணையை உருவாக்கு' },
  doHint: { en: 'Delivers everything still to go. The customer signs on their own phone from a link.', ms: 'Menghantar semua yang tinggal. Pelanggan menandatangani di telefon sendiri melalui pautan.', zh: '送出所有剩余货物。客户通过链接在自己的手机上签收。', ta: 'மீதமுள்ள அனைத்தையும் வழங்கும். வாடிக்கையாளர் இணைப்பு மூலம் தம் தொலைபேசியில் கையொப்பமிடுவார்.' },
  skipDep: { en: 'Deliver before the deposit (owner)', ms: 'Hantar sebelum deposit (pemilik)', zh: '订金到账前先送货（老板）', ta: 'முன்பணத்துக்கு முன் வழங்கு (உரிமையாளர்)' },
  skipSign: { en: 'No signature? Make the invoice', ms: 'Tiada tandatangan? Buat invois', zh: '没有签收？直接开发票', ta: 'கையொப்பம் இல்லையா? விலைப்பட்டியலை உருவாக்கு' },
  why: { en: 'Reason (kept on the document)', ms: 'Sebab (disimpan pada dokumen)', zh: '原因（记录在单据上）', ta: 'காரணம் (ஆவணத்தில் சேமிக்கப்படும்)' },
  mkInv: { en: 'Issue invoice', ms: 'Keluarkan invois', zh: '开具发票', ta: 'இன்வாய்ஸ் வழங்கு' },
  due: { en: 'Due date (optional, from the payment terms if blank)', ms: 'Tarikh tamat (pilihan, ikut terma bayaran jika kosong)', zh: '到期日（可选，留空则按付款条款）', ta: 'கடைசி தேதி (விருப்பம், காலியெனில் கட்டண விதிப்படி)' },
  allDone: { en: 'Everything is paid. Nothing more to do.', ms: 'Semua telah dibayar. Tiada lagi untuk dibuat.', zh: '已全部付清，无需再操作。', ta: 'அனைத்தும் செலுத்தப்பட்டது. வேறு எதுவும் தேவையில்லை.' },
  waitSign: { en: 'Waiting for the customer to sign for the delivery.', ms: 'Menunggu pelanggan menandatangani penerimaan.', zh: '等待客户签收。', ta: 'வாடிக்கையாளர் கையொப்பமிடக் காத்திருக்கிறது.' },
  dels: { en: 'Delivery orders', ms: 'Pesanan penghantaran', zh: '送货单', ta: 'டெலிவரி ஆணைகள்' },
  waiting: { en: 'Waiting for signature', ms: 'Menunggu tandatangan', zh: '等待签收', ta: 'கையொப்பத்திற்காகக் காத்திருக்கிறது' },
  signed: { en: 'Signed by', ms: 'Ditandatangani oleh', zh: '签收人', ta: 'கையொப்பமிட்டவர்' },
  problem: { en: 'Problem reported:', ms: 'Masalah dilaporkan:', zh: '已报告问题：', ta: 'தெரிவித்த சிக்கல்:' },
  link: { en: 'Get customer link', ms: 'Dapatkan pautan pelanggan', zh: '获取客户链接', ta: 'வாடிக்கையாளர் இணைப்பைப் பெறு' },
  linkL: { en: 'Customer link (shown once; send it to the customer)', ms: 'Pautan pelanggan (dipaparkan sekali; hantar kepada pelanggan)', zh: '客户链接（只显示一次，请发给客户）', ta: 'வாடிக்கையாளர் இணைப்பு (ஒருமுறை மட்டும்; வாடிக்கையாளருக்கு அனுப்பவும்)' },
  copy: { en: 'Copy link', ms: 'Salin pautan', zh: '复制链接', ta: 'இணைப்பை நகலெடு' }, copied: { en: 'Link copied', ms: 'Pautan disalin', zh: '链接已复制', ta: 'இணைப்பு நகலெடுக்கப்பட்டது' },
  docs: { en: 'Documents', ms: 'Dokumen', zh: '单据', ta: 'ஆவணங்கள்' }, pdf: { en: 'Download PDF', ms: 'Muat turun PDF', zh: '下载 PDF', ta: 'PDF பதிவிறக்கு' },
  docNo: { en: 'Number', ms: 'Nombor', zh: '编号', ta: 'எண்' }, type: { en: 'Type', ms: 'Jenis', zh: '类型', ta: 'வகை' }, st: { en: 'Status', ms: 'Status', zh: '状态', ta: 'நிலை' },
  pays: { en: 'Payments', ms: 'Bayaran', zh: '付款', ta: 'கட்டணங்கள்' }, reversed: { en: 'reversed', ms: 'dibatalkan', zh: '已冲销', ta: 'திரும்பப்பெற்றது' },
  linked: { en: 'Customer PO and sales order', ms: 'PO pelanggan dan pesanan jualan', zh: '客户采购单与销售订单', ta: 'வாடிக்கையாளர் PO மற்றும் விற்பனை ஆணை' },
  mkSo: { en: 'Make a sales order from the quote', ms: 'Buat pesanan jualan daripada sebut harga', zh: '由报价生成销售订单', ta: 'மேற்கோளிலிருந்து விற்பனை ஆணையை உருவாக்கு' },
  soMade: { en: 'Sales order made', ms: 'Pesanan jualan dibuat', zh: '已生成销售订单', ta: 'விற்பனை ஆணை உருவாக்கப்பட்டது' },
  prep: { en: 'LARIS records payments and never takes money. Each paper goes to the customer when you issue it, on Telegram or by email, if you have saved one of them.', ms: 'LARIS merekod bayaran dan tidak pernah mengambil wang. Setiap dokumen dihantar kepada pelanggan apabila anda mengeluarkannya, melalui Telegram atau e-mel, jika anda sudah menyimpan salah satunya.', zh: 'LARIS 只记录付款，从不收取款项。只要您已保存客户的 Telegram 或电子邮件，每份单据开出时就会发送给客户。', ta: 'LARIS கட்டணங்களைப் பதிவு செய்கிறது, பணத்தை எடுப்பதில்லை. வாடிக்கையாளரின் Telegram அல்லது மின்னஞ்சல் சேமிக்கப்பட்டிருந்தால், ஒவ்வொரு ஆவணமும் வழங்கும்போதே அனுப்பப்படும்.' },
  paidEarly: { en: 'Paid in full. This is still to do:', ms: 'Telah dibayar penuh. Ini masih perlu dibuat:', zh: '已全额付清。还需完成：', ta: 'முழுவதும் செலுத்தப்பட்டது. இன்னும் செய்ய வேண்டியது:' },
  working: { en: 'Working...', ms: 'Sedang diproses...', zh: '处理中...', ta: 'செயலாக்குகிறது...' },
} satisfies Record<string, Text>
const TT = (k: keyof typeof O) => t(O[k])
const newKey = () => (crypto.randomUUID?.() ?? `k-${Date.now()}-${Math.random().toString(36).slice(2)}`)

type Run = (fn: () => Promise<string>) => Promise<void>
const Step = ({ n, label, state, href, hint }: { n: number; label: string; state: 'done' | 'now' | 'todo'; href?: string; hint?: string }) => {
  const inner = <>{label}<span className="sr-only"> ({TT(state)})</span></>
  const cls = `chip ${state === 'done' ? 'chip-accepted' : state === 'now' ? 'chip-approved' : 'chip-draft'}`
  return <li className="flex items-center gap-1">{n > 1 && <span aria-hidden="true" className="text-muted">&rarr;</span>}
    {href ? <a href={href} className={`${cls} min-h-11`} aria-current={state === 'now' ? 'step' : undefined}>{inner}</a> : <span className={cls} title={hint} aria-current={state === 'now' ? 'step' : undefined}>{inner}</span>}</li>
}

function PayForm({ c, purpose, run }: { c: Chain; purpose: 'deposit' | 'balance'; run: Run }) {
  const left = purpose === 'deposit' && c.deposit ? Math.max(0, Number(c.deposit.amount) - Number(c.deposit.paid)) : Number(c.balance ?? 0)
  const toast = useToast()
  const k = c.claim  // what the customer says they paid fills the form in; the shop still checks every field
  const [amount, setAmount] = useState(k ? Number(k.amount).toFixed(2) : left > 0 ? left.toFixed(2) : '')
  const [method, setMethod] = useState<Method>(k?.method ?? 'duitnow')
  const [reference, setReference] = useState(k?.reference ?? '')
  const [paidOn, setPaidOn] = useState(k?.paid_on ?? today())
  const [key, setKey] = useState(newKey)  // the same key is sent again on a retry, so a double tap records once
  const [slip, setSlip] = useState<Slip>()
  const [reading, setReading] = useState(false)
  const file = useRef<HTMLInputElement>(null)
  const read = async (f: File) => {
    setReading(true)
    try {
      const fd = new FormData(); fd.append('image', f)
      const p = await api<Slip>('POST', '/payments/propose-from-slip', fd)
      setSlip(p)
      if (p.amount) setAmount(String(Number(p.amount).toFixed(2)))
      if (p.paid_on) setPaidOn(p.paid_on)
      if (p.reference) setReference(p.reference)
    } catch (e) { toast.error(msg(e)) } finally { setReading(false); if (file.current) file.current.value = '' }
  }
  const submit = () => run(async () => {
    const r = await api<{ receipt: { doc_no: string } | null }>('POST', `/jobs/${c.job.id}/payments`, {
      amount: amount.trim(), method, reference: reference.trim() || undefined, paid_on: paidOn, purpose: k?.what ?? purpose, idempotency_key: key, claim_id: k?.id,
      extraction: slip ? { amount: slip.amount, paid_on: slip.paid_on, reference: slip.reference, payer: slip.payer, confidence: slip.confidence } : undefined })
    setKey(newKey()); setSlip(undefined); setReference('')
    return `${TT('recorded')} ${r.receipt?.doc_no ?? ''}`
  })
  return (
    <form className="grid gap-3" onSubmit={e => { e.preventDefault(); void submit() }} aria-label={TT(purpose === 'deposit' ? 'payDep' : 'payBal')}>
      <MethodPick label={TT('method')} name="pay-method" value={method} set={setMethod} />
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="grid gap-1 text-sm"><span>{TT('amount')}</span><input className="input" inputMode="decimal" value={amount} onChange={e => setAmount(e.target.value)} /></label>
        <label className="grid gap-1 text-sm"><span>{TT(method === 'cheque' ? 'chequeNo' : 'ref')}</span><input className="input" maxLength={100} value={reference} onChange={e => setReference(e.target.value)} /></label>
        <label className="grid gap-1 text-sm"><span>{TT('date')}</span><input className="input" type="date" max={today()} value={paidOn} onChange={e => setPaidOn(e.target.value)} /></label>
      </div>
      <p className="text-sm text-muted">{TT(method === 'cheque' ? 'chequeHint' : 'slipNote')}</p>
      {!k?.has_slip && <label className="grid gap-1 text-sm"><span>{TT('slip')}</span>
        <input ref={file} className="input py-2" type="file" accept="image/*" disabled={reading} onChange={e => { const f = e.target.files?.[0]; if (f) void read(f) }} /></label>}
      {reading && <p role="status" className="text-sm text-muted">{TT('slipRead')}</p>}
      {slip && <p className="text-sm">{slip.payer ? `${TT('slipFrom')} ${slip.payer}. ` : ''}<b>{TT('slipNote')}</b></p>}
      <div><button className="btn btn-primary" disabled={!Number(amount) || !paidOn}>{TT(k ? 'clRec' : 'record')}</button></div>
    </form>
  )
}

// The customer pressed "I have paid" on their order page (src/api/payment_claims.py). Their slip, then: it arrived, or it did not.
function PayPart({ c, purpose, run }: { c: Chain; purpose: 'deposit' | 'balance'; run: Run }) {
  const k = c.claim, toast = useToast()
  const [pic, setPic] = useState(''), [why, setWhy] = useState(TT('clWhyD'))
  useEffect(() => {
    if (!k?.has_slip) return
    let url = '', gone = false
    blobUrl(`/payment-claims/${k.id}/slip`).then(u => { if (gone) URL.revokeObjectURL(u); else { url = u; setPic(u) } }, e => toast.error(msg(e)))
    return () => { gone = true; setPic(''); if (url) URL.revokeObjectURL(url) }
  }, [k?.id])  // eslint-disable-line react-hooks/exhaustive-deps
  if (!k) return <PayForm key="hand" c={c} purpose={purpose} run={run} />
  return (
    <div className="grid gap-3">
      <p className="font-semibold">{TT('clH').replace('{0}', rm(k.amount))}</p>
      <p>{[methodName(k.method), new Date(k.paid_on + 'T00:00:00').toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' }), k.reference].filter(Boolean).join(' · ')}</p>
      {pic && <a href={pic} target="_blank" rel="noreferrer" className="justify-self-start"><img src={pic} alt={TT('clSlip')} className="max-h-72 max-w-full rounded-ui border border-hairline" /></a>}
      <p className="text-sm">{TT('clDo')}</p>
      <PayForm key={k.id} c={c} purpose={purpose} run={run} />
      <details><summary className="min-h-11 cursor-pointer py-2 text-sm font-semibold">{TT('clNo')}</summary>
        <form className="mt-2 grid gap-2" onSubmit={e => { e.preventDefault(); void run(async () => { await api('POST', `/payment-claims/${k.id}/refuse`, { reason: why.trim() }); return TT('clTold') }) }}>
          <label className="grid gap-1 text-sm"><span>{TT('clWhy')}</span><textarea className="input" rows={2} maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /></label>
          <div><button className="btn" disabled={why.trim().length < 3}>{TT('clTell')}</button></div></form></details>
    </div>
  )
}

function CreditForm({ c, run, busy }: { c: Chain; run: Run; busy: boolean }) {
  const [amount, setAmount] = useState('')
  const [why, setWhy] = useState('')
  const [method, setMethod] = useState<Method>('transfer')
  const [ref, setRef] = useState('')
  const [on, setOn] = useState(today())
  const n = Number(amount), total = Number(c.total ?? 0), paid = Number(c.paid)
  const back = n > 0 && n <= total ? Math.max(0, Math.round((paid - (total - n)) * 100) / 100) : 0  // they have paid this much more than the order is then worth
  return (
    <PageSetup title={TT('crH')} icon="back">
      <form className="grid gap-3" onSubmit={e => { e.preventDefault(); void run(async () => { const r = await api<{ doc_no: string }>('POST', `/jobs/${c.job.id}/credit-notes`, { amount: amount.trim(), reason: why.trim(), ...(back > 0 && { refund_method: method, refund_reference: ref.trim() || undefined, refunded_on: on }) }); setAmount(''); setWhy(''); return `${TT('crDone')} ${r.doc_no}` }) }}>
        <p className="text-sm text-muted">{TT('crHint')}</p>
        <div className="grid gap-3 sm:grid-cols-[10rem_1fr]">
          <label className="grid gap-1 text-sm"><span>{TT('crAmount')}</span><input className="input" inputMode="decimal" value={amount} onChange={e => setAmount(e.target.value)} /></label>
          <label className="grid gap-1 text-sm"><span>{TT('crWhy')}</span><input className="input" maxLength={200} value={why} onChange={e => setWhy(e.target.value)} /></label>
        </div>
        {back > 0 && <>
          <MethodPick label={TT('crBack').replace('{0}', rm(back.toFixed(2)))} name="refund-method" value={method} set={setMethod} />
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="grid gap-1 text-sm"><span>{TT('ref')}</span><input className="input" maxLength={100} value={ref} onChange={e => setRef(e.target.value)} /></label>
            <label className="grid gap-1 text-sm"><span>{TT('crOn')}</span><input className="input" type="date" max={today()} value={on} onChange={e => setOn(e.target.value)} /></label>
          </div></>}
        <div><button className="btn btn-primary" disabled={busy || !(n > 0 && (n < total || n === total && paid > 0)) || !on || why.trim().length < 3}>{TT('crMake')}</button></div>
      </form>
    </PageSetup>
  )
}

type Link = { url: string; qr?: string }

function NextStep({ c, owner, run, busy, onLink }: { c: Chain; owner: boolean; run: Run; busy: boolean; onLink: (id: string, link: Link) => void }) {
  const ok = (k: string) => owner || can(k)
  const [pct, setPct] = useState(c.job.quote_deposit_pct ? String(Number(c.job.quote_deposit_pct)) : '50')  // 50 = the server's default when nothing is agreed (DEFAULT_DEPOSIT_PCT)
  const [due, setDue] = useState('')
  const [why, setWhy] = useState('')
  const hasPf = c.documents.some(d => d.kind === 'proforma' && d.status !== 'void')
  const left = c.delivery.lines.some(l => Number(l.issued) < Number(l.ordered))
  const mkDo = (override?: string) => run(async () => {
    const d = await api<{ id: string; doc_no: string }>('POST', `/jobs/${c.job.id}/delivery-orders`, override ? { override_reason: override } : {})
    try { onLink(d.id, await api<Link>('POST', `/deal-docs/${d.id}/delivery-link?send=1`)) } catch { /* no public address yet: the delivery panel offers the link again */ }
    return `${TT('delivery_order')} ${d.doc_no}`
  })
  const st = workStage(c)
  const title = st === 'paid' ? '' : st === 'awaiting_deposit' ? TT(hasPf ? 'payDep' : 'issuePf') : st === 'awaiting_payment' ? TT('payBal') : st === 'in_production' ? (left ? TT('mkDo') : '') : TT('mkInv')
  let body: ReactNode
  if (st === 'paid') body = <p>{TT('allDone')}</p>
  else if (st === 'awaiting_deposit' && !hasPf) body = !ok('issue_proforma') ? <p>{TT('noPerm')}</p> : (
    <form className="grid gap-2" onSubmit={e => { e.preventDefault(); void run(async () => { const r = await api<{ doc_no: string }>('POST', `/jobs/${c.job.id}/proforma`, { deposit_pct: pct.trim() ? Number(pct) : undefined }); return `${TT('pfDone')} ${r.doc_no}` }) }}>
      <label className="grid gap-1 text-sm"><span>{TT('pctL')}</span><input className="input w-28" inputMode="decimal" value={pct} onChange={e => setPct(e.target.value)} /></label>
      <p className="text-sm text-muted">{c.job.quote_deposit_pct ? TT('pctHint') : TT('pctNone')}</p>
      <div><button className="btn btn-primary" disabled={busy || !pct.trim()}>{TT('issuePf')}</button></div>
    </form>)
  else if (st === 'awaiting_deposit' || st === 'awaiting_payment') body = !ok('record_payments') ? <p>{TT('noPerm')}</p> : <>
    <PayPart c={c} purpose={st === 'awaiting_deposit' ? 'deposit' : 'balance'} run={run} />
    {st === 'awaiting_deposit' && <DepositLink c={c} owner={owner} run={run} busy={busy} />}
    {st === 'awaiting_deposit' && owner && left && (
      <details className="mt-2"><summary className="min-h-11 cursor-pointer py-2 text-sm font-semibold">{TT('skipDep')}</summary>
        <form className="mt-2 grid gap-2" onSubmit={e => { e.preventDefault(); void mkDo(why.trim()) }}>
          <label className="grid gap-1 text-sm"><span>{TT('why')}</span><input className="input" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /></label>
          <div><button className="btn" disabled={busy || why.trim().length < 3}>{TT('mkDo')}</button></div></form></details>)}
  </>
  else if (st === 'in_production') body = !left ? <><p>{TT('waitSign')}</p>
    {ok('issue_invoice') && !c.invoice && <details><summary className="min-h-11 cursor-pointer py-2 text-sm font-semibold">{TT('skipSign')}</summary>
      <form className="mt-2 grid gap-2" onSubmit={e => { e.preventDefault(); void run(async () => { const r = await api<{ doc_no: string }>('POST', `/jobs/${c.job.id}/invoice`, { override_reason: why.trim() }); return `${TT('invoice')} ${r.doc_no}` }) }}>
        <label className="grid gap-1 text-sm"><span>{TT('why')}</span><input className="input" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /></label>
        <div><button className="btn" disabled={busy || why.trim().length < 3}>{TT('mkInv')}</button></div></form></details>}</> : !ok('issue_delivery') ? <p>{TT('noPerm')}</p> : <>
    <p className="text-sm text-muted">{TT('doHint')}</p><div><button className="btn btn-primary" disabled={busy} onClick={() => void mkDo()}>{TT('mkDo')}</button></div></>
  else body = !ok('issue_invoice') ? <p>{TT('noPerm')}</p> : (  // delivered: the invoice is next
    <form className="grid gap-2" onSubmit={e => { e.preventDefault(); void run(async () => { const r = await api<{ doc_no: string }>('POST', `/jobs/${c.job.id}/invoice`, due ? { due_on: due } : {}); return `${TT('invoice')} ${r.doc_no}` }) }}>
      <label className="grid gap-1 text-sm"><span>{TT('due')}</span><input className="input w-48" type="date" min={today()} value={due} onChange={e => setDue(e.target.value)} /></label>
      <div><button className="btn btn-primary" disabled={busy}>{TT('mkInv')}</button></div>
    </form>)
  return <section aria-label={TT('next')} className="card mb-4 grid gap-3" data-guide="deals-actions"><h2 className="text-lg font-semibold">{TT('next')}</h2>{c.stage === 'paid' && st !== 'paid' && <p>{TT('paidEarly')}</p>}{title && <p className="font-semibold">{title}</p>}{body}</section>
}

function Delivery({ c, owner, run, links, onLink }: { c: Chain; owner: boolean; run: Run; links: Record<string, Link>; onLink: (id: string, link: Link) => void }) {
  const toast = useToast()
  const ok = owner || can('issue_delivery')
  if (!c.delivery_orders.some(d => d.status !== 'void' && (!d.signature || d.signature.problems))) return null  // all signed and nothing wrong: the papers list says who signed
  const get = (id: string) => run(async () => { onLink(id, await api<Link>('POST', `/deal-docs/${id}/delivery-link`)); return TT('link') })
  return (
    <section aria-label={TT('dels')} className="card mb-4 grid gap-3"><h2 className="text-lg font-semibold">{TT('dels')}</h2>
      <ul className="grid gap-3">{c.delivery_orders.filter(d => d.status !== 'void').map(d => (
        <li key={d.id} className="grid gap-2 rounded-ui border border-hairline p-3">
          <p className="flex flex-wrap items-center gap-2"><b>{d.doc_no}</b>
            <span className={`chip ${d.signature ? 'chip-accepted' : 'chip-draft'}`}>{d.signature ? `${TT('signed')} ${d.signature.name}` : TT('waiting')}</span>
            {d.signature && <span className="text-sm text-muted">{new Date(d.signature.at).toLocaleString(locale())}</span>}</p>
          {d.signature?.problems && <p className="text-sm text-warn">{TT('problem')} {d.signature.problems}</p>}
          <div className="flex flex-wrap items-center gap-2">
            {!d.signature && ok && <button className="btn" onClick={() => void get(d.id)}>{TT('link')}</button>}
            <button className="btn" onClick={() => void download(`/deal-docs/${d.id}/pdf`, `${d.doc_no}.pdf`).catch(e => toast.error(msg(e)))}>{TT('pdf')}</button>
          </div>
          {!d.signature && ok && c.reach && Object.values(c.reach).some(Boolean) && <div className="flex flex-wrap items-center gap-2 text-sm"><span className="text-muted">{t(D.signBy)}</span>
            <SendBy c={c} what={d.doc_no} run={run} send={async ch => { const r = await api<Link & { sent: Sent }>('POST', `/deal-docs/${d.id}/delivery-link?send=1&channel=${ch}`); onLink(d.id, r); return r.sent }} /></div>}
          {links[d.id] && <div className="grid gap-1"><label className="grid gap-1 text-sm"><span>{TT('linkL')}</span>
            <input className="input" readOnly value={links[d.id].url} onFocus={e => e.currentTarget.select()} /></label>
            <div><button className="btn" onClick={() => { void navigator.clipboard?.writeText(links[d.id].url).then(() => toast(TT('copied')), () => toast(links[d.id].url)) }}>{TT('copy')}</button></div>
            {links[d.id].qr && <img className="size-48 rounded-ui bg-white p-1" alt={t(D.scan)} src={`data:image/svg+xml,${encodeURIComponent(links[d.id].qr!)}`} />}
            {links[d.id].qr && <p className="text-sm text-muted">{t(D.scan)}</p>}</div>}
        </li>))}</ul>
    </section>
  )
}

const D = {
  h: { en: 'Deposit payment', ms: 'Bayaran deposit', zh: '订金付款', ta: 'முன்பண கட்டணம்' },
  open: { en: 'Waiting for the customer to pay', ms: 'Menunggu pelanggan membayar', zh: '等待客户付款', ta: 'வாடிக்கையாளர் செலுத்த காத்திருக்கிறது' },
  paid: { en: 'Deposit paid and recorded', ms: 'Deposit dibayar dan direkod', zh: '订金已付并入账', ta: 'முன்பணம் செலுத்தப்பட்டு பதிவானது' },
  expired: { en: 'Link expired: send a new one', ms: 'Pautan tamat: hantar yang baharu', zh: '链接已过期：请重新发送', ta: 'இணைப்பு காலாவதி: புதியதை அனுப்பு' },
  send: { en: 'Send the payment link', ms: 'Hantar pautan bayaran', zh: '发送付款链接', ta: 'கட்டண இணைப்பை அனுப்பு' },
  check: { en: 'Check now', ms: 'Semak sekarang', zh: '立即检查', ta: 'இப்போது சரிபார்' },
  sendDoc: { en: 'Send', ms: 'Hantar', zh: '发送', ta: 'அனுப்பு' },
  again: { en: 'Send again', ms: 'Hantar semula', zh: '再次发送', ta: 'மீண்டும் அனுப்பு' },
  sent: { en: 'Sent', ms: 'Dihantar', zh: '已发送', ta: 'அனுப்பப்பட்டது' },
  lost: { en: 'The email did not arrive. Check the address.', ms: 'E-mel tidak sampai. Semak alamat.', zh: '邮件未送达，请核对地址。', ta: 'மின்னஞ்சல் சென்றடையவில்லை. முகவரியைச் சரிபார்க்கவும்.' },
  failed: { en: 'Not sent', ms: 'Tidak dihantar', zh: '未发送', ta: 'அனுப்பப்படவில்லை' },
  sendBy: { en: 'Send {0} by {1}', ms: 'Hantar {0} melalui {1}', zh: '通过{1}发送 {0}', ta: '{0} ஐ {1} மூலம் அனுப்பு' },
  email: { en: 'Email', ms: 'E-mel', zh: '电子邮件', ta: 'மின்னஞ்சல்' },
  waReady: { en: 'WhatsApp is open with the message ready. Press send there.', ms: 'WhatsApp dibuka dengan mesej yang sedia. Tekan hantar di sana.', zh: 'WhatsApp 已打开，信息已写好，请在那里按发送。', ta: 'WhatsApp திறந்துள்ளது, செய்தி தயார். அங்கே அனுப்பு என்பதை அழுத்தவும்.' },
  waBlocked: { en: 'The browser blocked the WhatsApp window. Allow pop-ups for this page, then try again.', ms: 'Pelayar menyekat tetingkap WhatsApp. Benarkan pop timbul untuk halaman ini, kemudian cuba lagi.', zh: '浏览器拦截了 WhatsApp 窗口。请允许此页面弹出窗口后重试。', ta: 'உலாவி WhatsApp சாளரத்தைத் தடுத்தது. இந்தப் பக்கத்திற்கு பாப்-அப்களை அனுமதித்து மீண்டும் முயலவும்.' },
  nowhere: { en: 'No email, phone or Telegram is saved for this customer, so papers cannot be sent from here.', ms: 'Tiada e-mel, telefon atau Telegram disimpan untuk pelanggan ini, jadi dokumen tidak boleh dihantar dari sini.', zh: '此客户没有保存电子邮件、电话或 Telegram，因此无法从这里发送单据。', ta: 'இந்த வாடிக்கையாளருக்கு மின்னஞ்சல், தொலைபேசி அல்லது Telegram சேமிக்கப்படவில்லை, எனவே இங்கிருந்து ஆவணங்களை அனுப்ப முடியாது.' },
  noReach: { en: 'Add one', ms: 'Tambah', zh: '添加', ta: 'சேர்' },
  signBy: { en: 'Send the sign link', ms: 'Hantar pautan tandatangan', zh: '发送签收链接', ta: 'கையொப்ப இணைப்பை அனுப்பு' },
  payOff: { en: 'Billplz is not connected, so there is no online payment link yet. The customer can still pay by QR or transfer.', ms: 'Billplz belum disambung, jadi belum ada pautan bayaran dalam talian. Pelanggan masih boleh bayar dengan QR atau pindahan.', zh: '尚未连接 Billplz，所以还没有在线付款链接。客户仍可扫码或转账付款。', ta: 'Billplz இணைக்கப்படவில்லை, எனவே இணையக் கட்டண இணைப்பு இன்னும் இல்லை. வாடிக்கையாளர் QR அல்லது பரிமாற்றம் மூலம் செலுத்தலாம்.' },
  connect: { en: 'Connect Billplz', ms: 'Sambung Billplz', zh: '连接 Billplz', ta: 'Billplz ஐ இணை' },
  done: { en: 'Done.', ms: 'Siap.', zh: '完成。', ta: 'முடிந்தது.' },
  scan: { en: 'The customer can scan this to check and sign.', ms: 'Pelanggan boleh imbas untuk semak dan tandatangan.', zh: '客户扫码即可查看并签收。', ta: 'வாடிக்கையாளர் இதை ஸ்கேன் செய்து சரிபார்த்துக் கையொப்பமிடலாம்.' },
} satisfies Record<string, Text>

/** The online payment link, under "Record the deposit". Without Billplz one quiet line, for the owner only. */
function DepositLink({ c, owner, run, busy }: { c: Chain; owner: boolean; run: Run; busy: boolean }) {
  const l = c.deposit_link
  if (!c.online_pay) return owner ? <p className="text-sm text-muted">{t(D.payOff)} <a className="underline" href="#/settings/payments">{t(D.connect)}</a></p> : null
  return (
    <div className="flex flex-wrap items-center gap-3 border-t border-hairline pt-3">
      <h3 className="font-semibold">{t(D.h)}</h3>
      <span className="chip chip-approved">{t(l ? D[l.status === 'failed' ? 'expired' : l.status] : D.expired)}</span>
      <button className="btn" disabled={busy} onClick={() => void run(async () => { const r = await api<{ sent: Sent }>('POST', `/jobs/${c.job.id}/deposit-link`); return r.sent.status === 'sent' ? t(D.done) : (r.sent.detail ?? t(D.failed)) })}>{t(D.send)}</button>
      {l && <button className="btn" disabled={busy} onClick={() => void run(async () => { await api('POST', `/jobs/${c.job.id}/deposit/check`); return t(D.done) })}>{t(D.check)}</button>}
    </div>
  )
}

type Channel = 'email' | 'whatsapp' | 'telegram'
const WAYS: [Channel, 'email' | 'phone' | 'telegram', Text][] = [['email', 'email', D.email], ['whatsapp', 'phone', { en: 'WhatsApp', ms: 'WhatsApp' }], ['telegram', 'telegram', { en: 'Telegram', ms: 'Telegram' }]]

/** One button for each way this customer can be reached. WhatsApp opens the shop's own WhatsApp with the message written; the person there presses send. */
function SendBy({ c, what, send, run, busy }: { c: Chain; what: string; send: (ch: Channel) => Promise<Sent & { phone?: string; text?: string }>; run: Run; busy?: boolean }) {
  const ways = WAYS.filter(([, k]) => c.reach?.[k])
  if (!ways.length) return null
  const go = (ch: Channel) => {
    const win = ch === 'whatsapp' ? window.open('', '_blank') : null  // opened inside the click, or the browser blocks it
    if (ch === 'whatsapp' && !win) return void run(async () => { throw new Error(t(D.waBlocked)) })
    void run(async () => {
      try {
        const r = await send(ch)
        if (r.status === 'open' && win) { win.opener = null; win.location.href = `https://wa.me/${waNumber(r.phone!)}?text=${encodeURIComponent(r.text!)}`; return t(D.waReady) }
        win?.close()
        return r.status === 'sent' ? t(D.done) : (r.detail ?? t(D.failed))
      } catch (e) { win?.close(); throw e }
    })
  }
  return <>{ways.map(([ch, , name]) => <button key={ch} type="button" className="btn btn-sm" disabled={busy} aria-label={fill(D.sendBy, what, t(name))} onClick={() => go(ch)}>{t(name)}</button>)}</>
}

function SendCell({ d, c, run, busy }: { d: Doc; c: Chain; run: Run; busy: boolean }) {
  const sent = c.sent?.[d.id]
  if (d.status === 'void') return null
  return (
    <span className="flex flex-wrap items-center gap-2 text-sm">
      {(sent?.status === 'sent' || sent?.status === 'failed') && <span className={sent.status === 'sent' ? 'text-muted' : 'text-warn'} title={sent.detail ?? undefined}>{t(sent.detail === '[not delivered]' ? D.lost : D[sent.status])}</span>}
      <SendBy c={c} what={d.doc_no} run={run} busy={busy} send={ch => api('POST', `/deal-docs/${d.id}/send`, { channel: ch })} />
    </span>
  )
}

export function OrderPage({ id, owner }: { id: string; owner: boolean }) {
  useLang()
  const s = useFetch<Chain>(`/jobs/${id}/chain`)
  const list = useFetch<Linked[]>('/chain')
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const [links, setLinks] = useState<Record<string, Link>>({})  // a sign link is shown once, so it is kept here until the page is left
  const onLink = (did: string, link: Link) => setLinks(l => ({ ...l, [did]: link }))
  const c = s.data
  const linked = (list.data ?? []).filter(d => d.job_id === id)
  const run: Run = async fn => {
    setBusy(true)
    try { toast(await fn()); s.reload(); list.reload() } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  const live = (k: Doc['kind']) => c?.documents.some(d => d.kind === k && d.status !== 'void')
  const steps: [string, string, 'done' | 'now' | 'todo', string?, string?][] = !c ? [] : [
    [TT('quote'), 'quote', c.job.quote_id ? 'done' : 'todo', c.job.quote_id ? `#/doc/${c.job.quote_id}` : undefined, TT('none')],
    [TT('order'), 'order', 'done'],
    [TT('proforma'), 'proforma', live('proforma') ? 'done' : c.stage === 'awaiting_deposit' ? 'now' : 'todo'],
    [TT('delivery'), 'delivery', c.delivery.complete ? 'done' : c.delivery_orders.length || c.stage === 'in_production' ? 'now' : 'todo'],
    [TT('invoice'), 'invoice', live('invoice') ? 'done' : c.stage === 'delivered' ? 'now' : 'todo'],
    [TT('receipt'), 'receipt', c.stage === 'paid' ? 'done' : live('receipt') ? 'now' : 'todo'],
  ]
  const reachable = !!c?.reach && Object.values(c.reach).some(Boolean)
  const mayPay = owner || can('record_payments')
  const payNow = !!c && (workStage(c) === 'awaiting_payment' || (workStage(c) === 'awaiting_deposit' && !!live('proforma')))  // the next step is the payment form
  const so = linked.find(d => d.kind === 'so' || d.kind === 'cpo')
  return (
    <>
      <PageHeader title={c?.job.title || [TT('deal'), c?.job.quote_no].filter(Boolean).join(' ')} description={c?.job.customer} back={{ href: '#/customers', label: TT('deals') }} />
      <Async s={s} empty={!c}>
        {c && <>
          <nav aria-label={TT('trail')} className="mb-4" data-guide="deals-pipeline">
            <ol className="flex flex-wrap items-center gap-1">{steps.map(([label, k, state, href, hint], i) => <Step key={k} n={i + 1} label={label} state={state} href={href} hint={hint} />)}</ol>
          </nav>
          <div className="order-cols grid gap-4 lg:grid-cols-[minmax(0,1fr)_19rem] lg:items-start">
            <div className="grid min-w-0 gap-4">
              <CreditHold jobId={c.job.id} stamp={c.job.status} />
              <NextStep c={c} owner={owner} run={run} busy={busy} onLink={onLink} />
              {!payNow && c.claim && mayPay && <section className="card grid gap-3" aria-label={TT('payAny')}><PayPart c={c} purpose={c.invoice ? 'balance' : 'deposit'} run={run} /></section>}
              {payNow && mayPay && <PayQrCard jobId={c.job.id} balance={c.balance!} owner={owner} />}
              <Delivery c={c} owner={owner} run={run} links={links} onLink={onLink} />
              <DeliveryProof jobId={c.job.id} orders={c.documents.filter(d => d.kind === 'delivery_order' && d.status !== 'void')} />
              {c.documents.length > 0 && <section aria-label={TT('docs')} className="card" data-guide="deals-docs"><h2 className="text-lg font-semibold">{TT('docs')}</h2>
                {!reachable && c.job.customer_id && <p className="mt-1 text-sm text-muted">{t(D.nowhere)} <a className="underline" href={`#/contact/${c.job.customer_id}`}>{t(D.noReach)}</a></p>}
                <ul className="divide-y divide-hairline">{c.documents.map(d => (
                  <li key={d.id} className="grid gap-2 py-3 last:pb-0">
                    <p className="flex flex-wrap items-center gap-x-3 gap-y-1"><b>{TT(d.kind)}</b><span className="text-sm text-muted">{d.doc_no}</span><Status v={d.status} /><span className="ml-auto tabular-nums">{rm(d.total)}</span></p>
                    {(() => { const g = c.delivery_orders.find(x => x.id === d.id)?.signature; return g && <p className="text-sm text-muted">{TT('signed')} {g.name}, {new Date(g.at).toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' })}</p> })()}
                    <div className="flex flex-wrap items-center gap-2"><button className="btn btn-sm" aria-label={`${TT('pdf')} ${d.doc_no}`} onClick={() => void download(`/deal-docs/${d.id}/pdf`, `${d.doc_no}.pdf`).catch(e => toast.error(msg(e)))}>{TT('pdf')}</button>
                      {d.kind !== 'credit_note' && <SendCell d={d} c={c} run={run} busy={busy} />}</div>
                  </li>))}</ul>
              </section>}
              {c.payments.length > 0 && <section aria-label={TT('pays')} className="card"><h2 className="mb-2 text-lg font-semibold">{TT('pays')}</h2>
                <ul className="grid gap-1 text-sm">{c.payments.map(p => <li key={p.id} className="tabular-nums">{[new Date(p.paid_on + 'T00:00:00').toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' }), `${p.reverses_payment_id ? '-' : ''}${rm(p.amount)}`, methodName(p.method), p.reference].filter(Boolean).join(' · ')}{p.reversed ? ` (${TT('reversed')})` : p.is_refund ? ` (${TT('refund')})` : ''}</li>)}</ul></section>}
            </div>
            <aside className="grid min-w-0 gap-4">
              <section className="card grid gap-3" aria-label={TT('total')}>
                <p className="flex flex-wrap items-center gap-2"><span className={`chip ${c.stage === 'paid' ? 'chip-accepted' : 'chip-approved'}`}>{TT(c.stage)}</span>
                  {c.overdue && <span className="text-sm text-warn">{TT('late')}</span>}</p>
                <div><p className="text-sm text-muted">{TT('balance')}</p><p className="text-2xl font-semibold tabular-nums">{rm(c.balance)}</p></div>
                {Number(c.total) > 0 && <div className="grid gap-1"><progress className="h-2 w-full" max={Number(c.total)} value={Math.max(0, Number(c.paid))} aria-label={TT('paidL')} />
                  <p className="text-sm text-muted tabular-nums">{fill(O.paidOf, rm(c.paid), rm(c.total))}</p></div>}
                <dl className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1 text-sm tabular-nums">
                  {c.deposit && <><dt className="text-muted">{TT('deposit')} ({Number(c.deposit.pct)}%)</dt><dd className="text-right">{rm(c.deposit.paid)} / {rm(c.deposit.amount)}</dd></>}
                  {Number(c.credited) > 0 && <><dt className="text-muted">{TT('credited')}</dt><dd className="text-right">-{rm(c.credited)}</dd></>}
                </dl>
              </section>
              {c.delivery.lines.some(l => l.description) && <section className="card" aria-label={TT('items')}><h2 className="mb-2 text-md font-semibold">{TT('items')}</h2>
                <ul className="grid gap-3 text-sm">{c.delivery.lines.map(l => <li key={l.no} className="min-w-0"><p className="break-words font-semibold">{l.description}</p>
                  <p className="text-muted tabular-nums">{Number(l.signed) > 0 ? fill(O.outOf, `${Number(l.signed)}`, `${Number(l.ordered)} ${l.uom ?? ''}`.trim()) : `${Number(l.ordered)} ${l.uom ?? ''}`}</p></li>)}</ul></section>}
              <JobMaterials jobId={c.job.id} stamp={c.job.status} />
            </aside>
          </div>
          <section className="card fold-list mt-4" aria-labelledby="order-more"><h2 id="order-more" className="mb-2 text-lg font-semibold">{TT('more')}</h2>
            {!payNow && !c.claim && Number(c.balance) > 0 && mayPay && <PageSetup title={TT('payAny')} icon="check"><PayPart c={c} purpose={c.invoice ? 'balance' : 'deposit'} run={run} /></PageSetup>}
            {!payNow && Number(c.balance) > 0 && mayPay && <PayQrCard jobId={c.job.id} balance={c.balance!} owner={owner} />}
            {can('manage_contacts') && <TrackLink jobId={c.job.id} />}
            <JobStages jobId={c.job.id} />
            <JobComments jobId={c.job.id} />
            {owner && <EinvoiceOrderCard docs={c.documents.filter(d => (d.kind === 'invoice' || d.kind === 'credit_note') && d.status !== 'void')} />}
            {owner && c.invoice && Number(c.total) > 0 && <CreditForm c={c} run={run} busy={busy} />}
            <JobReturns jobId={c.job.id} />
            {(linked.length > 0 || c.job.quote_id) && <PageSetup title={TT('linked')} open={linked.length > 0}>
              <ul className="grid gap-1">{linked.map(d => <li key={d.id} className="flex flex-wrap items-center gap-2"><a href={`#/deals/d:${d.id}`}>{d.doc_no}</a><Status v={d.status} /><span className="tabular-nums text-muted">{rm(d.total)}</span></li>)}</ul>
              {c.job.quote_id && !so && (owner || can('manage_contacts')) && <div><button className="btn" disabled={busy} onClick={() => void run(async () => { await api('POST', `/chain/from-quote/${c.job.quote_id}`, { to: 'so' }); return TT('soMade') })}>{TT('mkSo')}</button></div>}
            </PageSetup>}
          </section>
          {so && <BuyLane trail={linked} owner={owner} onChanged={() => { s.reload(); list.reload() }} />}
          <p className="mt-4 text-sm text-muted">{TT('prep')}</p>
        </>}
      </Async>
    </>
  )
}
