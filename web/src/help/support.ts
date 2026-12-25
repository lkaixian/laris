import type { Text } from '../i18n'
import type { IconName } from '../icons'
import { ARTICLES } from './articles.ts'
import type { Article, Block } from './articles.ts'

/*
  The public Support centre (#/support, Support.tsx): the web app guides plus everything outside the web app: getting an account, the desktop app,
  the Android app, LARIS Enterprise and fixing problems. Same rule as articles.ts: only what LARIS really does, no em dash characters.
  English, Malay and Chinese; in Tamil these articles show in English and the page says so.
*/
type L3 = [en: string, ms: string, zh: string]
const T = ([en, ms, zh]: L3): Text => ({ en, ms, zh })
const p = (...a: L3): Block => ({ p: T(a) })
const note = (...a: L3): Block => ({ note: T(a) })
const warn = (...a: L3): Block => ({ note: T(a), warn: true })
const steps = (...s: L3[]): Block => ({ steps: s.map(T) })
const table = (head: L3[], ...rows: (L3 | string)[][]): Block => ({ table: { head: head.map(T), rows: rows.map(r => r.map(c => T(typeof c === 'string' ? [c, c, c] : c))) } })  // a plain string is the same in every language
const YES: L3 = ['Yes', 'Ya', '可以'], NO: L3 = ['No', 'Tidak', '不可以']
const art = (id: string, title: L3, summary: L3, body: Block[], related: string[], en: string, ms = '', zh = ''): Article => ({
  id, title: T(title), summary: T(summary), who: [], path: [], body, related, navKeys: [],
  keywords: { en: en.split('|'), ms: ms ? ms.split('|') : [], zh: zh ? zh.split('|') : [], ta: [] },
})

export const SUPPORT: Article[] = [
  // ---- getting started
  art('create-an-account', ['Create a business account', 'Cipta akaun perniagaan', '创建企业账户'],
    ['From your business name to the first sign-in.', 'Daripada nama perniagaan hingga log masuk pertama.', '从企业名称到第一次登录。'], [
      steps(
        ['On the sign-in page choose Create a business account.', 'Pada halaman log masuk pilih Cipta akaun perniagaan.', '在登录页选择"创建企业账户"。'],
        ['Type your business name and type of business, then press Check availability.', 'Taip nama dan jenis perniagaan, kemudian tekan Semak ketersediaan.', '输入企业名称和类型，然后检查名称是否可用。'],
        ['Type your name, email and a password of at least 10 characters. Very common passwords are refused.', 'Taip nama, e-mel dan kata laluan sekurang-kurangnya 10 aksara. Kata laluan yang terlalu biasa ditolak.', '输入姓名、邮箱和至少 10 个字符的密码。过于常见的密码会被拒绝。'],
        ['Type the 6-digit code we email you. It works for 10 minutes.', 'Taip kod 6 digit yang kami e-melkan. Ia sah selama 10 minit.', '输入我们发到邮箱的 6 位验证码，10 分钟内有效。'],
        ['Sign in. You are the owner of this business.', 'Log masuk. Anda ialah pemilik perniagaan ini.', '登录。您就是该企业的负责人。']),
      note('If your boss or a colleague already uses LARIS, do not create a second business. Ask the owner to invite you.', 'Jika bos atau rakan sekerja sudah menggunakan LARIS, jangan cipta perniagaan kedua. Minta pemilik menjemput anda.', '如果您的老板或同事已在使用 LARIS，请不要再创建企业，请负责人邀请您加入。'),
    ], ['first-things-to-set-up', 'email-code-missing', 'invite-your-team'], 'sign up|register|new account|create account|start', 'daftar|akaun baharu|mula', '注册|新账户|开始'),
  art('first-things-to-set-up', ['The first things to set up', 'Perkara pertama untuk disediakan', '首先要设置的内容'],
    ['Four steps, in this order, and you can send a real quote.', 'Empat langkah mengikut urutan ini, dan anda boleh menghantar sebut harga sebenar.', '按顺序完成四步，就可以发送真正的报价单。'], [
      steps(
        ['Business details: Settings, Business. The name, registration number, address and bank details appear on every quote.', 'Butiran perniagaan: Settings, Business. Nama, nombor pendaftaran, alamat dan butiran bank dipaparkan pada setiap sebut harga.', '企业资料：设置 > 企业。名称、注册号、地址和银行资料会显示在每张报价单上。'],
        ['Margin floor: Settings, Quotes. LARIS flags every quote that earns less than this.', 'Lantai margin: Settings, Quotes. LARIS menandakan setiap sebut harga yang untungnya kurang daripada ini.', '最低利润率：设置 > 报价。利润低于此值的报价单会被标记。'],
        ['Costs: upload a supplier quote, approve it and press Add prices to cost book. LARIS prices from these costs and your rules, never by guessing.', 'Kos: muat naik sebut harga pembekal, luluskan dan tekan Add prices to cost book. LARIS menetapkan harga daripada kos ini dan peraturan anda, bukan dengan meneka.', '成本：上传供应商报价单，批准后点击 Add prices to cost book。LARIS 按这些成本和您的规则定价，从不猜测。'],
        ['Customers: connect your own Telegram bot, so an enquiry in the chat becomes a draft quote you approve.', 'Pelanggan: sambungkan bot Telegram anda, supaya pertanyaan dalam sembang menjadi draf sebut harga untuk anda luluskan.', '客户：连接您自己的 Telegram 机器人，聊天中的询价会变成待您批准的报价草稿。']),
      note('No quote goes to a customer until you approve it, so it is safe to practise.', 'Tiada sebut harga dihantar kepada pelanggan sehingga anda meluluskannya, jadi selamat untuk berlatih.', '未经您批准，报价单不会发给客户，可以放心练习。'),
    ], ['how-a-quote-is-priced', 'connect-customer-bot', 'approve-send-export-quote'], 'setup|begin|first steps|onboarding|getting started', 'persediaan|langkah pertama|bermula', '设置|入门|第一步'),
  art('which-laris', ['Browser, desktop, phone or own server: which one?', 'Pelayar, desktop, telefon atau pelayan sendiri: yang mana?', '浏览器、桌面版、手机还是自己的服务器？'],
    ['What each one is for. They all use the same account and data.', 'Kegunaan setiap satu. Semuanya menggunakan akaun dan data yang sama.', '各自的用途。它们使用同一个账户和数据。'], [
      table([['Which', 'Yang mana', '类型'], ['Best for', 'Paling sesuai untuk', '适合'], ['To start', 'Untuk bermula', '如何开始']],
        [['LARIS Cloud, in your browser', 'LARIS Cloud, dalam pelayar', 'LARIS Cloud，用浏览器'], ['Everyone. It has every feature. Start here.', 'Semua orang. Ia mempunyai semua ciri. Mula di sini.', '所有人。功能最全，请从这里开始。'], ['Nothing to install. Works on a computer, tablet, iPhone or Android phone.', 'Tiada yang perlu dipasang. Berfungsi pada komputer, tablet, iPhone atau telefon Android.', '无需安装。电脑、平板、iPhone 和安卓手机都能用。']],
        [['LARIS Desktop (beta)', 'LARIS Desktop (beta)', 'LARIS Desktop 桌面版（测试版）'], ['People in LARIS all day. Opens fast, has keyboard shortcuts, keeps the last list on screen when the internet drops.', 'Mereka yang menggunakan LARIS sepanjang hari. Cepat dibuka, ada pintasan papan kekunci, mengekalkan senarai terakhir apabila internet terputus.', '整天使用 LARIS 的人。启动快，支持快捷键，断网时保留最后的列表。'], ['Install it on Windows or Linux.', 'Pasang pada Windows atau Linux.', '安装在 Windows 或 Linux 上。']],
        [['LARIS Mobile for Android (beta)', 'LARIS Mobile untuk Android (beta)', 'LARIS Mobile 安卓应用（测试版）'], ['Work away from the desk: customers, jobs, deliveries, payment slips, and approving sign-ins.', 'Kerja di luar meja: pelanggan, kerja, penghantaran, slip bayaran, dan meluluskan log masuk.', '外出工作：客户、工作、送货、付款单，以及批准登录。'], ['Install it on Android 11 or newer.', 'Pasang pada Android 11 atau lebih baharu.', '安装在 Android 11 或更高版本上。']],
        ['LARIS Enterprise', ['A business that wants its data, address and backups on its own computer.', 'Perniagaan yang mahu data, alamat dan sandaran pada komputer sendiri.', '希望把数据、网址和备份放在自己电脑上的企业。'], ['Run it on Windows or Linux with your own licence key.', 'Jalankan pada Windows atau Linux dengan kunci lesen anda sendiri.', '在 Windows 或 Linux 上运行，需要自己的许可证密钥。']]),
      p('The browser, desktop and Android apps use the same account and data, so you can switch at any time.', 'Pelayar, aplikasi desktop dan Android menggunakan akaun dan data yang sama, jadi anda boleh bertukar bila-bila masa.', '浏览器、桌面版和安卓应用使用同一个账户和数据，可随时切换。'),
    ], ['desktop-install', 'android-sign-in', 'enterprise-choose', 'laris-on-a-phone'], 'compare|versions|editions|app|difference|macos|iphone|tablet', 'banding|versi|aplikasi|beza', '比较|版本|应用|区别'),
  art('laris-on-a-phone', ['Use LARIS on a phone or tablet', 'Guna LARIS pada telefon atau tablet', '在手机或平板上使用 LARIS'],
    ['Open it in the browser and put it on your home screen.', 'Buka dalam pelayar dan letakkan pada skrin utama.', '在浏览器中打开，并添加到主屏幕。'], [
      steps(
        ['Open the LARIS address in Chrome (Android) or Safari (iPhone and iPad) and sign in.', 'Buka alamat LARIS dalam Chrome (Android) atau Safari (iPhone dan iPad) dan log masuk.', '用 Chrome（安卓）或 Safari（iPhone、iPad）打开 LARIS 网址并登录。'],
        ['Android: open the browser menu and choose Add to Home screen. iPhone: press Share, then Add to Home Screen.', 'Android: buka menu pelayar dan pilih Add to Home screen. iPhone: tekan Share, kemudian Add to Home Screen.', '安卓：打开浏览器菜单，选择"添加到主屏幕"。iPhone：点"分享"，再点"添加到主屏幕"。'],
        ['The menu button at the top opens the pages that a computer shows on the left.', 'Butang menu di atas membuka halaman yang dipaparkan di sebelah kiri pada komputer.', '顶部的菜单按钮会打开电脑上显示在左侧的页面。']),
      note('There is no iPhone app. The browser has every feature.', 'Tiada aplikasi iPhone. Pelayar mempunyai semua ciri.', '没有 iPhone 应用。浏览器具备全部功能。'),
    ], ['which-laris', 'android-pair'], 'mobile|phone|tablet|iphone|ipad|android|home screen', 'telefon|tablet|skrin utama', '手机|平板|主屏幕'),
  art('invite-your-team', ['Invite your team', 'Jemput pasukan anda', '邀请您的团队'],
    ['Each person gets their own sign-in. Staff never see cost or margin.', 'Setiap orang mendapat log masuk sendiri. Staf tidak pernah melihat kos atau margin.', '每个人都有自己的登录账户。员工看不到成本或利润。'], [
      steps(
        ['Owner: open Team and press Invite person.', 'Pemilik: buka Team dan tekan Invite person.', '负责人：打开"团队"，点击"邀请成员"。'],
        ['By email: type the address and choose a role. The person gets a link and picks their own username and password.', 'Melalui e-mel: taip alamat dan pilih peranan. Orang itu menerima pautan dan memilih nama pengguna serta kata laluan sendiri.', '通过邮箱：输入地址并选择角色。对方会收到链接，自行设置用户名和密码。'],
        ['With a password: for someone without email. You set the first password and tell them in person.', 'Dengan kata laluan: untuk orang tanpa e-mel. Anda tetapkan kata laluan pertama dan beritahu mereka sendiri.', '使用密码：适合没有邮箱的人。您设置初始密码并当面告知。'],
        ['When someone leaves, choose Deactivate. Their session ends at once.', 'Apabila seseorang berhenti, pilih Deactivate. Sesi mereka tamat serta-merta.', '有人离职时，选择"停用"，其会话会立即结束。']),
      note('Your plan sets how many people can join. Licence shows how many seats are used.', 'Pelan anda menetapkan bilangan orang yang boleh menyertai. Licence menunjukkan tempat yang digunakan.', '可加入的人数由套餐决定，"许可证"页面会显示已用席位。'),
    ], ['roles-and-hidden-costs', 'plans-and-limits'], 'invite|staff|user|seat|role|employee|add person|deactivate', 'jemput|staf|pengguna|tempat|peranan', '邀请|员工|用户|席位|角色'),
  art('language-and-look', ['Change the language, theme and background', 'Tukar bahasa, tema dan latar belakang', '更改语言、主题和背景'],
    ['Four languages, light or dark, and calmer visuals if you need them.', 'Empat bahasa, cerah atau gelap, dan paparan lebih tenang jika perlu.', '四种语言、浅色或深色，还可选择更简洁的视觉效果。'], [
      steps(
        ['Press your avatar at the top right and choose English, Bahasa Melayu, 中文 or தமிழ்.', 'Tekan avatar di kanan atas dan pilih English, Bahasa Melayu, 中文 atau தமிழ்.', '点击右上角头像，选择 English、Bahasa Melayu、中文或 தமிழ்。'],
        ['The moon or sun button switches between dark and light.', 'Butang bulan atau matahari menukar antara gelap dan cerah.', '月亮或太阳按钮可切换深色与浅色。'],
        ['The palette button opens Background and glass. Owners also find Reduce transparency and Lite visuals under Settings: they make pages plainer and faster.', 'Butang palet membuka Background and glass. Pemilik juga boleh menghidupkan Reduce transparency dan Lite visuals di Settings: halaman menjadi lebih ringkas dan pantas.', '调色板按钮可打开背景设置。负责人还可在设置中开启"减少透明效果"和"精简视觉效果"，让页面更简洁、更快。']),
      note('The choice is kept in this browser only. Messages from the server and AI answers can still be in English.', 'Pilihan disimpan dalam pelayar ini sahaja. Mesej pelayan dan jawapan AI mungkin masih dalam bahasa Inggeris.', '选择只保存在此浏览器中。服务器消息和 AI 回答可能仍为英文。'),
    ], ['keyboard-shortcuts', 'take-the-tour'], 'language|malay|chinese|tamil|dark mode|theme|background|slow', 'bahasa|tema|gelap|latar', '语言|深色|主题|背景'),

  // ---- signing in and security
  art('two-step-sign-in', ['Turn on two-step sign-in', 'Hidupkan log masuk dua langkah', '开启两步登录'],
    ['A second proof after the password. Three ways, use one.', 'Bukti kedua selepas kata laluan. Tiga cara, guna satu.', '输入密码后再验证一次。三种方式任选一种。'], [
      p('Open your avatar, then Account, then Two-step sign-in. Only one way can be on at a time.', 'Buka avatar anda, kemudian Account, kemudian Two-step sign-in. Hanya satu cara boleh dihidupkan pada satu masa.', '点击头像 > 账户 > 两步登录。同一时间只能开启一种方式。'),
      steps(
        ['Authenticator app (Google Authenticator, Microsoft Authenticator and others): scan the picture, type the 6-digit code.', 'Aplikasi pengesah (Google Authenticator, Microsoft Authenticator dan lain-lain): imbas gambar, taip kod 6 digit.', '身份验证器应用（Google、Microsoft 等）：扫描图片，输入 6 位代码。'],
        ['LARIS app for Android: the sign-in screen shows a number, you type it on the phone and confirm with your fingerprint or screen lock.', 'Aplikasi LARIS untuk Android: skrin log masuk memaparkan nombor, anda taip nombor itu pada telefon dan sahkan dengan cap jari atau kunci skrin.', 'LARIS 安卓应用：登录屏幕显示一个数字，您在手机上输入它，并用指纹或屏幕锁确认。'],
        ['Code by e-mail: each sign-in sends a 6-digit code that works once, for 10 minutes. The other two are safer, because whoever can read your mailbox can read the code.', 'Kod melalui e-mel: setiap log masuk menghantar kod 6 digit yang sah sekali, selama 10 minit. Dua cara lain lebih selamat, kerana sesiapa yang boleh membaca e-mel anda boleh membaca kod itu.', '邮箱验证码：每次登录发送一个 6 位代码，10 分钟内可用一次。另外两种更安全，因为能看到您邮箱的人也能看到代码。']),
      p('All three give you 8 recovery codes when you switch them on. Save them somewhere other than your phone: each signs you in once if the phone or mailbox is gone, and they are shown only then. You can make new ones on the same page.', 'Ketiga-tiga cara memberikan 8 kod pemulihan apabila dihidupkan. Simpan di tempat lain selain telefon: setiap satu membolehkan anda log masuk sekali jika telefon atau e-mel hilang, dan hanya dipaparkan ketika itu. Anda boleh membuat kod baharu di halaman yang sama.', '三种方式在开启时都会给您 8 个恢复码。请存放在手机以外的地方：手机或邮箱丢失时，每个可登录一次，且只显示这一次。可在同一页面生成新的恢复码。'),
      note('Text messages (SMS) are not offered.', 'Mesej teks (SMS) tidak ditawarkan.', '不提供短信验证码。'),
    ], ['android-pair', 'lost-phone', 'account-and-password'], '2fa|two factor|two step|authenticator|otp|code|security|recovery code', '2fa|dua langkah|pengesah|kod|keselamatan', '两步|双重验证|验证器|代码|安全'),
  art('passkeys', ['Sign in with a passkey', 'Log masuk dengan kunci laluan', '使用通行密钥登录'],
    ['Your fingerprint, face or screen lock instead of a password.', 'Cap jari, wajah atau kunci skrin anda, bukan kata laluan.', '用指纹、面容或屏幕锁代替密码。'], [
      steps(
        ['Sign in with your password on the device you want to use, then open Account and find Passkeys.', 'Log masuk dengan kata laluan pada peranti yang ingin digunakan, kemudian buka Account dan cari Kunci laluan.', '在要使用的设备上用密码登录，然后打开"账户"，找到"通行密钥"。'],
        ['Type your password, give the passkey a name and press Add a passkey. Your device asks for your fingerprint, face or screen lock.', 'Taip kata laluan, beri nama kepada kunci laluan dan tekan Tambah kunci laluan. Peranti meminta cap jari, wajah atau kunci skrin anda.', '输入密码，为通行密钥命名，然后点击"添加通行密钥"。设备会要求您验证指纹、面容或屏幕锁。'],
        ['Next time press Sign in with a passkey. No password and no code.', 'Kali seterusnya tekan Log masuk dengan kunci laluan. Tanpa kata laluan dan tanpa kod.', '下次点击"使用通行密钥登录"即可，无需密码和验证码。']),
      p('It works in the browser on Android, iPhone and computers. Phones and password managers often copy a passkey to your other devices. Where it is not copied, add one on each device.', 'Ia berfungsi dalam pelayar di Android, iPhone dan komputer. Telefon dan pengurus kata laluan sering menyalin kunci laluan ke peranti anda yang lain. Jika tidak disalin, tambah satu pada setiap peranti.', '可在安卓、iPhone 和电脑的浏览器中使用。手机和密码管理器通常会把通行密钥同步到您的其他设备；若没有同步，请在每台设备上各添加一个。'),
      p('Keep your password too. The desktop app still signs in with it.', 'Simpan juga kata laluan anda. Aplikasi desktop masih menggunakannya untuk log masuk.', '请同时保留密码，桌面版仍用密码登录。'),
      note('Lost a device? Remove its passkey under Account, Passkeys. If you change your password while two-step sign-in is off, all passkeys are removed and you add them again.', 'Peranti hilang? Buang kunci laluannya di Account, Kunci laluan. Jika anda menukar kata laluan ketika log masuk dua langkah dimatikan, semua kunci laluan dibuang dan anda perlu menambahnya semula.', '设备丢失？请在"账户 > 通行密钥"中移除它。如果在未开启两步登录时更改密码，所有通行密钥都会被移除，需要重新添加。'),
    ], ['two-step-sign-in', 'lost-phone'], 'passkey|fingerprint|face id|windows hello|screen lock|passwordless|webauthn', 'kunci laluan|cap jari|wajah|tanpa kata laluan', '通行密钥|指纹|面容|无密码'),
  art('lost-phone', ['I lost my phone and cannot sign in', 'Telefon saya hilang dan saya tidak dapat log masuk', '手机丢失，无法登录'],
    ['Recovery codes first, then your owner, then us.', 'Kod pemulihan dahulu, kemudian pemilik, kemudian kami.', '先用恢复码，再找负责人，最后联系我们。'], [
      steps(
        ['Type one of your recovery codes where the sign-in asks for a code. If it waits for the LARIS app instead, press No phone? Use a recovery code.', 'Taip satu kod pemulihan di tempat log masuk meminta kod. Jika ia menunggu aplikasi LARIS, tekan No phone? Use a recovery code.', '在登录要求验证码时输入一个恢复码。如果页面在等待 LARIS 应用，请点击“手机不在身边？使用恢复码”。'],
        ['Staff without a recovery code: ask the owner. In the desktop app, under Team, the owner chooses Reset two-step sign-in for you. Then sign in with your password and set it up again.', 'Staf tanpa kod pemulihan: minta pemilik. Dalam aplikasi desktop, di bawah Team, pemilik memilih Reset two-step sign-in untuk anda. Kemudian log masuk dengan kata laluan dan sediakannya semula.', '没有恢复码的员工：请负责人在桌面版的"团队"中为您选择 Reset two-step sign-in，然后用密码登录并重新设置。'],
        ['Owner without a recovery code: write to us from the email address of your account. We ask questions to be sure it is you, then start a reset. You get an email at once, and 48 hours later your password alone signs you in. The wait gives the real owner time to stop it. On your own Enterprise server, the person who runs the server uses reset-owner instead.', 'Pemilik tanpa kod pemulihan: tulis kepada kami dari alamat e-mel akaun anda. Kami bertanya untuk memastikan itu anda, kemudian memulakan tetapan semula. Anda menerima e-mel serta-merta, dan 48 jam kemudian kata laluan sahaja membolehkan anda masuk. Tempoh menunggu memberi masa kepada pemilik sebenar untuk menghentikannya. Pada pelayan Enterprise sendiri, orang yang mengurus pelayan menggunakan reset-owner.', '没有恢复码的负责人：请用账户邮箱写信给我们。我们会提问以确认身份，然后开始重置。您会立即收到邮件，48 小时后仅凭密码即可登录。等待时间让真正的负责人有机会停止。使用自己的 Enterprise 服务器时，由管理服务器的人使用 reset-owner。'],
        ['Once you are in: Account, Devices and sessions, sign out what you do not recognise, and remove the lost phone under Two-step sign-in.', 'Selepas masuk: Account, Devices and sessions, log keluar peranti yang tidak dikenali, dan buang telefon yang hilang di bawah Two-step sign-in.', '登录后：在账户 > 设备与会话中退出不认识的设备，并在两步登录中移除丢失的手机。']),
    ], ['two-step-sign-in', 'android-change-phone'], 'lost phone|locked out|stolen|recovery|cannot sign in|reset 2fa', 'telefon hilang|terkunci|dicuri|pemulihan', '手机丢失|锁定|被盗|恢复'),
  art('sign-in-problems', ['Forgot password, or sign-in does not work', 'Lupa kata laluan, atau tidak dapat log masuk', '忘记密码或无法登录'],
    ['The usual reasons and what to do.', 'Sebab biasa dan apa yang perlu dibuat.', '常见原因与处理方法。'], [
      steps(
        ['Forgot the password: press Forgot password? on the sign-in page. We email a 6-digit code, and you choose a new password.', 'Lupa kata laluan: tekan Forgot password? pada halaman log masuk. Kami e-melkan kod 6 digit dan anda pilih kata laluan baharu.', '忘记密码：在登录页点击"忘记密码？"。我们会发送 6 位验证码，您再设置新密码。'],
        ['No email on the account: the owner sets a new password for you under Team.', 'Akaun tanpa e-mel: pemilik menetapkan kata laluan baharu untuk anda di bawah Team.', '账户没有邮箱：由负责人在"团队"中为您设置新密码。'],
        ['Too many attempts: wait a minute, then try again. Check that Caps Lock is off.', 'Terlalu banyak cubaan: tunggu seminit, kemudian cuba lagi. Pastikan Caps Lock dimatikan.', '尝试次数过多：等一分钟再试，并确认大写锁定已关闭。'],
        ['Asked to choose a business: your email belongs to more than one. Pick the one you want.', 'Diminta memilih perniagaan: e-mel anda digunakan oleh lebih daripada satu. Pilih yang anda mahu.', '要求选择企业：您的邮箱属于多个企业，请选择要进入的那个。']),
      note('The website signs you out after 25 minutes without the mouse or keyboard, and every device after 12 hours. That is normal; an Enterprise server can use another time than 12 hours.', 'Laman web melog keluar anda selepas 25 minit tanpa tetikus atau papan kekunci, dan setiap peranti selepas 12 jam. Itu normal; pelayan Enterprise boleh menggunakan tempoh selain 12 jam.', '网站在 25 分钟无操作后会自动退出，所有设备在 12 小时后退出，这是正常的。Enterprise 服务器可将 12 小时改为其他时长。'),
    ], ['email-code-missing', 'lost-phone', 'google-sign-in'], 'forgot password|cannot log in|wrong password|signed out|session|too many attempts', 'lupa kata laluan|tidak dapat log masuk|sesi', '忘记密码|无法登录|会话|退出'),
  art('google-sign-in', ['Sign in with Google', 'Log masuk dengan Google', '使用 Google 登录'],
    ['Link your Google account once, then sign in with it.', 'Pautkan akaun Google sekali, kemudian log masuk dengannya.', '绑定一次 Google 账户，之后即可用它登录。'], [
      steps(
        ['Sign in with your password. Open Account, Sign in with Google, Link a Google account.', 'Log masuk dengan kata laluan. Buka Account, Sign in with Google, Link a Google account.', '先用密码登录。打开账户 > 使用 Google 登录 > 绑定 Google 账户。'],
        ['Next time, press Sign in with Google on the website or in the desktop app.', 'Lain kali, tekan Sign in with Google di laman web atau aplikasi desktop.', '下次在网站或桌面版点击"使用 Google 登录"。']),
      note('A grey Google button means this LARIS server has not switched it on. Use your password. Two-step sign-in, if on, is still asked for.', 'Butang Google kelabu bermaksud pelayan LARIS ini belum menghidupkannya. Guna kata laluan. Log masuk dua langkah, jika dihidupkan, masih diminta.', 'Google 按钮呈灰色表示此 LARIS 服务器未启用该功能，请使用密码。若已开启两步登录，仍需验证。'),
    ], ['two-step-sign-in', 'sign-in-problems'], 'google|gmail|oauth|sso|grey button', 'google|butang kelabu', 'google|谷歌|灰色按钮'),

  // ---- invoices: one warning only. Write the steps when MyInvois is officially on (src/api/einvoice.py, needs MYINVOIS_CLIENT_ID on the server).
  art('invoices-and-myinvois', ['Invoices and e-Invoice (LHDN MyInvois)', 'Invois dan e-Invois (MyInvois LHDN)', '发票与电子发票（LHDN MyInvois）'],
    ['Sending e-invoices to LHDN is not officially available in LARIS yet.', 'Penghantaran e-invois ke LHDN belum tersedia secara rasmi dalam LARIS.', 'LARIS 尚未正式支持向 LHDN 发送电子发票。'], [
      warn('LARIS does not officially support LHDN MyInvois yet. There are no steps or problem guides for it here until it does. Do not rely on LARIS to file an e-invoice with LHDN.', 'LARIS belum menyokong MyInvois LHDN secara rasmi. Langkah dan panduan masalah belum ada di sini sehingga ia disokong. Jangan bergantung pada LARIS untuk memfailkan e-invois dengan LHDN.', 'LARIS 尚未正式支持 LHDN MyInvois。在正式支持之前，这里没有相关步骤或问题指南。请勿依赖 LARIS 向 LHDN 提交电子发票。'),
      p('An invoice you issue from an order in LARIS is an ordinary invoice for your customer. It is not an e-invoice validated by LHDN. If you must send e-invoices now, use LHDN\'s own MyInvois portal or ask your tax agent.', 'Invois yang anda keluarkan daripada pesanan dalam LARIS ialah invois biasa untuk pelanggan anda. Ia bukan e-invois yang disahkan oleh LHDN. Jika anda perlu menghantar e-invois sekarang, guna portal MyInvois LHDN atau tanya ejen cukai anda.', '您在 LARIS 中从订单开出的发票是给客户的普通发票，不是经 LHDN 验证的电子发票。如果现在必须提交电子发票，请使用 LHDN 的 MyInvois 门户或咨询您的税务代理。'),
    ], ['jobs-board', 'report-a-problem'], 'invoice|e-invoice|einvoice|myinvois|lhdn|tax invoice|consolidated|tin', 'invois|e-invois|cukai|lhdn', '发票|电子发票|税务|lhdn'),

  art('take-deposits-billplz', ['Take deposits online with Billplz', 'Terima deposit dalam talian dengan Billplz', '用 Billplz 在线收订金'],
    ['Your customer pays by online banking and LARIS records it.', 'Pelanggan membayar melalui perbankan dalam talian dan LARIS merekodkannya.', '客户用网上银行付款，LARIS 自动记录。'], [
      p('You need your own Billplz account. The money goes to your account; LARIS never holds it. Billplz charges its own fee for each payment.', 'Anda memerlukan akaun Billplz sendiri. Wang masuk ke akaun anda; LARIS tidak pernah memegangnya. Billplz mengenakan yurannya sendiri bagi setiap bayaran.', '您需要自己的 Billplz 账户。款项直接进入您的账户，LARIS 不经手。Billplz 会就每笔付款收取自己的费用。'),
      steps(
        ['In Billplz, open Settings, Keys & Integration. Copy the API secret key and the X Signature key, and turn on X Signature Callback.', 'Di Billplz, buka Settings, Keys & Integration. Salin API secret key dan X Signature key, dan hidupkan X Signature Callback.', '在 Billplz 打开 Settings、Keys & Integration，复制 API secret key 和 X Signature key，并开启 X Signature Callback。'],
        ['In LARIS, open Settings, Getting paid, Customer deposits (Billplz). Paste both keys and press Save and test.', 'Di LARIS, buka Tetapan, Terima bayaran, Deposit pelanggan (Billplz). Tampal kedua-dua kunci dan tekan Simpan dan uji.', '在 LARIS 打开 设置、收款、客户订金（Billplz），粘贴两个密钥，点击"保存并测试"。'],
        ['Pay one small deposit yourself first and check that the order shows it as paid.', 'Bayar satu deposit kecil sendiri dahulu dan pastikan pesanan menunjukkannya sebagai dibayar.', '先自己付一笔小额订金，确认订单显示已付款。']),
      note('To give a deposit back, refund it from your bank. Neither Billplz nor LARIS has a refund button.', 'Untuk memulangkan deposit, buat bayaran balik dari bank anda. Billplz dan LARIS tiada butang bayaran balik.', '如需退还订金，请从您的银行转账。Billplz 和 LARIS 都没有退款按钮。'),
    ], ['get-paid-by-qr', 'jobs-board'], 'billplz|fpx|deposit|online banking|payment link|pay online|refund', 'billplz|fpx|deposit|perbankan|pautan bayaran|bayaran balik', 'billplz|fpx|订金|网上银行|付款链接|退款'),

  // ---- plans
  art('pay-your-plan', ['Pay, change or cancel your LARIS plan', 'Bayar, tukar atau batalkan pelan LARIS anda', '支付、更改或取消您的 LARIS 套餐'],
    ['When the bill comes and what happens if it is not paid.', 'Bila bil tiba dan apa berlaku jika tidak dibayar.', '账单何时发出，以及未付款会怎样。'], [
      steps(
        ['Open Licence, then Choose a plan or Change plan. The price for today shows before you pay.', 'Buka Licence, kemudian Pilih pelan atau Tukar pelan. Harga hari ini ditunjukkan sebelum anda membayar.', '打开"许可证"，点击选择套餐或更改套餐。付款前会显示今天的价格。'],
        ['Press Pay and approve it in your bank. LARIS opens by itself; there is no key to paste.', 'Tekan Bayar dan luluskan di bank anda. LARIS dibuka sendiri; tiada kunci untuk ditampal.', '点击支付并在银行确认。LARIS 会自动开通，无需粘贴密钥。']),
      p('The next bill comes by email 7 days before a month ends, or 14 days before a year ends. Nothing is taken automatically.', 'Bil seterusnya tiba melalui e-mel 7 hari sebelum bulan tamat, atau 14 hari sebelum tahun tamat. Tiada apa ditolak secara automatik.', '下一张账单会在月付到期前 7 天、年付到期前 14 天通过电邮发送。不会自动扣款。'),
      p('Not paid by the last day: everything works for 7 more days. After that you can read and download everything, but not add or change. Pay, and it opens again.', 'Tidak dibayar pada hari terakhir: semuanya berfungsi 7 hari lagi. Selepas itu anda boleh membaca dan memuat turun semuanya, tetapi tidak boleh menambah atau mengubah. Bayar, dan ia dibuka semula.', '到期日仍未付款：一切功能再保留 7 天。之后仍可查看和下载所有内容，但不能新增或修改。付款后即恢复。'),
      p('A bigger plan costs the difference for the days left. A smaller plan starts at the next bill. If you cancel, LARIS works until the end of what you paid for.', 'Pelan lebih besar dikenakan beza harga untuk hari yang tinggal. Pelan lebih kecil bermula pada bil seterusnya. Jika anda batalkan, LARIS berfungsi hingga tempoh berbayar tamat.', '升级只需付剩余天数的差价。降级从下一张账单开始。取消后可使用至已付费期限结束。'),
      note('Your bank took the money but the bill still shows: press I have paid, check now. Do not pay twice.', 'Bank telah menolak wang tetapi bil masih ada: tekan Saya sudah bayar, semak sekarang. Jangan bayar dua kali.', '银行已扣款但账单仍显示：点击"我已付款，立即检查"。请勿重复付款。'),
    ], ['plans-and-limits', 'licence', 'changes-not-saved'], 'pay|bill|renew|overdue|cancel plan|change plan|upgrade|downgrade|add-on|monthly|yearly|subscription|fpx', 'bayar|bil|tertunggak|batalkan|tukar pelan|naik taraf|bulanan|tahunan|langganan', '付款|账单|逾期|取消|更改套餐|升级|降级|月付|年付|续费'),
  art('plans-and-limits', ['Plans, seats and monthly limits', 'Pelan, tempat dan had bulanan', '套餐、席位与每月限额'],
    ['What a plan sets and what happens when you reach a limit.', 'Apa yang ditetapkan oleh pelan dan apa berlaku apabila anda mencapai had.', '套餐决定什么，以及达到限额时会怎样。'], [
      p('A plan sets how many people can sign in and what you can use each month. Prices are on the Pricing page.', 'Pelan menetapkan bilangan orang yang boleh log masuk dan apa yang boleh digunakan setiap bulan. Harga ada di halaman Harga.', '套餐决定可登录的人数以及每月的用量。价格请看价格页。'),
      table([['Plan', 'Pelan', '套餐'], ['Seats', 'Tempat', '席位'], ['Quotes a month', 'Sebut harga sebulan', '每月报价'], ['AI requests a month', 'Permintaan AI sebulan', '每月 AI 请求'], ['Photo readings a month', 'Bacaan gambar sebulan', '每月图片识别'], ['Storage', 'Storan', '存储空间']],  // checked against src/license.py in tests/test_license_admin.py
        ['Free', '1', '20', '100', '5', '100 MB'],
        ['Lite', '3', ['No limit', 'Tiada had', '不限'], '800', '30', '1 GB'],
        ['Standard', '10', ['No limit', 'Tiada had', '不限'], '3,000', '150', '3 GB'],
        ['Pro', '25', ['No limit', 'Tiada had', '不限'], '10,000', '500', '5 GB']),
      p('Advanced, Database and storage shows how much space you use.', 'Advanced, Pangkalan data dan storan menunjukkan ruang yang anda guna.', '"高级 > 数据库与存储"显示已用空间。'),
      p('Open Licence to see your plan, expiry and seats. To change plan, press Change plan there. If you only see Request a licence, send the request and we email you a key to paste.', 'Buka Licence untuk melihat pelan, tarikh luput dan tempat. Untuk menukar pelan, tekan Tukar pelan di situ. Jika anda hanya nampak Request a licence, hantar permohonan dan kami e-melkan kunci untuk ditampal.', '打开"许可证"查看套餐、到期日和席位。要更换套餐，点击其中的更改套餐。如果只看到申请许可证，请提交申请，我们会把密钥发到邮箱，粘贴即可。'),
      note('A licence that ended makes LARIS read-only. Everything you saved stays and can still be opened.', 'Lesen yang tamat menjadikan LARIS baca sahaja. Semua yang anda simpan kekal dan masih boleh dibuka.', '许可证到期后 LARIS 变为只读。已保存的内容都会保留并可查看。'),
    ], ['pay-your-plan', 'licence', 'invite-your-team'], 'plan|price|cost|how much|upgrade|seat|limit|free|billing|cancel|subscription|quota|ai limit|storage|disk space|database size', 'pelan|harga|naik taraf|tempat|had|percuma', '套餐|价格|升级|席位|限额|免费'),

  // ---- desktop app
  art('desktop-install', ['Install the desktop app', 'Pasang aplikasi desktop', '安装桌面版'],
    ['Windows 10 or 11, or Linux, 64-bit Intel or AMD.', 'Windows 10 atau 11, atau Linux, Intel atau AMD 64-bit.', 'Windows 10 或 11，或 Linux，64 位 Intel 或 AMD。'], [
      steps(
        ['Open Downloads on this website.', 'Buka Muat turun di laman web ini.', '打开本网站的"下载"页面。'],
        ['Windows: run LARIS-Setup.exe. It installs for you only, without an administrator password, and adds LARIS to the Start menu. The .zip holds a copy that runs without installing.', 'Windows: jalankan LARIS-Setup.exe. Ia dipasang untuk anda sahaja, tanpa kata laluan pentadbir, dan menambah LARIS ke menu Start. Fail .zip mengandungi salinan yang berjalan tanpa dipasang.', 'Windows：运行 LARIS-Setup.exe。只为您本人安装，无需管理员密码，并添加到开始菜单。.zip 内是免安装版本。'],
        ['Linux: unpack the .tar.gz and run ./laris-desktop. It needs GTK 3 and OpenSSL 3 (Debian and Ubuntu: sudo apt install libgtk-3-0 libssl3).', 'Linux: nyahmampat .tar.gz dan jalankan ./laris-desktop. Ia memerlukan GTK 3 dan OpenSSL 3 (Debian dan Ubuntu: sudo apt install libgtk-3-0 libssl3).', 'Linux：解压 .tar.gz 并运行 ./laris-desktop。需要 GTK 3 和 OpenSSL 3（Debian、Ubuntu：sudo apt install libgtk-3-0 libssl3）。'],
        ['Sign in with the same account as on the website.', 'Log masuk dengan akaun yang sama seperti di laman web.', '使用与网站相同的账户登录。']),
      note('There is no version for macOS or ARM computers. Use the browser there.', 'Tiada versi untuk macOS atau komputer ARM. Guna pelayar.', '没有 macOS 或 ARM 电脑版本，请使用浏览器。'),
    ], ['windows-warning', 'desktop-first-steps', 'desktop-own-server'], 'download|install|windows|linux|setup|exe|desktop', 'muat turun|pasang|desktop', '下载|安装|桌面'),
  art('desktop-first-steps', ['Find your way in the desktop app', 'Kenali aplikasi desktop', '熟悉桌面版'],
    ['The menu, shortcuts, bookmarks and themes.', 'Menu, pintasan, penanda halaman dan tema.', '菜单、快捷键、书签和主题。'], [
      p('The first screen asks what you want to do and lists what needs attention. Every other screen is in the menu on the left.', 'Skrin pertama bertanya apa yang anda mahu buat dan menyenaraikan perkara yang perlu perhatian. Skrin lain ada dalam menu di kiri.', '首页询问您要做什么，并列出需要处理的事项。其他页面都在左侧菜单中。'),
      steps(
        ['Ctrl+K finds a screen, Ctrl+Shift+P opens commands, Ctrl+B shows or hides the menu, F5 refreshes, Ctrl+comma opens Settings. Change them under Settings, this computer, Keyboard.', 'Ctrl+K mencari skrin, Ctrl+Shift+P membuka arahan, Ctrl+B memaparkan atau menyembunyikan menu, F5 menyegar semula, Ctrl+koma membuka Settings. Tukar di Settings, this computer, Keyboard.', 'Ctrl+K 查找页面，Ctrl+Shift+P 打开命令，Ctrl+B 显示或隐藏菜单，F5 刷新，Ctrl+逗号打开设置。可在设置的键盘部分更改。'],
        ['The star beside a page title bookmarks it. Up to five sit at the top of the menu.', 'Bintang di sebelah tajuk halaman menandakannya. Hingga lima berada di atas menu.', '页面标题旁的星号可添加书签，最多五个显示在菜单顶部。'],
        ['Ctrl with plus or minus changes the size of everything. Themes: Light, Dark, High contrast.', 'Ctrl dengan tambah atau tolak menukar saiz semua paparan. Tema: Light, Dark, High contrast.', 'Ctrl 加加号或减号可缩放界面。主题：浅色、深色、高对比度。'],
        ['Language is English, Malay or (from version 0.3) Chinese, on the sign-in screen or in Settings.', 'Bahasa ialah Inggeris, Melayu atau (dari versi 0.3) Cina, pada skrin log masuk atau dalam Settings.', '语言可选英文、马来文或中文（0.3 版起），在登录页或设置中更改。']),
    ], ['desktop-lock-and-offline', 'desktop-or-browser'], 'shortcut|keyboard|bookmark|theme|zoom|menu|high contrast', 'pintasan|papan kekunci|penanda|tema', '快捷键|键盘|书签|主题|缩放'),
  art('desktop-lock-and-offline', ['Lock screen, staying signed in and working offline', 'Skrin kunci, kekal log masuk dan luar talian', '锁屏、保持登录与离线'],
    ['What the desktop app does when you walk away or the internet drops.', 'Apa yang dibuat aplikasi desktop apabila anda beredar atau internet terputus.', '您离开或断网时桌面版的行为。'], [
      p('Lock screen (from version 0.3): after 15 minutes without the mouse or keyboard the screen hides until you type your password. Choose 5, 15, 30 minutes or never under Settings, General.', 'Skrin kunci (dari versi 0.3): selepas 15 minit tanpa tetikus atau papan kekunci, skrin disembunyikan sehingga anda menaip kata laluan. Pilih 5, 15, 30 minit atau tidak pernah di Settings, General.', '锁屏（0.3 版起）：15 分钟无操作后隐藏屏幕，输入密码才能继续。可在设置 > 常规中选择 5、15、30 分钟或从不。'),
      p('Keep me signed in: the next start goes straight in, until the 12 hours of the session are over. Your password is never stored, only an encrypted session.', 'Kekal log masuk: permulaan seterusnya terus masuk, sehingga sesi 12 jam tamat. Kata laluan tidak pernah disimpan, hanya sesi yang disulitkan.', '保持登录：在 12 小时会话结束前，下次启动可直接进入。从不保存密码，只保存加密的会话。'),
      p('Offline: the last list stays on screen under a banner that says how old it is. You cannot save changes until the connection is back; the app tries again by itself.', 'Luar talian: senarai terakhir kekal di skrin di bawah sepanduk yang menyatakan usianya. Anda tidak boleh menyimpan perubahan sehingga sambungan pulih; aplikasi mencuba semula sendiri.', '离线：保留最后的列表，并在横幅上注明时间。恢复连接前不能保存更改；应用会自动重试。'),
    ], ['cannot-reach-laris', 'sign-in-problems'], 'lock|offline|stay signed in|idle|no internet', 'kunci|luar talian|kekal log masuk', '锁屏|离线|保持登录'),
  art('get-paid-by-qr', ['Get paid with your own QR codes', 'Terima bayaran dengan kod QR anda sendiri', '用您自己的二维码收款'],
    ['Save up to 5 QR codes from your bank or wallet and show one on an order.', 'Simpan sehingga 5 kod QR daripada bank atau dompet dan tunjukkan pada pesanan.', '最多保存 5 个银行或钱包二维码，并在订单上显示。'], [
      p('The money goes from the customer straight to your bank or wallet. LARIS never holds it, and it cannot see whether the customer has paid.', 'Wang pergi terus daripada pelanggan ke bank atau dompet anda. LARIS tidak memegangnya dan tidak dapat melihat sama ada pelanggan sudah membayar.', '款项由客户直接进入您的银行或钱包。LARIS 不经手款项，也无法看到客户是否已付款。'),
      steps(
        ['Open Settings, Getting paid. Choose a picture of the QR your bank or wallet gave you, give it a name and press Save QR.', 'Buka Tetapan, Terima bayaran. Pilih gambar QR yang diberi oleh bank atau dompet anda, beri nama dan tekan Simpan QR.', '打开"设置 > 收款"。选择银行或钱包提供的二维码图片，输入名称，然后按 保存二维码。'],
        ['Open the order. Under Payment QR codes leave the amount empty for the whole balance, or type a part, then press Show pay QR.', 'Buka pesanan. Di bawah Payment QR codes, biarkan amaun kosong untuk seluruh baki, atau taip sebahagian, kemudian tekan Show pay QR.', '打开订单。在 Payment QR codes 下，金额留空表示全部余额，也可输入部分金额，然后按 Show pay QR。'],
        ['Let the customer scan the screen, or press Save as a picture and send it to them.', 'Biarkan pelanggan mengimbas skrin, atau tekan Save as a picture dan hantar kepada mereka.', '让客户扫描屏幕，或按 Save as a picture 保存后发送给客户。'],
        ['Check your bank or wallet app. When the money is there, record the payment on the order.', 'Semak aplikasi bank atau dompet anda. Apabila wang sudah masuk, rekodkan bayaran pada pesanan.', '查看您的银行或钱包应用。确认到账后，在订单上登记付款。'],
        ['The customer can also press I have paid on their order page and send a picture of the slip. You find it on Home under Payments to check: open the order, then press It arrived, or tell them it did not. For cash, Touch \'n Go, a bank transfer or a cheque, open the order and choose Record a payment.', 'Pelanggan juga boleh menekan Saya sudah bayar di halaman pesanan mereka dan menghantar gambar slip. Anda menemuinya di Laman Utama di bawah Bayaran untuk disemak: buka pesanan, kemudian tekan Sudah diterima, atau beritahu mereka ia belum diterima. Untuk tunai, Touch \'n Go, pindahan bank atau cek, buka pesanan dan pilih Rekod bayaran.', '客户也可以在订单页按“我已付款”并发送付款凭证图片。您会在首页的“待核对付款”看到：打开订单，按“已收到”，或告知未收到。若是现金、Touch \'n Go、银行转账或支票，请打开订单并选择“登记付款”。']),
      note('Before a customer uses a new QR, pay yourself a small amount with it. If a banking app refuses the QR with the amount in it, tick the box to show your bank\'s QR without the amount.', 'Sebelum pelanggan menggunakan QR baharu, bayar sedikit amaun kepada diri sendiri. Jika aplikasi bank menolak QR yang mengandungi amaun, tandakan kotak untuk menunjukkan QR bank tanpa amaun.', '在客户使用新二维码之前，请先给自己付一小笔款测试。如果银行应用拒绝带金额的二维码，请勾选显示不带金额的原始二维码。'),
      warn('Alipay, WeChat Pay and Touch \'n Go links are shown exactly as you saved them, without the amount. A personal Alipay or WeChat code is often paid in yuan, not ringgit: agree the amount with the customer first.', 'Pautan Alipay, WeChat Pay dan Touch \'n Go ditunjukkan seperti yang disimpan, tanpa amaun. Kod peribadi Alipay atau WeChat selalunya dibayar dalam yuan, bukan ringgit: persetujui amaun dengan pelanggan dahulu.', '支付宝、微信支付和 Touch \'n Go 链接按保存时原样显示，不含金额。个人支付宝或微信收款码通常以人民币付款，而不是林吉特：请先与客户确认金额。'),
      p('A supplier\'s bank details and QR codes, up to 5, are saved on the supplier\'s own page, so you can pay them from there.', 'Butiran bank dan kod QR pembekal, sehingga 5, disimpan pada halaman pembekal itu sendiri, supaya anda boleh membayar dari situ.', '供应商的银行资料和二维码（最多 5 个）保存在该供应商的页面上，方便您付款。'),
    ], ['invoices-and-myinvois', 'jobs-board', 'first-things-to-set-up'], 'qr|qr code|accept alipay|accept payment|duitnow|tng|touch n go|alipay|wechat pay|payment|get paid|bank account|pay supplier|collect money', 'kod qr|duitnow|bayaran|terima bayaran|bank|bayar pembekal', '二维码|收款|支付宝|微信支付|付款|银行|供应商付款'),
  art('online-shop', ['Build your online shop page', 'Bina halaman kedai dalam talian anda', '制作您的网上店面'],
    ['A public page with your products, made by you, with no code. In the browser and in the desktop app.', 'Halaman awam dengan produk anda, dibuat sendiri tanpa kod. Dalam pelayar dan aplikasi desktop.', '展示您产品的公开页面，自己制作，无需代码。浏览器和桌面版都可以。'], [
      steps(
        ['Choose what customers see: open Products, open a product and tick Show on public storefront. Only products a person has confirmed can be shown.', 'Pilih apa yang dilihat pelanggan: buka Produk, buka satu produk dan tandakan Papar di kedai awam. Hanya produk yang telah disahkan boleh dipaparkan.', '选择顾客能看到的产品：打开"产品"，打开一个产品并勾选"在公开店面展示"。只有经人确认的产品才能展示。'],
        ['Open Online shop (in the desktop app: Shop and marketing, Online shop). Under Look, pick one of the ready-made looks. You can still change colours, lettering and corners.', 'Buka Kedai dalam talian (dalam aplikasi desktop: Kedai dan pemasaran, Kedai dalam talian). Di bawah Rupa, pilih satu rupa sedia ada. Warna, gaya huruf dan bucu masih boleh diubah.', '打开"网上店面"（桌面版：网店与营销 > 网店）。在"外观"中选择一个现成外观，颜色、字体和边角仍可修改。'],
        ['Under Sections, start from a ready page or add sections one by one: products, pictures, text, questions and answers, a button, contact details. Click any part of the page beside it to change that part.', 'Di bawah Bahagian, mula daripada halaman sedia ada atau tambah bahagian satu demi satu: produk, gambar, teks, soal jawab, butang, butiran hubungan. Klik mana-mana bahagian halaman di sebelah untuk mengubahnya.', '在"版块"中，从现成页面开始，或逐个添加：产品、图片、文字、问答、按钮、联系方式。点击旁边页面的任何部分即可修改。'],
        ['Look at it as a phone and as a computer shows it, then press Save page. If a section is not finished, LARIS opens it for you.', 'Lihat paparannya pada telefon dan komputer, kemudian tekan Simpan halaman. Jika ada bahagian belum siap, LARIS membukanya untuk anda.', '分别查看手机和电脑上的样子，然后点击"保存页面"。如果有版块未完成，LARIS 会为您打开它。'],
        ['Under Address, choose the name in your address and press Open the shop. Copy the address, or save the QR code for your counter, van or name card.', 'Di bawah Alamat, pilih nama dalam alamat anda dan tekan Buka kedai. Salin alamat, atau simpan kod QR untuk kaunter, van atau kad nama.', '在"网址"中设置网址中的名称，然后点击"开启店面"。复制网址，或保存二维码用于柜台、货车或名片。']),
      note('Prices are never shown on this page. Customers ask you, by WhatsApp or by the enquiry form if you turned it on.', 'Harga tidak pernah dipaparkan pada halaman ini. Pelanggan bertanya kepada anda melalui WhatsApp, atau borang pertanyaan jika anda menghidupkannya.', '此页面从不显示价格。顾客通过 WhatsApp 向您询问；如果您开启了询价表单，也可以用表单。'),
      p('Changes go public only when you save. Undo takes back one step at a time. If you change the name in your address, old links and printed QR codes stop working.', 'Perubahan hanya dilihat umum selepas anda menyimpan. Buat asal mengembalikan satu langkah pada satu masa. Jika nama dalam alamat ditukar, pautan lama dan kod QR yang dicetak tidak lagi berfungsi.', '只有保存后，更改才会公开。"撤销"每次退回一步。如果更改网址中的名称，旧链接和已印刷的二维码将失效。'),
    ], ['approve-send-export-quote', 'ask-suppliers-and-catalog', 'desktop-first-steps'], 'storefront|online shop|website|web page|catalogue|catalog|qr code|gallery|banner|logo|colours', 'kedai dalam talian|laman web|katalog|kod qr|galeri|warna', '网店|网上店面|网站|目录|二维码|图库|颜色'),
  art('desktop-or-browser', ['What still needs the browser', 'Apa yang masih memerlukan pelayar', '哪些功能仍需使用浏览器'],
    ['The desktop app covers most screens. These are the exceptions.', 'Aplikasi desktop meliputi kebanyakan skrin. Ini pengecualiannya.', '桌面版涵盖大部分页面，以下是例外。'], [
      table([['What', 'Perkara', '功能'], ['Browser', 'Pelayar', '浏览器'], ['Desktop app', 'Aplikasi desktop', '桌面版']],
        [['Create an account, accept an invitation, reset a password, buy a plan', 'Cipta akaun, terima jemputan, tetapkan semula kata laluan, beli pelan', '创建账户、接受邀请、重置密码、购买套餐'], YES, NO],
        [['Scan barcodes, take or mask photos with the camera', 'Imbas kod bar, ambil atau tutup gambar dengan kamera', '用相机扫描条码、拍照或遮盖照片'], YES, ['Only by choosing a picture file', 'Hanya dengan memilih fail gambar', '只能选择图片文件']],
        [['Document layout editor, price rules, customer price lists, revising quote lines', 'Editor susun atur dokumen, peraturan harga, senarai harga pelanggan, menyemak baris sebut harga', '单据版式编辑、定价规则、客户价目表、修改报价行'], YES, NO],
        [['Create supplier contracts, import a price list, setup wizard, tour', 'Cipta kontrak pembekal, import senarai harga, wizard persediaan, lawatan', '创建供应商合同、导入价目表、设置向导、导览'], YES, NO],
        [['Menus in Tamil', 'Menu bahasa Tamil', '泰米尔语菜单'], YES, NO]),
      p('Your data is the same in both, so you can switch at any time.', 'Data anda sama dalam kedua-duanya, jadi anda boleh bertukar bila-bila masa.', '两边数据相同，可随时切换。'),
    ], ['which-laris', 'desktop-first-steps'], 'missing feature|not available|difference|web only|camera|barcode', 'ciri tiada|beza|kamera', '缺少功能|区别|相机|条码'),
  art('desktop-own-server', ['Connect the desktop app to your own server', 'Sambungkan aplikasi desktop ke pelayan anda', '将桌面版连接到自己的服务器'],
    ['For businesses that run LARIS Enterprise.', 'Untuk perniagaan yang menjalankan LARIS Enterprise.', '适用于运行 LARIS Enterprise 的企业。'], [
      steps(
        ['On the sign-in screen open Advanced.', 'Pada skrin log masuk buka Advanced.', '在登录页打开"高级"。'],
        ['Type your server address, for example https://laris.yourcompany.com, and sign in.', 'Taip alamat pelayan anda, contohnya https://laris.syarikatanda.com, dan log masuk.', '输入您的服务器地址，例如 https://laris.yourcompany.com，然后登录。']),
      note('The address must start with https. Only on the server computer itself does http://127.0.0.1:5000 work.', 'Alamat mesti bermula dengan https. Hanya pada komputer pelayan itu sendiri http://127.0.0.1:5000 berfungsi.', '地址必须以 https 开头。只有在服务器本机上才能使用 http://127.0.0.1:5000。'),
    ], ['enterprise-address', 'desktop-install'], 'server address|self host|enterprise|advanced|https', 'alamat pelayan|enterprise', '服务器地址|自托管|enterprise'),
  art('desktop-update-remove', ['Update or remove the desktop app', 'Kemas kini atau buang aplikasi desktop', '更新或卸载桌面版'],
    ['The app tells you about a new version; you decide.', 'Aplikasi memberitahu tentang versi baharu; anda yang memutuskan.', '有新版本时应用会提示，由您决定。'], [
      steps(
        ['Update: the app shows a link when a newer version is out. Download it and run it over the old one. It never downloads or runs anything by itself.', 'Kemas kini: aplikasi memaparkan pautan apabila ada versi baharu. Muat turun dan jalankan di atas yang lama. Ia tidak pernah memuat turun atau menjalankan apa-apa sendiri.', '更新：有新版本时会显示链接。下载后直接运行覆盖旧版。应用从不自行下载或运行任何内容。'],
        ['Remove on Windows: Windows Settings, Apps, LARIS, Uninstall. The kept sign-in is deleted too.', 'Buang pada Windows: Windows Settings, Apps, LARIS, Uninstall. Log masuk yang disimpan turut dipadam.', '在 Windows 上卸载：Windows 设置 > 应用 > LARIS > 卸载。保存的登录也会被删除。'],
        ['Remove on Linux: delete the program and the folder ~/.config/laris-desktop.', 'Buang pada Linux: padam program dan folder ~/.config/laris-desktop.', '在 Linux 上卸载：删除程序和 ~/.config/laris-desktop 文件夹。']),
      p('Removing the app does not touch your business data, which is on the server.', 'Membuang aplikasi tidak menjejaskan data perniagaan anda, yang berada di pelayan.', '卸载应用不会影响服务器上的企业数据。'),
    ], ['desktop-install', 'windows-warning'], 'update|new version|uninstall|remove|delete app', 'kemas kini|versi baharu|nyahpasang', '更新|新版本|卸载'),

  // ---- Android app
  art('android-sign-in', ['Sign in on the Android app', 'Log masuk pada aplikasi Android', '在安卓应用中登录'],
    ['LARIS Cloud or your own server, then your fingerprint.', 'LARIS Cloud atau pelayan sendiri, kemudian cap jari anda.', '选择 LARIS Cloud 或自有服务器，之后用指纹。'], [
      steps(
        ['Open the app. Choose LARIS Cloud, or Our own server and type its address (it starts with https://).', 'Buka aplikasi. Pilih LARIS Cloud, atau Pelayan sendiri dan taip alamatnya (bermula dengan https://).', '打开应用。选择 LARIS Cloud，或选择 Our own server（自有服务器）并输入以 https:// 开头的地址。'],
        ['Press Sign in. Your browser opens the LARIS website: sign in there the way you always do.', 'Tekan Log masuk. Pelayar anda membuka laman web LARIS: log masuk di sana seperti biasa.', '点击 Sign in（登录）。浏览器会打开 LARIS 网站，请照常登录。'],
        ['Check that it names you and your business, then press Connect this phone. The app opens again: confirm with your fingerprint or screen lock.', 'Pastikan nama anda dan perniagaan anda betul, kemudian tekan Sambungkan telefon ini. Aplikasi dibuka semula: sahkan dengan cap jari atau kunci skrin.', '确认显示的是您和您的企业，然后点击"连接此手机"。应用会重新打开：用指纹或屏幕锁确认。']),
      p('From then on your fingerprint opens it. After five minutes away it asks for your fingerprint again.', 'Selepas itu cap jari anda membukanya. Selepas lima minit ditinggalkan, ia meminta cap jari anda semula.', '此后用指纹即可打开。离开五分钟后会再次要求指纹。'),
      p('The phone keeps no password. You see it under Account, Two-step sign-in, and removing it there signs it out at once. It can also approve sign-ins on your computer, once you switch that on under Account.', 'Telefon tidak menyimpan kata laluan. Anda melihatnya di Akaun, Log masuk dua langkah, dan membuangnya di sana melog keluar serta-merta. Ia juga boleh meluluskan log masuk pada komputer, setelah anda menghidupkannya di Akaun.', '手机不保存密码。您可以在"账户 > 两步验证"中看到它，在那里移除会立即退出登录。在账户中开启后，它还可以批准电脑上的登录。'),
      note('If the app says that address cannot sign in this app yet, that server runs an older LARIS: use a 9-digit pairing code, or update the server.', 'Jika aplikasi berkata alamat itu belum boleh log masuk aplikasi ini, pelayan itu menggunakan LARIS yang lebih lama: guna kod pemasangan 9 digit, atau kemas kini pelayan.', '如果应用提示该地址还不能登录此应用，说明服务器上的 LARIS 版本较旧：请使用 9 位配对码，或更新服务器。'),
      steps(
        ['More than one account? Press the person at the top right, then Add another account.', 'Lebih daripada satu akaun? Tekan ikon orang di atas kanan, kemudian Tambah akaun lain.', '有多个账户？点击右上角的人像图标，然后选择 Add another account（添加其他账户）。'],
        ['The browser may still be signed in as someone else: press Use another account there, and sign in as the person you want to add.', 'Pelayar mungkin masih dilog masuk sebagai orang lain: tekan Guna akaun lain di sana, dan log masuk sebagai orang yang anda mahu tambah.', '浏览器可能仍登录着其他人：点击其中的"使用其他账户"，再以要添加的人登录。'],
        ['Switch with the same button. Your fingerprint opens each account, and sign-ins that wait are shown for all of them, with the name.', 'Tukar dengan butang yang sama. Cap jari anda membuka setiap akaun, dan log masuk yang menunggu dipaparkan untuk semuanya, bersama nama.', '用同一个按钮切换。每个账户都用指纹打开；所有账户等待批准的登录都会显示，并标明名称。']),
    ], ['android-work', 'android-approve', 'android-pair', 'android-change-phone'], 'android|sign in|login|fingerprint|own server|connect this phone', 'android|log masuk|cap jari|pelayan sendiri', '安卓|登录|指纹|自有服务器|连接手机'),
  art('android-work', ['Work with the Android app', 'Bekerja dengan aplikasi Android', '用安卓应用工作'],
    ['Customers, jobs, deliveries and payment slips on your phone.', 'Pelanggan, kerja, penghantaran dan slip bayaran pada telefon anda.', '在手机上处理客户、工作、送货和付款单。'], [
      p('The tabs at the bottom depend on your role and on the parts your business uses.', 'Tab di bawah bergantung pada peranan anda dan bahagian yang digunakan perniagaan anda.', '底部的标签取决于您的角色和企业使用的功能。'),
      table([['Tab', 'Tab', '标签'], ['What it shows', 'Apa yang dipaparkan', '显示内容'], ['What you can do', 'Apa yang boleh dibuat', '可以做什么']],
        [['Home', 'Utama', 'Home（首页）'], ['What needs you today, and sign-ins that wait.', 'Apa yang perlukan anda hari ini, dan log masuk yang menunggu.', '今天需要您处理的事项和等待批准的登录。'], ['Take a photo of a payment slip, approve a sign-in.', 'Ambil gambar slip bayaran, luluskan log masuk.', '拍摄付款单，批准登录。']],
        [['Customers', 'Pelanggan', 'Customers（客户）'], ['Who waits for an answer, the longest wait first.', 'Siapa yang menunggu jawapan, yang paling lama dahulu.', '等待回复的客户，等得最久的排在最前。'], ['Call, open WhatsApp, make a draft quote.', 'Telefon, buka WhatsApp, buat draf sebut harga.', '打电话、打开 WhatsApp、生成报价草稿。']],
        [['Jobs', 'Kerja', 'Jobs（工作）'], ['Late, today and the coming week.', 'Lewat, hari ini dan minggu hadapan.', '逾期、今天和未来一周。'], ['Move a job: To do, Doing, Done.', 'Gerakkan kerja: Belum, Sedang, Siap.', '更新进度：To do、Doing、Done。']],
        [['Deliveries', 'Hantar', 'Deliveries（送货）'], ['Orders nobody has signed for yet.', 'Pesanan yang belum ditandatangani.', '尚未签收的订单。'], ['Open the map, call, let the customer sign.', 'Buka peta, telefon, biar pelanggan tandatangan.', '打开地图、打电话、让客户签收。']]),
      steps(
        ['Customers: open an enquiry to read it. Call and WhatsApp open the phone\'s own apps.', 'Pelanggan: buka satu pertanyaan untuk membacanya. Panggil dan WhatsApp membuka aplikasi telefon anda.', '客户：打开一条询价查看内容。Call 和 WhatsApp 会打开手机上的应用。'],
        ['Press Make a draft quote. LARIS prices it with your own rules. Nothing is sent: check it on the website and send it there.', 'Tekan Buat draf sebut harga. LARIS menetapkan harga dengan peraturan anda. Tiada apa dihantar: semak dan hantar di laman web.', '点击 Make a draft quote。LARIS 按您的规则定价。不会自动发送：请在网站上检查并发送。'],
        ['Jobs: press To do, Doing or Done to move a job. Mine shows only your own.', 'Kerja: tekan Belum, Sedang atau Siap untuk menggerakkan kerja. Saya memaparkan kerja anda sahaja.', '工作：点击 To do、Doing 或 Done 更新进度。Mine 只显示您自己的工作。']),
      steps(
        ['Deliveries: press Customer signs here and hand over the phone.', 'Hantar: tekan Pelanggan tandatangan di sini dan serahkan telefon.', 'Deliveries（送货）：点击 Customer signs here，把手机交给客户。'],
        ['The customer checks the list, types their name, signs with a finger and ticks the box. They can write what is missing or damaged.', 'Pelanggan menyemak senarai, menaip nama, menandatangani dengan jari dan menandakan kotak. Mereka boleh menulis apa yang hilang atau rosak.', '客户核对清单，输入姓名，用手指签名并勾选确认框。缺少或损坏的物品可以写下来。'],
        ['Press Sign. The delivery order is signed and leaves the list.', 'Tekan Tandatangan. Pesanan penghantaran ditandatangani dan keluar daripada senarai.', '点击 Sign。送货单即完成签收并从列表中移除。']),
      steps(
        ['Payment slip: on Home press Photo of a payment slip, then take a photo or choose one.', 'Slip bayaran: di Utama tekan Gambar slip bayaran, kemudian ambil atau pilih gambar.', '付款单：在首页点击 Photo of a payment slip，然后拍照或选择照片。'],
        ['Check your bank first: a slip is not proof that the money arrived.', 'Semak bank anda dahulu: slip bukan bukti wang telah masuk.', '请先查看银行账户：付款单不能证明钱已到账。'],
        ['Check the order and the amount, choose Deposit or Balance, then press Record this payment. LARIS makes the receipt.', 'Semak pesanan dan jumlah, pilih Deposit atau Baki, kemudian tekan Rekod bayaran ini. LARIS membuat resit.', '核对订单和金额，选择 Deposit（订金）或 Balance（余款），再点击 Record this payment。LARIS 会生成收据。']),
      note('The app needs the internet. Nothing about your customers stays on the phone after it locks.', 'Aplikasi ini memerlukan internet. Tiada maklumat pelanggan kekal pada telefon selepas ia dikunci.', '应用需要联网。锁定后，手机上不会保留任何客户资料。'),
    ], ['android-sign-in', 'android-approve'], 'android|customers|jobs|delivery|signature|payment slip|camera|whatsapp', 'android|pelanggan|kerja|penghantaran|tandatangan|slip bayaran|kamera', '安卓|客户|工作|送货|签名|付款单|相机'),
  art('android-pair', ['Pair a phone with a 9-digit code', 'Pasangkan telefon dengan kod 9 digit', '用 9 位代码配对手机'],
    ['For a phone that only approves sign-ins. To sign in on the phone too, use Sign in in the app.', 'Untuk telefon yang hanya meluluskan log masuk. Untuk log masuk di telefon juga, guna Log masuk dalam aplikasi.', '适用于只批准登录的手机。如需在手机上登录，请使用应用中的 Sign in（登录）。'], [
      p('The app is a test version and is not in the Play Store. The file and the steps to install it are on the website: Downloads, then Android. It needs Android 11 or newer and a screen lock.', 'Aplikasi ini versi ujian dan tiada di Play Store. Fail dan langkah pemasangan ada di laman web: Muat turun, kemudian Android. Ia memerlukan Android 11 atau lebih baharu dan kunci skrin.', '该应用为测试版，尚未上架 Play 商店。安装文件和步骤在网站的“下载”页面，选择 Android。需要 Android 11 或更高版本以及屏幕锁。'),
      steps(
        ['On the website: Account, Two-step sign-in, Approve sign-ins on your phone, Pair a phone. Type your password. A 9-digit code shows for 10 minutes.', 'Di laman web: Account, Two-step sign-in, Approve sign-ins on your phone, Pair a phone. Taip kata laluan. Kod 9 digit dipaparkan selama 10 minit.', '在网站上：账户 > 两步登录 > 在手机上批准登录 > 配对手机。输入密码后显示 9 位代码，10 分钟有效。'],
        ['In the app press I have a 9-digit pairing code. Type the server address, the code and a name for the phone, then confirm with your fingerprint or screen lock.', 'Dalam aplikasi tekan Saya ada kod pemasangan 9 digit. Taip alamat pelayan, kod dan nama telefon, kemudian sahkan dengan cap jari atau kunci skrin.', '在应用中点击 I have a 9-digit pairing code，输入服务器地址、代码和手机名称，然后用指纹或屏幕锁确认。'],
        ['The website shows the phone by itself within a few seconds. Type your password there and press Switch on. Save the 8 recovery codes it shows, not only on this phone.', 'Laman web memaparkan telefon itu sendiri dalam beberapa saat. Taip kata laluan di sana dan tekan Switch on. Simpan 8 kod pemulihan yang dipaparkan, bukan pada telefon ini sahaja.', '几秒后网站会自动显示该手机。在网站上输入密码并点击"开启"。保存显示的 8 个恢复码，不要只存在这部手机里。']),
      note('If an authenticator app or e-mailed codes are on, switch them off first: only one way can be used.', 'Jika aplikasi pengesah atau kod e-mel dihidupkan, matikan dahulu: hanya satu cara boleh diguna.', '如果已开启身份验证器或邮箱验证码，请先关闭，因为只能使用一种方式。'),
    ], ['android-approve', 'two-step-sign-in', 'android-change-phone'], 'android|apk|pair|play store|phone app|9 digit code', 'android|pasangkan|aplikasi telefon', '安卓|配对|手机应用|9 位代码'),
  art('android-approve', ['Approve a sign-in on your phone', 'Luluskan log masuk pada telefon', '在手机上批准登录'],
    ['Type the number you see on the computer.', 'Taip nombor yang anda lihat pada komputer.', '输入电脑上显示的数字。'], [
      steps(
        ['Sign in on the computer. It shows a number.', 'Log masuk pada komputer. Ia memaparkan nombor.', '在电脑上登录，屏幕会显示一个数字。'],
        ['Open the LARIS app, type the number and press Approve.', 'Buka aplikasi LARIS, taip nombor itu dan tekan Luluskan.', '打开 LARIS 应用，输入该数字，然后点击 Approve（批准）。'],
        ['Confirm with your fingerprint or screen lock within 20 seconds. The computer continues by itself.', 'Sahkan dengan cap jari atau kunci skrin dalam masa 20 saat. Komputer meneruskan sendiri.', '在 20 秒内用指纹或屏幕锁确认，电脑会自动继续。']),
      note('A request you did not start means someone has your password. Tap No, it was not me, then change your password.', 'Permintaan yang bukan daripada anda bermaksud seseorang tahu kata laluan anda. Ketik No, it was not me, kemudian tukar kata laluan.', '如果出现并非您发起的请求，说明有人知道您的密码。请点击"不是我"，然后更改密码。'),
      p('The computer lets you in without a number? Then phone approval is still off. Connecting a phone does not turn it on: open Account, Approve sign-ins on your phone, type your password and press Switch on.', 'Komputer membenarkan anda masuk tanpa nombor? Kelulusan telefon masih dimatikan. Menyambung telefon tidak menghidupkannya: buka Akaun, Luluskan log masuk pada telefon anda, taip kata laluan dan tekan Hidupkan.', '电脑没有显示数字就直接登录？说明手机批准尚未开启。连接手机并不会自动开启：打开“账户”，在“在手机上批准登录”中输入密码并点击“开启”。'),
      p('Nothing appears? Keep the app open and check that the phone is online. Notifications while the app is closed only come if your LARIS server has them set up.', 'Tiada apa yang muncul? Biarkan aplikasi terbuka dan pastikan telefon dalam talian. Pemberitahuan semasa aplikasi ditutup hanya datang jika pelayan LARIS anda menyediakannya.', '没有显示？请保持应用打开并确认手机已联网。只有服务器设置了通知，应用关闭时才会收到提醒。'),
    ], ['android-pair', 'lost-phone'], 'approve|number|fingerprint|notification|nothing appears|not me|did not ask|not asked|switch on', 'luluskan|nombor|cap jari|pemberitahuan', '批准|数字|指纹|通知'),
  art('android-change-phone', ['Change or remove a paired phone', 'Tukar atau buang telefon yang dipasangkan', '更换或移除已配对的手机'],
    ['Add the new phone first, then remove the old one.', 'Tambah telefon baharu dahulu, kemudian buang yang lama.', '先添加新手机，再移除旧手机。'], [
      steps(
        ['While you still have the old phone, open LARIS on the new one and press Sign in.', 'Semasa masih ada telefon lama, buka LARIS pada yang baharu dan tekan Log masuk.', '趁旧手机还在，在新手机上打开 LARIS 并点击 Sign in（登录）。'],
        ['On the old phone press the person at the top right and choose Remove this phone (with several accounts: Remove this account). It is taken off your account at once.', 'Pada telefon lama tekan ikon orang di atas kanan dan pilih Keluarkan telefon ini (jika ada beberapa akaun: Keluarkan akaun ini). Ia dikeluarkan daripada akaun anda serta-merta.', '在旧手机上点击右上角的人像图标，选择 Remove this phone（移除此手机；有多个账户时为 Remove this account），它会立即从账户中移除。'],
        ['No longer have the old phone? On the website: Account, Two-step sign-in, type your password and press Remove beside it.', 'Tiada lagi telefon lama? Di laman web: Akaun, Log masuk dua langkah, taip kata laluan dan tekan Buang di sebelahnya.', '旧手机已不在？在网站上：账户 > 两步验证，输入密码并点击旁边的"移除"。']),
      note('While phone approval is on, the last phone cannot be removed, because you could no longer sign in: add the new one first, or switch phone approval off.', 'Semasa kelulusan telefon dihidupkan, telefon terakhir tidak boleh dibuang, kerana anda tidak lagi dapat log masuk: tambah yang baharu dahulu, atau matikan kelulusan telefon.', '开启手机批准时，最后一部手机不能移除，否则您将无法登录：请先添加新手机，或关闭手机批准。'),
    ], ['lost-phone', 'android-pair'], 'new phone|unpair|remove phone|replace', 'telefon baharu|nyahpasang', '新手机|取消配对|移除'),

  // ---- Enterprise
  art('enterprise-choose', ['What LARIS Enterprise is, and which edition to pick', 'Apa itu LARIS Enterprise dan edisi mana untuk dipilih', '什么是 LARIS Enterprise，如何选择版本'],
    ['All of LARIS on a computer you own. Three ways to run it.', 'Keseluruhan LARIS pada komputer milik anda. Tiga cara menjalankannya.', '在您自己的电脑上运行完整的 LARIS，有三种方式。'], [
      p('Your data, web address and backups stay with you. You need an Enterprise licence key and the licence public key; both come from us.', 'Data, alamat web dan sandaran kekal dengan anda. Anda memerlukan kunci lesen Enterprise dan kunci awam lesen; kedua-duanya daripada kami.', '数据、网址和备份都由您掌握。您需要 Enterprise 许可证密钥和许可证公钥，两者均由我们提供。'),
      table([['Which', 'Yang mana', '类型'], ['You run', 'Anda jalankan', '运行方式'], ['Choose it for', 'Pilih untuk', '适合']],
        ['Windows', ['One file, LARIS-Enterprise.exe. Nothing else to install.', 'Satu fail, LARIS-Enterprise.exe. Tiada yang lain perlu dipasang.', '一个文件 LARIS-Enterprise.exe，无需安装其他软件。'], ['One office computer that stays on and signed in.', 'Satu komputer pejabat yang sentiasa hidup dan log masuk.', '一台保持开机并登录的办公电脑。']],
        [['Windows with Docker', 'Windows dengan Docker', 'Windows + Docker'], 'LARIS-Enterprise-Docker.exe', ['A computer that already runs Docker Desktop.', 'Komputer yang sudah menjalankan Docker Desktop.', '已运行 Docker Desktop 的电脑。']],
        [['Linux with Docker', 'Linux dengan Docker', 'Linux + Docker'], ['Commands only, no window.', 'Arahan sahaja, tiada tetingkap.', '只有命令行，没有窗口。'], ['A server that is always on, also when nobody is signed in.', 'Pelayan yang sentiasa hidup, walaupun tiada sesiapa log masuk.', '始终运行、无人登录的服务器。']]),
      p('Both Windows editions can be used through a window or through commands. A backup made in one edition can be put back in another.', 'Kedua-dua edisi Windows boleh digunakan melalui tetingkap atau arahan. Sandaran daripada satu edisi boleh dipulihkan dalam edisi lain.', '两个 Windows 版本都可以用窗口或命令操作。一个版本的备份可以恢复到另一个版本。'),
    ], ['enterprise-windows', 'enterprise-docker', 'enterprise-linux', 'enterprise-licence-check'], 'enterprise|self host|own server|on premise|docker|edition', 'enterprise|pelayan sendiri|edisi', 'enterprise|自托管|自己的服务器|版本'),
  art('enterprise-windows', ['Install Enterprise on Windows', 'Pasang Enterprise pada Windows', '在 Windows 上安装 Enterprise'],
    ['One file, no administrator password, no Docker.', 'Satu fail, tanpa kata laluan pentadbir, tanpa Docker.', '一个文件，无需管理员密码，无需 Docker。'], [
      p('You need Windows 10 (version 1809 or later) or 11, 64-bit, 4 GB of memory and 3 GB of free disk.', 'Anda memerlukan Windows 10 (versi 1809 atau lebih baharu) atau 11, 64-bit, 4 GB memori dan 3 GB ruang cakera.', '需要 64 位 Windows 10（1809 或更高版本）或 11、4 GB 内存和 3 GB 可用磁盘空间。'),
      steps(
        ['Double-click LARIS-Enterprise.exe. It unpacks and opens a window that checks the computer.', 'Klik dua kali LARIS-Enterprise.exe. Ia dinyahmampat dan membuka tetingkap yang menyemak komputer.', '双击 LARIS-Enterprise.exe，解压后会打开窗口检查电脑。'],
        ['Fill in the licence public key, your business and the owner. Leave the web address empty to use LARIS on this computer only.', 'Isi kunci awam lesen, perniagaan dan pemilik. Biarkan alamat web kosong untuk guna LARIS pada komputer ini sahaja.', '填写许可证公钥、企业和负责人信息。网址留空表示只在本机使用。'],
        ['Write down the owner password at the end. It is shown once.', 'Catat kata laluan pemilik pada akhirnya. Ia dipaparkan sekali sahaja.', '最后请记下负责人密码，只显示一次。'],
        ['Open LARIS, sign in, open Licence and activate your licence key.', 'Buka LARIS, log masuk, buka Licence dan aktifkan kunci lesen.', '打开 LARIS 并登录，在"许可证"中激活密钥。']),
      note('LARIS runs in the background and starts when someone signs in to Windows, not before. Stop the computer from going to sleep: Windows Settings, System, Power.', 'LARIS berjalan di latar belakang dan bermula apabila seseorang log masuk ke Windows, bukan sebelumnya. Halang komputer daripada tidur: Windows Settings, System, Power.', 'LARIS 在后台运行，有人登录 Windows 后才会启动。请关闭电脑的睡眠：Windows 设置 > 系统 > 电源。'),
      p('If something stops the setup, press Try again: what is done is kept.', 'Jika persediaan terhenti, tekan Try again: apa yang sudah siap dikekalkan.', '如果安装中断，请点击 Try again，已完成的部分会保留。'),
    ], ['windows-warning', 'enterprise-address', 'enterprise-backups', 'enterprise-problems'], 'enterprise|install|windows|exe|wizard|sleep', 'enterprise|pasang|windows', 'enterprise|安装|windows|睡眠'),
  art('enterprise-docker', ['Install Enterprise on Windows with Docker', 'Pasang Enterprise pada Windows dengan Docker', '在 Windows + Docker 上安装 Enterprise'],
    ['For a computer that already uses Docker Desktop.', 'Untuk komputer yang sudah menggunakan Docker Desktop.', '适合已使用 Docker Desktop 的电脑。'], [
      steps(
        ['Install Docker Desktop first and read its terms: larger companies need a paid Docker plan.', 'Pasang Docker Desktop dahulu dan baca termanya: syarikat besar memerlukan pelan Docker berbayar.', '先安装 Docker Desktop 并阅读其条款：较大的公司需要付费的 Docker 套餐。'],
        ['In Docker Desktop, Settings, General, turn on starting when you sign in.', 'Dalam Docker Desktop, Settings, General, hidupkan permulaan semasa log masuk.', '在 Docker Desktop 的 Settings > General 中开启登录时自动启动。'],
        ['Run LARIS-Enterprise-Docker.exe and follow the same window as the other edition. Setup takes about 10 minutes, most of it downloading.', 'Jalankan LARIS-Enterprise-Docker.exe dan ikut tetingkap yang sama seperti edisi lain. Persediaan mengambil kira-kira 10 minit, kebanyakannya memuat turun.', '运行 LARIS-Enterprise-Docker.exe，按窗口提示操作，步骤与另一版本相同。约需 10 分钟，大部分时间在下载。']),
      note('Both Windows editions use port 5000, so only one can run at a time.', 'Kedua-dua edisi Windows menggunakan port 5000, jadi hanya satu boleh berjalan pada satu masa.', '两个 Windows 版本都使用 5000 端口，同一时间只能运行一个。'),
    ], ['enterprise-choose', 'enterprise-updates'], 'docker|docker desktop|container|port 5000', 'docker', 'docker|容器|端口'),
  art('enterprise-linux', ['Install Enterprise on Linux', 'Pasang Enterprise pada Linux', '在 Linux 上安装 Enterprise'],
    ['One command, for a server that is always on.', 'Satu arahan, untuk pelayan yang sentiasa hidup.', '一条命令，适合始终在线的服务器。'], [
      p('You need Docker Engine with the Compose plugin, 2 GB of memory and 5 GB of free disk. For your own address, point its name at the server and open ports 80 and 443.', 'Anda memerlukan Docker Engine dengan plugin Compose, 2 GB memori dan 5 GB ruang cakera. Untuk alamat sendiri, halakan namanya ke pelayan dan buka port 80 dan 443.', '需要 Docker Engine 和 Compose 插件、2 GB 内存和 5 GB 可用磁盘。使用自己的网址时，请将域名指向服务器并开放 80 和 443 端口。'),
      steps(
        ['Unpack the release: tar xzf laris-<version>.tar.gz, then cd laris-<version>', 'Nyahmampat keluaran: tar xzf laris-<version>.tar.gz, kemudian cd laris-<version>', '解压：tar xzf laris-<version>.tar.gz，然后 cd laris-<version>'],
        ['Run ./enterprise/laris.sh install. It asks for the address, the public key, the business and the owner.', 'Jalankan ./enterprise/laris.sh install. Ia bertanya alamat, kunci awam, perniagaan dan pemilik.', '运行 ./enterprise/laris.sh install，按提示输入网址、公钥、企业和负责人。'],
        ['Write down the one-time password, sign in and activate the licence key.', 'Catat kata laluan sekali guna, log masuk dan aktifkan kunci lesen.', '记下一次性密码，登录并激活许可证密钥。'],
        ['Run ./enterprise/laris.sh doctor. It says what is wrong and how to fix it.', 'Jalankan ./enterprise/laris.sh doctor. Ia menyatakan apa yang tidak kena dan cara membetulkannya.', '运行 ./enterprise/laris.sh doctor，它会说明问题和解决方法。']),
    ], ['enterprise-address', 'enterprise-commands', 'enterprise-problems'], 'linux|ubuntu|server|laris.sh|install|vps', 'linux|pelayan|pasang', 'linux|服务器|安装'),
  art('enterprise-address', ['Give your server its own web address', 'Beri pelayan anda alamat web sendiri', '为服务器设置自己的网址'],
    ['So the whole team, phones and customers can open it, over HTTPS.', 'Supaya seluruh pasukan, telefon dan pelanggan boleh membukanya melalui HTTPS.', '让整个团队、手机和客户都能通过 HTTPS 打开。'], [
      p('Without an address LARIS opens only on the server computer itself, at http://127.0.0.1:5000. That is enough for a trial.', 'Tanpa alamat, LARIS hanya boleh dibuka pada komputer pelayan itu sendiri, di http://127.0.0.1:5000. Itu cukup untuk percubaan.', '没有网址时，只能在服务器本机通过 http://127.0.0.1:5000 打开，适合试用。'),
      steps(
        ['Point a name you own, for example laris.yourcompany.com, at your internet address (an A record at your domain provider).', 'Halakan nama milik anda, contohnya laris.syarikatanda.com, ke alamat internet anda (rekod A di penyedia domain).', '将您拥有的域名（如 laris.yourcompany.com）指向您的公网地址（在域名服务商处添加 A 记录）。'],
        ['Open ports 80 and 443 to this computer in the router and the firewall.', 'Buka port 80 dan 443 ke komputer ini dalam penghala dan tembok api.', '在路由器和防火墙中将 80 和 443 端口开放到这台电脑。'],
        ['Windows: Settings, Web address. Linux: laris.sh domain laris.yourcompany.com. The certificate is fetched and renewed for you.', 'Windows: Settings, Web address. Linux: laris.sh domain laris.syarikatanda.com. Sijil diperoleh dan diperbaharui untuk anda.', 'Windows：Settings > Web address。Linux：laris.sh domain laris.yourcompany.com。证书会自动获取和续期。']),
      note('HTTPS does not come up? The name does not point here yet, or the ports are blocked. Some home internet lines cannot receive connections at all: ask your provider.', 'HTTPS tidak berfungsi? Nama belum menghala ke sini, atau port disekat. Sesetengah talian internet rumah tidak boleh menerima sambungan langsung: tanya penyedia anda.', 'HTTPS 无法使用？可能域名尚未指向这里，或端口被阻挡。某些家庭宽带无法接收外部连接，请咨询运营商。'),
    ], ['enterprise-problems', 'desktop-own-server'], 'domain|https|certificate|port 443|dns|address|ssl', 'domain|alamat|sijil|port', '域名|网址|证书|端口|https'),
  art('enterprise-backups', ['Back up and restore your own server', 'Sandar dan pulihkan pelayan anda', '备份与恢复自己的服务器'],
    ['Daily by itself, with an encrypted copy elsewhere if you want it.', 'Setiap hari secara automatik, dengan salinan disulitkan di tempat lain jika mahu.', '每天自动备份，还可将加密副本存放到其他地方。'], [
      steps(
        ['Every day LARIS saves a backup in the backups folder. Back up now: Backups page, or the command backup.', 'Setiap hari LARIS menyimpan sandaran dalam folder backups. Sandar sekarang: halaman Backups, atau arahan backup.', '每天自动在 backups 文件夹保存备份。立即备份：Backups 页面或 backup 命令。'],
        ['Turn on encrypted copies: Backups page, or the command offsite. You need storage of your own that speaks S3. Once a month LARIS proves that the newest copy can be restored.', 'Hidupkan salinan disulitkan: halaman Backups, atau arahan offsite. Anda memerlukan storan sendiri yang menyokong S3. Sebulan sekali LARIS membuktikan salinan terbaharu boleh dipulihkan.', '开启加密副本：Backups 页面或 offsite 命令。需要您自己的 S3 兼容存储。每月会验证最新副本可以恢复。'],
        ['Copy the backup key (backup-config, backup.key) to a safe place outside the computer. Without it the encrypted copies cannot be opened by anyone, us included.', 'Salin kunci sandaran (backup-config, backup.key) ke tempat selamat di luar komputer. Tanpanya salinan disulitkan tidak boleh dibuka oleh sesiapa, termasuk kami.', '将备份密钥（backup-config 中的 backup.key）复制到电脑以外的安全位置。没有它，任何人（包括我们）都无法打开加密副本。'],
        ['Restore: Backups page, choose the file and type the word it asks for. Newer entries are lost.', 'Pulihkan: halaman Backups, pilih fail dan taip perkataan yang diminta. Entri yang lebih baharu akan hilang.', '恢复：在 Backups 页面选择文件并输入要求的单词。较新的数据会丢失。']),
      note('A backup on the same computer does not survive a broken disk. Turn on the copies elsewhere.', 'Sandaran pada komputer yang sama tidak terselamat jika cakera rosak. Hidupkan salinan di tempat lain.', '同一台电脑上的备份无法应对硬盘损坏，请开启异地副本。'),
    ], ['enterprise-updates', 'enterprise-remove'], 'backup|restore|s3|encrypted|offsite|backup key|disaster', 'sandaran|pulih|salinan', '备份|恢复|加密|异地'),
  art('enterprise-updates', ['Update Enterprise, or roll back to the previous version', 'Kemas kini Enterprise, atau kembali ke versi sebelumnya', '更新 Enterprise 或回滚到上一版本'],
    ['Your data is backed up first, and a version that does not start undoes itself.', 'Data anda disandarkan dahulu, dan versi yang tidak bermula dibatalkan sendiri.', '先备份数据；无法启动的新版本会自动撤回。'], [
      steps(
        ['Windows, over the internet: open Updates and press Download and install when a newer version is shown. Tick the box there to have it done by itself at night.', 'Windows, melalui internet: buka Updates dan tekan Download and install apabila versi baharu dipaparkan. Tandakan kotak di situ supaya ia dibuat sendiri pada waktu malam.', 'Windows（联网）：打开 Updates，有新版本时按 Download and install。勾选那里的方框可在夜间自动安装。'],
        ['Windows, from a file: keep the .exe and the .exe.sig we send in one folder. Open Updates and choose the .exe. Our signature is checked first.', 'Windows, daripada fail: simpan .exe dan .exe.sig yang kami hantar dalam satu folder. Buka Updates dan pilih .exe. Tandatangan kami disemak dahulu.', 'Windows（使用文件）：将我们发送的 .exe 和 .exe.sig 放在同一文件夹，打开 Updates 并选择 .exe。会先检查我们的签名。'],
        ['Docker and Linux: the same with laris-<version>.tar.gz and its .sig, on the Updates page or with laris.sh update.', 'Docker dan Linux: sama dengan laris-<version>.tar.gz dan .sig, pada halaman Updates atau dengan laris.sh update.', 'Docker 和 Linux：同样使用 laris-<version>.tar.gz 及其 .sig，在 Updates 页面或用 laris.sh update。'],
        ['Roll back: Updates, Rollback to Previous Version. Tick the box only if the data must go back too; newer entries are then lost.', 'Kembali: Updates, Rollback to Previous Version. Tandakan kotak hanya jika data juga perlu kembali; entri lebih baharu akan hilang.', '回滚：Updates > Rollback to Previous Version。只有数据也需退回时才勾选，较新的数据会丢失。']),
      p('Security fixes: on Windows they come as a new version. With Docker or Linux, also run Install security update (laris.sh security) about once a month.', 'Pembaikan keselamatan: pada Windows ia datang sebagai versi baharu. Dengan Docker atau Linux, jalankan juga Install security update (laris.sh security) kira-kira sebulan sekali.', '安全修复：Windows 版随新版本提供。Docker 或 Linux 还应每月运行一次 Install security update（laris.sh security）。'),
      note('A file that is damaged or not from us is refused and nothing changes. Never install a LARIS file from anyone else.', 'Fail yang rosak atau bukan daripada kami ditolak dan tiada apa berubah. Jangan pasang fail LARIS daripada orang lain.', '损坏或非我们提供的文件会被拒绝，不会有任何更改。请勿安装他人提供的 LARIS 文件。'),
    ], ['enterprise-backups', 'enterprise-problems'], 'update|upgrade|rollback|security update|signature|new version', 'kemas kini|keselamatan|versi', '更新|升级|回滚|安全|签名'),
  art('enterprise-problems', ['Find out what is wrong with your server', 'Ketahui apa yang tidak kena dengan pelayan', '排查服务器问题'],
    ['The health check names each problem and its fix.', 'Pemeriksaan kesihatan menamakan setiap masalah dan pembetulannya.', '健康检查会列出每个问题及解决方法。'], [
      steps(
        ['Windows: open LARIS Enterprise, Health check. Linux: ./enterprise/laris.sh doctor.', 'Windows: buka LARIS Enterprise, Health check. Linux: ./enterprise/laris.sh doctor.', 'Windows：打开 LARIS Enterprise > Health check。Linux：./enterprise/laris.sh doctor。'],
        ['Do what the line under each problem says, then check again.', 'Lakukan apa yang dinyatakan di bawah setiap masalah, kemudian semak semula.', '按每个问题下方的提示处理，然后重新检查。'],
        ['LARIS does not open: press Restart on the Overview page. After a Windows restart, sign in to Windows first.', 'LARIS tidak terbuka: tekan Restart pada halaman Overview. Selepas Windows dimulakan semula, log masuk ke Windows dahulu.', 'LARIS 打不开：在 Overview 页面点击 Restart。Windows 重启后请先登录 Windows。'],
        ['Still not starting: Repair and Uninstall, Repair LARIS (laris.sh repair on Linux). It replaces damaged program files; your data stays.', 'Masih tidak bermula: Repair and Uninstall, Repair LARIS (laris.sh repair pada Linux). Ia menggantikan fail program yang rosak; data anda kekal.', '仍无法启动：Repair and Uninstall > Repair LARIS（Linux 用 laris.sh repair）。它会替换损坏的程序文件，数据保留。'],
        ['To see what LARIS is doing right now: Console page, Server log, live. Untick Everything to see only warnings and errors.', 'Untuk melihat apa yang LARIS sedang lakukan: halaman Console, Server log, live. Nyahtanda Everything untuk melihat amaran dan ralat sahaja.', '查看 LARIS 正在做什么：Console 页面 > Server log, live。取消勾选 Everything 可只看警告和错误。'],
        ['A licence key is refused: check that the public key and the licence key came from the same email, and that you run the newest LARIS Enterprise. A custom licence needs 2026.0.3 or newer.', 'Kunci lesen ditolak: pastikan kunci awam dan kunci lesen datang daripada e-mel yang sama, dan anda menggunakan LARIS Enterprise terbaharu. Lesen khas memerlukan 2026.0.3 atau lebih baharu.', '许可证密钥被拒绝：请确认公钥与许可证密钥来自同一封邮件，并已更新到最新的 LARIS Enterprise。定制许可证需要 2026.0.3 或更新版本。'],
        ['Disk nearly full: free some space at once. The database stops when the disk fills.', 'Cakera hampir penuh: kosongkan ruang segera. Pangkalan data berhenti apabila cakera penuh.', '磁盘快满：请立即释放空间，磁盘写满后数据库会停止。'],
        ['Still stuck: make the support files on the Health check page (doctor --bundle on Linux) and send us both. They hold no passwords, keys or customer data.', 'Masih buntu: buat fail sokongan pada halaman Health check (doctor --bundle pada Linux) dan hantar kedua-duanya. Ia tidak mengandungi kata laluan, kunci atau data pelanggan.', '仍未解决：在 Health check 页面生成支持文件（Linux 用 doctor --bundle）并将两个文件发给我们。其中不含密码、密钥或客户数据。']),
      note('Forgot the owner password? Settings page, or the command reset-owner.', 'Lupa kata laluan pemilik? Halaman Settings, atau arahan reset-owner.', '忘记负责人密码？使用 Settings 页面或 reset-owner 命令。'),
    ], ['cannot-reach-laris', 'enterprise-commands', 'report-a-problem'], 'doctor|health check|diagnose|not starting|repair|damaged|console|live log|log|bundle|disk full', 'pemeriksaan|diagnosis|tidak bermula|log', '健康检查|诊断|无法启动|日志|磁盘'),
  art('enterprise-commands', ['The commands, for people who prefer them', 'Arahan, untuk yang lebih suka menaip', '命令行用法'],
    ['The same names on Windows and Linux.', 'Nama yang sama pada Windows dan Linux.', 'Windows 和 Linux 使用相同的命令名称。'], [
      p('Setup offers to add the laris command to your PATH: then laris status and the rest work in every command window, and laris help says what each one does. You can turn it on or off later under Settings, or with path on and path off.', 'Persediaan menawarkan untuk menambah arahan laris pada PATH anda: kemudian laris status dan yang lain berfungsi dalam setiap tetingkap arahan, dan laris help menerangkan setiap satu. Hidupkan atau matikan kemudian di Settings, atau dengan path on dan path off.', '安装时可选择将 laris 命令加入 PATH：之后可在任何命令窗口使用 laris status 等命令，laris help 会说明每个命令的作用。也可稍后在 Settings 或用 path on、path off 开关。'),
      p('Without it, on Windows: "%LOCALAPPDATA%\\LARIS Enterprise\\laris.cmd" help. Windows with Docker: powershell -ExecutionPolicy Bypass -File enterprise\\laris.ps1 help. Linux: ./enterprise/laris.sh help.', 'Tanpanya, pada Windows: "%LOCALAPPDATA%\\LARIS Enterprise\\laris.cmd" help. Windows dengan Docker: powershell -ExecutionPolicy Bypass -File enterprise\\laris.ps1 help. Linux: ./enterprise/laris.sh help.', '若未添加，Windows："%LOCALAPPDATA%\\LARIS Enterprise\\laris.cmd" help。Windows + Docker：powershell -ExecutionPolicy Bypass -File enterprise\\laris.ps1 help。Linux：./enterprise/laris.sh help。'),
      steps(
        ['The easiest place on Windows: the Console page of the LARIS Enterprise window. Type a command there, or press Open a command window.', 'Tempat paling mudah pada Windows: halaman Console dalam tetingkap LARIS Enterprise. Taip arahan di situ, atau tekan Open a command window.', 'Windows 上最方便的地方：LARIS Enterprise 窗口的 Console 页面。可直接输入命令，或点击 Open a command window。'],
        ['status, doctor, logs: see that it runs, what is wrong, and why.', 'status, doctor, logs: lihat ia berjalan, apa yang tidak kena, dan sebabnya.', 'status、doctor、logs：查看运行状态、问题和原因。'],
        ['start, stop, restart.', 'start, stop, restart.', 'start、stop、restart：启动、停止、重启。'],
        ['config list, config set NAME value: settings. Secrets are hidden.', 'config list, config set NAME value: tetapan. Rahsia disembunyikan.', 'config list、config set NAME value：设置，敏感信息会隐藏。'],
        ['domain, ai, offsite, reset-owner: web address, AI, encrypted copies, a new password.', 'domain, ai, offsite, reset-owner: alamat web, AI, salinan disulitkan, kata laluan baharu.', 'domain、ai、offsite、reset-owner：网址、AI、加密副本、新密码。'],
        ['backup, restore, update, rollback, repair, uninstall.', 'backup, restore, update, rollback, repair, uninstall.', 'backup、restore、update、rollback、repair、uninstall：备份、恢复、更新、回滚、修复、卸载。']),
    ], ['enterprise-problems', 'enterprise-updates'], 'cli|path|command line|console|powershell|terminal|laris.cmd|laris.sh|script', 'arahan|terminal|skrip', '命令行|终端|脚本'),
  art('enterprise-licence-check', ['The Enterprise licence and what leaves your server', 'Lesen Enterprise dan apa yang keluar dari pelayan anda', 'Enterprise 许可证与离开服务器的数据'],
    ['A small check, 14 days of grace, and no customer data.', 'Semakan kecil, tempoh ihsan 14 hari, dan tiada data pelanggan.', '简单的检查、14 天宽限期，不发送客户数据。'], [
      p('Every 15 minutes your server asks our licence service whether your key is still valid. It sends the id of the key, nothing else.', 'Setiap 15 minit pelayan anda bertanya perkhidmatan lesen kami sama ada kunci masih sah. Ia menghantar id kunci sahaja.', '您的服务器每 15 分钟向我们的许可证服务查询密钥是否有效，只发送密钥编号。'),
      p('If it gets no answer for 14 days, LARIS becomes read-only until it does. Nothing is lost. The owner sees a warning during the last 7 days, and a Check now button once changes are paused.', 'Jika tiada jawapan selama 14 hari, LARIS menjadi baca sahaja sehingga ada jawapan. Tiada apa hilang. Pemilik melihat amaran pada 7 hari terakhir, dan butang Check now apabila perubahan dijeda.', '如果连续 14 天没有回应，LARIS 会变为只读，直到恢复。数据不会丢失。负责人会在最后 7 天看到提醒，暂停后可点击"立即检查"。'),
      p('A server without internet can use a key that needs no check. Ask us for one.', 'Pelayan tanpa internet boleh menggunakan kunci yang tidak perlu disemak. Minta daripada kami.', '没有互联网的服务器可以使用无需检查的密钥，请向我们索取。'),
      note('AI features send the text, audio or photo of that request to the AI service you chose. With AI off, nothing is sent.', 'Ciri AI menghantar teks, audio atau gambar permintaan itu kepada perkhidmatan AI pilihan anda. Jika AI dimatikan, tiada apa dihantar.', '使用 AI 功能时，该请求的文字、音频或图片会发送到您选择的 AI 服务。关闭 AI 则不发送任何内容。'),
    ], ['licence', 'changes-not-saved', 'privacy-basics'], '14 days|grace|offline|licence check|privacy|data leaves|read only', '14 hari|ihsan|luar talian|lesen', '14 天|宽限|离线|许可证|隐私'),
  art('enterprise-remove', ['Move to another computer, or remove Enterprise', 'Pindah ke komputer lain, atau buang Enterprise', '迁移到另一台电脑或卸载 Enterprise'],
    ['Take a backup with you. The data is only deleted if you say so.', 'Bawa sandaran bersama. Data hanya dipadam jika anda mahu.', '带走备份即可。只有您确认才会删除数据。'], [
      steps(
        ['Move: press Back up now, copy the newest laris-….sql.gz from the backups folder to the new computer, set LARIS up there and restore the file.', 'Pindah: tekan Back up now, salin laris-….sql.gz terbaharu dari folder backups ke komputer baharu, sediakan LARIS di sana dan pulihkan fail itu.', '迁移：点击 Back up now，将 backups 文件夹中最新的 laris-….sql.gz 复制到新电脑，在新电脑上安装 LARIS 并恢复该文件。'],
        ['Check the new one, then remove the old one.', 'Semak yang baharu, kemudian buang yang lama.', '确认新电脑正常后，再卸载旧的。'],
        ['Uninstall: the Repair and Uninstall page, or Windows Settings, Apps. Choose whether to keep the data. Linux: laris.sh uninstall.', 'Nyahpasang: halaman Repair and Uninstall, atau Windows Settings, Apps. Pilih sama ada mahu mengekalkan data. Linux: laris.sh uninstall.', '卸载：Repair and Uninstall 页面，或 Windows 设置 > 应用，并选择是否保留数据。Linux：laris.sh uninstall。']),
      note('If you delete the data, a last backup is saved in your user folder first. It holds secrets, so keep it private.', 'Jika anda memadam data, sandaran terakhir disimpan dalam folder pengguna anda dahulu. Ia mengandungi rahsia, jadi simpan dengan selamat.', '如果选择删除数据，会先在您的用户文件夹中保存最后一次备份。其中含有敏感信息，请妥善保管。'),
    ], ['enterprise-backups', 'enterprise-choose'], 'move|migrate|uninstall|remove|new computer', 'pindah|nyahpasang|buang', '迁移|卸载|新电脑'),

  // ---- fixing problems
  art('cannot-reach-laris', ['"Cannot reach LARIS"', '"Tidak dapat sambung ke LARIS"', '"无法连接到 LARIS"'],
    ['The app got no answer from the server. Nothing you saved is lost.', 'Aplikasi tidak mendapat jawapan daripada pelayan. Tiada apa yang anda simpan hilang.', '应用没有收到服务器回应。已保存的内容不会丢失。'], [
      steps(
        ['Open another website. If that fails too, it is your internet: check the Wi-Fi or cable.', 'Buka laman web lain. Jika itu juga gagal, masalahnya internet anda: semak Wi-Fi atau kabel.', '打开其他网站。如果也打不开，是您的网络问题，请检查 Wi-Fi 或网线。'],
        ['Other websites work: open Service status here. If LARIS is down, wait. A restart takes a minute or two and the page tries again by itself.', 'Laman web lain berfungsi: buka Status perkhidmatan di sini. Jika LARIS tidak aktif, tunggu. Mula semula mengambil seminit dua dan halaman mencuba sendiri.', '其他网站正常：请打开"服务状态"。如果 LARIS 停止服务，请稍候。重启需要一两分钟，页面会自动重试。'],
        ['Status is fine but only you cannot connect: try another network, such as your phone\'s. An office firewall may block LARIS.', 'Status baik tetapi hanya anda tidak dapat menyambung: cuba rangkaian lain, seperti telefon anda. Tembok api pejabat mungkin menyekat LARIS.', '状态正常但只有您无法连接：请换一个网络，例如手机热点。公司防火墙可能阻挡了 LARIS。'],
        ['Your own Enterprise server: check that the computer is on, then run the health check.', 'Pelayan Enterprise sendiri: pastikan komputer hidup, kemudian jalankan pemeriksaan kesihatan.', '自己的 Enterprise 服务器：确认电脑已开机，然后运行健康检查。']),
      note('If you were saving when it happened, look whether the entry is there before you type it again.', 'Jika anda sedang menyimpan ketika itu, lihat sama ada entri sudah ada sebelum menaipnya semula.', '如果当时正在保存，请先查看记录是否已存在，再重新输入。'),
    ], ['enterprise-problems', 'error-messages', 'desktop-lock-and-offline'], 'offline|server down|no connection|not loading|timeout|down', 'luar talian|pelayan|sambungan|tidak dimuat', '离线|服务器|无法连接|超时|打不开'),
  art('error-messages', ['What an error message means', 'Maksud mesej ralat', '错误消息的含义'],
    ['The ones you may see, and what to do.', 'Yang mungkin anda lihat, dan apa yang perlu dibuat.', '您可能看到的错误及处理方法。'], [
      steps(
        ['"The database is not reachable" (503): LARIS is busy or restarting. Wait a few seconds and try again.', '"The database is not reachable" (503): LARIS sibuk atau sedang dimulakan semula. Tunggu beberapa saat dan cuba lagi.', '"The database is not reachable"（503）：LARIS 正忙或正在重启。等几秒再试。'],
        ['"Too many attempts" (429): wait one minute.', '"Too many attempts" (429): tunggu seminit.', '"Too many attempts"（429）：请等一分钟。'],
        ['Signed out, or "unauthorized" (401): your session ended. Sign in again.', 'Dilog keluar, atau "unauthorized" (401): sesi anda tamat. Log masuk semula.', '已退出或 "unauthorized"（401）：会话已结束，请重新登录。'],
        ['No permission (403): your role does not allow it. The message names the permission; ask the owner.', 'Tiada kebenaran (403): peranan anda tidak membenarkannya. Mesej menamakan kebenaran itu; tanya pemilik.', '没有权限（403）：您的角色不允许。消息会说明所需权限，请联系负责人。'],
        ['A field is wrong (422): the message says which one.', 'Medan salah (422): mesej menyatakan yang mana.', '字段有误（422）：消息会指出是哪一项。'],
        ['"Internal" (500): a fault on our side. Send us the request id shown with it.', '"Internal" (500): kesilapan di pihak kami. Hantar id permintaan yang dipaparkan.', '"Internal"（500）：是我们的故障，请将显示的请求编号发给我们。']),
    ], ['cannot-reach-laris', 'report-a-problem', 'api-access'], 'error|500|503|429|403|401|422|code|request id|api', 'ralat|kod|kebenaran', '错误|代码|权限|请求编号'),
  art('email-code-missing', ['The email code or invitation does not arrive', 'Kod e-mel atau jemputan tidak sampai', '收不到验证码或邀请邮件'],
    ['Look in spam, check the address, ask for a new one.', 'Lihat dalam spam, semak alamat, minta yang baharu.', '查看垃圾邮件，检查地址，重新发送。'], [
      steps(
        ['Wait a minute and look in Spam or Promotions.', 'Tunggu seminit dan lihat dalam Spam atau Promotions.', '等一分钟，并查看垃圾邮件或推广邮件。'],
        ['Check the address for typing mistakes. For your safety the page does not say whether an address is known.', 'Semak kesilapan ejaan alamat. Demi keselamatan, halaman tidak menyatakan sama ada alamat itu dikenali.', '检查邮箱是否输错。为了安全，页面不会说明该邮箱是否已注册。'],
        ['Press Send a new code. Only the newest code works, for 10 minutes.', 'Tekan Send a new code. Hanya kod terbaharu sah, selama 10 minit.', '点击"重新发送验证码"。只有最新的代码有效，有效期 10 分钟。'],
        ['An invitation: ask the owner to choose Resend invitation under Team.', 'Jemputan: minta pemilik memilih Resend invitation di bawah Team.', '邀请邮件：请负责人在"团队"中选择"重新发送邀请"。']),
      note('An Enterprise server sends email only after its owner has set up a mail account in the settings.', 'Pelayan Enterprise menghantar e-mel hanya selepas pemiliknya menyediakan akaun mel dalam tetapan.', 'Enterprise 服务器需由负责人在设置中配置邮箱账户后才能发送邮件。'),
    ], ['sign-in-problems', 'invite-your-team'], 'email|code|spam|invitation|not received|verify', 'e-mel|kod|spam|jemputan', '邮件|验证码|垃圾邮件|邀请'),
  art('changes-not-saved', ['LARIS says changes are paused, or is read-only', 'LARIS menyatakan perubahan dijeda, atau baca sahaja', 'LARIS 提示已暂停更改或处于只读状态'],
    ['It is about the licence. Everything you saved is still there.', 'Ini tentang lesen. Semua yang anda simpan masih ada.', '与许可证有关。已保存的内容都在。'], [
      steps(
        ['Owner: open Licence and read the status.', 'Pemilik: buka Licence dan baca statusnya.', '负责人：打开"许可证"查看状态。'],
        ['An unpaid bill: press Pay there. LARIS opens again by itself.', 'Bil belum dibayar: tekan Bayar di situ. LARIS dibuka semula sendiri.', '账单未付：在该页点击支付，LARIS 会自动恢复。'],
        ['Expired or missing: activate a waiting offer, paste a key, or press Request a licence.', 'Tamat atau tiada: aktifkan tawaran yang menunggu, tampal kunci, atau tekan Request a licence.', '已过期或缺失：激活待处理的许可证、粘贴密钥，或申请许可证。'],
        ['Enterprise, no answer from the licence service: check the server\'s internet, then press Check now.', 'Enterprise, tiada jawapan daripada perkhidmatan lesen: semak internet pelayan, kemudian tekan Check now.', 'Enterprise 未收到许可证服务回应：检查服务器网络，然后点击"立即检查"。'],
        ['The clock is wrong: set the date and time of the server to automatic.', 'Jam salah: tetapkan tarikh dan masa pelayan kepada automatik.', '时间不正确：将服务器的日期和时间设为自动。']),
      p('Staff: tell the owner. Only the owner can change the licence.', 'Staf: beritahu pemilik. Hanya pemilik boleh menukar lesen.', '员工：请告知负责人，只有负责人可以更改许可证。'),
    ], ['pay-your-plan', 'licence', 'enterprise-licence-check'], 'read only|paused|expired|cannot save|licence|clock', 'baca sahaja|dijeda|tamat|tidak dapat simpan', '只读|暂停|过期|无法保存|许可证'),
  art('windows-warning', ['"Windows protected your PC"', '"Windows protected your PC"', '"Windows 已保护你的电脑"'],
    ['Our Windows programs are not code-signed yet. Check the file before you run it.', 'Program Windows kami belum ditandatangani kod. Semak fail sebelum menjalankannya.', '我们的 Windows 程序尚未进行代码签名。运行前请先核对文件。'], [
      steps(
        ['Use only a file from the Downloads page here, or one we sent you.', 'Guna hanya fail dari halaman Muat turun di sini, atau yang kami hantar.', '只使用本站下载页的文件，或我们发送给您的文件。'],
        ['Open PowerShell in the folder and run: Get-FileHash .\\LARIS-Setup.exe (use the name of your file).', 'Buka PowerShell dalam folder itu dan jalankan: Get-FileHash .\\LARIS-Setup.exe (guna nama fail anda).', '在该文件夹中打开 PowerShell，运行：Get-FileHash .\\LARIS-Setup.exe（使用您的文件名）。'],
        ['Compare the result with the SHA-256 in our message. The Downloads page shows the first 16 characters. The same: choose More info, then Run anyway.', 'Bandingkan hasilnya dengan SHA-256 dalam mesej kami. Halaman Muat turun memaparkan 16 aksara pertama. Jika sama: pilih More info, kemudian Run anyway.', '将结果与我们消息中的 SHA-256 比较。下载页显示前 16 个字符。一致：选择"更多信息" > "仍要运行"。'],
        ['Different: do not run it. Delete it and write to us.', 'Berbeza: jangan jalankan. Padam dan tulis kepada kami.', '不一致：请勿运行。删除文件并联系我们。']),
      note('Do not switch off your antivirus for LARIS.', 'Jangan matikan antivirus anda untuk LARIS.', '请勿为了 LARIS 关闭杀毒软件。'),
    ], ['desktop-install', 'enterprise-windows'], 'smartscreen|unknown publisher|virus|sha256|run anyway|protected your pc', 'amaran windows|antivirus|penerbit tidak dikenali', '警告|杀毒|未知发布者|sha256'),
  art('report-a-problem', ['Report a problem so we can fix it fast', 'Lapor masalah supaya kami dapat membaikinya dengan cepat', '如何报告问题以便尽快解决'],
    ['What to send, and what never to send.', 'Apa yang perlu dihantar, dan apa yang tidak boleh dihantar.', '应该发送什么，绝不要发送什么。'], [
      p('Open Report a problem at the bottom of this page. You do not need an account, and our answer appears on a private page of your own.', 'Buka Lapor masalah di bawah halaman ini. Anda tidak memerlukan akaun, dan jawapan kami dipaparkan di halaman peribadi anda.', '打开本页底部的“报告问题”。无需账户，我们的答复会显示在您的专属页面上。'),
      steps(
        ['Which one: browser, desktop app, Android app or Enterprise, and its version (Settings, or the left side of the Enterprise window).', 'Yang mana: pelayar, aplikasi desktop, aplikasi Android atau Enterprise, dan versinya (Settings, atau sebelah kiri tetingkap Enterprise).', '使用的是哪个：浏览器、桌面版、安卓应用或 Enterprise，以及版本号（在设置中，或 Enterprise 窗口左侧）。'],
        ['What you did, what you expected, what happened, and the time.', 'Apa yang anda buat, apa yang dijangka, apa yang berlaku, dan masanya.', '您做了什么、预期结果、实际结果以及时间。'],
        ['The words of the error and the request id if one is shown. A screenshot helps: cover customer names first.', 'Ayat ralat dan id permintaan jika dipaparkan. Tangkapan skrin membantu: tutup nama pelanggan dahulu.', '错误文字以及显示的请求编号。截图会有帮助，请先遮盖客户姓名。'],
        ['Enterprise: the two support files from the Health check page.', 'Enterprise: dua fail sokongan daripada halaman Health check.', 'Enterprise：Health check 页面生成的两个支持文件。']),
      note('Never send a password, a sign-in code, a recovery code, an API key or your backup key. We will never ask for them.', 'Jangan sekali-kali menghantar kata laluan, kod log masuk, kod pemulihan, kunci API atau kunci sandaran. Kami tidak akan memintanya.', '切勿发送密码、登录代码、恢复码、API 密钥或备份密钥。我们绝不会索取这些信息。'),
    ], ['error-messages', 'enterprise-problems'], 'contact|bug|report|ticket|support|help|email', 'hubungi|lapor|tiket|sokongan|masalah', '联系|报告|支持|问题'),
]

export interface Topic { id: string; icon: IconName; title: Text; desc: Text; ids: string[] }
const topic = (id: string, icon: IconName, title: Text, desc: Text, ids: string): Topic => ({ id, icon, title, desc, ids: ids.split(' ') })

/** Every article of the Support centre, by topic. support.test.ts fails when an article is in no topic, or in two. */
export const TOPICS: Topic[] = [
  topic('getting-started', 'check', { en: 'Getting started', ms: 'Bermula', zh: '入门', ta: 'தொடங்குதல்' },
    { en: 'An account, the first settings, your team.', ms: 'Akaun, tetapan pertama, pasukan anda.', zh: '账户、首次设置、团队。', ta: 'கணக்கு, முதல் அமைப்புகள், உங்கள் குழு.' },
    'create-an-account first-things-to-set-up which-laris laris-on-a-phone invite-your-team language-and-look take-the-tour keyboard-shortcuts'),
  topic('sign-in', 'lock', { en: 'Signing in and security', ms: 'Log masuk dan keselamatan', zh: '登录与安全', ta: 'உள்நுழைவும் பாதுகாப்பும்' },
    { en: 'Passwords, two-step sign-in, a lost phone.', ms: 'Kata laluan, log masuk dua langkah, telefon hilang.', zh: '密码、两步登录、手机丢失。', ta: 'கடவுச்சொல், இரு படி உள்நுழைவு, தொலைந்த தொலைபேசி.' },
    'sign-in-problems account-and-password passkeys two-step-sign-in lost-phone google-sign-in'),
  topic('quotes', 'quote', { en: 'Quotes, customers and jobs', ms: 'Sebut harga, pelanggan dan kerja', zh: '报价、客户与工作', ta: 'மேற்கோள்கள், வாடிக்கையாளர்கள், வேலைகள்' },
    { en: 'From the first message to the finished job.', ms: 'Daripada mesej pertama hingga kerja siap.', zh: '从第一条消息到完成工作。', ta: 'முதல் செய்தி முதல் முடிந்த வேலை வரை.' },
    'approve-send-export-quote how-a-quote-is-priced connect-customer-bot link-staff-telegram customise-bot-messages bot-reactions follow-ups-and-tracker jobs-board get-paid-by-qr take-deposits-billplz invoices-and-myinvois online-shop'),
  topic('buying', 'contacts', { en: 'Suppliers and buying', ms: 'Pembekal dan pembelian', zh: '供应商与采购', ta: 'விநியோகஸ்தர்களும் கொள்முதலும்' },
    { en: 'Costs, price requests and orders from overseas.', ms: 'Kos, permintaan harga dan pesanan dari luar negara.', zh: '成本、询价与海外订单。', ta: 'செலவுகள், விலைக் கோரிக்கைகள், வெளிநாட்டு ஆர்டர்கள்.' },
    'ask-suppliers-and-catalog stale-costs buy-overseas'),
  topic('manage', 'settings', { en: 'Plan, roles, privacy and connections', ms: 'Pelan, peranan, privasi dan sambungan', zh: '套餐、角色、隐私与连接', ta: 'திட்டம், பங்குகள், தனியுரிமை, இணைப்புகள்' },
    { en: 'For the owner of the business.', ms: 'Untuk pemilik perniagaan.', zh: '适用于企业负责人。', ta: 'வணிக உரிமையாளருக்கு.' },
    'plans-and-limits pay-your-plan licence roles-and-hidden-costs privacy-basics ai-guide api-access'),
  topic('desktop', 'home', { en: 'Desktop app', ms: 'Aplikasi desktop', zh: '桌面版', ta: 'டெஸ்க்டாப் செயலி' },
    { en: 'Windows and Linux, beta.', ms: 'Windows dan Linux, beta.', zh: 'Windows 和 Linux，测试版。', ta: 'Windows, Linux, பீட்டா.' },
    'desktop-install desktop-first-steps desktop-lock-and-offline desktop-or-browser desktop-own-server desktop-update-remove'),
  topic('android', 'key', { en: 'Android app', ms: 'Aplikasi Android', zh: '安卓应用', ta: 'Android செயலி' },
    { en: 'Customers, jobs, deliveries and sign-ins on your phone, beta.', ms: 'Pelanggan, kerja, penghantaran dan log masuk pada telefon, beta.', zh: '在手机上处理客户、工作、送货和登录，测试版。', ta: 'தொலைபேசியில் வாடிக்கையாளர்கள், வேலைகள், டெலிவரிகள், உள்நுழைவு, பீட்டா.' },
    'android-sign-in android-work android-approve android-pair android-change-phone'),
  topic('enterprise', 'plug', { en: 'LARIS Enterprise', ms: 'LARIS Enterprise', zh: 'LARIS Enterprise', ta: 'LARIS Enterprise' },
    { en: 'LARIS on your own computer or server.', ms: 'LARIS pada komputer atau pelayan anda sendiri.', zh: '在自己的电脑或服务器上运行 LARIS。', ta: 'உங்கள் சொந்தக் கணினி அல்லது சர்வரில் LARIS.' },
    'enterprise-choose enterprise-windows enterprise-docker enterprise-linux enterprise-address enterprise-backups enterprise-updates enterprise-problems enterprise-commands enterprise-licence-check enterprise-remove'),
  topic('fix', 'warn', { en: 'Fix a problem', ms: 'Baiki masalah', zh: '解决问题', ta: 'சிக்கலைச் சரிசெய்' },
    { en: 'What a message means and what to do next.', ms: 'Maksud mesej dan apa yang perlu dibuat.', zh: '消息的含义和下一步操作。', ta: 'ஒரு செய்தியின் பொருளும் அடுத்து செய்ய வேண்டியதும்.' },
    'cannot-reach-laris error-messages email-code-missing changes-not-saved windows-warning report-a-problem'),
]

export const EVERY: Article[] = [...ARTICLES, ...SUPPORT]
export const findAny = (id?: string) => EVERY.find(a => a.id === id)
export const topicOf = (id: string) => TOPICS.find(x => x.ids.includes(id))
