import { Fragment, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { SITE_NAV, SiteFooter, SiteHeader } from './SiteChrome'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { useToast } from './Toast'
import { Icon } from './icons'
import type { IconName } from './icons'

// Public page for people who connect their own programs: every address, event, limit and tool here exists in src/api/public_api.py, src/outbound.py
// and src/api/mcp.py. Change them together.
// Reading this as: a reference page for the person a shop owner asks to connect something, in the ocean and white glass look, dial ENERGY 2 / RHYTHM 2 / MOTION 1.
// The three ways in are the focal point, drawn as who talks to whom; below, words stay beside the code they explain. The prose is in four languages; code and names on the wire are not translated.
const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  title: x('For developers', 'Untuk pembangun', '开发者', 'உருவாக்குநர்களுக்கு'),
  lead: x('Let your own program ask LARIS for prices, hear about new orders and payments, or connect an AI tool.', 'Benarkan program anda bertanya harga kepada LARIS, menerima makluman pesanan dan bayaran baharu, atau sambungkan alat AI.', '让您自己的程序向 LARIS 查询价格、接收新订单和付款通知，或连接 AI 工具。', 'உங்கள் நிரல் LARIS இடம் விலை கேட்கவும், புதிய ஆர்டர், கட்டணங்களை அறியவும், AI கருவியை இணைக்கவும்.'),
  p1: x('Ask for prices from your website or order form', 'Minta harga dari laman web atau borang pesanan anda', '从您的网站或订单表单查询价格', 'உங்கள் இணையதளம் அல்லது ஆர்டர் படிவத்திலிருந்து விலை கேட்க'),
  p2: x('Be told when an order, invoice or payment happens', 'Dimaklumkan apabila ada pesanan, invois atau bayaran', '有订单、发票或付款时收到通知', 'ஆர்டர், விலைப்பட்டியல் அல்லது கட்டணம் நடக்கும்போது அறிய'),
  p3: x('Let Claude or another AI tool look things up', 'Benarkan Claude atau alat AI lain mencari maklumat', '让 Claude 或其他 AI 工具查询信息', 'Claude அல்லது வேறு AI கருவி தகவல் தேட அனுமதிக்க'),
  nYou: x('Your program', 'Program anda', '您的程序', 'உங்கள் நிரல்'), nSrv: x('Your server', 'Pelayan anda', '您的服务器', 'உங்கள் சேவையகம்'), nAi: x('AI tool', 'Alat AI', 'AI 工具', 'AI கருவி'),
  nOwner: x('Owner allows', 'Pemilik benarkan', '负责人允许', 'உரிமையாளர் அனுமதி'), nPrice: x('Prices', 'Harga', '价格', 'விலை'), nSigned: x('Signed message', 'Mesej bertandatangan', '签名消息', 'கையொப்பமிட்ட செய்தி'),
  ways: x('Three ways to connect', 'Tiga cara menyambung', '三种连接方式', 'இணைக்க மூன்று வழிகள்'),
  safe: x('Nobody gets in without a token. The address is public, like a sign-in page, but every request without a valid one is refused with 401. A token is given only after the owner signs in and allows the tool, and the owner can pause or stop it at any time.', 'Tiada sesiapa boleh masuk tanpa token. Alamat ini awam, seperti halaman log masuk, tetapi setiap permintaan tanpa token yang sah ditolak dengan 401. Token diberi hanya selepas pemilik log masuk dan membenarkan alat itu, dan pemilik boleh menjeda atau menghentikannya bila-bila masa.', '没有令牌，任何人都无法进入。此地址与登录页一样是公开的，但没有有效令牌的请求一律以 401 拒绝。只有负责人登录并允许该工具后才会发放令牌，负责人可随时暂停或停止。', 'token இல்லாமல் யாரும் நுழைய முடியாது. உள்நுழைவுப் பக்கம் போல இந்த முகவரி பொதுவானது, ஆனால் சரியான token இல்லாத ஒவ்வொரு கோரிக்கையும் 401 உடன் மறுக்கப்படும். உரிமையாளர் உள்நுழைந்து கருவியை அனுமதித்த பிறகே token வழங்கப்படும்; அவர் எப்போது வேண்டுமானாலும் இடைநிறுத்தலாம் அல்லது நிறுத்தலாம்.'),
  pick: x('Your AI tool', 'Alat AI anda', '您的 AI 工具', 'உங்கள் AI கருவி'),
  sent: x('What arrives', 'Apa yang tiba', '收到的内容', 'வந்து சேர்வது'),
  rules: x('How messages are sent', 'Cara mesej dihantar', '消息如何发送', 'செய்திகள் அனுப்பப்படும் விதம்'),
  test: x('Test your signature code', 'Uji kod tandatangan anda', '测试您的签名代码', 'உங்கள் கையொப்பக் குறியீட்டைச் சோதிக்க'),
  test1: x('Type a made-up secret and a message. Your code must give the same header. This is worked out in your browser and nothing is sent.', 'Taip rahsia rekaan dan satu mesej. Kod anda mesti memberi header yang sama. Ini dikira dalam pelayar anda dan tiada apa dihantar.', '输入一个虚构的密钥和一条消息，您的代码应得到相同的标头。计算在您的浏览器中完成，不会发送任何内容。', 'கற்பனையான ரகசியத்தையும் ஒரு செய்தியையும் உள்ளிடவும். உங்கள் குறியீடு அதே header ஐத் தர வேண்டும். இது உங்கள் உலாவியிலேயே கணக்கிடப்படுகிறது; எதுவும் அனுப்பப்படாது.'),
  secret: x('Made-up secret', 'Rahsia rekaan', '虚构的密钥', 'கற்பனை ரகசியம்'), body: x('Message', 'Mesej', '消息', 'செய்தி'),
  contents: x('On this page', 'Di halaman ini', '本页内容', 'இந்தப் பக்கத்தில்'),
  copy: x('Copy', 'Salin', '复制', 'நகலெடு'), copied: x('Copied', 'Disalin', '已复制', 'நகலெடுக்கப்பட்டது'),
  noCopy: x('Your browser did not allow copying. Select the text instead.', 'Pelayar anda tidak membenarkan salinan. Pilih teks itu.', '浏览器不允许复制，请手动选取文字。', 'உலாவி நகலெடுக்க அனுமதிக்கவில்லை. உரையைத் தேர்ந்தெடுக்கவும்.'),
  start: x('Get a key', 'Dapatkan kunci', '获取密钥', 'விசையைப் பெறுங்கள்'),
  start1: x('The owner of the business signs in, opens Connect to external platforms and creates a key. It is shown once and starts with lar_.', 'Pemilik perniagaan log masuk, membuka Sambung ke platform luar dan mencipta kunci. Ia dipaparkan sekali dan bermula dengan lar_.', '企业负责人登录后打开“连接外部平台”并创建密钥。密钥只显示一次，以 lar_ 开头。', 'வணிக உரிமையாளர் உள்நுழைந்து, வெளி தள இணைப்பைத் திறந்து விசையை உருவாக்குவார். அது ஒருமுறை மட்டுமே காட்டப்படும்; lar_ என்று தொடங்கும்.'),
  start2: x('A key belongs to one business. Keep it on your server: never in a web page, an app you hand out, or a chat.', 'Satu kunci untuk satu perniagaan. Simpan di pelayan anda: jangan dalam halaman web, aplikasi yang diedarkan atau sembang.', '一个密钥只属于一家企业。请保存在您的服务器上，切勿放进网页、对外发布的应用或聊天中。', 'ஒரு விசை ஒரு வணிகத்திற்கு உரியது. அதை உங்கள் சேவையகத்தில் வைத்திருங்கள்: வலைப்பக்கம், பிறருக்குத் தரும் செயலி, அரட்டையில் வேண்டாம்.'),
  open: x('Open Connect to external platforms', 'Buka Sambung ke platform luar', '打开“连接外部平台”', 'வெளி தள இணைப்பைத் திற'),
  addr: x('Address', 'Alamat', '地址', 'முகவரி'),
  addr1: x('These examples use the LARIS server you are reading this on. On LARIS Enterprise, use your own server\'s address.', 'Contoh ini menggunakan pelayan LARIS yang anda sedang baca. Untuk LARIS Enterprise, guna alamat pelayan anda sendiri.', '示例使用您当前浏览的 LARIS 服务器地址。使用 LARIS Enterprise 时，请换成您自己的服务器地址。', 'இந்த எடுத்துக்காட்டுகள் நீங்கள் இப்போது படிக்கும் LARIS சேவையகத்தைப் பயன்படுத்துகின்றன. LARIS Enterprise இல் உங்கள் சேவையக முகவரியைப் பயன்படுத்தவும்.'),
  calls: x('Ask for prices', 'Bertanya harga', '查询价格', 'விலை கேட்க'),
  calls1: x('Send the key in the X-API-Key header. Prices come from the business\'s own rules and saved costs, never from AI. Nothing is saved and no quote is made.', 'Hantar kunci dalam header X-API-Key. Harga datang daripada peraturan dan kos perniagaan itu sendiri, bukan AI. Tiada apa disimpan dan tiada sebut harga dibuat.', '在 X-API-Key 标头中发送密钥。价格来自企业自己的规则和已保存的成本，不使用 AI。不会保存任何内容，也不会生成报价单。', 'X-API-Key தலைப்பில் விசையை அனுப்பவும். விலை வணிகத்தின் சொந்த விதிகள், செலவுகளிலிருந்து வரும்; AI இலிருந்து அல்ல. எதுவும் சேமிக்கப்படாது, மேற்கோள் உருவாகாது.'),
  cRecipes: x('The products that can be priced, each with its recipe_key', 'Produk yang boleh dinilai harganya, setiap satu dengan recipe_key', '可计价的产品及其 recipe_key', 'விலை கணக்கிடக்கூடிய பொருட்கள், ஒவ்வொன்றின் recipe_key உடன்'),
  cPrice: x('Selling prices for a list of products and quantities', 'Harga jualan untuk senarai produk dan kuantiti', '一组产品和数量的售价', 'பொருட்கள், அளவுகளின் பட்டியலுக்கான விற்பனை விலை'),
  answer: x('The answer', 'Jawapan', '返回结果', 'பதில்'),
  calls2: x('Money is sent as text, so no digits are lost. A product in needs_review has no price: a person must work it out. below_margin_floor means the total is under the owner\'s own limit.', 'Wang dihantar sebagai teks supaya tiada digit hilang. Produk dalam needs_review tiada harga: seseorang perlu mengiranya. below_margin_floor bermaksud jumlah di bawah had pemilik.', '金额以文本发送，避免丢失精度。needs_review 中的产品没有价格，需要人工计算。below_margin_floor 表示总额低于负责人设定的下限。', 'இலக்கங்கள் இழக்காமல் இருக்க பணம் உரையாக அனுப்பப்படும். needs_review இல் உள்ள பொருளுக்கு விலை இல்லை: ஒருவர் கணக்கிட வேண்டும். below_margin_floor என்றால் மொத்தம் உரிமையாளரின் வரம்புக்குக் கீழே உள்ளது.'),
  events: x('Hear about events', 'Terima makluman peristiwa', '接收事件通知', 'நிகழ்வுகளை அறிய'),
  events1: x('The owner adds your https address in Settings, Advanced, Webhooks, and gets a signing secret, shown once. Up to 5 addresses.', 'Pemilik menambah alamat https anda di Tetapan, Lanjutan, Webhook, dan menerima rahsia tandatangan yang dipaparkan sekali. Sehingga 5 alamat.', '负责人在“设置 > 高级 > Webhook”中添加您的 https 地址，并获得只显示一次的签名密钥。最多 5 个地址。', 'உரிமையாளர் அமைப்புகள், மேம்பட்டவை, Webhook இல் உங்கள் https முகவரியைச் சேர்த்து, ஒருமுறை காட்டப்படும் கையொப்ப ரகசியத்தைப் பெறுவார். அதிகபட்சம் 5 முகவரிகள்.'),
  ev: x('Event', 'Peristiwa', '事件', 'நிகழ்வு'), when: x('Sent when', 'Dihantar apabila', '发送时机', 'அனுப்பப்படும் நேரம்'),
  eNew: x('An order is created', 'Pesanan dicipta', '创建订单', 'ஆர்டர் உருவாக்கப்படும்போது'), eDone: x('An order is finished', 'Pesanan selesai', '订单完成', 'ஆர்டர் முடியும்போது'),
  eDoc: x('That document is issued', 'Dokumen itu dikeluarkan', '开出相应单据', 'அந்த ஆவணம் வழங்கப்படும்போது'), ePay: x('A payment is recorded', 'Bayaran direkodkan', '记录付款', 'கட்டணம் பதிவாகும்போது'),
  eSign: x('A customer signs a delivery', 'Pelanggan menandatangani penghantaran', '客户签收', 'வாடிக்கையாளர் விநியோகத்தில் கையொப்பமிடும்போது'),
  events2: x('The message only names the record. It carries no customer, no amount and no address.', 'Mesej hanya menamakan rekod. Ia tidak membawa pelanggan, jumlah atau alamat.', '消息只标明是哪条记录，不含客户、金额或地址。', 'செய்தி பதிவை மட்டுமே குறிப்பிடும். வாடிக்கையாளர், தொகை, முகவரி இருக்காது.'),
  events3: x('Check the signature before you trust a message:', 'Semak tandatangan sebelum mempercayai mesej:', '信任消息之前，请先验证签名：', 'செய்தியை நம்பும் முன் கையொப்பத்தைச் சரிபார்க்கவும்:'),
  lang: x('Example language', 'Bahasa contoh', '示例语言', 'எடுத்துக்காட்டு மொழி'),
  r1: x('Answer with any 2xx status within 10 seconds. Redirects are not followed.', 'Jawab dengan status 2xx dalam 10 saat. Ubah hala tidak diikuti.', '请在 10 秒内返回任意 2xx 状态。不会跟随重定向。', '10 வினாடிகளுக்குள் ஏதேனும் 2xx நிலையுடன் பதிலளிக்கவும். வழிமாற்றங்கள் பின்பற்றப்படாது.'),
  r2: x('Events come oldest first, at least one minute after they happened.', 'Peristiwa tiba mengikut yang paling lama dahulu, sekurang-kurangnya satu minit selepas berlaku.', '事件按时间先后发送，至少在发生一分钟之后。', 'நிகழ்வுகள் பழையதிலிருந்து, நடந்து குறைந்தது ஒரு நிமிடம் கழித்து வரும்.'),
  r3: x('A failed message is sent again later, so the same one can arrive twice. Remember the event and id you have handled.', 'Mesej yang gagal dihantar semula, jadi mesej sama boleh tiba dua kali. Ingat event dan id yang telah diproses.', '发送失败的消息会稍后重发，因此同一条可能收到两次。请记住已处理的 event 和 id。', 'தோல்வியடைந்த செய்தி மீண்டும் அனுப்பப்படும்; ஒரே செய்தி இருமுறை வரலாம். கையாண்ட event, id ஐ நினைவில் வைக்கவும்.'),
  r4: x('After 20 failures in a row LARIS stops. The owner removes the address and adds it again to start over.', 'Selepas 20 kegagalan berturut-turut LARIS berhenti. Pemilik membuang alamat dan menambahnya semula untuk bermula semula.', '连续失败 20 次后 LARIS 会停止发送。负责人删除并重新添加该地址即可重新开始。', 'தொடர்ந்து 20 தோல்விகளுக்குப் பிறகு LARIS நிறுத்தும். உரிமையாளர் முகவரியை நீக்கி மீண்டும் சேர்த்தால் தொடங்கும்.'),
  r5: x('Your address must be public, on port 443 or 8443.', 'Alamat anda mesti awam, pada port 443 atau 8443.', '您的地址必须可公开访问，端口为 443 或 8443。', 'உங்கள் முகவரி பொதுவில், 443 அல்லது 8443 port இல் இருக்க வேண்டும்.'),
  ai: x('Connect an AI tool', 'Sambung alat AI', '连接 AI 工具', 'AI கருவியை இணைக்க'),
  ai1: x('LARIS is also an MCP server, the common way AI tools reach other software. It can look things up and work out prices. It cannot save, send or approve anything.', 'LARIS juga pelayan MCP, cara biasa alat AI mencapai perisian lain. Ia boleh mencari dan mengira harga. Ia tidak boleh menyimpan, menghantar atau meluluskan apa-apa.', 'LARIS 也是 MCP 服务器，这是 AI 工具连接其他软件的通用方式。它可以查询资料和计算价格，但不能保存、发送或批准任何内容。', 'LARIS ஒரு MCP சேவையகமும் கூட; AI கருவிகள் பிற மென்பொருளை அடையும் பொதுவான வழி. தேடவும் விலை கணக்கிடவும் முடியும். சேமிக்க, அனுப்ப, அங்கீகரிக்க முடியாது.'),
  ai2: x('Give the tool the address below. It opens LARIS in the browser; the owner signs in, chooses what the tool may use and presses Allow. One connection can cover several businesses, each allowed by its own owner. Names from the address book and phone numbers are hidden from the tool.', 'Beri alamat di bawah kepada alat itu. Ia membuka LARIS dalam pelayar; pemilik log masuk, memilih apa yang boleh digunakan oleh alat itu dan menekan Benarkan. Satu sambungan boleh meliputi beberapa perniagaan, setiap satu dibenarkan oleh pemiliknya sendiri. Nama daripada buku alamat dan nombor telefon disembunyikan daripada alat itu.', '把下面的地址提供给工具。它会在浏览器中打开 LARIS；负责人登录，选择工具可以使用的内容，然后点击“允许”。一个连接可以涵盖多家企业，每家由其负责人各自允许。通讯录中的姓名和电话号码会对工具隐藏。', 'கீழே உள்ள முகவரியைக் கருவிக்குக் கொடுக்கவும். அது உலாவியில் LARIS ஐத் திறக்கும்; உரிமையாளர் உள்நுழைந்து, கருவி எதைப் பயன்படுத்தலாம் என்று தேர்ந்து அனுமதி என்பதை அழுத்துவார். ஒரே இணைப்பு பல வணிகங்களை உள்ளடக்கலாம்; ஒவ்வொன்றையும் அதன் உரிமையாளர் அனுமதிப்பார். முகவரிப் புத்தகப் பெயர்களும் தொலைபேசி எண்களும் மறைக்கப்படும்.'),
  tool: x('Tool', 'Alat', '工具', 'கருவி'), does: x('What it does', 'Kegunaan', '作用', 'என்ன செய்யும்'),
  tSearch: x('Finds quotes, contacts, catalog items and whatever else the owner ticked', 'Mencari sebut harga, kenalan, item katalog dan apa-apa lagi yang ditandakan oleh pemilik', '查找报价单、联系人、产品目录以及负责人勾选的其他内容', 'மேற்கோள்கள், தொடர்புகள், பட்டியல் பொருட்கள், உரிமையாளர் தேர்ந்த மற்றவற்றைத் தேடும்'),
  tList: x('Lists the products that can be priced', 'Menyenaraikan produk yang boleh dinilai harganya', '列出可计价的产品', 'விலை கணக்கிடக்கூடிய பொருட்களைப் பட்டியலிடும்'),
  tPrice: x('Works out selling prices, the same as the price API', 'Mengira harga jualan, sama seperti API harga', '计算售价，与价格 API 相同', 'விலை API போலவே விற்பனை விலையைக் கணக்கிடும்'),
  cc: x('Then type /mcp, choose laris and Authenticate.', 'Kemudian taip /mcp, pilih laris dan Authenticate.', '然后输入 /mcp，选择 laris 和 Authenticate。', 'பின் /mcp என்று தட்டச்சு செய்து, laris, Authenticate ஐத் தேர்ந்தெடுக்கவும்.'),
  ag: x('Add this to .gemini/config/mcp_config.json in your home folder, then choose Authenticate in MCP Servers:', 'Tambah ini dalam .gemini/config/mcp_config.json di folder rumah anda, kemudian pilih Authenticate dalam MCP Servers:', '将以下内容加入主文件夹中的 .gemini/config/mcp_config.json，然后在 MCP Servers 中选择 Authenticate：', 'இதை முகப்புக் கோப்புறையில் உள்ள .gemini/config/mcp_config.json இல் சேர்த்து, MCP Servers இல் Authenticate ஐத் தேர்ந்தெடுக்கவும்:'),
  other: x('Another AI tool', 'Alat AI lain', '其他 AI 工具', 'மற்ற AI கருவி'),
  other1: x('Add a remote (Streamable HTTP) MCP server with this address. The tool must support sign-in through the browser (OAuth). If it does not, create a key with This key is for an AI tool ticked and send it as shown.', 'Tambah pelayan MCP jauh (Streamable HTTP) dengan alamat ini. Alat itu mesti menyokong log masuk melalui pelayar (OAuth). Jika tidak, cipta kunci dengan tanda untuk alat AI dan hantar seperti yang ditunjukkan.', '使用此地址添加远程 (Streamable HTTP) MCP 服务器。工具必须支持通过浏览器登录 (OAuth)。如果不支持，请创建密钥时勾选“用于 AI 工具”，并按如下方式发送。', 'இந்த முகவரியுடன் தொலை (Streamable HTTP) MCP சேவையகத்தைச் சேர்க்கவும். கருவி உலாவி வழி உள்நுழைவை (OAuth) ஆதரிக்க வேண்டும். இல்லையெனில், AI கருவிக்கான விசையை உருவாக்கி, காட்டியபடி அனுப்பவும்.'),
  limits: x('Errors and limits', 'Ralat dan had', '错误与限制', 'பிழைகளும் வரம்புகளும்'),
  limits1: x('60 requests a minute for each key, 16 KB for each request, 50 products in one price request. An error always has this shape. Give request_id to support when you ask for help.', '60 permintaan seminit bagi setiap kunci, 16 KB setiap permintaan, 50 produk dalam satu permintaan harga. Ralat sentiasa berbentuk begini. Beri request_id kepada sokongan apabila meminta bantuan.', '每个密钥每分钟 60 次请求，每次请求 16 KB，每次计价最多 50 个产品。错误始终采用以下格式。寻求帮助时请提供 request_id。', 'ஒவ்வொரு விசைக்கும் நிமிடத்திற்கு 60 கோரிக்கைகள், ஒவ்வொன்றும் 16 KB, ஒரு விலைக் கோரிக்கையில் 50 பொருட்கள். பிழை எப்போதும் இந்த வடிவில் இருக்கும். உதவி கேட்கும்போது request_id ஐக் கொடுக்கவும்.'),
  mean: x('Meaning', 'Maksud', '含义', 'பொருள்'),
  xKey: x('The key is missing, wrong or revoked', 'Kunci tiada, salah atau dibatalkan', '密钥缺失、错误或已撤销', 'விசை இல்லை, தவறு அல்லது ரத்து செய்யப்பட்டது'),
  xAi: x('Reading records by AI is off', 'Bacaan rekod oleh AI dimatikan', 'AI 读取记录功能已关闭', 'AI பதிவுகளைப் படிப்பது அணைக்கப்பட்டுள்ளது'),
  xBig: x('The request is too large', 'Permintaan terlalu besar', '请求过大', 'கோரிக்கை மிகப் பெரியது'),
  xRec: x('No such product; error.unknown lists them', 'Produk tiada; error.unknown menyenaraikannya', '产品不存在，error.unknown 会列出', 'அப்படிப் பொருள் இல்லை; error.unknown பட்டியலிடும்'),
  xBad: x('Something in the request is wrong; error.fields says what', 'Ada yang salah dalam permintaan; error.fields menerangkannya', '请求内容有误，error.fields 说明原因', 'கோரிக்கையில் தவறு உள்ளது; error.fields விளக்கும்'),
  xSlow: x('Too many requests. Wait a minute', 'Terlalu banyak permintaan. Tunggu seminit', '请求过多，请等待一分钟', 'அதிகக் கோரிக்கைகள். ஒரு நிமிடம் காத்திருக்கவும்'),
  rest: x('What you can rely on', 'Apa yang boleh diharap', '哪些可以依赖', 'எதை நம்பலாம்'),
  rest1: x('Only what is on this page is meant for other programs. The LARIS website and apps use more addresses, but those change without notice. If you need something that is missing, tell us.', 'Hanya yang ada di halaman ini untuk program lain. Laman dan aplikasi LARIS menggunakan alamat lain, tetapi ia berubah tanpa notis. Beritahu kami jika ada yang kurang.', '只有本页列出的内容供其他程序使用。LARIS 网站和应用还使用其他地址，但它们可能随时更改。如果缺少您需要的功能，请告诉我们。', 'இந்தப் பக்கத்தில் உள்ளவை மட்டுமே பிற நிரல்களுக்கானவை. LARIS தளமும் செயலிகளும் வேறு முகவரிகளைப் பயன்படுத்துகின்றன; அவை அறிவிப்பின்றி மாறும். தேவையானது இல்லை என்றால் சொல்லுங்கள்.'),
  ask: x('Ask for something', 'Buat permintaan', '提出需求', 'கேட்கவும்'),
} satisfies Record<string, Text>

const ANSWER = `{
  "lines": [
    {
      "recipe_key": "signboard_60x30",
      "description": "Signboard 60 x 30 cm",
      "qty": "2",
      "uom": "pcs",
      "unit_price": "85.00",
      "line_total": "170.00"
    }
  ],
  "total": "170.00",
  "currency": "RM",
  "below_margin_floor": false,
  "needs_review": [],
  "ai_used": false
}`
const LANGUAGES = ['curl', 'Python', 'Node.js'] as const
type Language = typeof LANGUAGES[number]
const ASK = (host: string): Record<Language, string> => ({
  curl: `# what can be priced
curl -H "X-API-Key: YOUR_API_KEY" \\
  ${host}/api/v1/recipes

# the price of two signboards
curl -X POST ${host}/api/v1/quote-price \\
  -H "X-API-Key: YOUR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"items":[{"recipe_key":"signboard_60x30","qty":2}]}'`,
  Python: `import os, requests

laris = requests.Session()
laris.headers["X-API-Key"] = os.environ["LARIS_API_KEY"]

# what can be priced
products = laris.get("${host}/api/v1/recipes").json()

# the price of two signboards
r = laris.post("${host}/api/v1/quote-price",
               json={"items": [{"recipe_key": "signboard_60x30", "qty": 2}]})
r.raise_for_status()
print(r.json()["total"])`,
  'Node.js': `const headers = {
  'X-API-Key': process.env.LARIS_API_KEY,
  'Content-Type': 'application/json',
}

// what can be priced
const products = await (await fetch('${host}/api/v1/recipes', { headers })).json()

// the price of two signboards
const r = await fetch('${host}/api/v1/quote-price', {
  method: 'POST', headers,
  body: JSON.stringify({ items: [{ recipe_key: 'signboard_60x30', qty: 2 }] }),
})
if (!r.ok) throw new Error((await r.json()).error.message)
console.log((await r.json()).total)`,
})
const PY = `import hashlib, hmac

def is_from_laris(secret, body, header):
    mac = hmac.new(secret.encode(), body, hashlib.sha256)
    want = "sha256=" + mac.hexdigest()
    return hmac.compare_digest(want, header)

# body = the raw request body, before any JSON parsing
# header = the X-Laris-Signature request header`
const JS = `import { createHmac, timingSafeEqual } from 'node:crypto'

function isFromLaris(secret, body, header) {
  const mac = createHmac('sha256', secret).update(body)
  const want = Buffer.from('sha256=' + mac.digest('hex'))
  const got = Buffer.from(header ?? '')
  return got.length === want.length && timingSafeEqual(got, want)
}
// body = the raw request body, before any JSON parsing
// header = the X-Laris-Signature request header`
const MESSAGE = '{"event": "invoice.issued", "id": "3f0c...", "ref": "INV-2026-0012", "at": "2026-12-24T09:30:00+00:00"}'

// Comments, text and keywords get a colour of their own; copying still copies the plain text.
const TOKENS = /((?<=^|\s)(?:#|\/\/) .*)|("(?:[^"\\\n]|\\.)*"|'[^'\n]*')|\b(import|from|def|return|const|function|await|if|throw|curl|claude|true|false)\b/gm
const painted = (code: string) => code.split(TOKENS).map((x, i) => x && (i % 4 ? <span key={i} className={['', 'tk-note', 'tk-text', 'tk-word'][i % 4]}>{x}</span> : <Fragment key={i}>{x}</Fragment>))

function Code({ children, name }: { children: string; name: string }) {
  const toast = useToast()
  const copy = () => { try { void navigator.clipboard.writeText(children).then(() => toast(t(S.copied)), () => toast(t(S.noCopy))) } catch { toast(t(S.noCopy)) } }
  return (
    <div className="dev-code">
      <div className="dev-code-top"><span>{name}</span><button type="button" onClick={copy} aria-label={`${t(S.copy)}: ${name}`}>{t(S.copy)}</button></div>
      <pre tabIndex={0} aria-label={name}><code>{painted(children)}</code></pre>
    </div>
  )
}

const Table = ({ head, rows }: { head: string[]; rows: [ReactNode, ...ReactNode[]][] }) => (
  <table className="dev-table"><thead><tr>{head.map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => j ? <td key={j}>{c}</td> : <th key={j} scope="row">{c}</th>)}</tr>)}</tbody></table>
)
const C = ({ children }: { children: string }) => <code>{children}</code>

// Who talks to whom, left to right.
const Flow = ({ nodes }: { nodes: [IconName | null, string][] }) => (
  <ol className="dev-flow">{nodes.map(([icon, name]) => <li key={name}>{icon ? <Icon name={icon} className="size-4 shrink-0" /> : <img src="/brand/laris-mark.png" alt="" className="h-4 w-auto" />}{name}</li>)}</ol>
)

function Segments<V extends string>({ label, name, of, value, set }: { label: string; name: string; of: readonly (readonly [V, string])[]; value: V; set: (v: V) => void }) {
  return (
    <div className="ent-seg" role="radiogroup" aria-label={label}>
      {of.map(([v, n]) => <label key={v}><input type="radio" name={name} checked={value === v} onChange={() => set(v)} /><span>{n}</span></label>)}
    </div>
  )
}

// The same sum the server does (src/outbound.py), so a developer can compare their own code with it. Browsers only offer it on https and localhost.
function SignatureTest() {
  const [secret, setSecret] = useState('made-up-secret'), [body, setBody] = useState(MESSAGE), [out, setOut] = useState('')
  useEffect(() => {
    if (!secret) { setOut(''); return }
    let on = true
    const b = new TextEncoder()
    void crypto.subtle.importKey('raw', b.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']).then(k => crypto.subtle.sign('HMAC', k, b.encode(body)))
      .then(x => { if (on) setOut('sha256=' + [...new Uint8Array(x)].map(n => n.toString(16).padStart(2, '0')).join('')) })
    return () => { on = false }
  }, [secret, body])
  return (
    <div className="dev-try">
      <h3>{t(S.test)}</h3><p>{t(S.test1)}</p>
      <label><span>{t(S.secret)}</span><input className="input min-h-11" value={secret} maxLength={200} autoComplete="off" spellCheck={false} onChange={e => setSecret(e.target.value)} /></label>
      <label><span>{t(S.body)}</span><textarea className="input" rows={3} value={body} maxLength={4000} spellCheck={false} onChange={e => setBody(e.target.value)} /></label>
      <Code name="X-Laris-Signature">{out || '...'}</Code>
    </div>
  )
}

const PARTS: [string, Text][] = [['start', S.start], ['prices', S.calls], ['events', S.events], ['ai', S.ai], ['errors', S.limits], ['rely', S.rest]]

export function Developers({ arg, dark, setDark }: { arg?: string; dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang()
  const [code, setCode] = useState<Language>('curl')
  const [tool, setTool] = useState<'cc' | 'ag' | 'other'>('cc')
  const [at, setAt] = useState('')
  const host = location.origin
  useEffect(() => { document.title = 'LARIS · ' + t(S.title, lang) }, [lang])
  useEffect(() => {  // #/developers/events opens at that part
    const el = arg && document.getElementById('dev-' + arg)
    if (el) { el.scrollIntoView(); el.focus({ preventScroll: true }) }
  }, [arg])
  useEffect(() => {  // the contents list marks the part being read
    const see = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) setAt(e.target.id.slice(4)) }), { rootMargin: '-20% 0px -70% 0px' })
    document.querySelectorAll('.dev-part').forEach(e => see.observe(e))
    return () => see.disconnect()
  }, [])
  const languages = <Segments label={t(S.lang, lang)} name="dev-lang" of={LANGUAGES.map(l => [l, l] as const)} value={code} set={setCode} />
  const part = (id: string, words: ReactNode, side?: ReactNode) => (
    <section id={'sec-' + id} aria-labelledby={'dev-' + id} className={`dev-part ${side ? 'dev-two' : ''}`}>
      <div className="dev-words"><h2 id={'dev-' + id} tabIndex={-1}>{t(PARTS.find(p => p[0] === id)![1], lang)}</h2>{words}</div>
      {side && <div className="dev-side">{side}</div>}
    </section>
  )
  const laris: [null, string] = [null, 'LARIS']
  const ways: [string, Text, Text, [IconName | null, string][]][] = [
    ['prices', S.calls, S.p1, [['settings', t(S.nYou, lang)], laris, ['revenue', t(S.nPrice, lang)]]],
    ['events', S.events, S.p2, [laris, ['lock', t(S.nSigned, lang)], ['bell', t(S.nSrv, lang)]]],
    ['ai', S.ai, S.p3, [['ask', t(S.nAi, lang)], ['check', t(S.nOwner, lang)], laris]],
  ]
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="support" />
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-7xl px-4 py-8 outline-none md:py-10">
        <div className="pub-band grid gap-10 p-6 md:p-12 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:items-center">
          <div>
            <h1 className="text-balance text-3xl font-bold leading-tight tracking-tight [overflow-wrap:anywhere] md:text-5xl [&:lang(ta)]:text-2xl">{t(S.title, lang)}</h1>
            <p className="mt-4 max-w-xl text-md text-[#d5e4ee] md:text-lg">{t(S.lead, lang)}</p>
            <p className="mt-7"><a className="lp-btn lp-btn-white" href="#/developers/start">{t(S.start, lang)}</a></p>
          </div>
          <nav aria-label={t(S.ways, lang)}>
            <ul className="dev-ways">{ways.map(([id, name, what, nodes]) => (
              <li key={id}><a href={`#/developers/${id}`}>
                <span className="flex items-center justify-between gap-3 text-md font-semibold">{t(name, lang)}<Icon name="right" className="size-5 shrink-0" /></span>
                <span className="mt-1 block text-base text-[#d5e4ee]">{t(what, lang)}</span>
                <Flow nodes={nodes} /></a></li>))}</ul>
          </nav>
        </div>
        <div className="mt-8 gap-8 xl:grid xl:grid-cols-[12rem_minmax(0,1fr)]">
          <nav aria-label={t(S.contents, lang)} className="mb-6 flex flex-wrap gap-1 xl:sticky xl:top-24 xl:mb-0 xl:grid xl:self-start">
            {PARTS.map(([id, l]) => <a key={id} className="sup-link min-h-11" href={`#/developers/${id}`} aria-current={at === id ? 'location' : undefined}>{t(l, lang)}</a>)}
          </nav>
          <div className="ent dev-sheet">
            {part('start', <>
              <p>{t(S.start1, lang)}</p><p>{t(S.start2, lang)}</p>
              <p><a className="btn btn-primary min-h-11" href="#/api-access">{t(S.open, lang)}</a></p>
            </>, <>
              <Code name={t(S.addr, lang)}>{host}</Code>
              <p className="text-sm text-muted">{t(S.addr1, lang)}</p>
            </>)}
            {part('prices', <>
              <p>{t(S.calls1, lang)}</p>
              <ul className="dev-calls">
                <li><span className="dev-get">GET</span><div><C>/api/v1/recipes</C><p>{t(S.cRecipes, lang)}</p></div></li>
                <li><span className="dev-post">POST</span><div><C>/api/v1/quote-price</C><p>{t(S.cPrice, lang)}</p></div></li>
              </ul>
              <p>{t(S.calls2, lang)}</p>
            </>, <>{languages}<Code name={code}>{ASK(host)[code]}</Code><Code name={t(S.answer, lang)}>{ANSWER}</Code></>)}
            {part('events', <>
              <p>{t(S.events1, lang)}</p>
              <Table head={[t(S.ev, lang), t(S.when, lang)]} rows={[
                [<C>job.created</C>, t(S.eNew, lang)], [<C>job.done</C>, t(S.eDone, lang)],
                [<><C>proforma.issued</C> <C>delivery_order.issued</C> <C>invoice.issued</C> <C>receipt.issued</C> <C>credit_note.issued</C></>, t(S.eDoc, lang)],
                [<C>payment.recorded</C>, t(S.ePay, lang)], [<C>delivery.signed</C>, t(S.eSign, lang)]]} />
              <p>{t(S.events2, lang)}</p>
              <h3>{t(S.rules, lang)}</h3>
              <ul>{[S.r1, S.r2, S.r3, S.r4, S.r5].map(r => <li key={r.en}>{t(r, lang)}</li>)}</ul>
            </>, <>
              <Code name={t(S.sent, lang)}>{`POST\nX-Laris-Signature: sha256=<hex>\nContent-Type: application/json\n\n${MESSAGE.replace(/, /g, ',\n ')}`}</Code>
              <p>{t(S.events3, lang)}</p>
              <Segments label={t(S.lang, lang)} name="dev-sign" of={[['Python', 'Python'], ['Node.js', 'Node.js']]} value={code === 'Node.js' ? 'Node.js' : 'Python'} set={setCode} />
              <Code name={code === 'Node.js' ? 'Node.js' : 'Python'}>{code === 'Node.js' ? JS : PY}</Code>
              {'subtle' in crypto && <SignatureTest />}
            </>)}
            {part('ai', <>
              <p>{t(S.ai1, lang)}</p><p>{t(S.ai2, lang)}</p>
              <p className="dev-safe"><Icon name="lock" className="mt-0.5 size-5 shrink-0" /><span>{t(S.safe, lang)}</span></p>
              <Table head={[t(S.tool, lang), t(S.does, lang)]} rows={[[<C>search</C>, t(S.tSearch, lang)], [<C>list_products</C>, t(S.tList, lang)], [<C>price_items</C>, t(S.tPrice, lang)]]} />
            </>, <>
              <Segments label={t(S.pick, lang)} name="dev-tool" of={[['cc', 'Claude Code'], ['ag', 'Antigravity'], ['other', t(S.other, lang)]]} value={tool} set={setTool} />
              {tool === 'cc' ? <><Code name="Claude Code">{`claude mcp add --transport http --scope user \\
  laris ${host}/api/mcp`}</Code><p>{t(S.cc, lang)}</p></>
                : tool === 'ag' ? <><p>{t(S.ag, lang)}</p><Code name="mcp_config.json">{`{ "mcpServers": { "laris": {\n  "serverUrl": "${host}/api/mcp"\n} } }`}</Code></>
                  : <><p>{t(S.other1, lang)}</p><Code name="MCP">{`${host}/api/mcp\n\n# without a browser:\nAuthorization: Bearer YOUR_API_KEY`}</Code></>}
            </>)}
            {part('errors', <>
              <p>{t(S.limits1, lang)}</p>
              <Table head={['error.code', t(S.mean, lang)]} rows={([['401 bad_key', S.xKey], ['403 ai_consent_required', S.xAi], ['413 too_large', S.xBig], ['422 unknown_recipe', S.xRec], ['422 invalid_request', S.xBad], ['429 slow_down', S.xSlow]] as [string, Text][]).map(([c, m]) => [<C>{c}</C>, t(m, lang)])} />
            </>, <Code name="JSON">{'{\n  "error": {\n    "code": "unknown_recipe",\n    "message": "unknown recipe_key: nope",\n    "request_id": "a806a0438d9c",\n    "retryable": false,\n    "unknown": ["nope"]\n  }\n}'}</Code>)}
            {part('rely', <><p>{t(S.rest1, lang)}</p><p><a className="btn min-h-11" href="#/report">{t(S.ask, lang)}</a></p></>)}
          </div>
        </div>
      </main>
      <SiteFooter />
    </div>
  )
}
