import { useEffect, useState } from 'react'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { ContactUs } from './ContactUs'
import { SiteFooter, SiteHeader, SITE_NAV } from './SiteChrome'

// Public page for LARIS Enterprise (#/enterprise). Works signed out. Every statement comes from docs/ENTERPRISE.md: change both together.
// Reading this as: a product page for a shop owner and the person who looks after their computers, in the LARIS ocean and white glass look,
// dial ENERGY 1 / RHYTHM 2 / MOTION 1. What stays and what leaves is the focal point: it is the reason to run your own server.
// No price: it is by agreement. The pictures are the real window with sample data (tests/enterprise_gui.ps1 -Shots <folder>).
const S = {
  h1: { en: 'Run LARIS on your own server', ms: 'Jalankan LARIS pada pelayan anda sendiri', zh: '在您自己的服务器上运行 LARIS', ta: 'உங்கள் சொந்த சேவையகத்தில் LARIS ஐ இயக்குங்கள்' },
  lead: { en: 'LARIS Enterprise is the same LARIS, installed on a computer you control. Your data, your web address and your backups stay with you.', ms: 'LARIS Enterprise ialah LARIS yang sama, dipasang pada komputer di bawah kawalan anda. Data, alamat web dan sandaran kekal dengan anda.', zh: 'LARIS Enterprise 就是同一个 LARIS，安装在由您掌控的电脑上。数据、网址和备份都由您保管。', ta: 'LARIS Enterprise அதே LARIS தான், உங்கள் கட்டுப்பாட்டில் உள்ள கணினியில் நிறுவப்படுகிறது. தரவு, இணைய முகவரி, காப்புப்பிரதிகள் உங்களிடமே இருக்கும்.' },
  ask: { en: 'Ask for Enterprise', ms: 'Minta Enterprise', zh: '申请 Enterprise', ta: 'Enterprise கேளுங்கள்' },
  guides: { en: 'Read the set-up guides', ms: 'Baca panduan pemasangan', zh: '阅读安装指南', ta: 'நிறுவல் வழிகாட்டிகளைப் படிக்கவும்' },
  ver: { en: 'Current version: 2026.0.0.ALPHA, an early version. The price is by agreement.', ms: 'Versi semasa: 2026.0.0.ALPHA, versi awal. Harga mengikut persetujuan.', zh: '当前版本：2026.0.0.ALPHA（早期版本）。价格另行商定。', ta: 'தற்போதைய பதிப்பு: 2026.0.0.ALPHA, ஆரம்பப் பதிப்பு. விலை பேசி முடிவு செய்யப்படும்.' },
  real: { en: 'The real window, with sample data', ms: 'Tetingkap sebenar, dengan data contoh', zh: '真实窗口，示例数据', ta: 'உண்மையான சாளரம், மாதிரித் தரவுடன்' },
  larger: { en: 'Open the picture larger', ms: 'Buka gambar lebih besar', zh: '打开大图', ta: 'படத்தைப் பெரிதாகத் திற' },
  health: { en: 'Health check: each problem comes with its fix', ms: 'Health check: setiap masalah disertakan cara membaikinya', zh: 'Health check：每个问题都附有解决方法', ta: 'Health check: ஒவ்வொரு சிக்கலுக்கும் தீர்வு உண்டு' },

  edgeH: { en: 'What stays with you, and what leaves', ms: 'Apa yang kekal dengan anda, dan apa yang keluar', zh: '哪些留在您这里，哪些会离开', ta: 'எது உங்களிடம் இருக்கும், எது வெளியே செல்லும்' },
  stayH: { en: 'On your server', ms: 'Pada pelayan anda', zh: '在您的服务器上', ta: 'உங்கள் சேவையகத்தில்' },
  leaveH: { en: 'Leaves it, and when', ms: 'Keluar, dan bila', zh: '离开服务器的内容与时间', ta: 'வெளியே செல்வதும், எப்போது என்பதும்' },
  edgeMore: { en: 'More about the licence check and your data', ms: 'Lagi tentang semakan lesen dan data anda', zh: '进一步了解许可证检查与您的数据', ta: 'உரிமச் சரிபார்ப்பும் உங்கள் தரவும்: மேலும்' },

  edH: { en: 'Three ways to run it', ms: 'Tiga cara menjalankannya', zh: '三种运行方式', ta: 'இயக்க மூன்று வழிகள்' },
  edP: { en: 'All three hold the same LARIS. A backup made in one can be put back in another, so you can move later.', ms: 'Ketiga-tiganya LARIS yang sama. Sandaran daripada satu boleh dipulihkan dalam yang lain, jadi anda boleh berpindah kemudian.', zh: '三种都是同一个 LARIS。一种的备份可以恢复到另一种，日后可以迁移。', ta: 'மூன்றும் அதே LARIS. ஒன்றின் காப்புப்பிரதியை மற்றொன்றில் மீட்கலாம், எனவே பின்னர் மாறலாம்.' },
  cEd: { en: 'Edition', ms: 'Edisi', zh: '版本', ta: 'பதிப்பு' },
  cWhen: { en: 'Choose it when', ms: 'Pilih apabila', zh: '适合的情况', ta: 'எப்போது தேர்வு செய்வது' },
  cNeed: { en: 'The computer needs', ms: 'Komputer memerlukan', zh: '电脑要求', ta: 'கணினிக்குத் தேவை' },
  cBoot: { en: 'After a restart', ms: 'Selepas mula semula', zh: '重启之后', ta: 'மறுதொடக்கத்திற்குப் பிறகு' },
  cCare: { en: 'You look after it with', ms: 'Anda menguruskannya dengan', zh: '管理方式', ta: 'நிர்வகிக்கும் முறை' },
  steps: { en: 'Steps to install', ms: 'Langkah pemasangan', zh: '安装步骤', ta: 'நிறுவும் படிகள்' },

  careH: { en: 'One window from set-up to backups', ms: 'Satu tetingkap, dari pemasangan hingga sandaran', zh: '从安装到备份，一个窗口完成', ta: 'நிறுவல் முதல் காப்புப்பிரதி வரை ஒரே சாளரம்' },
  careCmd: { en: 'Prefer typing? The same jobs as commands', ms: 'Lebih suka menaip? Kerja yang sama sebagai arahan', zh: '更喜欢命令行？同样的操作也有命令', ta: 'தட்டச்சு செய்ய விருப்பமா? அதே பணிகள் கட்டளைகளாக' },

  aiH: { en: 'You decide where AI runs', ms: 'Anda tentukan di mana AI berjalan', zh: 'AI 在哪里运行，由您决定', ta: 'AI எங்கு இயங்க வேண்டும் என்பதை நீங்களே முடிவு செய்யுங்கள்' },
  aiP: { en: 'AI reads messages, voice notes and photos. Prices always come from your own cost book and rules, never from AI.', ms: 'AI membaca mesej, nota suara dan gambar. Harga sentiasa daripada buku kos dan peraturan anda sendiri, bukan AI.', zh: 'AI 用于读取消息、语音和图片。价格始终来自您自己的成本簿和规则，绝不由 AI 决定。', ta: 'AI செய்திகள், குரல் குறிப்புகள், படங்களைப் படிக்கிறது. விலை எப்போதும் உங்கள் செலவுப் புத்தகத்திலிருந்தும் விதிகளிலிருந்துமே வரும், AI இலிருந்து அல்ல.' },

  graceH: { en: 'If our licence service cannot be reached', ms: 'Jika perkhidmatan lesen kami tidak dapat dihubungi', zh: '如果无法连接我们的许可证服务', ta: 'எங்கள் உரிமச் சேவையை அடைய முடியாவிட்டால்' },
  graceP: { en: 'Your server keeps working for 14 days without an answer. Nothing is deleted.', ms: 'Pelayan anda terus berfungsi selama 14 hari tanpa jawapan. Tiada apa-apa dipadam.', zh: '没有回应时，您的服务器仍可正常使用 14 天。不会删除任何数据。', ta: 'பதில் இல்லாமலும் உங்கள் சேவையகம் 14 நாட்கள் இயங்கும். எதுவும் நீக்கப்படாது.' },

  knowH: { en: 'Know this before you choose it', ms: 'Ketahui ini sebelum memilih', zh: '选择之前请先了解', ta: 'தேர்வு செய்யும் முன் இதை அறிந்துகொள்ளுங்கள்' },
  askH: { en: 'Ask for Enterprise', ms: 'Minta Enterprise', zh: '申请 Enterprise', ta: 'Enterprise கேளுங்கள்' },
  askP: { en: 'Write to us by email with the points on this list. Once the price is agreed, we send the installer and your licence keys.', ms: 'Tulis e-mel kepada kami dengan perkara dalam senarai ini. Selepas harga dipersetujui, kami hantar pemasang dan kunci lesen anda.', zh: '请按此清单给我们发邮件。价格商定后，我们会发送安装程序和许可证密钥。', ta: 'இந்தப் பட்டியலில் உள்ளவற்றுடன் மின்னஞ்சல் அனுப்புங்கள். விலை முடிவானதும் நிறுவியையும் உரிம விசைகளையும் அனுப்புவோம்.' },
  askL: { en: 'Put in the email', ms: 'Masukkan dalam e-mel', zh: '邮件中请写明', ta: 'மின்னஞ்சலில் குறிப்பிடவும்' },
} satisfies Record<string, Text>

const STAYS: Text[] = [
  { en: 'Customers, quotes, orders and invoices', ms: 'Pelanggan, sebut harga, pesanan dan invois', zh: '客户、报价、订单和发票', ta: 'வாடிக்கையாளர்கள், மேற்கோள்கள், ஆர்டர்கள், விலைப்பட்டியல்கள்' },
  { en: 'Your cost book and pricing rules', ms: 'Buku kos dan peraturan harga anda', zh: '成本簿和定价规则', ta: 'உங்கள் செலவுப் புத்தகமும் விலை விதிகளும்' },
  { en: 'Files and photos you add', ms: 'Fail dan gambar yang anda tambah', zh: '您添加的文件和图片', ta: 'நீங்கள் சேர்க்கும் கோப்புகளும் படங்களும்' },
  { en: 'Accounts and passwords of your team', ms: 'Akaun dan kata laluan pasukan anda', zh: '团队的账户和密码', ta: 'உங்கள் குழுவின் கணக்குகளும் கடவுச்சொற்களும்' },
  { en: 'The database, and a backup every day', ms: 'Pangkalan data, dan sandaran setiap hari', zh: '数据库，以及每日备份', ta: 'தரவுத்தளமும், தினசரி காப்புப்பிரதியும்' },
]
const LEAVES: [Text, Text][] = [
  [{ en: 'Licence check', ms: 'Semakan lesen', zh: '许可证检查', ta: 'உரிமச் சரிபார்ப்பு' },
    { en: 'The number of your key, every 15 minutes. With an offline key there is no check.', ms: 'Nombor kunci anda, setiap 15 minit. Dengan kunci luar talian, tiada semakan.', zh: '每 15 分钟发送一次密钥编号。使用离线密钥则不检查。', ta: 'உங்கள் விசையின் எண், 15 நிமிடங்களுக்கு ஒருமுறை. இணையமற்ற விசையில் சரிபார்ப்பு இல்லை.' }],
  [{ en: 'AI requests', ms: 'Permintaan AI', zh: 'AI 请求', ta: 'AI கோரிக்கைகள்' },
    { en: 'The text, voice note or photo of that request. Customer details in text are masked first. Only if you switch AI on.', ms: 'Teks, nota suara atau gambar permintaan itu. Butiran pelanggan dalam teks disembunyikan dahulu. Hanya jika anda hidupkan AI.', zh: '该请求的文字、语音或图片。文字中的客户信息会先遮盖。仅在您开启 AI 时发送。', ta: 'அந்தக் கோரிக்கையின் உரை, குரல் குறிப்பு அல்லது படம். உரையில் வாடிக்கையாளர் விவரங்கள் முதலில் மறைக்கப்படும். AI ஐ இயக்கினால் மட்டும்.' }],
  [{ en: 'Backup copies', ms: 'Salinan sandaran', zh: '备份副本', ta: 'காப்புப்பிரதி நகல்கள்' },
    { en: 'Encrypted, to storage you own. Only if you set it up.', ms: 'Disulitkan, ke storan milik anda. Hanya jika anda menetapkannya.', zh: '加密后存入您自己的存储空间。仅在您设置后发送。', ta: 'மறையாக்கப்பட்டு, உங்களுக்குச் சொந்தமான சேமிப்பகத்திற்கு. நீங்கள் அமைத்தால் மட்டும்.' }],
  [{ en: 'Services you connect', ms: 'Perkhidmatan yang anda sambungkan', zh: '您连接的服务', ta: 'நீங்கள் இணைக்கும் சேவைகள்' },
    { en: 'Email, WhatsApp, Telegram, MyInvois or card payment. Only the ones you set up.', ms: 'E-mel, WhatsApp, Telegram, MyInvois atau bayaran kad. Hanya yang anda tetapkan.', zh: '邮件、WhatsApp、Telegram、MyInvois 或银行卡付款。仅限您设置的服务。', ta: 'மின்னஞ்சல், WhatsApp, Telegram, MyInvois அல்லது அட்டைக் கட்டணம். நீங்கள் அமைத்தவை மட்டும்.' }],
  [{ en: 'Time, certificate and system parts', ms: 'Masa, sijil dan bahagian sistem', zh: '时间、证书和系统组件', ta: 'நேரம், சான்றிதழ், கணினிப் பாகங்கள்' },
    { en: 'The server asks for the exact time and for the certificate of your web address. The Docker editions also download system parts when you install or update.', ms: 'Pelayan meminta masa tepat dan sijil untuk alamat web anda. Edisi Docker juga memuat turun bahagian sistem semasa pemasangan atau kemas kini.', zh: '服务器会获取准确时间和您网址的证书。Docker 版本在安装或更新时还会下载系统组件。', ta: 'சேவையகம் சரியான நேரத்தையும் உங்கள் இணைய முகவரிக்கான சான்றிதழையும் கேட்கும். Docker பதிப்புகள் நிறுவும்போதும் புதுப்பிக்கும்போதும் கணினிப் பாகங்களைப் பதிவிறக்கும்.' }],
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
    need: { en: 'Docker Engine with Compose, 2 GB of memory, 5 GB of free disk.', ms: 'Docker Engine dengan Compose, 2 GB memori, 5 GB ruang cakera.', zh: 'Docker Engine 和 Compose，2 GB 内存，5 GB 可用磁盘。', ta: 'Compose உடன் Docker Engine, 2 GB நினைவகம், 5 GB காலி வட்டு.' },
    boot: { en: 'Starts with Docker. Nobody has to sign in.', ms: 'Bermula bersama Docker. Tiada sesiapa perlu log masuk.', zh: '随 Docker 启动，无需有人登录。', ta: 'Docker உடன் தொடங்கும். யாரும் உள்நுழைய வேண்டியதில்லை.' },
    care: { en: 'Commands', ms: 'Arahan', zh: '命令', ta: 'கட்டளைகள்' } },
]
const CARE: { pic: string; h: Text; p: Text }[] = [
  { pic: 'address', h: { en: 'Setting up', ms: 'Pemasangan', zh: '安装', ta: 'அமைத்தல்' },
    p: { en: 'It checks the computer, asks for your licence, your business and the web address, and does the rest. The owner gets a password on the screen, shown once.', ms: 'Ia menyemak komputer, bertanya lesen, perniagaan dan alamat web, kemudian membuat selebihnya. Pemilik menerima kata laluan pada skrin, dipaparkan sekali.', zh: '它会检查电脑，询问许可证、企业和网址，其余自动完成。负责人的密码在屏幕上显示一次。', ta: 'கணினியைச் சரிபார்த்து, உரிமம், வணிகம், இணைய முகவரியைக் கேட்டு, மீதியைத் தானே செய்யும். உரிமையாளரின் கடவுச்சொல் திரையில் ஒருமுறை காட்டப்படும்.' } },
  { pic: 'updates', h: { en: 'Updates', ms: 'Kemas kini', zh: '更新', ta: 'புதுப்பிப்புகள்' },
    p: { en: 'We send a signed file. A damaged or foreign file is refused. Your data is backed up first, and the old version comes back by itself if the new one does not start.', ms: 'Kami hantar fail bertandatangan. Fail yang rosak atau bukan daripada kami ditolak. Data disandarkan dahulu, dan versi lama kembali sendiri jika yang baharu tidak bermula.', zh: '我们发送已签名的文件，损坏或来源不明的文件会被拒绝。更新前先备份数据，新版本无法启动时会自动恢复旧版本。', ta: 'கையொப்பமிட்ட கோப்பை அனுப்புவோம். சேதமான அல்லது எங்களுடையதல்லாத கோப்பு மறுக்கப்படும். முதலில் தரவு காப்புப்பிரதி எடுக்கப்படும், புதியது தொடங்காவிட்டால் பழைய பதிப்பு தானாகவே திரும்பும்.' } },
  { pic: 'backups', h: { en: 'Backups', ms: 'Sandaran', zh: '备份', ta: 'காப்புப்பிரதிகள்' },
    p: { en: 'A backup is made every day. Add storage you own and encrypted copies go there too, so a broken computer does not take the backups with it.', ms: 'Sandaran dibuat setiap hari. Tambah storan milik anda dan salinan disulitkan turut dihantar ke sana, jadi komputer yang rosak tidak menghilangkan sandaran.', zh: '每天自动备份。添加您自己的存储空间后，加密副本也会存到那里，电脑损坏时备份不会一起丢失。', ta: 'தினமும் காப்புப்பிரதி எடுக்கப்படும். உங்கள் சேமிப்பகத்தைச் சேர்த்தால் மறையாக்கப்பட்ட நகல்கள் அங்கும் செல்லும், எனவே கணினி பழுதானாலும் காப்புப்பிரதிகள் இழக்கப்படாது.' } },
]
const AI: [Text, Text][] = [
  [{ en: 'Through the LARIS cloud', ms: 'Melalui awan LARIS', zh: '通过 LARIS 云端', ta: 'LARIS மேகம் வழியாக' }, { en: 'Nothing to arrange. It counts against the monthly numbers of your plan.', ms: 'Tiada apa perlu diuruskan. Ia dikira dalam had bulanan pelan anda.', zh: '无需另外安排，用量计入您套餐的每月额度。', ta: 'எதுவும் ஏற்பாடு செய்ய வேண்டாம். உங்கள் திட்டத்தின் மாத வரம்பில் கணக்கிடப்படும்.' }],
  [{ en: 'With your own ILMU key', ms: 'Dengan kunci ILMU anda sendiri', zh: '使用您自己的 ILMU 密钥', ta: 'உங்கள் சொந்த ILMU விசையுடன்' }, { en: 'Requests go from your server straight to ILMU, on your account.', ms: 'Permintaan pergi terus dari pelayan anda ke ILMU, atas akaun anda.', zh: '请求从您的服务器直接发送到 ILMU，使用您自己的账户。', ta: 'கோரிக்கைகள் உங்கள் சேவையகத்திலிருந்து நேராக ILMU க்கு, உங்கள் கணக்கில் செல்லும்.' }],
  [{ en: 'Not at all', ms: 'Tiada langsung', zh: '完全不用', ta: 'வேண்டவே வேண்டாம்' }, { en: 'Nothing is sent. The AI features are off, the rest of LARIS works.', ms: 'Tiada apa dihantar. Ciri AI dimatikan, bahagian lain LARIS berfungsi.', zh: '不发送任何内容。AI 功能关闭，LARIS 其余部分照常使用。', ta: 'எதுவும் அனுப்பப்படாது. AI அம்சங்கள் அணைந்திருக்கும், மற்ற LARIS வேலை செய்யும்.' }],
]
const GRACE: { bar: string; h: Text; p: Text }[] = [
  { bar: 'bg-[#1a7f5a]', h: { en: 'Days 1 to 7', ms: 'Hari 1 hingga 7', zh: '第 1 至 7 天', ta: 'நாள் 1 முதல் 7' }, p: { en: 'Everything works.', ms: 'Semuanya berfungsi.', zh: '一切正常。', ta: 'எல்லாம் வேலை செய்யும்.' } },
  { bar: 'bg-[#b7791f]', h: { en: 'Days 8 to 14', ms: 'Hari 8 hingga 14', zh: '第 8 至 14 天', ta: 'நாள் 8 முதல் 14' }, p: { en: 'Everything works. The owner sees how many days are left.', ms: 'Semuanya berfungsi. Pemilik melihat baki hari.', zh: '一切正常。负责人会看到剩余天数。', ta: 'எல்லாம் வேலை செய்யும். மீதமுள்ள நாட்களை உரிமையாளர் பார்ப்பார்.' } },
  { bar: 'bg-[#69737d]', h: { en: 'After that', ms: 'Selepas itu', zh: '之后', ta: 'அதன் பிறகு' }, p: { en: 'You can read everything. Changes wait until the first answer.', ms: 'Anda boleh membaca semuanya. Perubahan menunggu jawapan pertama.', zh: '可以查看所有内容，收到回应后才能更改。', ta: 'எல்லாவற்றையும் படிக்கலாம். முதல் பதில் வரும் வரை மாற்றங்கள் காத்திருக்கும்.' } },
]
const KNOW: Text[] = [
  { en: 'It is an early version. Try it next to the way you work now before you move over.', ms: 'Ini versi awal. Cuba bersama cara kerja sekarang sebelum berpindah sepenuhnya.', zh: '这是早期版本。请先与现有工作方式并行试用，再正式迁移。', ta: 'இது ஆரம்பப் பதிப்பு. முழுமையாக மாறும் முன், இப்போதைய முறையுடன் சேர்த்து முயன்று பாருங்கள்.' },
  { en: 'The Windows program is not code-signed yet, so Windows shows a warning. We send a checksum so you can be sure the file is ours.', ms: 'Program Windows belum ditandatangani kod, jadi Windows memaparkan amaran. Kami hantar nilai semak supaya anda pasti fail itu daripada kami.', zh: 'Windows 程序尚未进行代码签名，因此 Windows 会显示警告。我们会提供校验值，供您确认文件来自我们。', ta: 'Windows நிரல் இன்னும் குறியீட்டுக் கையொப்பம் பெறவில்லை, எனவே Windows எச்சரிக்கை காட்டும். கோப்பு எங்களுடையதே என உறுதிசெய்ய சரிபார்ப்பு எண்ணை அனுப்புவோம்.' },
  { en: 'The computer has to stay on. If it is off, nobody can open LARIS.', ms: 'Komputer mesti sentiasa hidup. Jika dimatikan, tiada sesiapa boleh membuka LARIS.', zh: '电脑必须保持开机。关机后任何人都无法打开 LARIS。', ta: 'கணினி எப்போதும் இயங்க வேண்டும். அணைந்தால் யாரும் LARIS ஐத் திறக்க முடியாது.' },
  { en: 'You look after the computer itself: its power, its internet and its own updates.', ms: 'Anda menjaga komputer itu sendiri: bekalan kuasa, internet dan kemas kininya.', zh: '电脑本身由您维护：电源、网络和系统更新。', ta: 'கணினியை நீங்களே பராமரிக்க வேண்டும்: மின்சாரம், இணையம், அதன் புதுப்பிப்புகள்.' },
]
const ASK: Text[] = [
  { en: 'The name of the business', ms: 'Nama perniagaan', zh: '企业名称', ta: 'வணிகத்தின் பெயர்' },
  { en: "The owner's email (the licence key works only for it)", ms: 'E-mel pemilik (kunci lesen hanya berfungsi untuknya)', zh: '负责人的邮箱（许可证密钥仅对该邮箱有效）', ta: 'உரிமையாளரின் மின்னஞ்சல் (உரிம விசை அதற்கு மட்டுமே வேலை செய்யும்)' },
  { en: 'How many people will use it', ms: 'Berapa orang akan menggunakannya', zh: '使用人数', ta: 'எத்தனை பேர் பயன்படுத்துவார்கள்' },
  { en: 'Which edition, and whether the server has internet', ms: 'Edisi mana, dan sama ada pelayan ada internet', zh: '选择哪个版本，服务器是否联网', ta: 'எந்தப் பதிப்பு, சேவையகத்திற்கு இணையம் உண்டா' },
]
const PIC = { w: 1390, h: 994 }
// On a phone the picture is moved to the left past the window's green menu, so the part that matters is larger. Pressing it opens the whole picture.
const Pic = ({ name, alt }: { name: string; alt: string }) => {
  const src = `./shots/enterprise-${name}.webp`
  return (
    <a href={src} target="_blank" rel="noreferrer" aria-label={`${alt}. ${t(S.larger)}`} className="block cursor-zoom-in overflow-hidden rounded-xl border border-hairline bg-white max-sm:aspect-[4/3]">
      <img src={src} alt="" width={PIC.w} height={PIC.h} decoding="async" className="block h-auto w-full max-sm:-ml-[30%] max-sm:w-[130%] max-sm:max-w-none" />
    </a>
  )
}

export function Enterprise({ dark, setDark }: { dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang()
  const [care, setCare] = useState(0)
  useEffect(() => { document.title = 'LARIS Enterprise' }, [])
  const body = ASK.map(x => `${t(x, lang)}:\n`).join('\n')
  const cols: [Text, 'when' | 'need' | 'boot' | 'care'][] = [[S.cWhen, 'when'], [S.cNeed, 'need'], [S.cBoot, 'boot'], [S.cCare, 'care']]
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="enterprise" />
      <main id="main" tabIndex={-1} className="pub mx-auto w-full max-w-6xl px-4 py-12 outline-none md:py-16">
        <section className="grid items-center gap-x-12 gap-y-8 pt-2 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] lg:py-6">
          <div>
            <h1 className="text-balance text-4xl font-bold leading-[1.08] tracking-tight md:text-5xl">{t(S.h1, lang)}</h1>
            <p className="mt-5 max-w-xl text-md text-muted md:text-lg">{t(S.lead, lang)}</p>
            <div className="mt-7 flex flex-wrap items-start gap-3">
              <ContactUs subject="LARIS Enterprise" body={body} label={S.ask} />
              <a className="btn min-h-11" href="#/support/enterprise">{t(S.guides, lang)}</a>
            </div>
            <p className="mt-6 max-w-md text-sm text-muted">{t(S.ver, lang)}</p>
          </div>
          <figure>
            <div className="rounded-2xl shadow-[0_30px_60px_-34px_rgb(0_12_24/.7)]"><Pic name="health" alt={t(S.health, lang)} /></div>
            <figcaption className="mt-3 text-sm text-muted"><strong className="font-semibold text-ink">{t(S.health, lang)}.</strong> {t(S.real, lang)}.</figcaption>
          </figure>
        </section>

        <section aria-labelledby="edge" className="pub-band mt-10 p-6 md:mt-12 md:p-10">
          <h2 id="edge" className="max-w-2xl text-balance text-2xl font-bold md:text-3xl">{t(S.edgeH, lang)}</h2>
          <div className="mt-7 grid gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-0">
            <div className="lg:pr-10">
              <h3 className="text-md font-semibold text-[#7fe3ff]">{t(S.stayH, lang)}</h3>
              <ul className="mt-3 grid gap-3 text-md font-medium md:text-lg">{STAYS.map(x => <li key={x.en}>{t(x, lang)}</li>)}</ul>
            </div>
            {/* the dashed line is the edge of the customer's network: under the list on a phone, beside it on a wide screen */}
            <div className="border-t-2 border-dashed border-white/40 pt-7 lg:border-l-2 lg:border-t-0 lg:pl-10 lg:pt-0">
              <h3 className="text-md font-semibold text-[#7fe3ff]">{t(S.leaveH, lang)}</h3>
              <dl className="mt-3 grid gap-4 text-base">
                {LEAVES.map(([a, b]) => <div key={a.en} className="gap-5 sm:grid sm:grid-cols-[10.5rem_minmax(0,1fr)]"><dt className="font-semibold">{t(a, lang)}</dt><dd className="text-white/85">{t(b, lang)}</dd></div>)}
              </dl>
            </div>
          </div>
          <p className="mt-7"><a className="inline-flex min-h-11 items-center font-semibold underline underline-offset-4 hover:text-[#7fe3ff]" href="#/support/enterprise-licence-check">{t(S.edgeMore, lang)}</a></p>
        </section>

        <section aria-labelledby="ed" className="mt-14 md:mt-20">
          <h2 id="ed" className="text-2xl font-bold md:text-3xl">{t(S.edH, lang)}</h2>
          <p className="mt-3 max-w-2xl text-md text-muted">{t(S.edP, lang)}</p>
          {/* a table on a wide screen, one block per edition on a phone: the roles keep it a table for a screen reader either way */}
          <table role="table" className="pub-table mt-6">
            <thead role="rowgroup"><tr role="row"><th role="columnheader" scope="col">{t(S.cEd, lang)}</th>{cols.map(([h]) => <th role="columnheader" scope="col" key={h.en}>{t(h, lang)}</th>)}</tr></thead>
            <tbody role="rowgroup">
              {EDITIONS.map(e => (
                <tr role="row" key={e.name}>
                  <th role="rowheader" scope="row"><span className="block text-lg font-bold">{e.name}</span>
                    <a className="inline-flex min-h-11 items-center text-sm font-semibold underline underline-offset-4" href={`#/support/${e.guide}`} aria-label={`${t(S.steps, lang)}: ${e.name}`}>{t(S.steps, lang)}</a></th>
                  {cols.map(([h, k]) => <td role="cell" key={k}><span aria-hidden="true" className="pub-label">{t(h, lang)}</span>{t(e[k], lang)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section aria-labelledby="care" className="mt-14 grid gap-x-12 gap-y-5 md:mt-20 lg:grid-cols-[minmax(0,4fr)_minmax(0,7fr)] lg:grid-rows-[auto_1fr]">
          <h2 id="care" className="text-balance text-2xl font-bold md:text-3xl">{t(S.careH, lang)}</h2>
          <div className="order-1 lg:order-none lg:col-start-1">
            <div className="grid gap-2">
              {CARE.map((c, i) => (
                <button key={c.pic} type="button" aria-pressed={care === i} aria-controls="care-pic" onClick={() => setCare(i)} className="pub-pick">
                  <span className="block text-md font-semibold">{t(c.h, lang)}</span>
                  <span className="mt-1 block text-base">{t(c.p, lang)}</span>
                </button>
              ))}
            </div>
            <p className="mt-3"><a className="link inline-flex min-h-11 items-center" href="#/support/enterprise-commands">{t(S.careCmd, lang)}</a></p>
          </div>
          <figure id="care-pic" className="lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:pt-2">
            <Pic name={CARE[care].pic} alt={t(CARE[care].h, lang)} />
            <figcaption className="mt-3 text-sm text-muted">{t(CARE[care].h, lang)}. {t(S.real, lang)}.</figcaption>
          </figure>
        </section>

        <section aria-labelledby="ai" className="mt-14 grid gap-x-12 gap-y-5 border-t border-hairline pt-10 md:mt-20 lg:grid-cols-[minmax(0,4fr)_minmax(0,7fr)]">
          <div>
            <h2 id="ai" className="text-balance text-2xl font-bold">{t(S.aiH, lang)}</h2>
            <p className="mt-3 max-w-md text-base text-muted">{t(S.aiP, lang)}</p>
          </div>
          <dl className="grid content-start">
            {AI.map(([a, b]) => <div key={a.en} className="gap-6 border-b border-hairline py-4 first:pt-1 last:border-0 sm:grid sm:grid-cols-[13rem_minmax(0,1fr)]"><dt className="text-md font-semibold">{t(a, lang)}</dt><dd className="text-base text-muted">{t(b, lang)}</dd></div>)}
          </dl>
        </section>

        <section aria-labelledby="grace" className="mt-10 border-t border-hairline pt-10">
          <h2 id="grace" className="text-balance text-2xl font-bold">{t(S.graceH, lang)}</h2>
          <p className="mt-2 max-w-2xl text-base text-muted">{t(S.graceP, lang)}</p>
          {/* the first two bars are 7 days wide each, the last one has no end */}
          <ol className="mt-6 grid gap-5 md:grid-cols-[7fr_7fr_6fr] md:gap-1.5">
            {GRACE.map(g => <li key={g.h.en}><span aria-hidden className={`block h-3 rounded-sm ${g.bar}`} /><strong className="mt-3 block text-md font-semibold">{t(g.h, lang)}</strong><span className="block max-w-xs text-base text-muted">{t(g.p, lang)}</span></li>)}
          </ol>
        </section>

        <section className="mt-14 grid gap-10 md:mt-20 lg:grid-cols-2 lg:gap-12">
          <div aria-labelledby="know" role="group">
            <h2 id="know" className="text-balance text-2xl font-bold">{t(S.knowH, lang)}</h2>
            <ul className="mt-5 grid list-disc gap-3 pl-5 text-base marker:text-muted">{KNOW.map(x => <li key={x.en}>{t(x, lang)}</li>)}</ul>
          </div>
          <div aria-labelledby="ask" role="group" className="card p-6 md:p-8">
            <h2 id="ask" className="text-2xl font-bold">{t(S.askH, lang)}</h2>
            <p className="mt-3 text-base text-muted">{t(S.askP, lang)}</p>
            <h3 className="mt-5 text-base font-semibold">{t(S.askL, lang)}</h3>
            <ul className="mt-2 grid list-disc gap-1.5 pl-5 text-base marker:text-muted">{ASK.map(x => <li key={x.en}>{t(x, lang)}</li>)}</ul>
            <div className="mt-6"><ContactUs subject="LARIS Enterprise" body={body} label={S.ask} /></div>
          </div>
        </section>
      </main>
      <SiteFooter dark={dark} />
    </div>
  )
}
