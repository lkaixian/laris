import { MOCK, api } from './api'
import { Async, PageHeader, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { PassportCard } from './Passport'
import { EsgCard } from './Esg'
import { Icon } from './icons'
import { t, useLang } from './i18n'
import { linePoints, since, type Snap } from './readinessHistory'
import { jump } from './jump'
import type { Text } from './i18n'

// JS-SEZ readiness (src/readiness.py): the server applies fixed rules to the business's records; this page only words them. No AI.
export interface Check { key: string; state: 'ok' | 'todo' | 'no_data' | 'info'; data: Record<string, unknown> }
interface Report { score: number; done: number; total: number; days: number; checks: Check[] }

const S = {
  title: { en: 'JS-SEZ readiness', ms: 'Kesediaan JS-SEZ', zh: 'JS-SEZ 就绪度', ta: 'JS-SEZ தயார்நிலை' },
  desc: { en: 'What a Singapore or JS-SEZ buyer is likely to ask for, checked against your own records by fixed rules. No AI scores this.', ms: 'Perkara yang mungkin diminta pembeli Singapura atau JS-SEZ, disemak pada rekod anda sendiri dengan peraturan tetap. Tiada AI memberi markah.', zh: '新加坡或 JS-SEZ 买家可能会要求的事项，按固定规则对照您自己的记录检查。不由 AI 评分。', ta: 'சிங்கப்பூர் அல்லது JS-SEZ வாங்குபவர் கேட்கக்கூடியவை, நிலையான விதிகளால் உங்கள் சொந்தப் பதிவுகளுடன் சரிபார்க்கப்படுகின்றன. AI மதிப்பெண் வழங்குவதில்லை.' },
  ready: { en: 'of the checks done', ms: 'semakan selesai', zh: '项检查已完成', ta: 'சரிபார்ப்புகள் முடிந்தன' },
  why: { en: 'Why it matters', ms: 'Sebab ia penting', zh: '为何重要', ta: 'ஏன் முக்கியம்' }, source: { en: 'From your records', ms: 'Daripada rekod anda', zh: '来自您的记录', ta: 'உங்கள் பதிவுகளிலிருந்து' }, fix: { en: 'Fix it', ms: 'Baiki', zh: '去处理', ta: 'சரிசெய்' },
  ok: { en: 'Done', ms: 'Selesai', zh: '已完成', ta: 'முடிந்தது' }, todo: { en: 'To do', ms: 'Perlu dibuat', zh: '待办', ta: 'செய்ய வேண்டியது' }, no_data: { en: 'No records yet', ms: 'Belum ada rekod', zh: '尚无记录', ta: 'இன்னும் பதிவுகள் இல்லை' }, info: { en: 'Check if it applies', ms: 'Semak jika berkenaan', zh: '请确认是否适用', ta: 'பொருந்துமா எனப் பாருங்கள்' },
  demo: { en: 'Not available in the demo.', ms: 'Tidak tersedia dalam demo.', zh: '演示中不可用。', ta: 'டெமோவில் கிடைக்காது.' },
  hist: { en: 'Your score over time', ms: 'Skor anda dari semasa ke semasa', zh: '您的分数变化', ta: 'காலப்போக்கில் உங்கள் மதிப்பெண்' },
  histHint: { en: 'One snapshot a week, kept as saved. Nothing is edited afterwards.', ms: 'Satu rekod seminggu, disimpan seperti asal. Tiada yang diubah kemudian.', zh: '每周保存一次，之后不再修改。', ta: 'வாரத்திற்கு ஒரு பதிவு, சேமித்தபடியே இருக்கும். பின்னர் எதுவும் மாற்றப்படாது.' },
  snap: { en: 'Save snapshot now', ms: 'Simpan rekod sekarang', zh: '立即保存记录', ta: 'இப்போதே பதிவைச் சேமி' }, snapDone: { en: 'Snapshot saved for this week', ms: 'Rekod minggu ini disimpan', zh: '本周记录已保存', ta: 'இந்த வாரப் பதிவு சேமிக்கப்பட்டது' },
  none: { en: 'No snapshot yet. The first one is saved this week, or save one now.', ms: 'Belum ada rekod. Yang pertama disimpan minggu ini, atau simpan sekarang.', zh: '尚无记录。第一条会在本周保存，您也可以立即保存。', ta: 'இன்னும் பதிவு இல்லை. முதலாவது இந்த வாரம் சேமிக்கப்படும், அல்லது இப்போதே சேமிக்கலாம்.' },
  sinceHead: { en: 'Since you started', ms: 'Sejak anda bermula', zh: '自开始使用以来', ta: 'நீங்கள் தொடங்கியதிலிருந்து' }, score: { en: 'Readiness score', ms: 'Skor kesediaan', zh: '就绪度分数', ta: 'தயார்நிலை மதிப்பெண்' },
  quote: { en: 'Quote turnaround', ms: 'Masa siapkan sebut harga', zh: '报价速度', ta: 'மேற்கோள் தரும் வேகம்' }, onTime: { en: 'On-time delivery', ms: 'Penghantaran tepat masa', zh: '准时交货', ta: 'நேரத்திற்கு விநியோகம்' },
  packFor: { en: 'Ready for {0}: {1} of {2}', ms: 'Sedia untuk {0}: {1} daripada {2}', zh: '{0} 准备情况：{1} / {2}', ta: '{0} க்குத் தயார்: {2} இல் {1}' }, packNone: { en: 'Pick up to three target sectors in Settings, Business tab, to see how ready you are for each.', ms: 'Pilih sehingga tiga sektor sasaran di Tetapan, tab Perniagaan, untuk melihat tahap kesediaan anda bagi setiap satu.', zh: '在“设置”的“业务”页选择最多三个目标行业，查看各行业的准备情况。', ta: 'அமைப்புகள், வணிகம் பகுதியில் மூன்று இலக்குத் துறைகள் வரை தேர்ந்தெடுத்து, ஒவ்வொன்றுக்கும் உங்கள் தயார்நிலையைப் பாருங்கள்.' },
  packSrc: { en: 'Source', ms: 'Sumber', zh: '来源', ta: 'ஆதாரம்' }, packSelf: { en: 'Self-declared, answered', ms: 'Dinyatakan sendiri, dijawab', zh: '自行申报，回答于', ta: 'சுய அறிவிப்பு, பதிலளித்தது' }, yes: { en: 'Yes', ms: 'Ya', zh: '是', ta: 'ஆம்' }, no: { en: 'No', ms: 'Tidak', zh: '否', ta: 'இல்லை' },
  packDoc: { en: 'Add this document in Settings, Business tab', ms: 'Tambah dokumen ini di Tetapan, tab Perniagaan', zh: '在“设置”的“业务”页添加此文件', ta: 'அமைப்புகள், வணிகம் பகுதியில் இந்த ஆவணத்தைச் சேர்க்கவும்' }, packAns: { en: 'Do you meet this?', ms: 'Adakah anda memenuhinya?', zh: '您符合此项吗？', ta: 'இதை நீங்கள் பூர்த்தி செய்கிறீர்களா?' },
  week: { en: 'Week of', ms: 'Minggu', zh: '周', ta: 'வாரம்' }, noFig: { en: 'no records', ms: 'tiada rekod', zh: '无记录', ta: 'பதிவுகள் இல்லை' },
} satisfies Record<string, Text>

const DAYS = { en: 'days', ms: 'hari', zh: '天', ta: 'நாட்கள்' }
const GAPS: Record<string, Text> = { tin: { en: 'TIN', ms: 'TIN' }, brn: { en: 'SSM number', ms: 'nombor SSM', zh: 'SSM 号码', ta: 'SSM எண்' }, msic: { en: 'MSIC code', ms: 'kod MSIC', zh: 'MSIC 代码', ta: 'MSIC குறியீடு' }, state: { en: 'state', ms: 'negeri', zh: '州属', ta: 'மாநிலம்' }, postcode: { en: 'postcode', ms: 'poskod', zh: '邮编', ta: 'அஞ்சல் குறியீடு' } }
const miss = (k: string[]) => k.map(x => GAPS[x] ? t(GAPS[x]) : x).join(', ')
const hours = (m: number) => m < 60 ? `${m} min` : m < 2880 ? `${Math.round(m / 60)} h` : `${Math.round(m / 1440)} ${t(DAYS)}`
type Item = { name: Text; why: Text; action: Text; href: string; at?: string; source: (d: any, days: number) => Text }  // eslint-disable-line @typescript-eslint/no-explicit-any
const ITEMS: Record<string, Item> = {
  sst: { name: { en: 'SST registration', ms: 'Pendaftaran SST', zh: 'SST 注册', ta: 'SST பதிவு' }, why: { en: 'Buyers check that your tax documents are correct before they add you as a supplier.', ms: 'Pembeli menyemak dokumen cukai anda betul sebelum menerima anda sebagai pembekal.', zh: '买家在将您列为供应商之前，会核对您的税务文件是否正确。', ta: 'உங்களைச் சப்ளையராகச் சேர்க்கும் முன், உங்கள் வரி ஆவணங்கள் சரியா என வாங்குபவர்கள் பார்ப்பார்கள்.' },
    action: { en: 'Add your SST number (only if you must register)', ms: 'Tambah nombor SST anda (hanya jika anda wajib daftar)', zh: '添加您的 SST 号码（仅在必须注册时）', ta: 'உங்கள் SST எண்ணைச் சேர்க்கவும் (பதிவு கட்டாயமானால் மட்டும்)' }, href: '#/settings/business', at: '[data-guide=st-sst]',
    source: d => d.number ? { en: `SST number ${d.number}`, ms: `Nombor SST ${d.number}`, zh: `SST 号码 ${d.number}`, ta: `SST எண் ${d.number}` } : { en: 'Not marked as SST registered', ms: 'Tidak ditandakan sebagai berdaftar SST', zh: '未标记为已注册 SST', ta: 'SST பதிவு பெற்றதாகக் குறிக்கப்படவில்லை' } },
  einvoice: { name: { en: 'E-invoice details', ms: 'Butiran e-invois', zh: '电子发票资料', ta: 'மின்-விலைப்பட்டியல் விவரங்கள்' }, why: { en: 'Large buyers need suppliers whose invoices can go through MyInvois.', ms: 'Pembeli besar memerlukan pembekal yang invoisnya boleh melalui MyInvois.', zh: '大型买家需要发票能通过 MyInvois 的供应商。', ta: 'பெரிய வாங்குபவர்களுக்கு MyInvois வழியாக விலைப்பட்டியல் அனுப்பக்கூடிய சப்ளையர்கள் தேவை.' },
    action: { en: 'Fill in the e-invoice settings, then check your TIN with LHDN', ms: 'Isi tetapan e-invois, kemudian semak TIN anda dengan LHDN', zh: '填写电子发票设置，然后向 LHDN 核对您的 TIN', ta: 'மின்-விலைப்பட்டியல் அமைப்புகளை நிரப்பி, உங்கள் TIN-ஐ LHDN உடன் சரிபார்க்கவும்' }, href: '#/settings/business',
    source: d => d.missing.length ? { en: `Missing: ${miss(d.missing)}`, ms: `Tiada: ${miss(d.missing)}`, zh: `缺少：${miss(d.missing)}`, ta: `இல்லாதவை: ${miss(d.missing)}` }
      : d.reason === 'not_verified' ? { en: 'Not verified with LHDN. Your TIN and SSM number are filled in; press "Check with LHDN" next to your TIN. A check counts for 180 days, and only one made against LHDN production.', ms: 'Belum disahkan dengan LHDN. TIN dan nombor SSM sudah diisi; tekan "Semak dengan LHDN" di sebelah TIN anda. Satu semakan sah selama 180 hari, dan hanya yang dibuat pada persekitaran sebenar LHDN.', zh: '尚未经 LHDN 核实。您的 TIN 和 SSM 号码已填写；请按 TIN 旁的“向 LHDN 核对”。核对结果有效期为 180 天，且仅限 LHDN 正式环境。', ta: 'LHDN உடன் சரிபார்க்கப்படவில்லை. உங்கள் TIN, SSM எண் நிரப்பப்பட்டுள்ளன; TIN அருகிலுள்ள LHDN சரிபார்ப்பு பொத்தானை அழுத்தவும். ஒரு சரிபார்ப்பு 180 நாட்களுக்குச் செல்லும், LHDN-இன் உண்மையான சூழலில் செய்தது மட்டுமே.' }
      : { en: `TIN and SSM number verified with LHDN on ${d.verified_on}.`, ms: `TIN dan nombor SSM disahkan dengan LHDN pada ${d.verified_on}.`, zh: `TIN 和 SSM 号码已于 ${d.verified_on} 经 LHDN 核实。`, ta: `TIN, SSM எண் ${d.verified_on} அன்று LHDN உடன் சரிபார்க்கப்பட்டன.` } },
  quote_speed: { name: { en: 'Quote turnaround', ms: 'Masa siapkan sebut harga', zh: '报价速度', ta: 'மேற்கோள் தரும் வேகம்' }, why: { en: 'A buyer comparing suppliers often takes the first complete quote.', ms: 'Pembeli yang membandingkan pembekal selalunya mengambil sebut harga lengkap yang pertama.', zh: '比较供应商的买家往往会选择第一份完整的报价。', ta: 'சப்ளையர்களை ஒப்பிடும் வாங்குபவர் பெரும்பாலும் முதல் முழுமையான மேற்கோளை ஏற்பார்.' },
    action: { en: 'Answer open enquiries', ms: 'Jawab pertanyaan yang belum dijawab', zh: '回复未处理的询价', ta: 'நிலுவையிலுள்ள விசாரணைகளுக்குப் பதிலளி' }, href: '#/inbox',
    source: (d, days) => d.median_minutes == null ? { en: `No quote sent from an enquiry in ${days} days`, ms: `Tiada sebut harga daripada pertanyaan dalam ${days} hari`, zh: `${days} 天内没有由询价发出的报价`, ta: `${days} நாட்களில் விசாரணையிலிருந்து மேற்கோள் அனுப்பப்படவில்லை` } : { en: `Median ${hours(d.median_minutes)} over ${d.quotes} quotes in ${days} days (target: within 24 h)`, ms: `Median ${hours(d.median_minutes)} bagi ${d.quotes} sebut harga dalam ${days} hari (sasaran: dalam 24 jam)`, zh: `${days} 天内 ${d.quotes} 份报价的中位数为 ${hours(d.median_minutes)}（目标：24 小时内）`, ta: `${days} நாட்களில் ${d.quotes} மேற்கோள்களின் இடைநிலை ${hours(d.median_minutes)} (இலக்கு: 24 மணிநேரத்திற்குள்)` } },
  on_time: { name: { en: 'On-time delivery', ms: 'Penghantaran tepat masa', zh: '准时交货', ta: 'நேரத்திற்கு விநியோகம்' }, why: { en: 'Delivery record is one of the first things a supply-chain team asks for.', ms: 'Rekod penghantaran antara perkara pertama yang ditanya pasukan rantaian bekalan.', zh: '交货记录是供应链团队最先询问的事项之一。', ta: 'விநியோகப் பதிவு, விநியோகச் சங்கிலிக் குழு முதலில் கேட்பவற்றில் ஒன்று.' },
    action: { en: 'Set a due date on each job and close it when delivered', ms: 'Tetapkan tarikh siap bagi setiap kerja dan tutup apabila dihantar', zh: '为每项工作设定截止日期，交货后将其完成', ta: 'ஒவ்வொரு வேலைக்கும் கடைசி நாளை அமைத்து, விநியோகித்ததும் முடிக்கவும்' }, href: '#/jobs',
    source: (d, days) => d.total ? { en: `${d.good} of ${d.total} finished jobs on time in ${days} days, ${d.pct}% (target: ${d.need}%)`, ms: `${d.good} daripada ${d.total} kerja siap tepat masa dalam ${days} hari, ${d.pct}% (sasaran: ${d.need}%)`, zh: `${days} 天内 ${d.total} 项完成的工作中有 ${d.good} 项准时，${d.pct}%（目标：${d.need}%）`, ta: `${days} நாட்களில் முடிந்த ${d.total} வேலைகளில் ${d.good} நேரத்திற்கு முடிந்தன, ${d.pct}% (இலக்கு: ${d.need}%)` } : { en: `No finished job with a due date in ${days} days`, ms: `Tiada kerja siap bertarikh dalam ${days} hari`, zh: `${days} 天内没有设定截止日期的已完成工作`, ta: `${days} நாட்களில் கடைசி நாளுடன் முடிந்த வேலை இல்லை` } },
  chain: { name: { en: 'Complete paperwork', ms: 'Dokumen lengkap', zh: '单据齐全', ta: 'முழுமையான ஆவணங்கள்' }, why: { en: 'Buyers audit the trail: quote, order, delivery order, invoice and receipt.', ms: 'Pembeli mengaudit jejak: sebut harga, pesanan, nota hantar, invois dan resit.', zh: '买家会审核整套记录：报价、订单、送货单、发票和收据。', ta: 'மேற்கோள், ஆர்டர், டெலிவரி ஆணை, விலைப்பட்டியல், ரசீது என முழுத் தொடரையும் வாங்குபவர்கள் தணிக்கை செய்வார்கள்.' },
    action: { en: 'Issue the missing documents on finished orders', ms: 'Keluarkan dokumen yang tertinggal pada pesanan siap', zh: '为已完成的订单补开缺少的单据', ta: 'முடிந்த ஆர்டர்களில் விடுபட்ட ஆவணங்களை வெளியிடவும்' }, href: '#/jobs',
    source: (d, days) => d.total ? { en: `${d.good} of ${d.total} finished jobs have every document, ${d.pct}% (target: ${d.need}%, last ${days} days)`, ms: `${d.good} daripada ${d.total} kerja siap mempunyai semua dokumen, ${d.pct}% (sasaran: ${d.need}%, ${days} hari lepas)`, zh: `${d.total} 项完成的工作中有 ${d.good} 项单据齐全，${d.pct}%（目标：${d.need}%，最近 ${days} 天）`, ta: `முடிந்த ${d.total} வேலைகளில் ${d.good} இல் எல்லா ஆவணங்களும் உள்ளன, ${d.pct}% (இலக்கு: ${d.need}%, கடந்த ${days} நாட்கள்)` } : { en: `No finished job in ${days} days`, ms: `Tiada kerja siap dalam ${days} hari`, zh: `${days} 天内没有已完成的工作`, ta: `${days} நாட்களில் முடிந்த வேலை இல்லை` } },
  terms: { name: { en: 'Payment terms', ms: 'Terma bayaran', zh: '付款条款', ta: 'கட்டண நிபந்தனைகள்' }, why: { en: 'A buyer needs your terms in writing before raising a purchase order.', ms: 'Pembeli perlukan terma bertulis sebelum mengeluarkan pesanan belian.', zh: '买家开出采购单之前，需要您的书面条款。', ta: 'கொள்முதல் ஆணை வெளியிடும் முன் வாங்குபவருக்கு உங்கள் நிபந்தனைகள் எழுத்தில் தேவை.' },
    action: { en: 'Write your payment terms', ms: 'Tulis terma bayaran anda', zh: '填写您的付款条款', ta: 'உங்கள் கட்டண நிபந்தனைகளை எழுதவும்' }, href: '#/settings/quotes', at: '[data-guide=st-quotes]', source: d => d.terms ? { en: String(d.terms), ms: String(d.terms) } : { en: 'No payment terms on your quotes', ms: 'Tiada terma bayaran pada sebut harga', zh: '您的报价没有付款条款', ta: 'உங்கள் மேற்கோள்களில் கட்டண நிபந்தனைகள் இல்லை' } },
  pdpa: { name: { en: 'Data protection contact', ms: 'Hubungan perlindungan data', zh: '资料保护联系人', ta: 'தரவுப் பாதுகாப்புத் தொடர்பு' }, why: { en: 'Multinationals ask who handles personal data.', ms: 'Syarikat multinasional bertanya siapa mengurus data peribadi.', zh: '跨国公司会询问由谁负责个人资料。', ta: 'தனிப்பட்ட தரவை யார் கையாளுகிறார்கள் என்று பன்னாட்டு நிறுவனங்கள் கேட்கும்.' },
    action: { en: 'Name a contact', ms: 'Namakan pegawai', zh: '指定联系人', ta: 'ஒரு தொடர்பை நியமி' }, href: '#/privacy', source: () => ({ en: 'Privacy and data settings', ms: 'Tetapan privasi dan data', zh: '隐私与数据设置', ta: 'தனியுரிமை மற்றும் தரவு அமைப்புகள்' }) },
  waste: { name: { en: 'Waste log', ms: 'Log sisa', zh: '废料记录', ta: 'கழிவுப் பதிவு' }, why: { en: 'Buyers with ESG reporting ask suppliers for basic waste figures.', ms: 'Pembeli yang membuat laporan ESG meminta angka sisa asas daripada pembekal.', zh: '需要做 ESG 报告的买家会向供应商索取基本的废料数据。', ta: 'ESG அறிக்கை தரும் வாங்குபவர்கள் அடிப்படைக் கழிவு எண்ணிக்கைகளைக் கேட்பார்கள்.' },
    action: { en: 'Log your waste', ms: 'Rekodkan sisa', zh: '记录废料', ta: 'கழிவைப் பதிவு செய்' }, href: '#/performance', source: (d, days) => ({ en: `${d.entries} entries in ${days} days`, ms: `${d.entries} catatan dalam ${days} hari`, zh: `${days} 天内 ${d.entries} 条记录`, ta: `${days} நாட்களில் ${d.entries} பதிவுகள்` }) },
  esg: { name: { en: 'ESG records', ms: 'Rekod ESG', zh: 'ESG 记录', ta: 'ESG பதிவுகள்' }, why: { en: 'Buyers with ESG reporting ask suppliers for electricity use and waste, month by month.', ms: 'Pembeli yang membuat laporan ESG meminta penggunaan elektrik dan sisa daripada pembekal, bulan demi bulan.', zh: '需要做 ESG 报告的买家会按月向供应商索取用电量和废料数据。', ta: 'ESG அறிக்கை தரும் வாங்குபவர்கள் மின்சாரப் பயன்பாடு, கழிவு ஆகியவற்றை மாதந்தோறும் கேட்பார்கள்.' },
    action: { en: 'Add electricity for 3 months and log your waste', ms: 'Tambah elektrik untuk 3 bulan dan rekodkan sisa anda', zh: '添加 3 个月的用电量并记录废料', ta: '3 மாத மின்சாரத்தைச் சேர்த்து, கழிவைப் பதிவு செய்யவும்' }, href: '#/performance', source: d => ({ en: `${d.months} of the last 12 months have electricity; ${d.waste_entries} waste entries`, ms: `${d.months} daripada 12 bulan lepas ada elektrik; ${d.waste_entries} catatan sisa`, zh: `最近 12 个月中有 ${d.months} 个月有用电记录；${d.waste_entries} 条废料记录`, ta: `கடந்த 12 மாதங்களில் ${d.months} மாதங்களுக்கு மின்சாரப் பதிவு உள்ளது; ${d.waste_entries} கழிவுப் பதிவுகள்` }) },
  sgd: { name: { en: 'Quoting in SGD', ms: 'Sebut harga dalam SGD', zh: '以新元报价', ta: 'SGD இல் மேற்கோள்' }, why: { en: 'Singapore buyers compare prices in their own currency.', ms: 'Pembeli Singapura membandingkan harga dalam mata wang mereka.', zh: '新加坡买家以本国货币比较价格。', ta: 'சிங்கப்பூர் வாங்குபவர்கள் தங்கள் சொந்த நாணயத்தில் விலைகளை ஒப்பிடுவார்கள்.' },
    action: { en: 'Set SGD and your exchange rate', ms: 'Tetapkan SGD dan kadar pertukaran anda', zh: '设置新元和您的汇率', ta: 'SGD மற்றும் உங்கள் மாற்று விகிதத்தை அமைக்கவும்' }, href: '#/settings/quotes', at: '[data-guide=st-currency]',
    source: d => d.rate ? { en: `1 SGD = RM ${Number(d.rate)}, your own rate`, ms: `1 SGD = RM ${Number(d.rate)}, kadar anda sendiri`, zh: `1 SGD = RM ${Number(d.rate)}，您自己的汇率`, ta: `1 SGD = RM ${Number(d.rate)}, உங்கள் சொந்த விகிதம்` } : { en: 'No SGD rate set', ms: 'Kadar SGD belum ditetapkan', zh: '尚未设置新元汇率', ta: 'SGD விகிதம் அமைக்கப்படவில்லை' } },
}

interface PackCheck { key: string; label: { en: string; ms: string }; why: { en: string; ms: string }; source: { ref: string; retrieved: string }; kind: 'readiness' | 'document' | 'declared'; state: Check['state']; ref: string | null; answered_at: string | null; answer: boolean | null }
interface Pack { id: string; name: { en: string; ms: string }; done: number; total: number; checks: PackCheck[] }

// One card per target sector (config/sector_packs.yaml): the same fix-it pattern as the checks above. A self-declared answer is stored with its time and shown to buyers as SELF-DECLARED.
function PacksCard() {
  const [lang] = useLang()
  const s = useFetch<Pack[]>('/readiness/packs')
  const toast = useToast()
  const L = lang === 'ms' ? 'ms' : 'en'
  const answer = (p: Pack, c: PackCheck, a: boolean) => void api('PUT', `/readiness/packs/${p.id}/${c.key}`, { answer: a }).then(() => s.reload(), x => toast.error(msg(x)))
  return (
    <Async s={s} empty={false}>{s.data && (s.data.length === 0 ? <p className="card mt-4 text-sm text-muted">{t(S.packNone)}</p> : s.data.map(p => (
      <section key={p.id} className="card mt-4 grid gap-2" aria-labelledby={`pack-${p.id}`}>
        <h2 id={`pack-${p.id}`} className="text-lg font-semibold">{t(S.packFor).replace('{0}', p.name[L]).replace('{1}', String(p.done)).replace('{2}', String(p.total))}</h2>
        <ul className="grid gap-3">{p.checks.filter(c => c.state !== 'info').map(c => {
          const it = c.kind === 'readiness' && c.ref ? ITEMS[c.ref] : undefined
          return <li key={c.key} className="grid gap-1 border-t border-hairline pt-2 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2"><b>{c.label[L]}</b><span className={`chip ${c.state === 'ok' ? 'chip-accepted' : c.state === 'info' || c.state === 'no_data' ? 'chip-draft' : 'chip-warn'}`}>{t(S[c.state])}</span></div>
            <p><span className="text-muted">{t(S.why)}: </span>{c.why[L]}</p>
            <p className="text-xs text-muted">{t(S.packSrc)}: {c.source.ref} ({c.source.retrieved})</p>
            {c.kind === 'declared' && <p className="flex flex-wrap items-center gap-2"><span>{t(S.packAns)}</span>
              <button type="button" className="btn" aria-pressed={c.answer === true} onClick={() => answer(p, c, true)}>{t(S.yes)}</button><button type="button" className="btn" aria-pressed={c.answer === false} onClick={() => answer(p, c, false)}>{t(S.no)}</button>
              {c.answered_at && <span className="text-xs text-muted">{t(S.packSelf)} {c.answered_at.slice(0, 10)}</span>}</p>}
            {c.state !== 'ok' && it && <p><a className="btn" href={it.href}>{t(S.fix)}: {t(it.action)}</a></p>}
            {c.state !== 'ok' && c.kind === 'document' && <p><a className="btn" href="#/settings/business">{t(S.fix)}: {t(S.packDoc)}</a></p>}
          </li>
        })}</ul>
      </section>)))}</Async>
  )
}

const W = 520, H = 140

// The weekly snapshots (src/snapshots.py): a line of the score and the first-against-latest figures. Plain SVG, no chart library.
function History() {
  useLang()
  const s = useFetch<Snap[]>('/insights/readiness/history')
  const toast = useToast()
  const rows = s.data ?? []
  const pts = linePoints(rows, W, H)
  const d = since(rows)
  const fig = (a: number | null, f: (v: number) => string) => a == null ? t(S.noFig) : f(a)
  const mins = (v: number) => hours(v), pct = (v: number) => `${v}%`
  const save = () => void api('POST', '/insights/readiness/snapshot').then(() => { toast(t(S.snapDone)); s.reload() }, x => toast.error(msg(x)))
  return (
    <section className="card mb-3 grid gap-2" aria-labelledby="hist-h">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="hist-h" className="text-md font-semibold">{t(S.hist)}</h2>
        <button type="button" className="btn" onClick={save}>{t(S.snap)}</button>
      </div>
      <p className="text-sm text-muted">{t(S.histHint)}</p>
      {rows.length === 0 ? <p className="text-sm">{t(S.none)}</p> : <>
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full max-w-xl" role="img"
             aria-label={`${t(S.score)}: ${rows.map(r => `${t(S.week)} ${r.week_of} ${r.score}%`).join(', ')}`}>
          {[0, 50, 100].map(v => <g key={v}><line x1="0" x2={W} y1={H - 6 - (v / 100) * (H - 12)} y2={H - 6 - (v / 100) * (H - 12)} stroke="var(--soft)" strokeWidth="1" />
            <text x="2" y={H - 8 - (v / 100) * (H - 12)} fontSize="10" fill="var(--muted)">{v}</text></g>)}
          {pts.length > 1 && <polyline points={pts.map(p => `${p.x},${p.y}`).join(' ')} fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinejoin="round" />}
          {pts.map((p, i) => <circle key={rows[i].week_of} cx={p.x} cy={p.y} r="3.5" fill="var(--accent)"><title>{`${rows[i].week_of}: ${rows[i].score}%`}</title></circle>)}
        </svg>
        {d && <div className="grid gap-1 text-sm">
          <h3 className="font-semibold">{t(S.sinceHead)}</h3>
          <p>{t(S.score)}: <b className="tabular-nums">{d.first.score}% → {d.last.score}%</b></p>
          <p>{t(S.quote)}: <b>{fig(d.first.median_quote_minutes, mins)} → {fig(d.last.median_quote_minutes, mins)}</b></p>
          <p>{t(S.onTime)}: <b>{fig(d.first.on_time_pct, pct)} → {fig(d.last.on_time_pct, pct)}</b></p>
        </div>}
      </>}
    </section>
  )
}

export function ReadinessView() {
  useLang()
  const s = useFetch<Report>(MOCK ? null : '/insights/readiness')
  return (
    <>
      <PageHeader title={t(S.title)} description={t(S.desc)} />
      {MOCK ? <p className="card text-muted">{t(S.demo)}</p> : <Async s={s}>{s.data && <>
        <p className="card mb-3 text-3xl font-semibold tabular-nums">{s.data.score}% <span className="text-base font-normal text-muted">{s.data.done}/{s.data.total} {t(S.ready)}</span></p>
        <History />
        <ul className="grid gap-3">
          {s.data.checks.map(c => {
            const it = ITEMS[c.key]
            return it && <li key={c.key} className="card grid gap-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-2 text-md font-semibold"><Icon name={c.state === 'ok' ? 'check' : 'warn'} className="size-4 shrink-0 text-accent" />{t(it.name)}</h2>
                <span className={`chip ${c.state === 'ok' ? 'chip-accepted' : c.state === 'info' || c.state === 'no_data' ? 'chip-draft' : 'chip-warn'}`}>{t(S[c.state])}</span>
              </div>
              <p className="text-sm"><span className="text-muted">{t(S.source)}: </span>{t(it.source(c.data, s.data!.days))}</p>
              <p className="text-sm"><span className="text-muted">{t(S.why)}: </span>{t(it.why)}</p>
              {c.state !== 'ok' && <p><a className="btn" href={it.href} onClick={e => { if (it.at) { e.preventDefault(); jump(it.href, it.at) } }}>{t(S.fix)}: {t(it.action)}</a></p>}
            </li>
          })}
        </ul>
      </>}</Async>}
      {!MOCK && <><PacksCard /><EsgCard /><PassportCard /></>}
    </>
  )
}
