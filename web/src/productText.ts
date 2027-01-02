import type { Text } from './i18n'

// Texts of the product pages (Product.tsx). Every statement comes from the support guides (help/support.ts), the developer pages or src/downloadpage.py: change both together.
export const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
export type ProductId = 'web' | 'builder' | 'shop' | 'forms' | 'desktop' | 'android' | 'ai'
export interface Page { name: Text; h1: Text; lead: Text; acts: [Text, string][]; facts: Text[]; pic: string; cap: Text; endH: Text; endP: Text; endActs: [Text, string][]; know: Text[] }

const make = x('Create an account', 'Buka akaun', '创建账户', 'கணக்கை உருவாக்கு')
const plans = x('See the plans', 'Lihat pelan', '查看套餐', 'திட்டங்களைப் பார்க்கவும்')

export const S = {
  inFirst: x('Sign in to open LARIS Builder', 'Log masuk untuk membuka LARIS Builder', '登录后打开 LARIS Builder', 'LARIS Builder ஐத் திறக்க உள்நுழையவும்'),
  real: x('The real screen, with sample data.', 'Skrin sebenar, dengan data contoh.', '真实界面，示例数据。', 'உண்மையான திரை, மாதிரித் தரவுடன்.'),
  larger: x('Open the picture larger', 'Buka gambar lebih besar', '打开大图', 'படத்தைப் பெரிதாகத் திற'),
  know: x('Good to know', 'Perlu diketahui', '须知', 'தெரிந்துகொள்ள வேண்டியவை'),
  sample: x('Sample', 'Contoh', '示例', 'மாதிரி'),
  // web
  roleH: x('One quote, seen by two people', 'Satu sebut harga, dilihat dua orang', '同一份报价，两个人看到的不同', 'ஒரே விலைக்கூறல், இருவர் பார்வையில்'),
  roleP: x('Your staff can do their work without seeing what you pay your suppliers. Switch, and watch the right side of the page.', 'Staf boleh bekerja tanpa melihat harga yang anda bayar kepada pembekal. Tukar, dan lihat bahagian kanan halaman.', '员工可以照常工作，却看不到您付给供应商的价钱。切换一下，留意页面右侧。', 'நீங்கள் வழங்குநர்களுக்குச் செலுத்தும் விலையைப் பார்க்காமலேயே ஊழியர்கள் வேலை செய்யலாம். மாற்றிப் பார்த்து, பக்கத்தின் வலதுபுறத்தைக் கவனியுங்கள்.'),
  who: x('Who is looking', 'Siapa yang melihat', '谁在查看', 'யார் பார்க்கிறார்'),
  owner: x('Owner', 'Pemilik', '老板', 'உரிமையாளர்'),
  staff: x('Staff', 'Staf', '员工', 'ஊழியர்'),
  shown: x('Shown', 'Dipaparkan', '可见', 'தெரியும்'),
  hidden: x('Hidden', 'Disembunyikan', '隐藏', 'மறைக்கப்பட்டது'),
  yes: x('Yes', 'Ya', '可以', 'ஆம்'),
  no: x('No', 'Tidak', '不可以', 'இல்லை'),
  roleMore: x('This is how the Staff role starts. The owner can change it or add roles.', 'Beginilah peranan Staf pada mulanya. Pemilik boleh mengubahnya atau menambah peranan.', '这是“员工”角色的初始设置。老板可以更改，或添加其他角色。', 'ஊழியர் பங்கு இப்படித்தான் தொடங்கும். உரிமையாளர் இதை மாற்றலாம், புதிய பங்குகளைச் சேர்க்கலாம்.'),
  flowH: x('One order, from the first message to the money', 'Satu pesanan, dari mesej pertama hingga bayaran', '一张订单，从第一条消息到收款', 'ஒரே ஆர்டர், முதல் செய்தியிலிருந்து பணம் வரை'),
  whichH: x('Browser, desktop or phone?', 'Pelayar, desktop atau telefon?', '用浏览器、桌面版还是手机？', 'உலாவியா, டெஸ்க்டாப்பா, கைப்பேசியா?'),
  whichP: x('One account opens all three, with the same data. Use whichever is in front of you.', 'Satu akaun untuk ketiga-tiganya, dengan data yang sama. Guna yang mana ada di hadapan anda.', '同一个账户通用三者，数据相同。手边有什么就用什么。', 'மூன்றுக்கும் ஒரே கணக்கு, ஒரே தரவு. உங்கள் முன் எது உள்ளதோ அதைப் பயன்படுத்துங்கள்.'),
  about: x('About', 'Perkara', '项目', 'விவரம்'),
  browser: x('Browser', 'Pelayar', '浏览器', 'உலாவி'),
  desk: x('Desktop app', 'Aplikasi desktop', '桌面版', 'டெஸ்க்டாப் செயலி'),
  phone: x('Android app', 'Aplikasi Android', '安卓应用', 'Android செயலி'),
  // shop
  lookH: x('Try the looks on a sample shop', 'Cuba rupa pada kedai contoh', '在示例店面上试试各种外观', 'மாதிரிக் கடையில் தோற்றங்களை முயன்று பாருங்கள்'),
  lookP: x('These are the seven ready-made looks. In LARIS you can still change the colours, lettering and corners of each.', 'Inilah tujuh rupa siap pakai. Dalam LARIS, anda masih boleh mengubah warna, gaya huruf dan bucu setiap satu.', '这是七款现成外观。在 LARIS 中，每款的颜色、字体和边角都可以再调整。', 'இவை ஏழு ஆயத்தத் தோற்றங்கள். LARIS இல் ஒவ்வொன்றின் நிறங்கள், எழுத்து, மூலைகளை மேலும் மாற்றலாம்.'),
  look: x('Look', 'Rupa', '外观', 'தோற்றம்'),
  shopName: x('Kedai Contoh', 'Kedai Contoh', '示例招牌店', 'மாதிரிக் கடை'),
  shopTag: x('Signs and banners made in Johor Bahru', 'Papan tanda dan kain rentang dibuat di Johor Bahru', '新山制作的招牌与横幅', 'ஜொகூர் பாருவில் செய்யப்படும் பலகைகள், பதாகைகள்'),
  ourP: x('Our products', 'Produk kami', '我们的产品', 'எங்கள் பொருட்கள்'),
  askPrice: x('Send an enquiry', 'Hantar pertanyaan', '发送询价', 'விசாரணை அனுப்பு'),
  buyH: x('What your customer does', 'Apa yang pelanggan anda lakukan', '顾客怎么做', 'உங்கள் வாடிக்கையாளர் செய்வது'),
  wayH: x('Build it here, or bring your own', 'Bina di sini, atau bawa laman sendiri', '在这里制作，或使用自己的网站', 'இங்கேயே உருவாக்குங்கள், அல்லது உங்களுடையதைக் கொண்டு வாருங்கள்'),
  wayP: x('Both stand at the same address, so a printed QR code keeps working when you change from one to the other.', 'Kedua-duanya di alamat yang sama, jadi kod QR yang dicetak tetap berfungsi apabila anda bertukar.', '两者使用同一个地址，切换后已印出的二维码仍然有效。', 'இரண்டும் ஒரே முகவரியில் இருப்பதால், மாற்றினாலும் அச்சிட்ட QR குறியீடு தொடர்ந்து வேலை செய்யும்.'),
  builder: x('The page builder', 'Pembina halaman', '页面编辑器', 'பக்க உருவாக்கி'),
  own: x('Your own website', 'Laman web sendiri', '自己的网站', 'உங்கள் சொந்த இணையதளம்'),
  // forms
  tryH: x('Fill in the form, and watch your side', 'Isi borang, dan lihat pihak anda', '填写表单，看看您这边', 'படிவத்தை நிரப்பி, உங்கள் பக்கத்தைப் பாருங்கள்'),
  tryP: x('Your customer picks from your shop and sees no price. LARIS makes the draft quote with the prices of your shop. This sample shop is made up.', 'Pelanggan memilih daripada kedai anda tanpa melihat harga. LARIS membuat draf sebut harga dengan harga kedai anda. Kedai contoh ini rekaan.', '顾客从您的店面挑选，看不到价格。LARIS 用您店里的价格生成报价草稿。此示例店为虚构。', 'வாடிக்கையாளர் உங்கள் கடையிலிருந்து தேர்ந்தெடுக்கிறார்; விலை தெரியாது. LARIS உங்கள் கடை விலைகளில் வரைவு விலைக்கூறலை உருவாக்குகிறது. இந்த மாதிரிக் கடை கற்பனையானது.'),
  cust: x('Your customer fills in', 'Pelanggan anda mengisi', '顾客填写', 'உங்கள் வாடிக்கையாளர் நிரப்புவது'),
  many: x('What would you like, and how many?', 'Apa yang anda mahu, dan berapa?', '您想要什么，要多少？', 'உங்களுக்கு என்ன வேண்டும், எத்தனை?'),
  you: x('You get a draft quote', 'Anda mendapat draf sebut harga', '您得到一份报价草稿', 'உங்களுக்கு ஒரு வரைவு விலைக்கூறல்'),
  noPrice: x('No price yet: you type it', 'Belum ada harga: anda yang taip', '尚无价格：由您填写', 'இன்னும் விலை இல்லை: நீங்கள் உள்ளிடுங்கள்'),
  total: x('Total so far', 'Jumlah setakat ini', '目前合计', 'இதுவரை மொத்தம்'),
  nothing: x('Nothing chosen yet.', 'Belum ada pilihan.', '尚未选择。', 'இன்னும் எதுவும் தேர்ந்தெடுக்கவில்லை.'),
  draftOnly: x('It stays a draft until a person has checked it and sends it.', 'Ia kekal draf sehingga seseorang menyemak dan menghantarnya.', '在有人检查并发送之前，它一直是草稿。', 'ஒருவர் சரிபார்த்து அனுப்பும் வரை இது வரைவாகவே இருக்கும்.'),
  formH: x('From an idea to the answer', 'Daripada idea kepada jawapan', '从想法到回复', 'யோசனையிலிருந்து பதில் வரை'),
  knowsH: x('It knows your shop', 'Ia mengenali kedai anda', '它了解您的店', 'இது உங்கள் கடையை அறியும்'),
  putH: x('Other ways to make and use a form', 'Cara lain membuat dan menggunakan borang', '制作和使用表单的其他方式', 'படிவத்தை உருவாக்க, பயன்படுத்த வேறு வழிகள்'),
  // desktop
  findH: x('Type two letters to open a page', 'Taip dua huruf untuk membuka halaman', '输入两个字即可打开页面', 'இரண்டு எழுத்துகளைத் தட்டச்சு செய்து பக்கத்தைத் திறக்கவும்'),
  findP: x('LARIS Desktop has more than a hundred pages, and Ctrl+K finds any of them. Try it with a few of the real names.', 'LARIS Desktop mempunyai lebih seratus halaman, dan Ctrl+K menemui mana-mana satu. Cuba dengan beberapa nama sebenar.', 'LARIS 桌面版有一百多个页面，按 Ctrl+K 都能找到。用部分真实名称试试看。', 'LARIS Desktop இல் நூற்றுக்கும் மேற்பட்ட பக்கங்கள் உள்ளன; Ctrl+K எதையும் கண்டுபிடிக்கும். சில உண்மையான பெயர்களுடன் முயன்று பாருங்கள்.'),
  find: x('Find a page', 'Cari halaman', '查找页面', 'பக்கத்தைத் தேடு'),
  none: x('Nothing by that name in this sample.', 'Tiada nama itu dalam contoh ini.', '此示例中没有该名称。', 'இந்த மாதிரியில் அந்தப் பெயர் இல்லை.'),
  keysH: x('Four keys worth learning', 'Empat kekunci yang patut diingat', '值得记住的四个按键', 'கற்றுக்கொள்ள வேண்டிய நான்கு விசைகள்'),
  dayH: x('Made for sitting at all day', 'Dibuat untuk kegunaan sepanjang hari', '适合整天坐着使用', 'நாள் முழுவதும் பயன்படுத்த ஏற்றது'),
  offH: x('When the internet drops', 'Apabila internet terputus', '断网的时候', 'இணையம் துண்டிக்கப்படும்போது'),
  offP: x('The list you were reading does not vanish.', 'Senarai yang sedang anda baca tidak hilang.', '您正在看的列表不会消失。', 'நீங்கள் படித்துக்கொண்டிருந்த பட்டியல் மறையாது.'),
  getH: x('Pick your file', 'Pilih fail anda', '选择您的文件', 'உங்கள் கோப்பைத் தேர்ந்தெடுக்கவும்'),
  toGet: x('To the download', 'Ke muat turun', '前往下载', 'பதிவிறக்கத்திற்கு'),
  goodFor: x('Good for', 'Sesuai untuk', '适合', 'ஏற்றது'),
  how: x('How', 'Cara', '方法', 'எப்படி'),
  // android
  workH: x('A working day with the app', 'Sehari bekerja dengan aplikasi', '带着应用的一个工作日', 'செயலியுடன் ஒரு வேலை நாள்'),
  workP: x('Choose a time of the day.', 'Pilih satu waktu.', '选择一个时间。', 'ஒரு நேரத்தைத் தேர்ந்தெடுக்கவும்.'),
  signH: x('Your phone opens your computer', 'Telefon membuka komputer anda', '用手机登录电脑', 'உங்கள் கைப்பேசி கணினியைத் திறக்கும்'),
  safeH: x('If you lose the phone', 'Jika telefon hilang', '如果手机丢了', 'கைப்பேசி தொலைந்தால்'),
  instH: x('Put it on your phone', 'Pasang pada telefon anda', '安装到手机', 'உங்கள் கைப்பேசியில் நிறுவவும்'),
  // ai
  tickH: x('You tick what it may use', 'Anda tanda apa yang boleh digunakannya', '由您勾选它能用什么', 'அது எதைப் பயன்படுத்தலாம் என்பதை நீங்களே குறிக்கிறீர்கள்'),
  tickP: x('Change the ticks and see which questions your AI tool can still answer. The answers are made up.', 'Ubah tanda dan lihat soalan mana yang masih boleh dijawab oleh alat AI anda. Jawapannya rekaan.', '更改勾选，看看您的 AI 工具还能回答哪些问题。答案均为虚构。', 'குறிகளை மாற்றி, உங்கள் AI கருவி எந்தக் கேள்விகளுக்கு இன்னும் பதிலளிக்க முடியும் என்று பாருங்கள். பதில்கள் கற்பனையானவை.'),
  may: x('This tool may', 'Alat ini boleh', '此工具可以', 'இந்தக் கருவி செய்யலாம்'),
  asks: x('You ask your AI tool', 'Anda bertanya alat AI', '您问 AI 工具', 'நீங்கள் AI கருவியிடம் கேட்கிறீர்கள்'),
  cannot: x('It cannot: the owner has not ticked this.', 'Tidak boleh: pemilik belum menandakannya.', '无法回答：老板没有勾选此项。', 'முடியாது: உரிமையாளர் இதைக் குறிக்கவில்லை.'),
  never: x('It cannot. No tick allows this: only a person in LARIS sends or approves.', 'Tidak boleh. Tiada tanda membenarkannya: hanya orang dalam LARIS menghantar atau meluluskan.', '不可以。没有任何勾选能允许这件事：只有 LARIS 里的人才能发送或批准。', 'முடியாது. எந்தக் குறியும் இதை அனுமதிக்காது: LARIS இல் உள்ள ஒருவரே அனுப்பவோ ஒப்புதல் அளிக்கவோ முடியும்.'),
  wayAiH: x('Five ways to connect', 'Lima cara menyambung', '五种连接方式', 'இணைக்க ஐந்து வழிகள்'),
  wayAiP: x('Start with an AI tool if you do not write programs. The other four are for whoever looks after your website or system.', 'Mulakan dengan alat AI jika anda tidak menulis program. Empat yang lain untuk orang yang menjaga laman web atau sistem anda.', '如果您不写程序，请从 AI 工具开始。其余四种适合负责您网站或系统的人。', 'நீங்கள் நிரல் எழுதுபவர் இல்லையெனில் AI கருவியுடன் தொடங்குங்கள். மற்ற நான்கும் உங்கள் இணையதளம் அல்லது அமைப்பைக் கவனிப்பவருக்கானவை.'),
  way: x('Way', 'Cara', '方式', 'வழி'),
  does: x('What it does', 'Fungsinya', '用途', 'என்ன செய்யும்'),
  needs: x('What you need', 'Yang diperlukan', '需要什么', 'என்ன தேவை'),
  guardH: x('What stays hidden from the AI', 'Apa yang tidak dilihat oleh AI', 'AI 看不到什么', 'AI க்குத் தெரியாதவை'),
}

export const PAGES: Record<ProductId, Page> = {
  web: {
    name: x('LARIS on the web', 'LARIS di web', 'LARIS 网页版', 'இணையத்தில் LARIS'),
    h1: x('Run the whole order in your browser', 'Urus seluruh pesanan dalam pelayar', '在浏览器里处理整张订单', 'முழு ஆர்டரையும் உலாவியில் நடத்துங்கள்'),
    lead: x('Enquiries, quotes, jobs, invoices and payments of your shop in one place. There is nothing to install.', 'Pertanyaan, sebut harga, kerja, invois dan bayaran kedai anda di satu tempat. Tiada apa-apa perlu dipasang.', '店里的询价、报价、工单、发票和付款都在一处，无需安装。', 'உங்கள் கடையின் விசாரணைகள், விலைக்கூறல்கள், வேலைகள், விலைப்பட்டியல்கள், பணம் அனைத்தும் ஒரே இடத்தில். எதையும் நிறுவ வேண்டியதில்லை.'),
    acts: [[make, '#/register'], [plans, '#/pricing']],
    facts: [x('Computer, tablet or phone', 'Komputer, tablet atau telefon', '电脑、平板或手机', 'கணினி, டேப்லெட் அல்லது கைப்பேசி'), x('English, Malay, Chinese, Tamil', 'Inggeris, Melayu, Cina, Tamil', '英文、马来文、中文、淡米尔文', 'ஆங்கிலம், மலாய், சீனம், தமிழ்'), x('With a free plan', 'Ada pelan percuma', '提供免费套餐', 'இலவசத் திட்டமும் உண்டு')],
    pic: 'jobs', cap: x('The work board: to do, in progress, done.', 'Papan kerja: perlu dibuat, sedang dibuat, siap.', '工单看板：待办、进行中、完成。', 'வேலைப் பலகை: செய்ய வேண்டியவை, நடப்பவை, முடிந்தவை.'),
    endH: x('Start with one real order', 'Mulakan dengan satu pesanan sebenar', '从一张真实订单开始', 'ஒரு உண்மையான ஆர்டருடன் தொடங்குங்கள்'),
    endP: x('Create an account, type in one quote you are working on, and follow it to the payment.', 'Buka akaun, taip satu sebut harga yang sedang anda usahakan, dan ikutinya hingga bayaran.', '创建账户，输入一份正在处理的报价，然后一路跟进到收款。', 'கணக்கை உருவாக்கி, இப்போது கையாளும் ஒரு விலைக்கூறலை உள்ளிட்டு, பணம் வரும் வரை பின்தொடருங்கள்.'),
    endActs: [[make, '#/register'], [x('Read the first steps', 'Baca langkah pertama', '阅读入门步骤', 'முதல் படிகளைப் படிக்கவும்'), '#/support/first-things-to-set-up']],
    know: [
      x('The free plan is for one person and has monthly limits. The pricing page lists them.', 'Pelan percuma untuk seorang dan mempunyai had bulanan. Halaman harga menyenaraikannya.', '免费套餐供一人使用，并有每月限额，详见价格页面。', 'இலவசத் திட்டம் ஒருவருக்கானது, மாதாந்திர வரம்புகள் உண்டு. விலைப் பக்கத்தில் அவை பட்டியலிடப்பட்டுள்ளன.'),
      x('LARIS makes ordinary invoices. It does not send e-invoices to LHDN MyInvois yet.', 'LARIS membuat invois biasa. Ia belum menghantar e-invois ke LHDN MyInvois.', 'LARIS 制作普通发票，目前还不能向 LHDN MyInvois 提交电子发票。', 'LARIS சாதாரண விலைப்பட்டியல்களை உருவாக்கும். LHDN MyInvois க்கு மின்-விலைப்பட்டியல்களை இன்னும் அனுப்பாது.'),
      x('It needs the internet.', 'Ia memerlukan internet.', '需要联网使用。', 'இதற்கு இணையம் தேவை.'),
    ],
  },
  builder: {
    name: x('LARIS Builder', 'LARIS Builder', 'LARIS Builder', 'LARIS Builder'),
    h1: x('Make your website and your forms yourself', 'Bina laman web dan borang anda sendiri', '自己制作网站和表单', 'உங்கள் இணையதளத்தையும் படிவங்களையும் நீங்களே உருவாக்குங்கள்'),
    lead: x('One place for what your customers open: pages with your products, and forms that arrive as enquiries. You sign in with your LARIS account. There is no second password.', 'Satu tempat untuk apa yang dibuka pelanggan: halaman dengan produk anda, dan borang yang masuk sebagai pertanyaan. Anda log masuk dengan akaun LARIS. Tiada kata laluan kedua.', '顾客会打开的内容都在这里制作：展示产品的网页，以及以询价形式送达的表单。用您的 LARIS 账户登录，无需另设密码。', 'வாடிக்கையாளர்கள் திறப்பவை அனைத்தும் ஒரே இடத்தில்: உங்கள் பொருட்களுடன் பக்கங்கள், விசாரணையாக வரும் படிவங்கள். LARIS கணக்கால் உள்நுழையுங்கள். இரண்டாவது கடவுச்சொல் இல்லை.'),
    acts: [[x('Open LARIS Builder', 'Buka LARIS Builder', '打开 LARIS Builder', 'LARIS Builder ஐத் திறக்கவும்'), '/builder'], [make, '#/register']],
    facts: [x('Part of every plan', 'Dalam setiap pelan', '每个套餐都包含', 'எல்லாத் திட்டங்களிலும் உண்டு'), x('No code needed', 'Tidak perlu kod', '无需编程', 'நிரல் தேவையில்லை'), x('Or let your AI tool do it', 'Atau biar alat AI anda melakukannya', '也可交给您的 AI 工具', 'அல்லது உங்கள் AI கருவியிடம் விடுங்கள்')],
    pic: 'builder-start', cap: x('The start page of LARIS Builder.', 'Halaman mula LARIS Builder.', 'LARIS Builder 的起始页。', 'LARIS Builder இன் தொடக்கப் பக்கம்.'),
    endH: x('Put up one page today', 'Siarkan satu halaman hari ini', '今天就上线一个页面', 'இன்றே ஒரு பக்கத்தை வெளியிடுங்கள்'),
    endP: x('Take a ready website, put in your products and opening hours, and send the draft to somebody you trust before you publish.', 'Ambil laman web siap, masukkan produk dan waktu operasi, dan hantar draf kepada seseorang yang anda percayai sebelum menerbitkannya.', '选一个现成网站，放入产品和营业时间，发布前先把草稿发给信任的人看看。', 'தயாரான இணையதளத்தை எடுத்து, பொருட்களையும் திறந்திருக்கும் நேரத்தையும் சேர்த்து, வெளியிடும் முன் நம்பகமான ஒருவருக்கு வரைவை அனுப்புங்கள்.'),
    endActs: [[x('Open LARIS Builder', 'Buka LARIS Builder', '打开 LARIS Builder', 'LARIS Builder ஐத் திறக்கவும்'), '/builder'], [x('Read how it works', 'Baca cara ia berfungsi', '阅读使用方法', 'எப்படி இயங்குகிறது என்று படிக்கவும்'), '#/support/online-shop']],
    know: [
      x('You need a LARIS account. The free plan is enough, with a website of one page.', 'Anda perlu akaun LARIS. Pelan percuma sudah memadai, dengan laman web satu halaman.', '需要 LARIS 账户。免费套餐即可使用，网站限一个页面。', 'LARIS கணக்கு தேவை. இலவசத் திட்டமே போதும்; அதில் ஒரு பக்க இணையதளம்.'),
      x('The address is larisniaga.com/shop/ and your name. Your own domain name is not possible yet.', 'Alamatnya ialah larisniaga.com/shop/ dan nama anda. Nama domain sendiri belum boleh digunakan.', '网址是 larisniaga.com/shop/ 加您的名称，目前还不能使用自己的域名。', 'முகவரி larisniaga.com/shop/ உடன் உங்கள் பெயர். சொந்த டொமைன் பெயர் இன்னும் சாத்தியமில்லை.'),
      x('Nobody pays on these pages. Customers ask, and you send a quote.', 'Tiada sesiapa membayar di halaman ini. Pelanggan bertanya, dan anda menghantar sebut harga.', '顾客不会在这些页面付款，而是向您询问，由您发送报价。', 'இந்தப் பக்கங்களில் யாரும் பணம் செலுத்துவதில்லை. வாடிக்கையாளர் கேட்பார், நீங்கள் விலைக்கூறல் அனுப்புவீர்கள்.'),
    ],
  },
  shop: {
    name: x('LARIS Websites', 'LARIS Websites', 'LARIS Websites', 'LARIS Websites'),
    h1: x('A website that shows your products', 'Laman web yang memaparkan produk anda', '展示您产品的网站', 'உங்கள் பொருட்களைக் காட்டும் இணையதளம்'),
    lead: x('Start from a ready website, pick a look, tick the products to show, and share the address or its QR code. When a customer asks for a price, the question lands in LARIS.', 'Mula daripada laman web siap, pilih rupa, tandakan produk untuk dipaparkan, dan kongsi alamat atau kod QR. Apabila pelanggan bertanya harga, soalannya masuk ke LARIS.', '从现成网站开始，选择外观，勾选要展示的产品，分享网址或二维码。顾客询价时，问题直接进入 LARIS。', 'தயாரான இணையதளத்திலிருந்து தொடங்கி, ஒரு தோற்றத்தைத் தேர்ந்து, காட்ட வேண்டிய பொருட்களைக் குறித்து, முகவரியை அல்லது QR குறியீட்டைப் பகிருங்கள். வாடிக்கையாளர் விலை கேட்டால், அது LARIS க்கு வரும்.'),
    acts: [[make, '#/register'], [x('How to build it', 'Cara membinanya', '制作方法', 'உருவாக்கும் முறை'), '#/support/online-shop']],
    facts: [x('No code needed', 'Tidak perlu kod', '无需编程', 'நிரல் தேவையில்லை'), x('Part of every plan', 'Dalam setiap pelan', '每个套餐都包含', 'எல்லாத் திட்டங்களிலும் உண்டு'), x('Or upload your own website', 'Atau muat naik laman sendiri', '也可上传自己的网站', 'அல்லது உங்கள் இணையதளத்தைப் பதிவேற்றலாம்')],
    pic: 'builder', cap: x('The website editor. The page in the middle is what your customers get.', 'Editor laman web. Halaman di tengah ialah apa yang pelanggan lihat.', '网站编辑器。中间的页面就是顾客看到的样子。', 'இணையதளத் திருத்தி. நடுவில் உள்ள பக்கமே வாடிக்கையாளர் காண்பது.'),
    endH: x('Open your website', 'Buka laman web anda', '开通您的网站', 'உங்கள் இணையதளத்தைத் திறக்கவும்'),
    endP: x('Start with five products and your phone number. Add the rest when customers begin to ask.', 'Mulakan dengan lima produk dan nombor telefon. Tambah yang lain apabila pelanggan mula bertanya.', '先放五件产品和电话号码，等顾客开始询问再添加其他内容。', 'ஐந்து பொருட்களுடனும் உங்கள் தொலைபேசி எண்ணுடனும் தொடங்குங்கள். வாடிக்கையாளர்கள் கேட்கத் தொடங்கியதும் மற்றவற்றைச் சேருங்கள்.'),
    endActs: [[make, '#/register'], [x('Use your own website', 'Guna laman web sendiri', '使用自己的网站', 'உங்கள் சொந்த இணையதளத்தைப் பயன்படுத்த'), '#/support/own-shop-website']],
    know: [
      x('Prices are never shown on the page. Customers ask you.', 'Harga tidak pernah dipaparkan. Pelanggan bertanya anda.', '页面从不显示价格，由顾客向您询问。', 'பக்கத்தில் விலைகள் ஒருபோதும் காட்டப்படாது. வாடிக்கையாளர்கள் உங்களிடம் கேட்பார்கள்.'),
      x('It is not a checkout: nobody pays on this page.', 'Ini bukan halaman bayaran: tiada sesiapa membayar di sini.', '这不是结账页面，顾客不会在此付款。', 'இது பணம் செலுத்தும் பக்கம் அல்ல: இங்கு யாரும் பணம் செலுத்துவதில்லை.'),
      x('If you change the name in the address, old links and printed QR codes stop working.', 'Jika anda menukar nama dalam alamat, pautan lama dan kod QR yang dicetak tidak lagi berfungsi.', '更改网址中的名称后，旧链接和已印出的二维码会失效。', 'முகவரியில் உள்ள பெயரை மாற்றினால், பழைய இணைப்புகளும் அச்சிட்ட QR குறியீடுகளும் வேலை செய்யாது.'),
    ],
  },
  forms: {
    name: x('LARIS Forms', 'LARIS Forms', 'LARIS Forms', 'LARIS Forms'),
    h1: x('Forms that end in a quote', 'Borang yang berakhir dengan sebut harga', '填完表单，报价就有了', 'விலைக்கூறலில் முடியும் படிவங்கள்'),
    lead: x('Ask customers what they need, with a link, a QR code or on your own website. Their answer arrives in LARIS as an enquiry, and what they picked from your shop becomes a draft quote.', 'Tanya pelanggan apa yang mereka perlukan, melalui pautan, kod QR atau di laman web anda. Jawapan masuk ke LARIS sebagai pertanyaan, dan pilihan dari kedai anda menjadi draf sebut harga.', '用链接、二维码或在您的网站上询问顾客需要什么。回复以询价形式进入 LARIS，从店里挑选的产品会变成报价草稿。', 'இணைப்பு, QR குறியீடு அல்லது உங்கள் இணையதளம் மூலம் வாடிக்கையாளருக்கு என்ன தேவை என்று கேளுங்கள். பதில் LARIS இல் விசாரணையாக வரும்; கடையிலிருந்து தேர்ந்தெடுத்தவை வரைவு விலைக்கூறலாகும்.'),
    acts: [[make, '#/register'], [x('How to make a form', 'Cara membuat borang', '制作方法', 'படிவம் உருவாக்கும் முறை'), '#/support/laris-forms']],
    facts: [x('Part of every plan', 'Dalam setiap pelan', '每个套餐都包含', 'எல்லாத் திட்டங்களிலும் உண்டு'), x('Customers need no account', 'Pelanggan tidak perlu akaun', '顾客无需账户', 'வாடிக்கையாளருக்குக் கணக்கு தேவையில்லை'), x('Sizes and photos too', 'Termasuk saiz dan foto', '也可填写尺寸和上传照片', 'அளவுகளும் படங்களும் உண்டு')],
    pic: 'form-editor', cap: x('The form editor, with the page your customers get.', 'Editor borang, dengan halaman yang pelanggan lihat.', '表单编辑器，以及顾客看到的页面。', 'படிவத் திருத்தி, வாடிக்கையாளர் காணும் பக்கத்துடன்.'),
    endH: x('Make the form you need today', 'Buat borang yang anda perlukan hari ini', '今天就制作您需要的表单', 'இன்று தேவையான படிவத்தை உருவாக்குங்கள்'),
    endP: x('Take a ready-made one, change the questions, and send the link to one customer first.', 'Ambil yang siap, ubah soalannya, dan hantar pautan kepada seorang pelanggan dahulu.', '选一张现成的，改好问题，先把链接发给一位顾客。', 'தயாரான ஒன்றை எடுத்து, கேள்விகளை மாற்றி, முதலில் ஒரு வாடிக்கையாளருக்கு இணைப்பை அனுப்புங்கள்.'),
    endActs: [[make, '#/register'], [x('How to make a form', 'Cara membuat borang', '制作方法', 'படிவம் உருவாக்கும் முறை'), '#/support/laris-forms']],
    know: [
      x('You need a LARIS account to make forms. The free plan is enough.', 'Anda perlu akaun LARIS untuk membuat borang. Pelan percuma sudah memadai.', '制作表单需要 LARIS 账户，免费套餐即可。', 'படிவங்களை உருவாக்க LARIS கணக்கு தேவை. இலவசத் திட்டமே போதும்.'),
      x('Up to 50 forms in a business, with up to 40 questions each.', 'Sehingga 50 borang bagi satu perniagaan, dengan sehingga 40 soalan setiap satu.', '每家商家最多 50 张表单，每张最多 40 个问题。', 'ஒரு வணிகத்திற்கு 50 படிவங்கள் வரை, ஒவ்வொன்றிலும் 40 கேள்விகள் வரை.'),
      x('A form takes no payment, and it never shows your prices.', 'Borang tidak menerima bayaran, dan tidak pernah memaparkan harga anda.', '表单不收款，也从不显示您的价格。', 'படிவம் பணம் பெறாது; உங்கள் விலைகளை ஒருபோதும் காட்டாது.'),
    ],
  },
  desktop: {
    name: x('LARIS Desktop', 'LARIS Desktop', 'LARIS 桌面版', 'LARIS Desktop'),
    h1: x('LARIS in a window of its own', 'LARIS dalam tetingkapnya sendiri', 'LARIS，自成一个窗口', 'LARIS, தனக்கென ஒரு சாளரத்தில்'),
    lead: x('The app for the computer on your counter. Move around with the keyboard, lock it when you walk away, and keep your browser for other things.', 'Aplikasi untuk komputer di kaunter anda. Bergerak dengan papan kekunci, kunci apabila anda beredar, dan guna pelayar untuk hal lain.', '为柜台电脑准备的应用。用键盘切换页面，离开时自动锁定，浏览器留作他用。', 'உங்கள் கவுண்டர் கணினிக்கான செயலி. விசைப்பலகையால் நகருங்கள், விலகும்போது பூட்டுங்கள், உலாவியை மற்ற வேலைகளுக்கு வைத்துக்கொள்ளுங்கள்.'),
    acts: [[x('Download', 'Muat turun', '下载', 'பதிவிறக்கு'), '/download'], [x('How to install it', 'Cara memasang', '安装方法', 'நிறுவும் முறை'), '#/support/desktop-install']],
    facts: [x('Windows 10 or 11', 'Windows 10 atau 11', 'Windows 10 或 11', 'Windows 10 அல்லது 11'), x('Linux', 'Linux', 'Linux', 'Linux'), x('A test version (BETA)', 'Versi ujian (BETA)', '测试版 (BETA)', 'சோதனைப் பதிப்பு (BETA)')],
    pic: 'desk-home', cap: x('Home: what needs you now.', 'Utama: apa yang memerlukan anda sekarang.', '首页：现在需要您处理的事。', 'முகப்பு: இப்போது உங்களைத் தேவைப்படுபவை.'),
    endH: x('Install it next to the browser', 'Pasang di samping pelayar', '与浏览器并用', 'உலாவியுடன் சேர்த்து நிறுவுங்கள்'),
    endP: x('Sign in with the same account. You can go back to the browser at any time: the data is the same.', 'Log masuk dengan akaun yang sama. Anda boleh kembali ke pelayar bila-bila masa: datanya sama.', '用同一个账户登录。随时可以回到浏览器，数据完全相同。', 'அதே கணக்கில் உள்நுழையுங்கள். எப்போது வேண்டுமானாலும் உலாவிக்குத் திரும்பலாம்: தரவு ஒன்றே.'),
    endActs: [[x('Download', 'Muat turun', '下载', 'பதிவிறக்கு'), '/download'], [x('What still needs the browser', 'Yang masih memerlukan pelayar', '哪些仍需浏览器', 'இன்னும் உலாவி தேவைப்படுபவை'), '#/support/desktop-or-browser']],
    know: [
      x('There is no version for macOS or ARM computers. Use the browser there.', 'Tiada versi untuk macOS atau komputer ARM. Guna pelayar di sana.', '没有 macOS 或 ARM 电脑的版本，请改用浏览器。', 'macOS அல்லது ARM கணினிகளுக்குப் பதிப்பு இல்லை. அங்கு உலாவியைப் பயன்படுத்துங்கள்.'),
      x('The app tells you about a new version. It never installs one by itself.', 'Aplikasi memberitahu apabila ada versi baharu. Ia tidak memasangnya sendiri.', '有新版本时应用会提醒您，但绝不会自行安装。', 'புதிய பதிப்பு வந்தால் செயலி தெரிவிக்கும். தானாக நிறுவாது.'),
      x('LARIS is not code-signed yet, so Windows may show a warning. The download page says what to press.', 'LARIS belum ditandatangani kod, jadi Windows mungkin memaparkan amaran. Halaman muat turun menerangkan apa yang perlu ditekan.', 'LARIS 尚未进行代码签名，Windows 可能会显示警告。下载页面说明了该怎么按。', 'LARIS இன்னும் குறியீட்டுக் கையொப்பமிடப்படவில்லை; Windows எச்சரிக்கை காட்டலாம். எதை அழுத்துவது என்று பதிவிறக்கப் பக்கம் சொல்கிறது.'),
    ],
  },
  android: {
    name: x('LARIS for Android', 'LARIS untuk Android', 'LARIS 安卓版', 'Android க்கான LARIS'),
    h1: x('Take the shop with you', 'Bawa kedai bersama anda', '把店带在身边', 'கடையை உடன் எடுத்துச் செல்லுங்கள்'),
    lead: x('See who is waiting, move a job, let the customer sign for the delivery and record a payment slip, from wherever you are.', 'Lihat siapa yang menunggu, gerakkan kerja, minta pelanggan menandatangani penghantaran dan rekod slip bayaran, dari mana-mana.', '无论在哪里，都能查看谁在等待、推进工单、让顾客签收，并记录付款单据。', 'எங்கிருந்தும், யார் காத்திருக்கிறார்கள் என்று பாருங்கள், வேலையை நகர்த்துங்கள், விநியோகத்திற்கு வாடிக்கையாளர் கையொப்பமிடட்டும், பணச் சீட்டைப் பதிவு செய்யுங்கள்.'),
    acts: [[x('Get the app', 'Dapatkan aplikasi', '获取应用', 'செயலியைப் பெறுங்கள்'), '/download/android'], [x('How to sign in', 'Cara log masuk', '登录方法', 'உள்நுழையும் முறை'), '#/support/android-sign-in']],
    facts: [x('Android 11 or newer', 'Android 11 atau lebih baharu', 'Android 11 或更新版本', 'Android 11 அல்லது புதியது'), x('Opens with your fingerprint', 'Dibuka dengan cap jari anda', '用指纹打开', 'உங்கள் கைரேகையால் திறக்கும்'), x('English and Malay', 'Inggeris dan Melayu', '英文和马来文', 'ஆங்கிலம், மலாய்')],
    pic: 'phone-home', cap: x('Home and Jobs.', 'Utama dan Kerja.', '首页和工单。', 'முகப்பும் வேலைகளும்.'),
    endH: x('Try it on tomorrow’s deliveries', 'Cuba pada penghantaran esok', '从明天的送货开始试用', 'நாளைய விநியோகங்களில் முயன்று பாருங்கள்'),
    endP: x('Install the app, sign in, and let your first customer sign on the screen.', 'Pasang aplikasi, log masuk, dan biar pelanggan pertama menandatangani pada skrin.', '安装应用并登录，让第一位顾客在屏幕上签收。', 'செயலியை நிறுவி, உள்நுழைந்து, முதல் வாடிக்கையாளர் திரையில் கையொப்பமிடட்டும்.'),
    endActs: [[x('Get the app', 'Dapatkan aplikasi', '获取应用', 'செயலியைப் பெறுங்கள்'), '/download/android'], [x('What the app can do', 'Apa yang aplikasi boleh lakukan', '应用能做什么', 'செயலி செய்யக்கூடியவை'), '#/support/android-work']],
    know: [
      x('It is a test version and not in the Play Store. You download the file from our website.', 'Ini versi ujian dan tiada dalam Play Store. Anda memuat turun fail dari laman web kami.', '这是测试版，尚未上架 Play Store，请从我们的网站下载文件。', 'இது சோதனைப் பதிப்பு, Play Store இல் இல்லை. எங்கள் இணையதளத்திலிருந்து கோப்பைப் பதிவிறக்குங்கள்.'),
      x('There is no iPhone app. Open LARIS in Safari and add it to the home screen.', 'Tiada aplikasi iPhone. Buka LARIS dalam Safari dan tambah ke skrin utama.', '没有 iPhone 应用。请用 Safari 打开 LARIS 并添加到主屏幕。', 'iPhone செயலி இல்லை. Safari இல் LARIS ஐத் திறந்து முகப்புத் திரையில் சேர்க்கவும்.'),
      x('The app needs the internet.', 'Aplikasi memerlukan internet.', '应用需要联网。', 'செயலிக்கு இணையம் தேவை.'),
    ],
  },
  ai: {
    name: x('AI tools and API', 'Alat AI dan API', 'AI 工具和 API', 'AI கருவிகள், API'),
    h1: x('Let your AI tool look things up', 'Biar alat AI anda membuat semakan', '让您的 AI 工具查询资料', 'உங்கள் AI கருவி தகவல் தேடட்டும்'),
    lead: x('Connect Claude, another AI tool or your own program to LARIS. You choose what it may read. It cannot send or approve a quote or a message.', 'Sambungkan Claude, alat AI lain atau program anda sendiri ke LARIS. Anda pilih apa yang boleh dibacanya. Ia tidak boleh menghantar atau meluluskan sebut harga atau mesej.', '把 Claude、其他 AI 工具或您自己的程序连接到 LARIS。能读什么由您决定，它不能发送或批准报价和消息。', 'Claude, வேறு AI கருவி அல்லது உங்கள் சொந்த நிரலை LARIS உடன் இணைக்கவும். அது எதைப் படிக்கலாம் என்பதை நீங்கள் தேர்ந்தெடுக்கிறீர்கள். அது மேற்கோளையோ செய்தியையோ அனுப்பவோ ஒப்புதல் அளிக்கவோ முடியாது.'),
    acts: [[x('Connect an AI tool', 'Sambungkan alat AI', '连接 AI 工具', 'AI கருவியை இணைக்கவும்'), '#/developers/ai'], [x('Developer pages', 'Halaman pembangun', '开发者页面', 'உருவாக்குநர் பக்கங்கள்'), '#/developers']],
    facts: [x('Part of every plan', 'Dalam setiap pelan', '每个套餐都包含', 'எல்லாத் திட்டங்களிலும் உண்டு'), x('The owner allows each tool', 'Pemilik membenarkan setiap alat', '每个工具都由老板授权', 'ஒவ்வொரு கருவியையும் உரிமையாளர் அனுமதிக்கிறார்'), x('Pause or stop it at any time', 'Jeda atau hentikan bila-bila masa', '随时可暂停或停止', 'எப்போது வேண்டுமானாலும் நிறுத்தலாம்')],
    pic: 'connect', cap: x('Every connected tool, what it may use and when it stops.', 'Setiap alat yang disambung, apa yang boleh digunakannya dan bila ia tamat.', '每个已连接的工具、其权限和到期日。', 'இணைக்கப்பட்ட ஒவ்வொரு கருவியும், அது பயன்படுத்தக்கூடியவையும், முடியும் நாளும்.'),
    endH: x('Connect it in two minutes', 'Sambung dalam dua minit', '两分钟完成连接', 'இரண்டு நிமிடங்களில் இணைக்கவும்'),
    endP: x('Give your AI tool the LARIS address. LARIS opens in your browser: sign in, tick what it may use, and press Allow.', 'Beri alamat LARIS kepada alat AI anda. LARIS dibuka dalam pelayar: log masuk, tandakan apa yang boleh digunakannya, dan tekan Allow.', '把 LARIS 地址交给您的 AI 工具。浏览器会打开 LARIS：登录、勾选权限，然后按“允许”。', 'உங்கள் AI கருவிக்கு LARIS முகவரியைக் கொடுங்கள். உலாவியில் LARIS திறக்கும்: உள்நுழைந்து, அது பயன்படுத்தக்கூடியவற்றைக் குறித்து, அனுமதியுங்கள்.'),
    endActs: [[x('See the steps', 'Lihat langkahnya', '查看步骤', 'படிகளைப் பார்க்கவும்'), '#/developers/ai'], [x('Ready-made n8n workflows', 'Aliran kerja n8n siap pakai', '现成的 n8n 工作流', 'ஆயத்த n8n பணிப்பாய்வுகள்'), '#/developers/n8n']],
    know: [
      x('The AI company you use sees the questions and the answers, and bills you itself.', 'Syarikat AI yang anda guna melihat soalan dan jawapan, dan mengenakan bilnya sendiri.', '您使用的 AI 公司会看到问题和答案，并自行向您收费。', 'நீங்கள் பயன்படுத்தும் AI நிறுவனம் கேள்விகளையும் பதில்களையும் பார்க்கும், தனியாகக் கட்டணம் வசூலிக்கும்.'),
      x('Lookups by your own AI tools have their own monthly number, up to 80,000 on Pro.', 'Semakan oleh alat AI anda mempunyai jumlah bulanan sendiri, sehingga 80,000 pada Pro.', '您自己的 AI 工具查询有单独的每月额度，Pro 最多 80,000 次。', 'உங்கள் AI கருவிகளின் தேடல்களுக்குத் தனி மாத எண்ணிக்கை உண்டு; Pro இல் 80,000 வரை.'),
      x('Keep keys on your server. Never put one in a web page or a chat.', 'Simpan kunci pada pelayan anda. Jangan letakkan dalam halaman web atau sembang.', '请把密钥保存在服务器上，切勿放进网页或聊天中。', 'விசைகளை உங்கள் சேவையகத்தில் வைத்திருங்கள். இணையப் பக்கத்திலோ அரட்டையிலோ ஒருபோதும் இட வேண்டாம்.'),
    ],
  },
}

// web: what the two pictures show
export const SEES: { h: Text; staff: boolean; way: 'see' | 'do' }[] = [
  { h: x('Price and total', 'Harga dan jumlah', '单价和总额', 'விலையும் மொத்தமும்'), staff: true, way: 'see' },
  { h: x('Your cost and margin', 'Kos dan margin anda', '您的成本和利润', 'உங்கள் செலவும் லாபமும்'), staff: false, way: 'see' },
  { h: x('Send the quote', 'Hantar sebut harga', '发送报价', 'விலைக்கூறலை அனுப்பு'), staff: false, way: 'do' },
  { h: x('Download the PDF', 'Muat turun PDF', '下载 PDF', 'PDF ஐப் பதிவிறக்கு'), staff: true, way: 'do' },
]
export interface Pick { pic: string; h: Text; p: Text }
export const FLOW: Pick[] = [
  { pic: 'enquiry', h: x('Enquiry', 'Pertanyaan', '询价', 'விசாரணை'), p: x('Messages from Telegram, WhatsApp and your web form wait in one list, once you connect them. You see who has waited longest.', 'Mesej daripada Telegram, WhatsApp dan borang web menunggu dalam satu senarai, sebaik disambungkan. Anda nampak siapa paling lama menunggu.', '连接后，来自 Telegram、WhatsApp 和网页表单的消息集中在一个列表，谁等得最久一目了然。', 'இணைத்ததும், Telegram, WhatsApp, இணையப் படிவச் செய்திகள் ஒரே பட்டியலில் இருக்கும். அதிக நேரம் காத்திருப்பவர் யார் என்று தெரியும்.') },
  { pic: 'owner', h: x('Quote', 'Sebut harga', '报价', 'விலைக்கூறல்'), p: x('LARIS prices it with your own rules and costs. A person checks it before it goes out.', 'LARIS mengira harga dengan peraturan dan kos anda sendiri. Seseorang menyemaknya sebelum dihantar.', 'LARIS 按您自己的规则和成本计价，发出前由人核对。', 'உங்கள் சொந்த விதிகளாலும் செலவுகளாலும் LARIS விலையிடும். அனுப்பும் முன் ஒருவர் சரிபார்ப்பார்.') },
  { pic: 'jobs', h: x('Job', 'Kerja', '工单', 'வேலை'), p: x('An accepted quote becomes a job with a date and a person. Late work stands out.', 'Sebut harga yang diterima menjadi kerja dengan tarikh dan orang. Kerja lewat mudah dilihat.', '顾客接受报价后即成为工单，有日期和负责人，逾期一眼可见。', 'ஏற்கப்பட்ட விலைக்கூறல், தேதியும் பொறுப்பாளரும் கொண்ட வேலையாகும். தாமதமானவை தனித்துத் தெரியும்.') },
  { pic: 'orders', h: x('Papers', 'Dokumen', '单据', 'ஆவணங்கள்'), p: x('Proforma, delivery order, invoice and receipt come from the same order, so nothing is typed twice.', 'Proforma, nota penghantaran, invois dan resit datang daripada pesanan yang sama, jadi tiada yang ditaip dua kali.', '形式发票、送货单、发票和收据都来自同一张订单，不用重复输入。', 'ப்ரோஃபார்மா, விநியோக ஆணை, விலைப்பட்டியல், ரசீது அனைத்தும் ஒரே ஆர்டரிலிருந்து வருவதால் எதையும் இருமுறை தட்டச்சு செய்ய வேண்டியதில்லை.') },
  { pic: 'money', h: x('Payment', 'Bayaran', '收款', 'பணம்'), p: x('See who still owes you and how late they are. Reminders go out by themselves if you switch them on.', 'Lihat siapa masih berhutang dan berapa lama lewat. Peringatan dihantar sendiri jika anda menghidupkannya.', '看清谁还欠款、逾期多久。开启后，提醒会自动发出。', 'யார் இன்னும் பணம் தர வேண்டும், எவ்வளவு தாமதம் என்று பாருங்கள். இயக்கினால் நினைவூட்டல்கள் தானாகச் செல்லும்.') },
]
export const WHICH: Text[][] = [
  [x('Best for', 'Paling sesuai untuk', '最适合', 'மிகவும் ஏற்றது'), x('Everything LARIS does', 'Semua yang LARIS lakukan', 'LARIS 的全部功能', 'LARIS செய்யும் அனைத்தும்'), x('A whole day at one computer', 'Sehari suntuk di satu komputer', '整天在同一台电脑前', 'ஒரே கணினியில் முழு நாள்'), x('Work outside the shop', 'Kerja di luar kedai', '店外工作', 'கடைக்கு வெளியே வேலை')],
  [x('Runs on', 'Berjalan pada', '运行环境', 'இயங்குவது'), x('Any computer, tablet or phone', 'Mana-mana komputer, tablet atau telefon', '任何电脑、平板或手机', 'எந்தக் கணினி, டேப்லெட், கைப்பேசியிலும்'), x('Windows 10 or 11, or Linux', 'Windows 10 atau 11, atau Linux', 'Windows 10、11 或 Linux', 'Windows 10, 11 அல்லது Linux'), x('Android 11 or newer', 'Android 11 atau lebih baharu', 'Android 11 或更新版本', 'Android 11 அல்லது புதியது')],
  [x('Quotes', 'Sebut harga', '报价', 'விலைக்கூறல்கள்'), x('Make, check and send', 'Buat, semak dan hantar', '制作、核对和发送', 'உருவாக்கு, சரிபார், அனுப்பு'), x('Make, check and send', 'Buat, semak dan hantar', '制作、核对和发送', 'உருவாக்கு, சரிபார், அனுப்பு'), x('Make a draft', 'Buat draf', '制作草稿', 'வரைவை உருவாக்கு')],
  [x('Camera', 'Kamera', '相机', 'கேமரா'), x('Barcodes and product photos', 'Kod bar dan foto produk', '条码和产品照片', 'பட்டைக் குறியீடுகள், பொருள் படங்கள்'), x('Choose a picture file', 'Pilih fail gambar', '选择图片文件', 'படக் கோப்பைத் தேர்ந்தெடுக்கவும்'), x('Payment slips and QR sign-in', 'Slip bayaran dan log masuk QR', '付款单据和扫码登录', 'பணச் சீட்டுகள், QR உள்நுழைவு')],
  [x('Create an account, buy a plan', 'Buka akaun, beli pelan', '创建账户、购买套餐', 'கணக்கு உருவாக்க, திட்டம் வாங்க'), x('Yes', 'Ya', '可以', 'ஆம்'), x('In the browser', 'Dalam pelayar', '请用浏览器', 'உலாவியில்'), x('In the browser', 'Dalam pelayar', '请用浏览器', 'உலாவியில்')],
  [x('Languages', 'Bahasa', '语言', 'மொழிகள்'), x('English, Malay, Chinese, Tamil', 'Inggeris, Melayu, Cina, Tamil', '英文、马来文、中文、淡米尔文', 'ஆங்கிலம், மலாய், சீனம், தமிழ்'), x('English, Malay, Chinese', 'Inggeris, Melayu, Cina', '英文、马来文、中文', 'ஆங்கிலம், மலாய், சீனம்'), x('English, Malay', 'Inggeris, Melayu', '英文、马来文', 'ஆங்கிலம், மலாய்')],
]

// shop: the same looks as DESIGNS in src/shop_design.py (tests/test_developer_pages.py compares the colours)
export const LOOKS: { id: string; name: Text; bg: string; ink: string; go: string; font?: 'classic'; corners?: 'round' | 'square'; products?: 'large' | 'list'; centre?: true }[] = [
  { id: 'fresh', name: x('Fresh', 'Segar', '清新', 'புதுமை'), bg: '#ffffff', ink: '#14211b', go: '#0b6b4a' },
  { id: 'harbour', name: x('Harbour', 'Pelabuhan', '海港', 'துறைமுகம்'), bg: '#f5f9fc', ink: '#12263a', go: '#0b5cad', centre: true },
  { id: 'clay', name: x('Clay', 'Tanah liat', '陶土', 'களிமண்'), bg: '#fffaf3', ink: '#33231a', go: '#a3400f', corners: 'round', products: 'large' },
  { id: 'heritage', name: x('Heritage', 'Warisan', '传统', 'பாரம்பரியம்'), bg: '#fbf8f1', ink: '#2a2620', go: '#7a2e2e', font: 'classic', corners: 'square', centre: true },
  { id: 'bright', name: x('Bright', 'Ceria', '明亮', 'பிரகாசம்'), bg: '#ffffff', ink: '#1f1633', go: '#b3246b', corners: 'round' },
  { id: 'night', name: x('Night', 'Malam', '夜色', 'இரவு'), bg: '#14181b', ink: '#f2f5f4', go: '#5fd0a0' },
  { id: 'plain', name: x('Plain', 'Ringkas', '简约', 'எளிமை'), bg: '#ffffff', ink: '#111111', go: '#111111', corners: 'square', products: 'list' },
]
export const GOODS: { art: string; h: Text; p: Text }[] = [
  { art: 'sign', h: x('Shopfront sign', 'Papan tanda kedai', '店面招牌', 'கடை முகப்புப் பலகை'), p: x('3 x 6 ft, 4 x 8 ft', '3 x 6 kaki, 4 x 8 kaki', '3 x 6 尺、4 x 8 尺', '3 x 6 அடி, 4 x 8 அடி') },
  { art: 'box', h: x('Lightbox', 'Kotak lampu', '灯箱', 'ஒளிப்பெட்டி'), p: x('2 x 3 ft', '2 x 3 kaki', '2 x 3 尺', '2 x 3 அடி') },
  { art: 'banner', h: x('Vinyl banner', 'Kain rentang vinil', '喷绘横幅', 'வினைல் பதாகை'), p: x('Any size', 'Sebarang saiz', '任意尺寸', 'எந்த அளவும்') },
  { art: 'cards', h: x('Name cards', 'Kad nama', '名片', 'பெயர் அட்டைகள்'), p: x('90 x 54 mm', '90 x 54 mm', '90 x 54 毫米', '90 x 54 மிமீ') },
]
export const BUYS: { h: Text; p: Text }[] = [
  { h: x('Finds a product', 'Mencari produk', '找到产品', 'பொருளைக் காண்கிறார்'), p: x('From your link, or the QR code on your counter, van or name card.', 'Daripada pautan anda, atau kod QR di kaunter, van atau kad nama.', '通过您的链接，或柜台、货车、名片上的二维码。', 'உங்கள் இணைப்பிலிருந்தோ, கவுண்டர், வேன், பெயர் அட்டையில் உள்ள QR குறியீட்டிலிருந்தோ.') },
  { h: x('Asks for a price', 'Bertanya harga', '询问价格', 'விலை கேட்கிறார்'), p: x('By WhatsApp, or with the enquiry form if you turned it on.', 'Melalui WhatsApp, atau borang pertanyaan jika anda menghidupkannya.', '用 WhatsApp，或您已开启的询价表单。', 'WhatsApp மூலம், அல்லது நீங்கள் இயக்கியிருந்தால் விசாரணைப் படிவம் மூலம்.') },
  { h: x('Gets your answer', 'Menerima jawapan anda', '收到您的答复', 'உங்கள் பதிலைப் பெறுகிறார்'), p: x('A form enquiry waits in LARIS with the name and phone number, ready to become a quote.', 'Pertanyaan daripada borang menunggu dalam LARIS dengan nama dan nombor telefon, sedia dijadikan sebut harga.', '表单询价连同姓名和电话进入 LARIS，可直接做成报价。', 'படிவ விசாரணை, பெயரும் தொலைபேசி எண்ணும் கொண்டு LARIS இல் காத்திருக்கும்; அதை விலைக்கூறலாக மாற்றலாம்.') },
]
export const OWNSITE: Text[][] = [
  [x('Made with', 'Dibuat dengan', '制作方式', 'உருவாக்குவது'), x('Ready-made looks and sections. No code', 'Rupa dan bahagian siap pakai. Tanpa kod', '现成外观和版块，无需编程', 'ஆயத்தத் தோற்றங்களும் பகுதிகளும். நிரல் இல்லை'), x('Your own HTML, CSS and JavaScript, in one .zip', 'HTML, CSS dan JavaScript anda sendiri, dalam satu .zip', '您自己的 HTML、CSS 和 JavaScript，打包成一个 .zip', 'உங்கள் சொந்த HTML, CSS, JavaScript, ஒரே .zip இல்')],
  [x('Products', 'Produk', '产品', 'பொருட்கள்'), x('Filled in by LARIS', 'Diisi oleh LARIS', '由 LARIS 填入', 'LARIS நிரப்பும்'), x('Filled in by LARIS where you put its words', 'Diisi oleh LARIS di tempat anda letakkan kata kuncinya', '在您放置标记的位置由 LARIS 填入', 'நீங்கள் குறிச்சொற்களை இடும் இடத்தில் LARIS நிரப்பும்')],
  [x('Enquiries', 'Pertanyaan', '询价', 'விசாரணைகள்'), x('WhatsApp button and enquiry form', 'Butang WhatsApp dan borang pertanyaan', 'WhatsApp 按钮和询价表单', 'WhatsApp பொத்தானும் விசாரணைப் படிவமும்'), x('A link to both. No forms of your own', 'Pautan ke kedua-duanya. Tiada borang sendiri', '链接到这两者，不能使用自己的表单', 'இரண்டிற்கும் இணைப்பு. சொந்தப் படிவங்கள் இல்லை')],
  [x('Limits', 'Had', '限制', 'வரம்புகள்'), x('20 pages with 20 sections each, 12 pictures in a gallery. One page on the Free plan', '20 halaman dengan 20 bahagian setiap satu, 12 gambar dalam galeri. Satu halaman pada pelan Free', '20 个页面，每页 20 个版块，图库最多 12 张图片。Free 套餐限一个页面', '20 பக்கங்கள், ஒவ்வொன்றிலும் 20 பகுதிகள், தொகுப்பில் 12 படங்கள். Free திட்டத்தில் ஒரு பக்கம்'), x('300 files, 15 MB together. No PHP or WordPress', '300 fail, 15 MB semuanya. Tiada PHP atau WordPress', '300 个文件，共 15 MB，不支持 PHP 或 WordPress', '300 கோப்புகள், மொத்தம் 15 MB. PHP அல்லது WordPress இல்லை')],
]

// desktop: real page names from desktop/src/screens.rs. The app has no Tamil, so these stay in English there.
const n = (en: string, ms: string, zh: string): Text => ({ en, ms, zh, ta: en })
export const SCREENS: [Text, string?][] = [
  [n('Home', 'Utama', '首页'), 'Alt+1'], [n('Enquiries', 'Pertanyaan', '询价'), 'Alt+2'], [n('Quotes', 'Sebut harga', '报价'), 'Alt+3'], [n('Jobs', 'Kerja', '工单'), 'Alt+4'], [n('Customers', 'Pelanggan', '客户'), 'Alt+5'], [n('Money owed', 'Wang tertunggak', '应收款'), 'Alt+6'], [n('Stock', 'Stok', '库存'), 'Alt+7'],
  [n('Delivery route', 'Laluan penghantaran', '送货路线')], [n('Follow-ups', 'Susulan', '跟进')], [n('Supplier directory', 'Direktori pembekal', '供应商目录')], [n('Stock forecast', 'Ramalan stok', '库存预测')], [n('Compare prices', 'Banding harga', '比价')], [n('Cost changes', 'Perubahan kos', '成本变动')], [n('Cost book', 'Buku kos', '成本簿')],
  [n('Bills to pay', 'Bil perlu dibayar', '应付账单')], [n('Cash flow forecast', 'Ramalan aliran tunai', '现金流预测')], [n('Job profit', 'Untung kerja', '工作利润')], [n('Won and lost', 'Menang dan kalah', '成交与失单')], [n('Due to order again', 'Patut pesan semula', '该再次下单的客户')], [n('Quiet customers', 'Pelanggan senyap', '久未联系的客户')],
  [n('Accounting export', 'Eksport perakaunan', '会计导出')], [n('SST summary', 'Ringkasan SST', 'SST 汇总')], [n('Team', 'Pasukan', '团队')], [n('Document templates', 'Templat dokumen', '文件模板')], [n('Price rules', 'Peraturan harga', '价格规则')], [n('Payment reminders', 'Peringatan bayaran', '付款提醒')], [n('Online shop', 'Kedai dalam talian', '网店')], [n('Morning briefing', 'Taklimat pagi', '早报')],
]
export const KEYS: [string, Text][] = [
  ['Ctrl+K', x('Find a page', 'Cari halaman', '查找页面', 'பக்கத்தைத் தேடு')],
  ['Ctrl+Shift+P', x('Open commands', 'Buka arahan', '打开命令', 'கட்டளைகளைத் திற')],
  ['Ctrl+B', x('Show or hide the menu', 'Papar atau sembunyi menu', '显示或隐藏菜单', 'பட்டியைக் காட்டு அல்லது மறை')],
  ['F5', x('Refresh', 'Muat semula', '刷新', 'புதுப்பி')],
]
export const DESK: Pick[] = [
  { pic: 'desk-order', h: x('The order beside the list', 'Pesanan di sebelah senarai', '列表旁边就是订单', 'பட்டியலுக்கு அருகில் ஆர்டர்'), p: x('Click a job and it opens on the right, with the next step on a button. The list stays where it was.', 'Klik satu kerja dan ia dibuka di kanan, dengan langkah seterusnya pada butang. Senarai kekal di tempatnya.', '点击工单，右侧即打开详情，下一步就在按钮上，列表保持不动。', 'ஒரு வேலையைக் கிளிக் செய்தால் வலதுபுறம் திறக்கும், அடுத்த படி பொத்தானில் இருக்கும். பட்டியல் அதே இடத்தில் இருக்கும்.') },
  { pic: 'desk-lock', h: x('Locks when you walk away', 'Terkunci apabila anda beredar', '离开时自动锁定', 'நீங்கள் விலகும்போது பூட்டிக்கொள்ளும்'), p: x('After 15 quiet minutes the screen hides until you type your password. Choose 5, 15, 30 minutes or never.', 'Selepas 15 minit tanpa kegunaan, skrin disembunyikan sehingga anda menaip kata laluan. Pilih 5, 15, 30 minit atau tidak pernah.', '闲置 15 分钟后屏幕隐藏，输入密码才能继续。可选 5、15、30 分钟或从不。', '15 நிமிடம் பயன்படுத்தாவிட்டால் கடவுச்சொல் இடும் வரை திரை மறையும். 5, 15, 30 நிமிடம் அல்லது ஒருபோதும் வேண்டாம் என்று தேர்ந்தெடுக்கலாம்.') },
  { pic: 'desk-appearance', h: x('Looks the way you like', 'Rupa mengikut citarasa anda', '外观随您喜好', 'உங்களுக்குப் பிடித்த தோற்றம்'), p: x('Light, dark or high contrast, in your shop’s own colour. Make everything larger if the screen is far away.', 'Cerah, gelap atau kontras tinggi, dalam warna kedai anda. Besarkan semuanya jika skrin jauh.', '浅色、深色或高对比度，并可用您店铺的颜色。屏幕离得远时可整体放大。', 'வெளிர், இருள் அல்லது உயர் மாறுபாடு, உங்கள் கடையின் நிறத்தில். திரை தூரத்தில் இருந்தால் அனைத்தையும் பெரிதாக்கலாம்.') },
  { pic: 'desk-keyboard', h: x('Your own shortcuts', 'Pintasan anda sendiri', '自定义快捷键', 'உங்கள் சொந்தக் குறுக்குவிசைகள்'), p: x('Give any page or button a key of its own.', 'Beri mana-mana halaman atau butang kekuncinya sendiri.', '可为任何页面或按钮指定按键。', 'எந்தப் பக்கத்திற்கும் பொத்தானுக்கும் தனி விசை கொடுக்கலாம்.') },
]
export const OFFLINE: { tone: string; h: Text; p: Text }[] = [
  { tone: 'ok', h: x('Connected', 'Bersambung', '已连接', 'இணைந்துள்ளது'), p: x('You read and change everything.', 'Anda membaca dan mengubah semuanya.', '可查看和更改所有内容。', 'அனைத்தையும் படிக்கலாம், மாற்றலாம்.') },
  { tone: 'soon', h: x('Connection lost', 'Sambungan terputus', '连接中断', 'இணைப்பு துண்டிப்பு'), p: x('The last list stays on screen, under a banner that says how old it is. Changes cannot be saved.', 'Senarai terakhir kekal pada skrin, di bawah sepanduk yang menyatakan usianya. Perubahan tidak dapat disimpan.', '最后的列表留在屏幕上，上方横条注明其时间。更改无法保存。', 'கடைசிப் பட்டியல் திரையில் இருக்கும்; அது எவ்வளவு பழையது என்று மேலே காட்டப்படும். மாற்றங்களைச் சேமிக்க முடியாது.') },
  { tone: 'ok', h: x('Back again', 'Kembali semula', '恢复连接', 'மீண்டும் இணைப்பு'), p: x('The app tries by itself and carries on.', 'Aplikasi mencuba sendiri dan bersambung semula.', '应用会自行重试并继续。', 'செயலி தானாக முயன்று தொடரும்.') },
]
export const FILES: { h: Text; when: Text; how: Text }[] = [
  { h: x('Windows, installer', 'Windows, pemasang', 'Windows 安装程序', 'Windows, நிறுவி'), when: x('Your own computer', 'Komputer anda sendiri', '自己的电脑', 'உங்கள் சொந்தக் கணினி'), how: x('Run LARIS-Setup.exe. It installs for you only and needs no administrator password.', 'Jalankan LARIS-Setup.exe. Ia dipasang untuk anda sahaja dan tidak memerlukan kata laluan pentadbir.', '运行 LARIS-Setup.exe。只为您安装，无需管理员密码。', 'LARIS-Setup.exe ஐ இயக்கவும். உங்களுக்கு மட்டுமே நிறுவும், நிர்வாகி கடவுச்சொல் தேவையில்லை.') },
  { h: x('Windows, .zip', 'Windows, .zip', 'Windows .zip', 'Windows, .zip'), when: x('A computer where you may not install programs', 'Komputer yang tidak membenarkan pemasangan', '不允许安装程序的电脑', 'நிரல்களை நிறுவ முடியாத கணினி'), how: x('Unpack it and start LARIS. Nothing is installed.', 'Buka zip dan mulakan LARIS. Tiada apa-apa dipasang.', '解压后启动 LARIS，无需安装。', 'பிரித்தெடுத்து LARIS ஐத் தொடங்கவும். எதுவும் நிறுவப்படாது.') },
  { h: x('Linux', 'Linux', 'Linux', 'Linux'), when: x('64-bit Intel or AMD computers', 'Komputer Intel atau AMD 64-bit', '64 位 Intel 或 AMD 电脑', '64-பிட் Intel அல்லது AMD கணினிகள்'), how: x('Unpack it and run ./laris-desktop. It needs GTK 3 and OpenSSL 3.', 'Buka fail dan jalankan ./laris-desktop. Ia memerlukan GTK 3 dan OpenSSL 3.', '解压后运行 ./laris-desktop，需要 GTK 3 和 OpenSSL 3。', 'பிரித்தெடுத்து ./laris-desktop ஐ இயக்கவும். GTK 3, OpenSSL 3 தேவை.') },
]

// android
export const DAY: (Pick & { at: string })[] = [
  { at: '08:30', pic: 'phone-customers', h: x('Who is waiting?', 'Siapa yang menunggu?', '谁在等？', 'யார் காத்திருக்கிறார்கள்?'), p: x('New enquiries, with the longest wait first. Call or open WhatsApp from the message.', 'Pertanyaan baharu, yang paling lama menunggu dahulu. Telefon atau buka WhatsApp terus dari mesej.', '新询价按等待时间排列，可直接拨号或打开 WhatsApp。', 'புதிய விசாரணைகள், அதிக நேரம் காத்திருப்பவர் முதலில். செய்தியிலிருந்தே அழைக்கலாம் அல்லது WhatsApp திறக்கலாம்.') },
  { at: '09:00', pic: 'phone-enquiry', h: x('Make a draft quote', 'Buat draf sebut harga', '制作报价草稿', 'விலைக்கூறல் வரைவை உருவாக்கு'), p: x('LARIS reads the message and prices it with your rules. Nothing is sent until you have checked it.', 'LARIS membaca mesej dan mengira harga dengan peraturan anda. Tiada apa-apa dihantar sehingga anda menyemaknya.', 'LARIS 读取消息并按您的规则计价。核对之前不会发出任何内容。', 'LARIS செய்தியைப் படித்து உங்கள் விதிகளால் விலையிடும். நீங்கள் சரிபார்க்கும் வரை எதுவும் அனுப்பப்படாது.') },
  { at: '11:00', pic: 'phone-jobs', h: x('Move the work along', 'Gerakkan kerja', '推进工作', 'வேலையை நகர்த்துங்கள்'), p: x('Late, today and the coming week. One press moves a job to Doing or Done.', 'Lewat, hari ini dan minggu depan. Satu tekan menukar kerja kepada Doing atau Done.', '逾期、今天和未来一周。按一下即可把工单改为进行中或完成。', 'தாமதமானவை, இன்று, வரும் வாரம். ஒரே அழுத்தத்தில் வேலையை Doing அல்லது Done க்கு மாற்றலாம்.') },
  { at: '15:00', pic: 'phone-sign', h: x('The customer signs', 'Pelanggan menandatangani', '顾客签收', 'வாடிக்கையாளர் கையொப்பமிடுகிறார்'), p: x('Hand over the phone. They check the list, sign with a finger and can write what is missing.', 'Serahkan telefon. Mereka menyemak senarai, menandatangani dengan jari dan boleh menulis apa yang kurang.', '把手机递给顾客。对方核对清单、用手指签名，也可注明缺少什么。', 'கைப்பேசியைக் கொடுங்கள். அவர் பட்டியலைச் சரிபார்த்து, விரலால் கையொப்பமிட்டு, குறைகளை எழுதலாம்.') },
  { at: '17:30', pic: 'phone-home', h: x('Record the payment slip', 'Rekod slip bayaran', '记录付款单据', 'பணச் சீட்டைப் பதிவு செய்'), p: x('Photograph the slip. LARIS reads the amount and finds the order. You check your bank, then record it.', 'Ambil foto slip. LARIS membaca jumlah dan mencari pesanan. Anda semak bank, kemudian rekodkan.', '拍下单据，LARIS 读取金额并找到订单。您核对银行后再记录。', 'சீட்டைப் படமெடுங்கள். LARIS தொகையைப் படித்து ஆர்டரைக் கண்டுபிடிக்கும். வங்கியைச் சரிபார்த்து, பிறகு பதிவு செய்யுங்கள்.') },
]
export const APPROVE: Text[] = [
  x('Sign in on the computer. It shows a number.', 'Log masuk pada komputer. Ia memaparkan satu nombor.', '在电脑上登录，屏幕显示一个数字。', 'கணினியில் உள்நுழையவும். அது ஒரு எண்ணைக் காட்டும்.'),
  x('Type that number in the app and press Approve.', 'Taip nombor itu dalam aplikasi dan tekan Approve.', '在应用中输入该数字并按 Approve。', 'அந்த எண்ணைச் செயலியில் உள்ளிட்டு Approve ஐ அழுத்தவும்.'),
  x('Confirm with your fingerprint. The computer continues by itself.', 'Sahkan dengan cap jari. Komputer bersambung sendiri.', '用指纹确认，电脑会自动继续。', 'கைரேகையால் உறுதிசெய்யவும். கணினி தானாகத் தொடரும்.'),
]
export const approveMore = x('Switch this on once under Account. Or scan the QR code on the sign-in page, and type no password at all.', 'Hidupkan sekali di bawah Akaun. Atau imbas kod QR pada halaman log masuk, tanpa menaip kata laluan.', '请先在“账户”中开启一次。也可以扫描登录页上的二维码，完全不用输入密码。', 'கணக்கு பகுதியில் இதை ஒருமுறை இயக்கவும். அல்லது உள்நுழைவுப் பக்கத்தில் உள்ள QR குறியீட்டை ஸ்கேன் செய்யுங்கள்; கடவுச்சொல் தேவையில்லை.')
export const SAFE: { h: Text; p: Text }[] = [
  { h: x('It stays closed', 'Ia kekal tertutup', '保持关闭', 'அது மூடியே இருக்கும்'), p: x('After five minutes away the app asks for a fingerprint or the screen lock.', 'Selepas lima minit, aplikasi meminta cap jari atau kunci skrin.', '离开五分钟后，应用会要求指纹或屏幕锁。', 'ஐந்து நிமிடங்களுக்குப் பிறகு செயலி கைரேகை அல்லது திரைப் பூட்டைக் கேட்கும்.') },
  { h: x('Nothing is left on it', 'Tiada apa-apa tertinggal', '不留资料', 'அதில் எதுவும் இருக்காது'), p: x('No password is kept on the phone, and nothing about your customers stays once it locks.', 'Tiada kata laluan disimpan pada telefon, dan tiada maklumat pelanggan kekal selepas ia terkunci.', '手机不保存密码，锁定后也不留任何顾客资料。', 'கைப்பேசியில் கடவுச்சொல் வைக்கப்படாது; பூட்டிய பின் வாடிக்கையாளர் தகவல் எதுவும் இருக்காது.') },
  { h: x('You can cut it off', 'Anda boleh memutuskannya', '您可以断开它', 'நீங்கள் அதைத் துண்டிக்கலாம்'), p: x('Remove the phone under Account on the website, and it is signed out at once.', 'Buang telefon di bawah Akaun di laman web, dan ia dilog keluar serta-merta.', '在网站的“账户”中移除该手机，它会立即登出。', 'இணையதளத்தில் கணக்கு பகுதியில் கைப்பேசியை நீக்கினால் உடனே வெளியேற்றப்படும்.') },
]
export const INSTALL: Text[] = [
  x('Open the Android page under Downloads on your phone and press Download.', 'Buka halaman Android di bawah Muat turun pada telefon anda dan tekan Muat turun.', '用手机打开“下载”里的安卓页面并按下载。', 'கைப்பேசியில் பதிவிறக்கப் பகுதியில் உள்ள Android பக்கத்தைத் திறந்து பதிவிறக்கவும்.'),
  x('Open the file. The page explains what Android asks you before it installs.', 'Buka fail itu. Halaman tersebut menerangkan apa yang Android tanya sebelum memasang.', '打开文件。该页面说明了 Android 安装前会询问什么。', 'கோப்பைத் திறக்கவும். நிறுவும் முன் Android கேட்பவற்றை அந்தப் பக்கம் விளக்குகிறது.'),
  x('Press Sign in. Your browser opens LARIS: sign in there and press Connect this phone.', 'Tekan Sign in. Pelayar membuka LARIS: log masuk di sana dan tekan Connect this phone.', '按 Sign in，浏览器会打开 LARIS：登录后按“连接此手机”。', 'Sign in ஐ அழுத்தவும். உலாவியில் LARIS திறக்கும்: உள்நுழைந்து இந்தக் கைப்பேசியை இணைக்கவும்.'),
]

// ai: the ticks of src/api/ai_connect.py (TOOLS), with a made-up question for each
export const TICKS: { id: string; h: Text; q: Text; a: Text; on: boolean }[] = [
  { id: 'search', on: true, h: x('Search my records', 'Cari dalam rekod saya', '搜索我的记录', 'என் பதிவுகளில் தேடு'), q: x('What did we quote for the clinic lightbox?', 'Berapa kita sebut harga untuk kotak lampu klinik?', '诊所灯箱我们报了多少？', 'கிளினிக் ஒளிப்பெட்டிக்கு என்ன விலை கூறினோம்?'), a: x('QT-2026-0031, RM 1,480.00, sent on 12 December.', 'QT-2026-0031, RM 1,480.00, dihantar pada 12 Disember.', 'QT-2026-0031，RM 1,480.00，12 月 12 日发出。', 'QT-2026-0031, RM 1,480.00, டிசம்பர் 12 அன்று அனுப்பப்பட்டது.') },
  { id: 'list_products', on: true, h: x('See which products can be priced', 'Lihat produk yang boleh dihargakan', '查看哪些产品可计价', 'விலையிடக்கூடிய பொருட்களைப் பார்'), q: x('Which products can you price for me?', 'Produk mana yang boleh awak kira harganya?', '哪些产品你能帮我计价？', 'எந்தப் பொருட்களுக்கு விலை கணக்கிட முடியும்?'), a: x('Acrylic signboard, vinyl banner and name cards.', 'Papan tanda akrilik, kain rentang vinil dan kad nama.', '亚克力招牌、喷绘横幅和名片。', 'அக்ரிலிக் பலகை, வினைல் பதாகை, பெயர் அட்டைகள்.') },
  { id: 'price_items', on: true, h: x('Work out selling prices with my price rules', 'Kira harga jualan dengan peraturan harga saya', '按我的价格规则计算售价', 'என் விலை விதிகளால் விற்பனை விலையைக் கணக்கிடு'), q: x('How much for 40 acrylic signboards?', 'Berapa harga 40 papan tanda akrilik?', '40 块亚克力招牌多少钱？', '40 அக்ரிலிக் பலகைகளுக்கு எவ்வளவு?'), a: x('RM 60.00 each, RM 2,400.00 together, by your own rules. This is not a quote yet.', 'RM 60.00 sekeping, RM 2,400.00 semuanya, mengikut peraturan anda. Ini belum sebut harga.', '按您的规则，每块 RM 60.00，共 RM 2,400.00。这还不是正式报价。', 'உங்கள் விதிப்படி ஒன்று RM 60.00, மொத்தம் RM 2,400.00. இது இன்னும் விலைக்கூறல் அல்ல.') },
  { id: 'list_orders', on: false, h: x('See my orders and what is still to pay, without customer names', 'Lihat pesanan dan baki bayaran, tanpa nama pelanggan', '查看订单和未付金额，不含顾客姓名', 'ஆர்டர்களையும் செலுத்த வேண்டியதையும் பார், வாடிக்கையாளர் பெயர் இன்றி'), q: x('What is late this week?', 'Apa yang lewat minggu ini?', '这周有哪些逾期？', 'இந்த வாரம் எவை தாமதம்?'), a: x('Two orders are late: a shopfront sign, and 500 name cards with RM 120.00 still to pay.', 'Dua pesanan lewat: papan tanda kedai, dan 500 kad nama dengan baki RM 120.00.', '两张订单逾期：店面招牌，以及 500 张名片，尚欠 RM 120.00。', 'இரண்டு ஆர்டர்கள் தாமதம்: ஒரு முகப்புப் பலகை, RM 120.00 பாக்கியுள்ள 500 பெயர் அட்டைகள்.') },
  { id: 'document_templates', on: false, h: x('Suggest a new look for my invoices and other papers', 'Cadangkan rupa baharu untuk invois dan dokumen lain', '为我的发票和其他单据建议新外观', 'என் விலைப்பட்டியல்களுக்கும் பிற ஆவணங்களுக்கும் புதிய தோற்றத்தைப் பரிந்துரை'), q: x('Put our logo colour on the invoice.', 'Guna warna logo kita pada invois.', '在发票上使用我们的标志颜色。', 'விலைப்பட்டியலில் எங்கள் லோகோ நிறத்தைப் பயன்படுத்து.'), a: x('Saved as a suggestion. Your invoices change only when you accept it in LARIS.', 'Disimpan sebagai cadangan. Invois anda berubah hanya apabila anda menerimanya dalam LARIS.', '已存为建议。只有您在 LARIS 中接受后，发票才会改变。', 'பரிந்துரையாகச் சேமிக்கப்பட்டது. LARIS இல் நீங்கள் ஏற்றால் மட்டுமே விலைப்பட்டியல் மாறும்.') },
  { id: 'forms', on: false, h: x('Read my forms and write drafts of forms', 'Baca borang saya dan tulis draf borang', '查看我的表单并撰写表单草稿', 'என் படிவங்களைப் படித்து, படிவ வரைவுகளை எழுது'), q: x('Make a form for name card orders.', 'Buat borang untuk pesanan kad nama.', '做一张名片订购表单。', 'பெயர் அட்டை ஆர்டருக்கு ஒரு படிவம் உருவாக்கு.'), a: x('The draft is ready with 5 questions. Look at it in LARIS Forms and press Publish.', 'Draf sudah siap dengan 5 soalan. Semak dalam LARIS Forms dan tekan Terbitkan.', '草稿已完成，共 5 个问题。请在 LARIS Forms 中查看并按发布。', '5 கேள்விகளுடன் வரைவு தயார். LARIS Forms இல் பார்த்து வெளியிடு என்பதை அழுத்தவும்.') },
  { id: 'form_answers', on: false, h: x('Read what customers answered in my forms, without their names and contacts', 'Baca jawapan pelanggan dalam borang saya, tanpa nama dan butiran hubungan', '查看顾客在我的表单中的回复，不含姓名和联系方式', 'என் படிவங்களில் வாடிக்கையாளர்களின் பதில்களைப் படி, பெயர் மற்றும் தொடர்பு விவரம் இல்லாமல்'), q: x('What do people ask for most in the order form?', 'Apa yang paling banyak diminta dalam borang pesanan?', '订购表单中大家最常要什么？', 'ஆர்டர் படிவத்தில் மக்கள் அதிகம் கேட்பது எது?'), a: x('Matt lamination: 14 of the last 40 answers mention it.', 'Laminasi matt: 14 daripada 40 jawapan terakhir menyebutnya.', '哑膜：最近 40 份回复中有 14 份提到。', 'மேட் லேமினேஷன்: கடைசி 40 பதில்களில் 14 அதைக் குறிப்பிடுகின்றன.') },
  { id: 'website', on: false, h: x('Read my website and write drafts of it', 'Baca laman web saya dan tulis drafnya', '查看我的网站并撰写草稿', 'என் இணையதளத்தைப் படித்து, அதன் வரைவுகளை எழுது'), q: x('Add a page with our opening hours.', 'Tambah satu halaman dengan waktu operasi kami.', '加一个营业时间页面。', 'எங்கள் திறக்கும் நேரத்துடன் ஒரு பக்கம் சேர்.'), a: x('Done as a draft: a page Opening hours, linked in the menu. Customers see no change yet.', 'Siap sebagai draf: halaman Waktu operasi, dengan pautan dalam menu. Pelanggan belum melihat perubahan.', '已存为草稿：“营业时间”页面，并加入菜单。顾客还看不到更改。', 'வரைவாக முடிந்தது: திறக்கும் நேரம் பக்கம், பட்டியில் இணைப்புடன். வாடிக்கையாளர்கள் இன்னும் மாற்றத்தைப் பார்க்கவில்லை.') },
  { id: 'website_publish', on: false, h: x('Publish my website, and share it or stop sharing it', 'Terbitkan laman web saya, dan kongsi atau berhenti berkongsi', '发布我的网站，并分享或停止分享', 'என் இணையதளத்தை வெளியிடு, பகிர் அல்லது பகிர்வதை நிறுத்து'), q: x('Looks good. Publish it.', 'Nampak baik. Terbitkan.', '看起来不错，发布吧。', 'நன்றாக இருக்கிறது. வெளியிடு.'), a: x('Published. Customers see it at larisniaga.com/shop/your-name.', 'Diterbitkan. Pelanggan melihatnya di larisniaga.com/shop/nama-anda.', '已发布。顾客可在 larisniaga.com/shop/您的名称 看到。', 'வெளியிடப்பட்டது. வாடிக்கையாளர்கள் larisniaga.com/shop/உங்கள்-பெயர் இல் பார்க்கலாம்.') },
]
export const sendQ = x('Send the quote to the customer.', 'Hantar sebut harga itu kepada pelanggan.', '把报价发给顾客。', 'விலைக்கூறலை வாடிக்கையாளருக்கு அனுப்பு.')
export const WAYS: { h: Text; to: string; does: Text; needs: Text }[] = [
  { h: x('AI tool', 'Alat AI', 'AI 工具', 'AI கருவி'), to: '#/developers/ai', does: x('Claude or another tool answers questions from your records', 'Claude atau alat lain menjawab soalan daripada rekod anda', 'Claude 或其他工具根据您的记录回答问题', 'Claude அல்லது வேறு கருவி உங்கள் பதிவுகளிலிருந்து பதிலளிக்கும்'), needs: x('A tool that can sign in through the browser', 'Alat yang boleh log masuk melalui pelayar', '支持通过浏览器登录的工具', 'உலாவி வழியாக உள்நுழையக்கூடிய கருவி') },
  { h: x('Prices', 'Harga', '价格', 'விலைகள்'), to: '#/developers/prices', does: x('Your website or order form asks for selling prices', 'Laman web atau borang pesanan anda meminta harga jualan', '您的网站或订购表单查询售价', 'உங்கள் இணையதளம் அல்லது ஆர்டர் படிவம் விற்பனை விலையைக் கேட்கும்'), needs: x('An API key', 'Kunci API', 'API 密钥', 'API விசை') },
  { h: x('Records', 'Rekod', '记录', 'பதிவுகள்'), to: '#/developers/read', does: x('Copy orders, papers and customers into your own system', 'Salin pesanan, dokumen dan pelanggan ke sistem anda', '把订单、单据和顾客复制到您的系统', 'ஆர்டர்கள், ஆவணங்கள், வாடிக்கையாளர்களை உங்கள் அமைப்பில் நகலெடு'), needs: x('An API key with a tick for each list', 'Kunci API dengan tanda bagi setiap senarai', '为每个列表勾选了权限的 API 密钥', 'ஒவ்வொரு பட்டியலுக்கும் குறியிட்ட API விசை') },
  { h: x('Events', 'Peristiwa', '事件', 'நிகழ்வுகள்'), to: '#/developers/events', does: x('LARIS tells your server about a new order, invoice or payment', 'LARIS memberitahu pelayan anda tentang pesanan, invois atau bayaran baharu', '有新订单、发票或付款时，LARIS 通知您的服务器', 'புதிய ஆர்டர், விலைப்பட்டியல், பணம் வந்தால் LARIS உங்கள் சேவையகத்திற்குத் தெரிவிக்கும்'), needs: x('A public https address', 'Alamat https awam', '公开的 https 地址', 'பொது https முகவரி') },
  { h: x('n8n', 'n8n', 'n8n', 'n8n'), to: '#/developers/n8n', does: x('Three ready-made workflows, such as a Telegram message for each enquiry', 'Tiga aliran kerja siap pakai, contohnya mesej Telegram bagi setiap pertanyaan', '三个现成工作流，例如每次询价都发 Telegram 消息', 'மூன்று ஆயத்தப் பணிப்பாய்வுகள், எ.கா. ஒவ்வொரு விசாரணைக்கும் Telegram செய்தி'), needs: x('Your own n8n', 'n8n anda sendiri', '您自己的 n8n', 'உங்கள் சொந்த n8n') },
]
export const GUARDS: { h: Text; p: Text }[] = [
  { h: x('Names and contacts', 'Nama dan kenalan', '姓名和联系方式', 'பெயர்களும் தொடர்புகளும்'), p: x('In search results, phone numbers, emails, ID and card numbers and the names in your address book are replaced by placeholders.', 'Dalam hasil carian, nombor telefon, e-mel, nombor IC dan kad serta nama dalam buku alamat diganti dengan penanda.', '搜索结果中的电话、电邮、证件和卡号以及通讯录里的姓名，都会换成占位符。', 'தேடல் முடிவுகளில் தொலைபேசி எண்கள், மின்னஞ்சல்கள், அடையாள, அட்டை எண்கள், முகவரிப் புத்தகப் பெயர்கள் குறியீடுகளால் மாற்றப்படும்.') },
  { h: x('Costs and suppliers', 'Kos dan pembekal', '成本和供应商', 'செலவுகளும் வழங்குநர்களும்'), p: x('Left out unless you tick them for an AI tool. The API never sends them.', 'Tidak disertakan melainkan anda menandakannya untuk alat AI. API tidak pernah menghantarnya.', '除非您为 AI 工具勾选，否则不包含。API 从不发送这些资料。', 'AI கருவிக்கு நீங்கள் குறித்தால் தவிர சேர்க்கப்படாது. API ஒருபோதும் அனுப்பாது.') },
  { h: x('Other businesses', 'Perniagaan lain', '其他商家', 'பிற வணிகங்கள்'), p: x('A connection belongs to the business whose owner allowed it. To add another, its owner must allow it too.', 'Sambungan dimiliki oleh perniagaan yang pemiliknya membenarkannya. Untuk menambah yang lain, pemiliknya juga perlu membenarkan.', '连接只属于老板已授权的商家。要添加另一家，也必须由其老板授权。', 'இணைப்பு, அதை அனுமதித்த உரிமையாளரின் வணிகத்திற்கே உரியது. இன்னொன்றைச் சேர்க்க அதன் உரிமையாளரும் அனுமதிக்க வேண்டும்.') },
]

export const MAKES: Pick[] = [
  { pic: 'form-start', h: x('Start from a ready-made form', 'Mulakan daripada borang siap', '从现成表单开始', 'தயாரான படிவத்திலிருந்து தொடங்குங்கள்'), p: x('Orders from your shop, site measurements, artwork approval and more. Or start empty, or from a file.', 'Pesanan dari kedai, ukuran tapak, kelulusan reka bentuk dan lain-lain. Atau mula kosong, atau daripada fail.', '店内订购、现场测量、设计稿确认等。也可以从空白或文件开始。', 'கடை ஆர்டர்கள், இட அளவீடு, வடிவமைப்பு ஒப்புதல் மற்றும் பல. அல்லது வெறுமையாக, அல்லது கோப்பிலிருந்து தொடங்கலாம்.') },
  { pic: 'form-editor', h: x('Change it and see it at once', 'Ubah dan lihat serta-merta', '修改后立即看到效果', 'மாற்றி உடனே பாருங்கள்'), p: x('The page beside the editor is the page your customers get. They see a change only after you publish.', 'Halaman di sebelah editor ialah halaman pelanggan anda. Mereka melihat perubahan hanya selepas anda terbitkan.', '编辑器旁边就是顾客看到的页面。发布之后他们才会看到更改。', 'பக்கத்தில் உள்ளதே வாடிக்கையாளர் காணும் பக்கம். வெளியிட்ட பிறகே அவர்கள் மாற்றத்தைப் பார்ப்பார்கள்.') },
  { pic: 'form-answers', h: x('Read every answer', 'Baca setiap jawapan', '查看每份回复', 'ஒவ்வொரு பதிலையும் படியுங்கள்'), p: x('With its pictures. Keep them as Excel, CSV, PDF or JSON, and choose after how many days they are deleted.', 'Berserta gambar. Simpan sebagai Excel, CSV, PDF atau JSON, dan pilih selepas berapa hari ia dipadam.', '附带图片。可存为 Excel、CSV、PDF 或 JSON，并设定多少天后删除。', 'படங்களுடன். Excel, CSV, PDF அல்லது JSON ஆகச் சேமித்து, எத்தனை நாட்களில் நீக்க வேண்டும் என்று தேர்ந்தெடுக்கலாம்.') },
]
export const KNOWS: { h: Text; p: Text }[] = [
  { h: x('Your products', 'Produk anda', '您的产品', 'உங்கள் பொருட்கள்'), p: x('A question can show what is in your online shop, with sizes and pictures. When the shop changes, the form does too.', 'Soalan boleh memaparkan isi kedai dalam talian anda, dengan saiz dan gambar. Apabila kedai berubah, borang turut berubah.', '问题可以显示您网上店面的产品、尺寸和图片。店面更改时，表单也随之更改。', 'ஒரு கேள்வி உங்கள் ஆன்லைன் கடையில் உள்ளவற்றை அளவு, படத்துடன் காட்டலாம். கடை மாறும்போது படிவமும் மாறும்.') },
  { h: x('Your customers', 'Pelanggan anda', '您的顾客', 'உங்கள் வாடிக்கையாளர்கள்'), p: x('An answer becomes an enquiry of that customer. If you already have that phone number or email, LARIS asks whether it is the same person.', 'Jawapan menjadi pertanyaan pelanggan itu. Jika nombor telefon atau e-mel itu sudah ada, LARIS bertanya sama ada ia orang yang sama.', '回复会成为该顾客的询价。如果该电话或电邮已存在，LARIS 会询问是否为同一人。', 'பதில் அந்த வாடிக்கையாளரின் விசாரணையாகும். அந்தத் தொலைபேசி எண் அல்லது மின்னஞ்சல் ஏற்கனவே இருந்தால், அதே நபரா என்று LARIS கேட்கும்.') },
  { h: x('What must not be asked', 'Apa yang tidak boleh ditanya', '不该问的内容', 'கேட்கக் கூடாதவை'), p: x('A form that asks for a password, a one-time code or a card number cannot be published.', 'Borang yang meminta kata laluan, kod sekali guna atau nombor kad tidak boleh diterbitkan.', '索要密码、一次性验证码或银行卡号的表单无法发布。', 'கடவுச்சொல், ஒருமுறைக் குறியீடு அல்லது அட்டை எண்ணைக் கேட்கும் படிவத்தை வெளியிட முடியாது.') },
]
export const PUTS: { h: Text; to: string; does: Text; needs: Text }[] = [
  { h: x('Ask an AI tool', 'Minta alat AI', '请 AI 工具代劳', 'AI கருவியிடம் கேளுங்கள்'), to: '#/developers/ai', does: x('Claude or another tool writes the draft from what you tell it. You read it and publish.', 'Claude atau alat lain menulis draf daripada kata-kata anda. Anda baca dan terbitkan.', 'Claude 或其他工具根据您的描述写出草稿，由您查看并发布。', 'நீங்கள் சொல்வதிலிருந்து Claude அல்லது வேறு கருவி வரைவை எழுதும். நீங்கள் படித்து வெளியிடுவீர்கள்.'), needs: x('Your OK for forms, in LARIS', 'Kebenaran anda untuk borang, dalam LARIS', '在 LARIS 中勾选允许使用表单', 'LARIS இல் படிவங்களுக்கு உங்கள் அனுமதி') },
  { h: x('From a file', 'Daripada fail', '从文件', 'கோப்பிலிருந்து'), to: '#/developers/form-files', does: x('One form or a list of them, out of Excel, JSON or YAML', 'Satu borang atau satu senarai, daripada Excel, JSON atau YAML', '从 Excel、JSON 或 YAML 导入一张或一批表单', 'Excel, JSON அல்லது YAML இலிருந்து ஒரு படிவம் அல்லது பட்டியல்'), needs: x('A file up to 1 MB. There are samples', 'Fail sehingga 1 MB. Ada contoh', '不超过 1 MB 的文件，提供示例', '1 MB வரையிலான கோப்பு. மாதிரிகள் உண்டு') },
  { h: x('Answers into your own system', 'Jawapan ke sistem anda', '把回复送入您的系统', 'பதில்கள் உங்கள் அமைப்புக்கு'), to: '#/developers/read', does: x('Your program, or n8n, collects the answers', 'Program anda, atau n8n, mengambil jawapan', '由您的程序或 n8n 读取回复', 'உங்கள் நிரல் அல்லது n8n பதில்களைச் சேகரிக்கும்'), needs: x('A key with the form answers ticked', 'Kunci dengan jawapan borang ditandakan', '勾选了表单回复的密钥', 'படிவப் பதில்கள் குறிக்கப்பட்ட விசை') },
]
// The sample shop of the forms page: RM for one, none where the shop has not set a price
export const PICKS: { h: Text; rm?: number }[] = [
  { h: x('Banner, 3 x 1 m', 'Kain rentang, 3 x 1 m', '横幅，3 x 1 米', 'பதாகை, 3 x 1 மீ'), rm: 45 },
  { h: x('Business cards, 100 pieces', 'Kad perniagaan, 100 keping', '名片，100 张', 'வணிக அட்டைகள், 100'), rm: 38 },
  { h: x('Light box, 60 x 90 cm', 'Kotak lampu, 60 x 90 cm', '灯箱，60 x 90 厘米', 'ஒளிப்பெட்டி, 60 x 90 செ.மீ') },
]

// builder: what it makes, who sees it when, what it looks like, and the same by an AI tool (help/support.ts online-shop, laris-forms, website-with-ai, own-shop-website)
export const B = {
  twoH: x('What you can make', 'Apa yang boleh anda buat', '可以制作什么', 'எவற்றை உருவாக்கலாம்'),
  seeH: x('You decide who sees it', 'Anda tentukan siapa yang melihatnya', '谁能看到，由您决定', 'யார் பார்க்கலாம் என்பதை நீங்களே முடிவு செய்யுங்கள்'),
  seeP: x('Your work is saved by itself as a draft. Press each state to see what it means.', 'Kerja anda disimpan sendiri sebagai draf. Tekan setiap keadaan untuk melihat maksudnya.', '您的工作会自动存为草稿。点击各个状态查看含义。', 'உங்கள் வேலை தானாகவே வரைவாகச் சேமிக்கப்படும். ஒவ்வொரு நிலையையும் அழுத்திப் பொருளைப் பாருங்கள்.'),
  state: x('The website is', 'Laman web ini', '网站状态', 'இணையதளத்தின் நிலை'),
  showH: x('Look inside', 'Lihat di dalam', '看看里面', 'உள்ளே பாருங்கள்'),
  aiH: x('Or say it to your AI tool', 'Atau beritahu alat AI anda', '或者告诉您的 AI 工具', 'அல்லது உங்கள் AI கருவியிடம் சொல்லுங்கள்'),
  aiP: x('Claude Code, Codex and other tools can write, publish and share your website, each only as far as you have ticked. Every draft they write makes a save point first. This talk is an example.', 'Claude Code, Codex dan alat lain boleh menulis, menerbitkan dan berkongsi laman web anda, masing-masing hanya setakat yang anda tandakan. Setiap draf yang ditulis membuat titik simpan dahulu. Perbualan ini ialah contoh.', 'Claude Code、Codex 等工具可以撰写、发布和分享您的网站，但仅限于您勾选的范围。每次写草稿前都会先建立保存点。以下对话为示例。', 'Claude Code, Codex போன்ற கருவிகள் நீங்கள் குறித்த அளவுக்கு மட்டும் உங்கள் இணையதளத்தை எழுதி, வெளியிட்டு, பகிரலாம். ஒவ்வொரு வரைவுக்கும் முன் ஒரு சேமிப்புப் புள்ளி உருவாகும். இந்த உரையாடல் ஓர் எடுத்துக்காட்டு.'),
  aiGo: x('Connect your AI tool', 'Sambungkan alat AI anda', '连接您的 AI 工具', 'உங்கள் AI கருவியை இணைக்கவும்'),
}
export const MAKE2: { h: Text; to: string; does: Text; needs: Text }[] = [
  { h: x('LARIS Websites', 'LARIS Websites', 'LARIS Websites', 'LARIS Websites'), to: '#/product/shop', does: x('Up to 20 pages with a menu: products, pictures, opening hours, reviews, questions and answers, a form', 'Sehingga 20 halaman dengan menu: produk, gambar, waktu operasi, ulasan, soal jawab, borang', '最多 20 个页面，带菜单：产品、图片、营业时间、评价、问答、表单', 'மெனுவுடன் 20 பக்கங்கள் வரை: பொருட்கள், படங்கள், திறந்திருக்கும் நேரம், மதிப்புரைகள், கேள்வி பதில், படிவம்'), needs: x('The products you have in LARIS', 'Produk yang ada dalam LARIS', '您在 LARIS 里的产品', 'LARIS இல் உள்ள உங்கள் பொருட்கள்') },
  { h: x('LARIS Forms', 'LARIS Forms', 'LARIS Forms', 'LARIS Forms'), to: '#/product/forms', does: x('Orders, measurements, approvals or feedback. What a customer picks becomes a draft quote', 'Pesanan, ukuran, kelulusan atau maklum balas. Pilihan pelanggan menjadi draf sebut harga', '订单、尺寸、批准或反馈。顾客所选产品变成报价草稿', 'ஆர்டர்கள், அளவுகள், ஒப்புதல் அல்லது கருத்து. வாடிக்கையாளர் தேர்ந்தெடுப்பது வரைவு விலைக்கூறலாகும்'), needs: x('Your questions, or a ready-made form', 'Soalan anda, atau borang siap', '您的问题，或一张现成表单', 'உங்கள் கேள்விகள், அல்லது தயாரான படிவம்') },
  { h: x('Your own files', 'Fail anda sendiri', '您自己的文件', 'உங்கள் சொந்தக் கோப்புகள்'), to: '#/support/own-shop-website', does: x('A website you or a designer wrote, shown at your LARIS address with your products in it', 'Laman web yang ditulis oleh anda atau pereka, dipaparkan di alamat LARIS dengan produk anda', '由您或设计师编写的网站，放在您的 LARIS 网址并带有您的产品', 'நீங்களோ வடிவமைப்பாளரோ எழுதிய இணையதளம், உங்கள் பொருட்களுடன் LARIS முகவரியில்'), needs: x('HTML, CSS and JavaScript, up to 15 MB', 'HTML, CSS dan JavaScript, sehingga 15 MB', 'HTML、CSS 和 JavaScript，最多 15 MB', 'HTML, CSS, JavaScript, 15 MB வரை') },
]
export const WHO: Text[] = [x('You', 'Anda', '您', 'நீங்கள்'), x('Somebody with the draft link', 'Seseorang dengan pautan draf', '持有草稿链接的人', 'வரைவு இணைப்பு உள்ளவர்'), x('Your customers', 'Pelanggan anda', '您的顾客', 'உங்கள் வாடிக்கையாளர்கள்')]
const draft = x('The draft', 'Draf', '草稿', 'வரைவு'), pub = x('The published pages', 'Halaman yang diterbitkan', '已发布的页面', 'வெளியிடப்பட்ட பக்கங்கள்'), nil = x('Nothing', 'Tiada apa-apa', '看不到', 'எதுவும் இல்லை')
export const STATES: { h: Text; p: Text; sees: [Text, Text, Text] }[] = [
  { h: x('A draft', 'Draf', '草稿', 'வரைவு'), p: x('You are still working on it.', 'Anda masih mengerjakannya.', '您还在制作。', 'நீங்கள் இன்னும் செய்து கொண்டிருக்கிறீர்கள்.'), sees: [draft, nil, nil] },
  { h: x('Shown to somebody', 'Ditunjukkan kepada seseorang', '给某人看', 'ஒருவருக்குக் காட்டப்பட்டது'), p: x('You sent a private link, for example to your partner. Stop sharing and the link never works again.', 'Anda menghantar pautan peribadi, contohnya kepada rakan kongsi. Berhenti berkongsi dan pautan itu tidak berfungsi lagi.', '您发送了私人链接，例如给合伙人。停止分享后，该链接永久失效。', 'தனிப்பட்ட இணைப்பை, எடுத்துக்காட்டாக உங்கள் கூட்டாளிக்கு, அனுப்பியுள்ளீர்கள். பகிர்வதை நிறுத்தினால் அந்த இணைப்பு மீண்டும் இயங்காது.'), sees: [draft, draft, nil] },
  { h: x('Published', 'Diterbitkan', '已发布', 'வெளியிடப்பட்டது'), p: x('Customers see this version until you publish again, whatever you change meanwhile.', 'Pelanggan melihat versi ini sehingga anda menerbitkan lagi, walau apa pun yang anda ubah.', '在您再次发布之前，无论您改了什么，顾客看到的都是这个版本。', 'நீங்கள் மீண்டும் வெளியிடும் வரை, இடையில் எதை மாற்றினாலும், வாடிக்கையாளர்கள் இந்தப் பதிப்பையே காண்பார்கள்.'), sees: [draft, nil, pub] },
  { h: x('Switched off', 'Dimatikan', '已关闭', 'நிறுத்தப்பட்டது'), p: x('Nobody else can open it. Your work stays, and you can switch it on again.', 'Tiada orang lain boleh membukanya. Kerja anda kekal, dan anda boleh menghidupkannya semula.', '其他人都打不开。您的工作会保留，随时可再次开启。', 'வேறு யாரும் திறக்க முடியாது. உங்கள் வேலை அப்படியே இருக்கும்; மீண்டும் இயக்கலாம்.'), sees: [draft, nil, nil] },
]
export const INSIDE: Pick[] = [
  { pic: 'builder', h: x('The website editor', 'Editor laman web', '网站编辑器', 'இணையதளத் திருத்தி'), p: x('Pages on the left, your page in the middle, the part you pressed on the right. See it as a phone or a computer shows it.', 'Halaman di kiri, halaman anda di tengah, bahagian yang ditekan di kanan. Lihat seperti di telefon atau komputer.', '左边是页面列表，中间是您的页面，右边是所选部分的设置。可查看手机和电脑上的样子。', 'இடப்பக்கம் பக்கங்கள், நடுவில் உங்கள் பக்கம், வலப்பக்கம் நீங்கள் அழுத்திய பகுதி. கைப்பேசியிலும் கணினியிலும் எப்படித் தெரியும் என்று பாருங்கள்.') },
  { pic: 'form-editor', h: x('The form editor', 'Editor borang', '表单编辑器', 'படிவத் திருத்தி'), p: x('Questions beside the page your customer gets.', 'Soalan di sebelah halaman yang pelanggan terima.', '问题旁边就是顾客看到的页面。', 'வாடிக்கையாளர் பெறும் பக்கத்தின் அருகில் கேள்விகள்.') },
  { pic: 'form-answers', h: x('The answers', 'Jawapan', '回复', 'பதில்கள்'), p: x('Read them, keep them as a file, or start a quote.', 'Baca, simpan sebagai fail, atau mulakan sebut harga.', '查看、存为文件，或直接开始报价。', 'படியுங்கள், கோப்பாகச் சேமியுங்கள், அல்லது விலைக்கூறலைத் தொடங்குங்கள்.') },
]
export const SAY: { q: Text; a: Text; no?: true }[] = [
  { q: x('Make a website with my products, a page about us and our opening hours. Show me first.', 'Buat laman web dengan produk saya, halaman tentang kami dan waktu operasi. Tunjukkan dahulu.', '用我的产品做一个网站，加上关于我们和营业时间。先给我看看。', 'என் பொருட்கள், எங்களைப் பற்றிய பக்கம், திறந்திருக்கும் நேரத்துடன் இணையதளம் உருவாக்கு. முதலில் எனக்குக் காட்டு.'), a: x('The draft has three pages. Here is a private link to look at it. Customers see nothing yet.', 'Draf itu mempunyai tiga halaman. Ini pautan peribadi untuk melihatnya. Pelanggan belum melihat apa-apa.', '草稿有三个页面，这是供您查看的私人链接。顾客还看不到。', 'வரைவில் மூன்று பக்கங்கள் உள்ளன. பார்க்க இதோ தனிப்பட்ட இணைப்பு. வாடிக்கையாளர்களுக்கு இன்னும் எதுவும் தெரியாது.') },
  { q: x('Good. Publish it, and stop sharing the draft.', 'Bagus. Terbitkan, dan berhenti berkongsi draf.', '很好。发布它，并停止分享草稿。', 'நன்று. வெளியிடு, வரைவைப் பகிர்வதை நிறுத்து.'), a: x('Published at your shop address. The draft link no longer works.', 'Diterbitkan di alamat kedai anda. Pautan draf tidak lagi berfungsi.', '已发布到您的店面网址，草稿链接已失效。', 'உங்கள் கடை முகவரியில் வெளியிடப்பட்டது. வரைவு இணைப்பு இனி இயங்காது.') },
  { q: x('Add a form that asks for the card number.', 'Tambah borang yang meminta nombor kad.', '加一张索要银行卡号的表单。', 'அட்டை எண்ணைக் கேட்கும் படிவத்தைச் சேர்.'), a: x('LARIS does not publish a form that asks for a card number, a password or a one-time code.', 'LARIS tidak menerbitkan borang yang meminta nombor kad, kata laluan atau kod sekali guna.', 'LARIS 不发布索要银行卡号、密码或一次性验证码的表单。', 'அட்டை எண், கடவுச்சொல் அல்லது ஒருமுறைக் குறியீட்டைக் கேட்கும் படிவத்தை LARIS வெளியிடாது.'), no: true },
]
