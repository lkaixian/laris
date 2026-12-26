import { useEffect, useState } from 'react'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { ContactUs } from './ContactUs'
import { SiteFooter, SiteHeader, SITE_NAV } from './SiteChrome'

// Public page for LARIS Enterprise (#/enterprise). Works signed out. Every statement comes from docs/ENTERPRISE.md: change both together.
// Reading this as: a product page for a shop owner and the person who looks after their computers, in the LARIS ocean look, dial ENERGY 2 / RHYTHM 3 / MOTION 1.
// The edge of the customer's server is the focal point: the reader decides what crosses it, and those choices end up in the email at the bottom.
// No price: it is by agreement. The pictures are the real window with sample data (tests/enterprise_gui.ps1 -Shots <folder>).
const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  h1: { en: 'Run LARIS on your own server', ms: 'Jalankan LARIS pada pelayan anda sendiri', zh: '在您自己的服务器上运行 LARIS', ta: 'உங்கள் சொந்த சேவையகத்தில் LARIS ஐ இயக்குங்கள்' },
  lead: { en: 'LARIS Enterprise is the same LARIS, installed on a computer you control. Your data, your web address and your backups stay with you.', ms: 'LARIS Enterprise ialah LARIS yang sama, dipasang pada komputer di bawah kawalan anda. Data, alamat web dan sandaran kekal dengan anda.', zh: 'LARIS Enterprise 就是同一个 LARIS，安装在由您掌控的电脑上。数据、网址和备份都由您保管。', ta: 'LARIS Enterprise அதே LARIS தான், உங்கள் கட்டுப்பாட்டில் உள்ள கணினியில் நிறுவப்படுகிறது. தரவு, இணைய முகவரி, காப்புப்பிரதிகள் உங்களிடமே இருக்கும்.' },
  ask: { en: 'Ask for Enterprise', ms: 'Minta Enterprise', zh: '申请 Enterprise', ta: 'Enterprise கேளுங்கள்' },
  get: { en: 'Download the setup file', ms: 'Muat turun fail pemasangan', zh: '下载安装文件', ta: 'நிறுவல் கோப்பைப் பதிவிறக்கு' },
  guides: { en: 'Read the set-up guides', ms: 'Baca panduan pemasangan', zh: '阅读安装指南', ta: 'நிறுவல் வழிகாட்டிகளைப் படிக்கவும்' },
  real: { en: 'The real window, with sample data', ms: 'Tetingkap sebenar, dengan data contoh', zh: '真实窗口，示例数据', ta: 'உண்மையான சாளரம், மாதிரித் தரவுடன்' },
  larger: { en: 'Open the picture larger', ms: 'Buka gambar lebih besar', zh: '打开大图', ta: 'படத்தைப் பெரிதாகத் திற' },
  health: { en: 'Health check: each problem comes with its fix', ms: 'Health check: setiap masalah disertakan cara membaikinya', zh: 'Health check：每个问题都附有解决方法', ta: 'Health check: ஒவ்வொரு சிக்கலுக்கும் தீர்வு உண்டு' },
  stayH: { en: 'On your server', ms: 'Pada pelayan anda', zh: '在您的服务器上', ta: 'உங்கள் சேவையகத்தில்' },
  edgeMore: { en: 'More about the licence check and your data', ms: 'Lagi tentang semakan lesen dan data anda', zh: '进一步了解许可证检查与您的数据', ta: 'உரிமச் சரிபார்ப்பும் உங்கள் தரவும்: மேலும்' },
  edH: { en: 'Three ways to run it', ms: 'Tiga cara menjalankannya', zh: '三种运行方式', ta: 'இயக்க மூன்று வழிகள்' },
  edP: { en: 'All three hold the same LARIS. A backup made in one can be put back in another, so you can move later.', ms: 'Ketiga-tiganya LARIS yang sama. Sandaran daripada satu boleh dipulihkan dalam yang lain, jadi anda boleh berpindah kemudian.', zh: '三种都是同一个 LARIS。一种的备份可以恢复到另一种，日后可以迁移。', ta: 'மூன்றும் அதே LARIS. ஒன்றின் காப்புப்பிரதியை மற்றொன்றில் மீட்கலாம், எனவே பின்னர் மாறலாம்.' },
  cNeed: { en: 'The computer needs', ms: 'Komputer memerlukan', zh: '电脑要求', ta: 'கணினிக்குத் தேவை' },
  cBoot: { en: 'After a restart', ms: 'Selepas mula semula', zh: '重启之后', ta: 'மறுதொடக்கத்திற்குப் பிறகு' },
  cCare: { en: 'You look after it with', ms: 'Anda menguruskannya dengan', zh: '管理方式', ta: 'நிர்வகிக்கும் முறை' },
  steps: { en: 'Steps to install', ms: 'Langkah pemasangan', zh: '安装步骤', ta: 'நிறுவும் படிகள்' },
  careH: { en: 'One window from set-up to backups', ms: 'Satu tetingkap, dari pemasangan hingga sandaran', zh: '从安装到备份，一个窗口完成', ta: 'நிறுவல் முதல் காப்புப்பிரதி வரை ஒரே சாளரம்' },
  careCmd: { en: 'Prefer typing? The same jobs as commands', ms: 'Lebih suka menaip? Kerja yang sama sebagai arahan', zh: '更喜欢命令行？同样的操作也有命令', ta: 'தட்டச்சு செய்ய விருப்பமா? அதே பணிகள் கட்டளைகளாக' },
  graceH: { en: 'If our licence service cannot be reached', ms: 'Jika perkhidmatan lesen kami tidak dapat dihubungi', zh: '如果无法连接我们的许可证服务', ta: 'எங்கள் உரிமச் சேவையை அடைய முடியாவிட்டால்' },
  graceP: { en: 'Your server keeps working for 14 days without an answer. Nothing is deleted.', ms: 'Pelayan anda terus berfungsi selama 14 hari tanpa jawapan. Tiada apa-apa dipadam.', zh: '没有回应时，您的服务器仍可正常使用 14 天。不会删除任何数据。', ta: 'பதில் இல்லாமலும் உங்கள் சேவையகம் 14 நாட்கள் இயங்கும். எதுவும் நீக்கப்படாது.' },
  ver: x('An early version (ALPHA)', 'Versi awal (ALPHA)', '早期版本（ALPHA）', 'ஆரம்பப் பதிப்பு (ALPHA)'),
  price: x('Price by agreement', 'Harga mengikut persetujuan', '价格面议', 'விலை உடன்பாட்டின்படி'),
  runs: x('Windows or Linux', 'Windows atau Linux', 'Windows 或 Linux', 'Windows அல்லது Linux'),

  edgeH: x('You decide what leaves your server', 'Anda tentukan apa yang keluar dari pelayan anda', '哪些数据离开服务器，由您决定', 'உங்கள் சேவையகத்திலிருந்து எது வெளியேறும் என்பதை நீங்களே முடிவு செய்யுங்கள்'),
  edgeP: x('Change the choices and see what goes out. You can change them again later.', 'Ubah pilihan dan lihat apa yang keluar. Anda boleh mengubahnya lagi kemudian.', '更改选项，看看哪些内容会发送出去。以后仍可再改。', 'தேர்வுகளை மாற்றி, எது வெளியேறுகிறது என்று பாருங்கள். பின்னரும் மாற்றலாம்.'),
  always: x('Always here', 'Sentiasa di sini', '始终留在这里', 'எப்போதும் இங்கேயே'),
  out: x('Leaves', 'Keluar', '会离开', 'வெளியேறும்'),
  stay: x('Stays', 'Kekal', '不离开', 'இங்கேயே'),
  sum: x('Leaves with these choices: {0}.', 'Keluar dengan pilihan ini: {0}.', '按此选择会离开：{0}。', 'இந்தத் தேர்வுகளில் வெளியேறுவது: {0}.'),
  sum0: x('With these choices only the requests below leave.', 'Dengan pilihan ini, hanya permintaan di bawah yang keluar.', '按此选择，只有下列请求会离开。', 'இந்தத் தேர்வுகளில் கீழே உள்ள கோரிக்கைகள் மட்டுமே வெளியேறும்.'),
  time: x('In every set-up the server asks for the exact time, and for a certificate if it has its own web address. The Docker editions also download system parts when you install or update.', 'Dalam setiap pemasangan, pelayan meminta masa tepat, dan sijil jika ia mempunyai alamat web sendiri. Edisi Docker juga memuat turun bahagian sistem semasa pemasangan atau kemas kini.', '无论如何设置，服务器都会获取准确时间；如有自己的网址，还会获取证书。Docker 版本在安装或更新时还会下载系统组件。', 'எந்த அமைப்பிலும் சேவையகம் சரியான நேரத்தைக் கேட்கும்; சொந்த இணைய முகவரி இருந்தால் சான்றிதழையும் கேட்கும். Docker பதிப்புகள் நிறுவும்போதும் புதுப்பிக்கும்போதும் கணினிப் பாகங்களைப் பதிவிறக்கும்.'),
  needs: x('LARIS Cloud needs an online key.', 'LARIS Cloud memerlukan kunci dalam talian.', 'LARIS Cloud 需要在线密钥。', 'LARIS Cloud சேவைக்கு இணைய விசை தேவை.'),

  cmpH: x('LARIS Cloud, or your own server?', 'LARIS Cloud, atau pelayan sendiri?', 'LARIS Cloud，还是自己的服务器？', 'LARIS Cloud ஆ, சொந்தச் சேவையகமா?'),
  cmpP: x('The screens and features are the same. If nobody in your business looks after computers, choose LARIS Cloud.', 'Skrin dan cirinya sama. Jika tiada sesiapa dalam perniagaan anda menjaga komputer, pilih LARIS Cloud.', '界面和功能相同。如果企业里没有人维护电脑，请选择 LARIS Cloud。', 'திரைகளும் அம்சங்களும் ஒன்றே. உங்கள் வணிகத்தில் கணினிகளைப் பராமரிக்க யாரும் இல்லையெனில், LARIS Cloud ஐத் தேர்ந்தெடுங்கள்.'),
  online: x('LARIS Cloud', 'LARIS Cloud', 'LARIS Cloud', 'LARIS Cloud'),
  own: x('Your own server', 'Pelayan anda sendiri', '自己的服务器', 'சொந்தச் சேவையகம்'),
  plans: x('See the online plans', 'Lihat pelan dalam talian', '查看在线版套餐', 'இணையத் திட்டங்களைப் பாருங்கள்'),
  about: x('What differs', 'Perbezaan', '区别', 'வேறுபாடு'),

  pick: x('Choose', 'Pilih', '选择', 'தேர்ந்தெடு'),
  picked: x('Chosen', 'Dipilih', '已选择', 'தேர்ந்தெடுக்கப்பட்டது'),

  askH: x('Your request, ready to send', 'Permintaan anda, sedia dihantar', '您的申请，可直接发送', 'உங்கள் கோரிக்கை, அனுப்பத் தயார்'),
  askP: x('It carries the choices you made on this page. Add the name of the business and the owner\'s email in the message: the licence key works only for that email.', 'Ia membawa pilihan anda di halaman ini. Tambah nama perniagaan dan e-mel pemilik dalam mesej: kunci lesen hanya berfungsi untuk e-mel itu.', '其中包含您在本页的选择。请在邮件中补充企业名称和负责人邮箱：许可证密钥仅对该邮箱有效。', 'இந்தப் பக்கத்தில் நீங்கள் செய்த தேர்வுகள் இதில் உள்ளன. செய்தியில் வணிகத்தின் பெயரையும் உரிமையாளரின் மின்னஞ்சலையும் சேர்க்கவும்: உரிம விசை அந்த மின்னஞ்சலுக்கு மட்டுமே வேலை செய்யும்.'),
  people: x('How many people will use it', 'Berapa orang akan menggunakannya', '使用人数', 'எத்தனை பேர் பயன்படுத்துவார்கள்'),
  edition: x('Edition', 'Edisi', '版本', 'பதிப்பு'),
  biz: x('Name of the business', 'Nama perniagaan', '企业名称', 'வணிகத்தின் பெயர்'),
  mail: x("Owner's email", 'E-mel pemilik', '负责人邮箱', 'உரிமையாளரின் மின்னஞ்சல்'),
  change: x('Change', 'Ubah', '更改', 'மாற்று'),
  nextH: x('What happens next', 'Apa yang berlaku selepas itu', '接下来', 'அடுத்து என்ன நடக்கும்'),
  knowH: x('Two things to know first', 'Dua perkara untuk diketahui dahulu', '请先了解两点', 'முதலில் அறிய வேண்டிய இரண்டு'),
} satisfies Record<string, Text>

const STAYS: Text[] = [
  { en: 'Customers, quotes, orders and invoices', ms: 'Pelanggan, sebut harga, pesanan dan invois', zh: '客户、报价、订单和发票', ta: 'வாடிக்கையாளர்கள், மேற்கோள்கள், ஆர்டர்கள், விலைப்பட்டியல்கள்' },
  { en: 'Your cost book and pricing rules', ms: 'Buku kos dan peraturan harga anda', zh: '成本簿和定价规则', ta: 'உங்கள் செலவுப் புத்தகமும் விலை விதிகளும்' },
  { en: 'Files and photos you add', ms: 'Fail dan gambar yang anda tambah', zh: '您添加的文件和图片', ta: 'நீங்கள் சேர்க்கும் கோப்புகளும் படங்களும்' },
  { en: 'Accounts and passwords of your team', ms: 'Akaun dan kata laluan pasukan anda', zh: '团队的账户和密码', ta: 'உங்கள் குழுவின் கணக்குகளும் கடவுச்சொற்களும்' },
  { en: 'The database, and a backup every day', ms: 'Pangkalan data, dan sandaran setiap hari', zh: '数据库，以及每日备份', ta: 'தரவுத்தளமும், தினசரி காப்புப்பிரதியும்' },
]
type Id = 'lic' | 'ai' | 'copy' | 'svc'
const CHOICES: { id: Id; h: Text; opts: { v: string; l: Text; p: Text; out?: true }[] }[] = [
  { id: 'lic', h: x('Licence check', 'Semakan lesen', '许可证检查', 'உரிமச் சரிபார்ப்பு'), opts: [
    { v: 'online', out: true, l: x('Online key', 'Kunci dalam talian', '在线密钥', 'இணைய விசை'), p: x('The number of your key goes to us every 15 minutes. Nothing else.', 'Nombor kunci anda dihantar kepada kami setiap 15 minit. Tiada yang lain.', '每 15 分钟向我们发送一次密钥编号，仅此而已。', 'உங்கள் விசையின் எண் 15 நிமிடங்களுக்கு ஒருமுறை எங்களுக்கு வரும். வேறு எதுவும் இல்லை.') },
    { v: 'offline', l: x('Offline key', 'Kunci luar talian', '离线密钥', 'இணையமற்ற விசை'), p: x('No check. Only the end date inside the key counts.', 'Tiada semakan. Hanya tarikh tamat dalam kunci dikira.', '不做检查，只以密钥内的到期日为准。', 'சரிபார்ப்பு இல்லை. விசையில் உள்ள முடிவுத் தேதி மட்டுமே பொருந்தும்.') }] },
  { id: 'ai', h: x('AI requests', 'Permintaan AI', 'AI 请求', 'AI கோரிக்கைகள்'), opts: [
    { v: 'cloud', out: true, l: x('LARIS Cloud', 'LARIS Cloud', 'LARIS Cloud', 'LARIS Cloud'), p: x('The text, voice note or photo of that request goes to us. Customer details in text are masked first. It counts against your plan.', 'Teks, nota suara atau gambar permintaan itu dihantar kepada kami. Butiran pelanggan dalam teks disembunyikan dahulu. Ia dikira dalam pelan anda.', '该请求的文字、语音或图片会发送给我们，文字中的客户信息会先遮盖。用量计入您的套餐。', 'அந்தக் கோரிக்கையின் உரை, குரல் குறிப்பு அல்லது படம் எங்களுக்கு வரும். உரையில் வாடிக்கையாளர் விவரங்கள் முதலில் மறைக்கப்படும். உங்கள் திட்டத்தில் கணக்கிடப்படும்.') },
    { v: 'own', out: true, l: x('A service I choose', 'Perkhidmatan pilihan saya', '我选择的服务', 'நான் தேர்வு செய்யும் சேவை'), p: x('The request goes from your server straight to ILMU, OpenAI or another service like it, on your account. Customer details in text are masked first.', 'Permintaan pergi terus dari pelayan anda ke ILMU, OpenAI atau perkhidmatan lain sepertinya, atas akaun anda. Butiran pelanggan dalam teks disembunyikan dahulu.', '请求从您的服务器直接发送到 ILMU、OpenAI 或同类服务，使用您自己的账户。文字中的客户信息会先隐藏。', 'கோரிக்கை உங்கள் சேவையகத்திலிருந்து நேராக ILMU, OpenAI அல்லது அதுபோன்ற சேவைக்கு, உங்கள் கணக்கில் செல்லும். உரையில் உள்ள வாடிக்கையாளர் விவரங்கள் முதலில் மறைக்கப்படும்.') },
    { v: 'here', l: x('AI on my computer', 'AI pada komputer saya', '我电脑上的 AI', 'என் கணினியில் உள்ள AI'), p: x('Ollama, LM Studio or the like answers on your own computer. Nothing is sent. It needs a strong computer.', 'Ollama, LM Studio atau seumpamanya menjawab pada komputer anda sendiri. Tiada apa dihantar. Ia memerlukan komputer yang kuat.', '由您电脑上的 Ollama、LM Studio 等回答，不发送任何内容。需要性能较好的电脑。', 'உங்கள் கணினியில் உள்ள Ollama, LM Studio போன்றவை பதிலளிக்கும். எதுவும் அனுப்பப்படாது. வலுவான கணினி தேவை.') },
    { v: 'off', l: x('No AI', 'Tanpa AI', '不用 AI', 'AI வேண்டாம்'), p: x('Nothing is sent. The AI features are off, the rest of LARIS works.', 'Tiada apa dihantar. Ciri AI dimatikan, bahagian lain LARIS berfungsi.', '不发送任何内容。AI 功能关闭，LARIS 其余部分照常使用。', 'எதுவும் அனுப்பப்படாது. AI அம்சங்கள் அணைந்திருக்கும், மற்ற LARIS வேலை செய்யும்.') }] },
  { id: 'copy', h: x('Backup copies', 'Salinan sandaran', '备份副本', 'காப்புப்பிரதி நகல்கள்'), opts: [
    { v: 'own', out: true, l: x('Also in my storage', 'Juga dalam storan saya', '也存到我的存储空间', 'என் சேமிப்பகத்திலும்'), p: x('Encrypted copies go to storage you own. We cannot open them.', 'Salinan disulitkan dihantar ke storan milik anda. Kami tidak boleh membukanya.', '加密副本存入您自己的存储空间，我们无法打开。', 'மறையாக்கப்பட்ட நகல்கள் உங்களுக்குச் சொந்தமான சேமிப்பகத்திற்குச் செல்லும். எங்களால் திறக்க முடியாது.') },
    { v: 'here', l: x('On this computer only', 'Pada komputer ini sahaja', '只在这台电脑', 'இந்தக் கணினியில் மட்டும்'), p: x('Nothing is sent. If the computer breaks, its backups are lost too.', 'Tiada apa dihantar. Jika komputer rosak, sandarannya turut hilang.', '不发送任何内容。电脑损坏时，备份也会一起丢失。', 'எதுவும் அனுப்பப்படாது. கணினி பழுதானால் காப்புப்பிரதிகளும் இழக்கப்படும்.') }] },
  { id: 'svc', h: x('Messages and payments', 'Mesej dan bayaran', '消息与付款', 'செய்திகளும் கட்டணங்களும்'), opts: [
    { v: 'on', out: true, l: x('Connected', 'Disambungkan', '已连接', 'இணைக்கப்பட்டது'), p: x('Email, WhatsApp, Telegram or card payment. Only the ones you set up.', 'E-mel, WhatsApp, Telegram atau bayaran kad. Hanya yang anda tetapkan.', '邮件、WhatsApp、Telegram 或银行卡付款。仅限您设置的服务。', 'மின்னஞ்சல், WhatsApp, Telegram அல்லது அட்டைக் கட்டணம். நீங்கள் அமைத்தவை மட்டும்.') },
    { v: 'off', l: x('None', 'Tiada', '不连接', 'எதுவும் இல்லை'), p: x('Nothing is sent. Quotes and password resets cannot go by email.', 'Tiada apa dihantar. Sebut harga dan set semula kata laluan tidak boleh dihantar melalui e-mel.', '不发送任何内容。报价和密码重置无法通过邮件发送。', 'எதுவும் அனுப்பப்படாது. மேற்கோள்களும் கடவுச்சொல் மீட்டமைப்பும் மின்னஞ்சலில் செல்ல முடியாது.') }] },
]
const COMPARE: [Text, Text, Text][] = [
  [x('Where your data is', 'Di mana data anda', '数据在哪里', 'உங்கள் தரவு எங்கே'), x('On the server we run', 'Pada pelayan yang kami kendalikan', '在我们运行的服务器上', 'நாங்கள் இயக்கும் சேவையகத்தில்'), x('On your computer', 'Pada komputer anda', '在您的电脑上', 'உங்கள் கணினியில்')],
  [x('Who could open it', 'Siapa boleh membukanya', '谁能打开数据', 'யார் திறக்க முடியும்'), x('Our team has no permission to read it. That is a rule, not a lock.', 'Pasukan kami tiada kebenaran untuk membacanya. Itu peraturan, bukan kunci.', '我们的团队无权阅读。这是规定，不是技术上的锁。', 'எங்கள் குழுவுக்குப் படிக்க அனுமதி இல்லை. அது விதி, பூட்டு அல்ல.'), x('Only people you let in. We have no access.', 'Hanya orang yang anda benarkan. Kami tiada akses.', '只有您允许的人。我们没有访问权限。', 'நீங்கள் அனுமதிப்பவர்கள் மட்டும். எங்களுக்கு அணுகல் இல்லை.')],
  [x('Updates', 'Kemas kini', '更新', 'புதுப்பிப்புகள்'), x('We install them', 'Kami memasangnya', '由我们安装', 'நாங்கள் நிறுவுவோம்'), x('We send a signed file, you install it', 'Kami hantar fail bertandatangan, anda memasangnya', '我们发送已签名的文件，由您安装', 'கையொப்பமிட்ட கோப்பை அனுப்புவோம், நீங்கள் நிறுவுவீர்கள்')],
  [x('Storage', 'Storan', '存储空间', 'சேமிப்பகம்'), x('100 MB to 5 GB, by plan', '100 MB hingga 5 GB, mengikut pelan', '100 MB 至 5 GB，视套餐而定', '100 MB முதல் 5 GB வரை, திட்டத்தின்படி'), x('As much as your disk holds', 'Sebanyak yang muat dalam cakera anda', '取决于您的磁盘', 'உங்கள் வட்டு கொள்ளும் அளவு')],
  [x('To keep it open', 'Untuk kekal dibuka', '保持可用', 'தொடர்ந்து திறந்திருக்க'), x('We keep the server running', 'Kami memastikan pelayan berjalan', '由我们保持服务器运行', 'சேவையகத்தை நாங்கள் இயக்குவோம்'), x('Your computer has to stay on. You look after its power, internet and updates.', 'Komputer anda mesti sentiasa hidup. Anda menjaga kuasa, internet dan kemas kininya.', '您的电脑必须保持开机，电源、网络和系统更新由您维护。', 'உங்கள் கணினி எப்போதும் இயங்க வேண்டும். மின்சாரம், இணையம், புதுப்பிப்புகளை நீங்கள் கவனிக்க வேண்டும்.')],
  [x('Price', 'Harga', '价格', 'விலை'), x('On the pricing page, with a free plan', 'Di halaman harga, ada pelan percuma', '见价格页，有免费套餐', 'விலைப் பக்கத்தில், இலவசத் திட்டமும் உண்டு'), x('By agreement', 'Mengikut persetujuan', '面议', 'உடன்பாட்டின்படி')],
]
const WINDOW: Text = { en: 'A window, or commands', ms: 'Tetingkap, atau arahan', zh: '窗口或命令', ta: 'சாளரம் அல்லது கட்டளைகள்' }
const EDITIONS: { name: string; guide: string; when: Text; need: Text; boot: Text; care: Text }[] = [
  { name: 'Windows', guide: 'enterprise-windows',
    when: { en: 'One office computer can stay on.', ms: 'Satu komputer pejabat boleh sentiasa hidup.', zh: '有一台可以保持开机的办公电脑。', ta: 'ஒரு அலுவலகக் கணினி எப்போதும் இயங்க முடியும்.' },
    need: { en: 'Windows 10 (1809 or later) or 11, 64-bit, 4 GB of memory, 3 GB of free disk. Nothing to install first.', ms: 'Windows 10 (1809 atau lebih baharu) atau 11, 64-bit, 4 GB memori, 3 GB ruang cakera. Tiada apa perlu dipasang dahulu.', zh: 'Windows 10（1809 或更高）或 11，64 位，4 GB 内存，3 GB 可用磁盘。无需预先安装任何软件。', ta: 'Windows 10 (1809 அல்லது பிந்தையது) அல்லது 11, 64-bit, 4 GB நினைவகம், 3 GB காலி வட்டு. முன்கூட்டியே எதுவும் நிறுவ வேண்டாம்.' },
    boot: { en: 'Starts when someone signs in to Windows.', ms: 'Bermula apabila seseorang log masuk ke Windows.', zh: '有人登录 Windows 后启动。', ta: 'யாராவது Windows இல் உள்நுழையும்போது தொடங்கும்.' }, care: WINDOW },
  { name: 'Windows + Docker', guide: 'enterprise-docker',
    when: { en: 'The computer already runs Docker Desktop.', ms: 'Komputer itu sudah menjalankan Docker Desktop.', zh: '电脑上已经在使用 Docker Desktop。', ta: 'கணினியில் ஏற்கனவே Docker Desktop இயங்குகிறது.' },
    need: { en: 'Docker Desktop. Larger companies need a paid Docker plan: read its terms.', ms: 'Docker Desktop. Syarikat besar memerlukan pelan Docker berbayar: baca termanya.', zh: 'Docker Desktop。较大的公司需要付费的 Docker 套餐，请阅读其条款。', ta: 'Docker Desktop. பெரிய நிறுவனங்களுக்குக் கட்டண Docker திட்டம் தேவை: அதன் விதிமுறைகளைப் படிக்கவும்.' },
    boot: { en: 'Starts with Docker Desktop, after someone signs in.', ms: 'Bermula bersama Docker Desktop, selepas seseorang log masuk.', zh: '有人登录后，随 Docker Desktop 启动。', ta: 'யாராவது உள்நுழைந்த பின் Docker Desktop உடன் தொடங்கும்.' }, care: WINDOW },
  { name: 'Linux + Docker', guide: 'enterprise-linux',
    when: { en: 'You have a server that runs day and night.', ms: 'Anda mempunyai pelayan yang berjalan siang dan malam.', zh: '您有一台昼夜运行的服务器。', ta: 'இரவும் பகலும் இயங்கும் சேவையகம் உங்களிடம் உள்ளது.' },
    need: { en: 'Ubuntu or Debian, 2 GB of memory, 5 GB of free disk. Setup installs Docker if you say yes.', ms: 'Ubuntu atau Debian, 2 GB memori, 5 GB ruang cakera. Persediaan memasang Docker jika anda bersetuju.', zh: 'Ubuntu 或 Debian，2 GB 内存，5 GB 可用磁盘。经您同意后会自动安装 Docker。', ta: 'Ubuntu அல்லது Debian, 2 GB நினைவகம், 5 GB காலி வட்டு. நீங்கள் ஒப்புக்கொண்டால் அமைப்பு Docker ஐ நிறுவும்.' },
    boot: { en: 'Starts with Docker. Nobody has to sign in.', ms: 'Bermula bersama Docker. Tiada sesiapa perlu log masuk.', zh: '随 Docker 启动，无需有人登录。', ta: 'Docker உடன் தொடங்கும். யாரும் உள்நுழைய வேண்டியதில்லை.' },
    care: { en: 'A menu in the terminal, or commands', ms: 'Menu dalam terminal, atau arahan', zh: '终端菜单或命令', ta: 'முனையத்தில் ஒரு பட்டி, அல்லது கட்டளைகள்' } },
]
const CARE: { pic: string; h: Text; p: Text }[] = [
  { pic: 'address', h: { en: 'Setting up', ms: 'Pemasangan', zh: '安装', ta: 'அமைத்தல்' },
    p: { en: 'It checks the computer, asks for your licence, your business and the web address, and does the rest. The owner gets a password on the screen, shown once.', ms: 'Ia menyemak komputer, bertanya lesen, perniagaan dan alamat web, kemudian membuat selebihnya. Pemilik menerima kata laluan pada skrin, dipaparkan sekali.', zh: '它会检查电脑，询问许可证、企业和网址，其余自动完成。负责人的密码在屏幕上显示一次。', ta: 'கணினியைச் சரிபார்த்து, உரிமம், வணிகம், இணைய முகவரியைக் கேட்டு, மீதியைத் தானே செய்யும். உரிமையாளரின் கடவுச்சொல் திரையில் ஒருமுறை காட்டப்படும்.' } },
  { pic: 'updates', h: { en: 'Updates', ms: 'Kemas kini', zh: '更新', ta: 'புதுப்பிப்புகள்' },
    p: { en: 'We send a signed file. A damaged or foreign file is refused. Your data is backed up first, and the old version comes back by itself if the new one does not start.', ms: 'Kami hantar fail bertandatangan. Fail yang rosak atau bukan daripada kami ditolak. Data disandarkan dahulu, dan versi lama kembali sendiri jika yang baharu tidak bermula.', zh: '我们发送已签名的文件，损坏或来源不明的文件会被拒绝。更新前先备份数据，新版本无法启动时会自动恢复旧版本。', ta: 'கையொப்பமிட்ட கோப்பை அனுப்புவோம். சேதமான அல்லது எங்களுடையதல்லாத கோப்பு மறுக்கப்படும். முதலில் தரவு காப்புப்பிரதி எடுக்கப்படும், புதியது தொடங்காவிட்டால் பழைய பதிப்பு தானாகவே திரும்பும்.' } },
  { pic: 'backups', h: { en: 'Backups', ms: 'Sandaran', zh: '备份', ta: 'காப்புப்பிரதிகள்' },
    p: { en: 'A backup is made every day. Add storage you own and encrypted copies go there too, so a broken computer does not take the backups with it.', ms: 'Sandaran dibuat setiap hari. Tambah storan milik anda dan salinan disulitkan turut dihantar ke sana, jadi komputer yang rosak tidak menghilangkan sandaran.', zh: '每天自动备份。添加您自己的存储空间后，加密副本也会存到那里，电脑损坏时备份不会一起丢失。', ta: 'தினமும் காப்புப்பிரதி எடுக்கப்படும். உங்கள் சேமிப்பகத்தைச் சேர்த்தால் மறையாக்கப்பட்ட நகல்கள் அங்கும் செல்லும், எனவே கணினி பழுதானாலும் காப்புப்பிரதிகள் இழக்கப்படாது.' } },
]
const GRACE: { tone: string; h: Text; p: Text }[] = [
  { tone: 'ok', h: { en: 'Days 1 to 7', ms: 'Hari 1 hingga 7', zh: '第 1 至 7 天', ta: 'நாள் 1 முதல் 7' }, p: { en: 'Everything works.', ms: 'Semuanya berfungsi.', zh: '一切正常。', ta: 'எல்லாம் வேலை செய்யும்.' } },
  { tone: 'soon', h: { en: 'Days 8 to 14', ms: 'Hari 8 hingga 14', zh: '第 8 至 14 天', ta: 'நாள் 8 முதல் 14' }, p: { en: 'Everything works. The owner sees how many days are left.', ms: 'Semuanya berfungsi. Pemilik melihat baki hari.', zh: '一切正常。负责人会看到剩余天数。', ta: 'எல்லாம் வேலை செய்யும். மீதமுள்ள நாட்களை உரிமையாளர் பார்ப்பார்.' } },
  { tone: 'wait', h: { en: 'After that', ms: 'Selepas itu', zh: '之后', ta: 'அதன் பிறகு' }, p: { en: 'You can read everything. Changes wait until the first answer.', ms: 'Anda boleh membaca semuanya. Perubahan menunggu jawapan pertama.', zh: '可以查看所有内容，收到回应后才能更改。', ta: 'எல்லாவற்றையும் படிக்கலாம். முதல் பதில் வரும் வரை மாற்றங்கள் காத்திருக்கும்.' } },
]
const KNOW: Text[] = [
  { en: 'It is an early version. Try it next to the way you work now before you move over.', ms: 'Ini versi awal. Cuba bersama cara kerja sekarang sebelum berpindah sepenuhnya.', zh: '这是早期版本。请先与现有工作方式并行试用，再正式迁移。', ta: 'இது ஆரம்பப் பதிப்பு. முழுமையாக மாறும் முன், இப்போதைய முறையுடன் சேர்த்து முயன்று பாருங்கள்.' },
  { en: 'The Windows program is not code-signed yet, so Windows shows a warning. We send a checksum so you can be sure the file is ours.', ms: 'Program Windows belum ditandatangani kod, jadi Windows memaparkan amaran. Kami hantar nilai semak supaya anda pasti fail itu daripada kami.', zh: 'Windows 程序尚未进行代码签名，因此 Windows 会显示警告。我们会提供校验值，供您确认文件来自我们。', ta: 'Windows நிரல் இன்னும் குறியீட்டுக் கையொப்பம் பெறவில்லை, எனவே Windows எச்சரிக்கை காட்டும். கோப்பு எங்களுடையதே என உறுதிசெய்ய சரிபார்ப்பு எண்ணை அனுப்புவோம்.' },
]
const NEXT: Text[] = [
  x('We answer by email and agree the price with you.', 'Kami membalas melalui e-mel dan mempersetujui harga dengan anda.', '我们通过邮件回复，并与您商定价格。', 'மின்னஞ்சலில் பதிலளித்து, உங்களுடன் விலையை முடிவு செய்வோம்.'),
  x('You get the installer, its checksum, the public key and your licence key.', 'Anda menerima pemasang, nilai semaknya, kunci awam dan kunci lesen anda.', '您会收到安装程序、校验值、公钥和许可证密钥。', 'நிறுவி, அதன் சரிபார்ப்பு மதிப்பு, பொது விசை, உரிம விசை ஆகியவற்றைப் பெறுவீர்கள்.'),
  x('You run it. It checks the computer, asks its questions and sets LARIS up.', 'Anda jalankannya. Ia menyemak komputer, bertanya soalan dan menyediakan LARIS.', '运行安装程序。它会检查电脑、询问几个问题并装好 LARIS。', 'நீங்கள் இயக்குங்கள். அது கணினியைச் சரிபார்த்து, கேள்விகள் கேட்டு, LARIS ஐ அமைக்கும்.'),
  x('The owner signs in, activates the licence and invites the team.', 'Pemilik log masuk, mengaktifkan lesen dan menjemput pasukan.', '负责人登录、激活许可证并邀请团队。', 'உரிமையாளர் உள்நுழைந்து, உரிமத்தைச் செயல்படுத்தி, குழுவை அழைப்பார்.'),
]
const Pic = ({ name, alt, crop = '' }: { name: string; alt: string; crop?: string }) => {
  const src = `./shots/enterprise-${name}.webp`
  return <a href={src} target="_blank" rel="noreferrer" aria-label={`${alt}. ${t(S.larger)}`} className={`ent-pic ${crop}`}><img src={src} alt="" width={1390} height={994} decoding="async" /></a>
}

export function Enterprise({ dark, setDark }: { dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang()
  const [care, setCare] = useState(0)
  const [ed, setEd] = useState(0)
  const [people, setPeople] = useState('')
  const [c, setC] = useState<Record<Id, string>>({ lic: 'online', ai: 'cloud', copy: 'own', svc: 'on' })
  useEffect(() => {
    document.title = 'LARIS Enterprise'
    if (location.hash.startsWith('#/enterprise/ask')) requestAnimationFrame(() => { document.getElementById('ask')?.scrollIntoView(); document.getElementById('ask')?.focus() })  // from the setup window: straight to the request
  }, [])
  // AI through LARIS Cloud signs in with the online key (enterprise/laris.sh ai), so an offline key moves it to a service of the customer's own.
  const choose = (id: Id, v: string) => setC(o => ({ ...o, [id]: v, ...(id === 'lic' && v === 'offline' && o.ai === 'cloud' ? { ai: 'own' } : {}) }))
  const now = CHOICES.map(q => ({ q, o: q.opts.find(o => o.v === c[q.id])! }))
  const leaving = now.filter(n => n.o.out).map(n => t(n.q.h, lang))
  const lines: [string, string][] = [[t(S.edition, lang), EDITIONS[ed].name], ...now.map(({ q, o }): [string, string] => [t(q.h, lang), t(o.l, lang)])]
  const body = [...[S.biz, S.mail].map(k => `${t(k, lang)}: `), `${t(S.people, lang)}: ${people}`, ...lines.map(l => l.join(': '))].join('\n') + '\n'
  const dot = lang === 'zh' ? '。' : '. '
  const spec: [Text, 'need' | 'boot' | 'care'][] = [[S.cNeed, 'need'], [S.cBoot, 'boot'], [S.cCare, 'care']]
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="enterprise" />
      <main id="main" tabIndex={-1} className="ent mx-auto outline-none">
        <section className="ent-hero">
          <div className="ent-hero-text">
            <img src="/brand/laris-enterprise.png" alt="" width={84} height={84} className="mb-5" />
            <h1>{t(S.h1, lang)}</h1>
            <p className="ent-lead">{t(S.lead, lang)}</p>
            <div className="mt-8 flex flex-wrap gap-3">
              <a className="lp-btn lp-btn-white" href="#ask" onClick={e => { e.preventDefault(); document.getElementById('ask')?.focus(); document.getElementById('ask')?.scrollIntoView() }}>{t(S.ask, lang)}</a>
              <a className="lp-btn lp-btn-ghost" href="/download/enterprise">{t(S.get, lang)}</a>
              <a className="lp-btn lp-btn-ghost" href="#/support/enterprise">{t(S.guides, lang)}</a>
            </div>
            <ul className="ent-facts">{[S.runs, S.price, S.ver].map(k => <li key={k.en}>{t(k, lang)}</li>)}</ul>
          </div>
          <figure className="ent-hero-pic">
            <Pic name="health" alt={t(S.health, lang)} crop="cut" />
            <figcaption>{t(S.health, lang)}{dot}{t(S.real, lang)}{dot}</figcaption>
          </figure>
        </section>

        <div className="ent-sheet">
          <section aria-labelledby="edge">
            <h2 id="edge">{t(S.edgeH, lang)}</h2>
            <p className="ent-sub">{t(S.edgeP, lang)}</p>
            <div className="ent-edge">
              <div className="ent-server">
                <h3>{t(S.stayH, lang)}</h3>
                <p>{t(S.always, lang)}</p>
                <ul>{STAYS.map(k => <li key={k.en}>{t(k, lang)}</li>)}</ul>
              </div>
              {/* the dashed line is the edge of the customer's server: a choice that sends something draws an arrow through it */}
              <div className="ent-rows">
                {now.map(({ q, o }) => (
                  <fieldset key={q.id} className="ent-row" data-out={!!o.out}>
                    <legend>{t(q.h, lang)}</legend>
                    <div className="ent-seg">
                      {q.opts.map(k => { const no = q.id === 'ai' && k.v === 'cloud' && c.lic === 'offline'; return (
                        <label key={k.v}><input type="radio" name={`ent-${q.id}`} checked={o.v === k.v} disabled={no} aria-describedby={no ? 'ent-needs' : undefined} onChange={() => choose(q.id, k.v)} /><span>{t(k.l, lang)}</span></label>) })}
                    </div>
                    <p><strong>{t(o.out ? S.out : S.stay, lang)}{dot}</strong>{t(o.p, lang)}{q.id === 'ai' && c.lic === 'offline' && <span id="ent-needs"> {t(S.needs, lang)}</span>}</p>
                  </fieldset>
                ))}
                <p className="ent-sum" role="status">{leaving.length ? t(S.sum, lang).replace('{0}', leaving.join(lang === 'zh' ? '、' : ', ')) : t(S.sum0, lang)}</p>
                <p className="ent-small">{t(S.time, lang)} <a className="link" href="#/support/enterprise-licence-check">{t(S.edgeMore, lang)}</a></p>
              </div>
            </div>
          </section>

          <section aria-labelledby="cmp" className="ent-two">
            <div>
              <h2 id="cmp">{t(S.cmpH, lang)}</h2>
              <p className="ent-sub">{t(S.cmpP, lang)}</p>
              <p className="mt-4"><a className="link inline-flex min-h-11 items-center" href="#/pricing">{t(S.plans, lang)}</a></p>
            </div>
            {/* a table on a wide screen, one block per row on a phone: the roles keep it a table for a screen reader either way */}
            <table role="table" className="pub-table">
              <thead role="rowgroup"><tr role="row"><th role="columnheader" scope="col"><span className="sr-only">{t(S.about, lang)}</span></th>{([[S.online, 'cloud'], [S.own, 'enterprise']] as const).map(([h, i]) => <th role="columnheader" scope="col" key={h.en}><img src={`/brand/laris-${i}.png`} alt="" width={44} height={44} className="mb-2" />{t(h, lang)}</th>)}</tr></thead>
              <tbody role="rowgroup">{COMPARE.map(([h, a, b]) => (
                <tr role="row" key={h.en}><th role="rowheader" scope="row">{t(h, lang)}</th>
                  {([[S.online, a], [S.own, b]] as const).map(([k, v]) => <td role="cell" key={k.en}><span aria-hidden="true" className="pub-label">{t(k, lang)}</span>{t(v, lang)}</td>)}</tr>
              ))}</tbody>
            </table>
          </section>

          <section aria-labelledby="ed">
            <h2 id="ed">{t(S.edH, lang)}</h2>
            <p className="ent-sub">{t(S.edP, lang)}</p>
            <div className="ent-eds" role="radiogroup" aria-labelledby="ed">
              {EDITIONS.map((e, i) => (
                <div key={e.name} className="ent-ed" data-on={ed === i}>
                  <label><input type="radio" name="ent-ed" checked={ed === i} onChange={() => setEd(i)} />
                    <span className="ent-ed-name">{e.name}</span><span className="ent-ed-when">{t(e.when, lang)}</span><span aria-hidden="true" className="ent-ed-pick">{t(ed === i ? S.picked : S.pick, lang)}</span></label>
                  <dl>{spec.map(([h, k]) => <div key={k}><dt>{t(h, lang)}</dt><dd>{t(e[k], lang)}</dd></div>)}</dl>
                  <a className="link" href={`#/support/${e.guide}`} aria-label={`${t(S.steps, lang)}: ${e.name}`}>{t(S.steps, lang)}</a>
                </div>
              ))}
            </div>
          </section>

          <section aria-labelledby="care" className="ent-care">
            <div>
              <h2 id="care">{t(S.careH, lang)}</h2>
              <div className="mt-6 grid gap-2">
                {CARE.map((k, i) => (
                  <button key={k.pic} type="button" aria-pressed={care === i} aria-controls="care-pic" onClick={() => setCare(i)} className="pub-pick">
                    <span className="block text-lg font-semibold">{t(k.h, lang)}</span>
                    <span className="mt-1 block text-md">{t(k.p, lang)}</span>
                  </button>
                ))}
              </div>
              <p className="mt-3"><a className="link inline-flex min-h-11 items-center" href="#/support/enterprise-commands">{t(S.careCmd, lang)}</a></p>
            </div>
            <figure id="care-pic">
              <Pic name={CARE[care].pic} alt={t(CARE[care].h, lang)} />
              <figcaption>{t(CARE[care].h, lang)}{dot}{t(S.real, lang)}{dot}</figcaption>
            </figure>
          </section>

          <section aria-labelledby="grace">
            <h2 id="grace">{t(S.graceH, lang)}</h2>
            <p className="ent-sub">{t(S.graceP, lang)}</p>
            <ol className="ent-grace">
              {GRACE.map((g, i) => (
                <li key={g.h.en} data-tone={g.tone}>
                  <span aria-hidden="true" className="ent-days">{i < 2 ? Array.from({ length: 7 }, (_, d) => <i key={d}>{i * 7 + d + 1}</i>) : <i>15+</i>}</span>
                  <strong>{t(g.h, lang)}</strong><span>{t(g.p, lang)}</span>
                </li>
              ))}
            </ol>
          </section>
        </div>

        <section aria-labelledby="ask" className="ent-ask">
          <div>
            <h2 id="ask" tabIndex={-1}>{t(S.askH, lang)}</h2>
            <p className="ent-lead">{t(S.askP, lang)}</p>
            <dl className="ent-req">
              {lines.map(([k, v], i) => <div key={k}><dt>{k}</dt><dd>{v}</dd><dd><a href={i ? '#edge' : '#ed'} aria-label={`${t(S.change, lang)}: ${k}`} onClick={e => { e.preventDefault(); const at = document.querySelector<HTMLElement>(i ? `input[name="ent-${CHOICES[i - 1].id}"]:checked` : 'input[name="ent-ed"]:checked'); at?.focus({ preventScroll: true }); at?.closest('fieldset,.ent-ed')?.scrollIntoView({ block: 'center' }) }}>{t(S.change, lang)}</a></dd></div>)}
              <div><dt><label htmlFor="ent-people">{t(S.people, lang)}</label></dt><dd><input id="ent-people" type="number" min={1} max={9999} inputMode="numeric" value={people} onChange={e => setPeople(e.target.value.replace(/\D/g, '').slice(0, 4))} /></dd></div>
            </dl>
            <div className="mt-7"><ContactUs subject="LARIS Enterprise" body={body} label={S.ask} className="lp-btn lp-btn-white" /></div>
          </div>
          <div className="ent-next">
            <h3>{t(S.nextH, lang)}</h3>
            <ol>{NEXT.map(k => <li key={k.en}>{t(k, lang)}</li>)}</ol>
            <h3>{t(S.knowH, lang)}</h3>
            <ul>{KNOW.map(k => <li key={k.en}>{t(k, lang)}</li>)}</ul>
          </div>
        </section>
      </main>
      <SiteFooter dark={dark} />
    </div>
  )
}
