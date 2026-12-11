import type { Text } from './i18n'

// One short line per menu item, shown in a small pop-up when you point at it or tab to it.
const h = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
export const NAV_HINTS: Record<string, Text> = {
  home: h('Your day at a glance: what needs you now.', 'Ringkasan hari anda: apa yang perlukan anda sekarang.', '一览今天：现在需要您处理的事。', 'இன்றைய நிலை: இப்போது உங்கள் கவனம் தேவைப்படுபவை.'),
  approvals: h('What a person still has to check or approve before it goes out.', 'Apa yang masih perlu disemak atau diluluskan oleh seseorang sebelum dihantar.', '发出前仍需人工检查或批准的事项。', 'அனுப்பும் முன் ஒருவர் சரிபார்க்க அல்லது அங்கீகரிக்க வேண்டியவை.'),
  tracker: h('Every supplier and customer quote, from received to sent.', 'Setiap sebut harga pembekal dan pelanggan, daripada diterima hingga dihantar.', '所有供应商和客户报价，从收到到发出。', 'பெறப்பட்டதிலிருந்து அனுப்பியது வரை அனைத்து மேற்கோள்களும்.'),
  track: h('What is due and what is late, by colour.', 'Apa yang perlu siap dan apa yang lewat, ikut warna.', '按颜色查看到期和逾期事项。', 'எது முடிய வேண்டும், எது தாமதம், நிறத்தால்.'),
  jobs: h('The work board: to do, in progress, done.', 'Papan kerja: akan dibuat, sedang dibuat, siap.', '工作看板：待办、进行中、已完成。', 'வேலைப் பலகை: செய்ய வேண்டியவை, நடப்பவை, முடிந்தவை.'),
  customers: h('Order to receipt: see each step, and get any document as a file.', 'Pesanan hingga resit: lihat setiap langkah dan dapatkan mana-mana dokumen sebagai fail.', '从订单到收据：查看每一步，并把任何文件下载下来。', 'ஆர்டர் முதல் ரசீது வரை: ஒவ்வொரு படியையும் பார்த்து எந்த ஆவணத்தையும் கோப்பாகப் பெறுங்கள்.'),
  performance: h('Staff, customers and warnings worked out from your records.', 'Kakitangan, pelanggan dan amaran daripada rekod anda.', '根据记录得出的员工、客户和提醒。', 'பதிவுகளிலிருந்து ஊழியர், வாடிக்கையாளர், எச்சரிக்கைகள்.'),
  receivables: h('Unpaid invoices by age, and payment reminders.', 'Invois belum dibayar mengikut umur, dan peringatan bayaran.', '按账龄查看未付发票和付款提醒。', 'செலுத்தப்படாத இன்வாய்ஸ்கள் மற்றும் நினைவூட்டல்கள்.'),
  buying: h('What you ordered from suppliers, and what has arrived.', 'Apa yang anda pesan daripada pembekal, dan apa yang telah tiba.', '你向供应商订的货，以及已到的货。', 'சப்ளையர்களிடம் ஆர்டர் செய்தவை, வந்தவை.'),
  templates: h('Upload your own Word template for any customer document.', 'Muat naik templat Word anda sendiri untuk mana-mana dokumen pelanggan.', '为任何客户文件上传你自己的 Word 模板。', 'எந்த வாடிக்கையாளர் ஆவணத்திற்கும் உங்கள் Word வார்ப்புருவைப் பதிவேற்றுங்கள்.'),
  inbox: h('What customers asked for, waiting for an answer.', 'Permintaan pelanggan yang menunggu jawapan.', '客户提出、等待回复的询问。', 'பதிலுக்காகக் காத்திருக்கும் வாடிக்கையாளர் கேள்விகள்.'),
  followups: h('Quotes with no reply yet, and a message to chase them.', 'Sebut harga tanpa balasan, dan mesej untuk menyusul.', '尚无回复的报价，以及催办消息。', 'பதில் வராத மேற்கோள்கள், பின்தொடர ஒரு செய்தி.'),
  contacts: h('Your customers and suppliers in one book.', 'Pelanggan dan pembekal anda dalam satu buku.', '客户和供应商通讯录。', 'வாடிக்கையாளர்கள், சப்ளையர்கள் ஒரே புத்தகத்தில்.'),
  ask: h('Send a photo to suppliers and get a price back.', 'Hantar gambar kepada pembekal dan dapatkan harga.', '把照片发给供应商，获取报价。', 'சப்ளையர்களுக்குப் படம் அனுப்பி விலை பெறுங்கள்.'),
  catalog: h('Turn product photos into priced items to quote from.', 'Tukar gambar produk kepada item berharga untuk disebut harga.', '把产品照片变成可报价的商品。', 'பொருள் படங்களை விலையுள்ள பொருட்களாக மாற்றுங்கள்.'),
  reports: h('A plain-words summary of sales, margin and money owed.', 'Ringkasan mudah jualan, margin dan wang tertunggak.', '销售、利润率和欠款的通俗总结。', 'விற்பனை, இலாபம், நிலுவை பற்றிய எளிய சுருக்கம்.'),
  revenue: h('Money in and out, and the profit you keep, for any period.', 'Wang masuk dan keluar, serta untung yang anda simpan, bagi mana-mana tempoh.', '任意时间段的收入、支出和您留下的利润。', 'எந்தக் காலத்துக்கும் வரும், போகும் பணமும் உங்கள் லாபமும்.'),
  alerts: h('Quotes whose cost has changed since you priced them.', 'Sebut harga yang kosnya berubah sejak dinilai.', '定价后成本已变化的报价。', 'விலை நிர்ணயித்த பிறகு செலவு மாறிய மேற்கோள்கள்.'),
  activity: h('Who did what and when, day by day.', 'Siapa buat apa dan bila, hari demi hari.', '谁在何时做了什么，按天查看。', 'யார் எப்போது என்ன செய்தார், நாள் வாரியாக.'),
  team: h('Add people and link their Telegram.', 'Tambah orang dan pautkan Telegram mereka.', '添加成员并绑定其 Telegram。', 'நபர்களைச் சேர்த்து Telegram இணையுங்கள்.'),
  roles: h('Choose what each role can see and do.', 'Pilih apa yang boleh dilihat dan dibuat setiap peranan.', '设置每个角色可查看和可操作的内容。', 'ஒவ்வொரு பங்கும் பார்க்க, செய்யக்கூடியதைத் தேர்ந்தெடுங்கள்.'),
  settings: h('Business name, logo, quote defaults and channels.', 'Nama perniagaan, logo, lalai sebut harga dan saluran.', '公司名称、标志、报价默认值和渠道。', 'வணிகப் பெயர், லோகோ, மேற்கோள் இயல்புகள், சேனல்கள்.'),
  privacy: h('Customer data rights, consent and the breach register.', 'Hak data pelanggan, persetujuan dan daftar pelanggaran.', '客户数据权利、同意和泄露登记。', 'வாடிக்கையாளர் தரவு உரிமைகள், ஒப்புதல், மீறல் பதிவு.'),
  'api-access': h('How LARIS works with Orbyte, and keys that let Orbyte modules or other software read your prices.', 'Cara LARIS bekerja dengan Orbyte, dan kunci untuk modul Orbyte atau perisian lain membaca harga anda.', 'LARIS 如何与 Orbyte 配合，以及让 Orbyte 模块或其他软件读取价格的密钥。', 'LARIS Orbyte உடன் எப்படிச் செயல்படுகிறது, மற்றும் Orbyte தொகுதிகள் அல்லது பிற மென்பொருள் விலைகளைப் படிக்க உதவும் விசைகள்.'),
  'ai-settings': h('Choose what the AI may read and see its activity.', 'Pilih apa yang AI boleh baca dan lihat aktivitinya.', '选择 AI 可读取的内容并查看其活动。', 'AI எதைப் படிக்கலாம் என்பதைத் தேர்ந்தெடுத்து செயல்பாட்டைப் பாருங்கள்.'),
  status: h('Is everything connected and working?', 'Adakah semuanya bersambung dan berfungsi?', '所有服务是否已连接并正常运行？', 'எல்லாம் இணைந்து வேலை செய்கிறதா?'),
  licence: h('Your plan, seats and expiry.', 'Pelan, tempat duduk dan tarikh tamat anda.', '您的套餐、席位和到期日。', 'உங்கள் திட்டம், இருக்கைகள், காலாவதி.'),
  issuer: h('Issue licence keys (platform admin only).', 'Keluarkan kunci lesen (pentadbir platform sahaja).', '签发许可证密钥（仅平台管理员）。', 'உரிமச் சாவிகளை வழங்குங்கள் (தளநிர்வாகி மட்டும்).'),
}
