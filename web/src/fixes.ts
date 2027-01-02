import type { Text } from './i18n'

// Problems and fixes (#/problems, Problems.tsx). Every message LARIS can show is a line of src/error_words.tsv, which the server gives out as /problems.tsv.
// Here stands why such a message comes and what to do, once for all messages with the same cause: the first reason whose `m` fits the English text has it.
// fixes.test.ts keeps the promise "every message": one that fits no reason fails the test. Guide languages: English, Malay, Chinese, like help/support.ts.
type L3 = [en: string, ms: string, zh: string]
const T = ([en, ms, zh]: L3): Text => ({ en, ms, zh })
export interface Reason { id: string; topic: TopicId; h: Text; why: Text; steps: Text[]; guide?: string; m: RegExp }
export type TopicId = 'signin' | 'plan' | 'papers' | 'money' | 'lhdn' | 'files' | 'ai' | 'chats' | 'online' | 'links' | 'typing' | 'server'
const r = (id: string, topic: TopicId, h: L3, why: L3, steps: L3[], m: RegExp, guide?: string): Reason => ({ id, topic, h: T(h), why: T(why), steps: steps.map(T), m, guide })

export const TOPIC: [TopicId, Text][] = [
  ['signin', { en: 'Signing in and your account', ms: 'Log masuk dan akaun anda', zh: '登录与账户', ta: 'உள்நுழைவும் உங்கள் கணக்கும்' }],
  ['plan', { en: 'Plans, limits and licence', ms: 'Pelan, had dan lesen', zh: '套餐、限额与许可证', ta: 'திட்டங்கள், வரம்புகள், உரிமம்' }],
  ['papers', { en: 'Quotes, orders and papers', ms: 'Sebut harga, pesanan dan dokumen', zh: '报价、订单与单据', ta: 'விலைக்கூறல்கள், ஆர்டர்கள், ஆவணங்கள்' }],
  ['money', { en: 'Payments and bills', ms: 'Bayaran dan bil', zh: '收款与账单', ta: 'கட்டணங்களும் பில்களும்' }],
  ['lhdn', { en: 'E-invoice (LHDN MyInvois)', ms: 'E-invois (LHDN MyInvois)', zh: '电子发票（LHDN MyInvois）', ta: 'மின்-விலைப்பட்டியல் (LHDN MyInvois)' }],
  ['files', { en: 'Files, photos and imports', ms: 'Fail, foto dan import', zh: '文件、照片与导入', ta: 'கோப்புகள், படங்கள், இறக்குமதி' }],
  ['ai', { en: 'AI and photo reading', ms: 'AI dan bacaan foto', zh: 'AI 与照片识别', ta: 'AI மற்றும் பட வாசிப்பு' }],
  ['chats', { en: 'WhatsApp, Telegram and email', ms: 'WhatsApp, Telegram dan e-mel', zh: 'WhatsApp、Telegram 与电邮', ta: 'WhatsApp, Telegram, மின்னஞ்சல்' }],
  ['online', { en: 'Websites and forms', ms: 'Laman web dan borang', zh: '网站与表单', ta: 'இணையதளங்களும் படிவங்களும்' }],
  ['links', { en: 'Connections to other services', ms: 'Sambungan ke perkhidmatan lain', zh: '与其他服务的连接', ta: 'பிற சேவைகளுடன் இணைப்புகள்' }],
  ['typing', { en: 'Something you typed or chose', ms: 'Sesuatu yang anda taip atau pilih', zh: '您输入或选择的内容', ta: 'நீங்கள் தட்டச்சு செய்தவை, தேர்ந்தவை' }],
  ['server', { en: 'LARIS itself and the connection', ms: 'LARIS sendiri dan sambungan', zh: 'LARIS 本身与网络', ta: 'LARIS மற்றும் இணைப்பு' }],
]

// Words of a status, a unit or a comparison: they stand inside other sentences and are no message of their own.
export const WORDS = /^(draft|sent|approved|accepted|rejected|superseded|void|cancelled|received|parsed|reviewed|issued|paid|expired|job_created|open|closed|done|quote|quotation|invoice|proforma|receipt|delivery order|credit note|customer|supplier|order|job|email|name|state|city|postcode|address|phone number|registered name|Tax Identification Number \(TIN\)|business registration number \(SSM\)|MSIC business activity code|Your business|The customer|AI messages|photo reads|AI tool lookups|Free|Contact us|same price|same lead time|Lowest price|and \{\}% on time|RM \{\} .*|\{\} days? (slower|faster)|Ranked by price.*|Back to normal: \{\}|\{\} line\(s\) need review)$/

const again: L3 = ['Wait a few minutes, then do it once more. Nothing you typed on other pages is lost.', 'Tunggu beberapa minit, kemudian cuba sekali lagi. Apa yang anda taip di halaman lain tidak hilang.', '等几分钟再试一次。您在其他页面输入的内容不会丢失。']
const status: L3 = ['If it stays, look at larisniaga.com/status: it shows which service has trouble.', 'Jika berterusan, lihat larisniaga.com/status: ia menunjukkan perkhidmatan mana yang bermasalah.', '如果仍未恢复，请查看 larisniaga.com/status，那里显示哪项服务有问题。']
const askOwner: L3 = ['If you are not the owner, ask the owner to do it. Settings with money, keys and people are theirs.', 'Jika anda bukan pemilik, minta pemilik melakukannya. Tetapan tentang wang, kunci dan orang ialah milik mereka.', '如果您不是老板，请让老板操作。涉及钱、密钥和人员的设置由老板管理。']
const reload: L3 = ['Reload the page, so that you see the newest state.', 'Muat semula halaman supaya anda melihat keadaan terkini.', '重新加载页面，查看最新状态。']
const runs: L3 = ['If this is a server of your own, tell the person who runs it exactly what the message says.', 'Jika ini pelayan anda sendiri, beritahu orang yang mengurusnya tepat apa yang tertulis.', '如果这是您自己的服务器，请把提示内容原样告诉管理服务器的人。']

export const REASONS: Reason[] = [
  r('forum', 'online', ['The Forum does not take what you wrote', 'Forum tidak menerima apa yang anda tulis', '论坛不接受您写的内容'],
    ['Everybody can read the Forum, so it checks names, keeps keys and passwords out, and our team can close a topic.', 'Semua orang boleh membaca Forum, jadi ia menyemak nama, menolak kunci dan kata laluan, dan pasukan kami boleh menutup topik.', '论坛人人可读，因此会检查名称、拦截密钥和密码，我们的团队也可以关闭主题。'], [
      ['Is it about a name? Choose another one. It may not look like the name of our team or of another person.', 'Tentang nama? Pilih yang lain. Ia tidak boleh menyerupai nama pasukan kami atau orang lain.', '与名称有关？请换一个，不能与我们的团队或他人相似。'],
      ['Is it about a key or a password? Take it out of the text. If it was ever shown to others, make a new one.', 'Tentang kunci atau kata laluan? Buangkannya daripada teks. Jika pernah dilihat orang lain, buat yang baharu.', '与密钥或密码有关？请从内容中删除；如果曾被他人看到，请重新生成。'],
      ['Is the topic closed? Write a new one and name the old title.', 'Topik sudah ditutup? Tulis topik baharu dan sebut tajuk lama.', '主题已关闭？请发起新主题并注明原标题。']],
    /([Tt]he Forum|our team\. Choose another|This topic is closed|topics under News|You wrote a lot in a short time)/, 'forum'),
  // ---- signing in
  r('wrong-password', 'signin', ['The user name, email or password is not accepted', 'Nama pengguna, e-mel atau kata laluan tidak diterima', '用户名、邮箱或密码不被接受'],
    ['What was typed does not match an account. For your safety LARIS does not say which part is wrong.', 'Apa yang ditaip tidak sepadan dengan mana-mana akaun. Demi keselamatan anda, LARIS tidak menyatakan bahagian mana yang salah.', '输入的内容与任何账户都不匹配。为了安全，LARIS 不会说明哪一部分有误。'], [
      ['Look at the password with the eye button, and check capital letters and the keyboard language.', 'Lihat kata laluan dengan butang mata, dan semak huruf besar serta bahasa papan kekunci.', '用眼睛按钮查看密码，检查大小写和键盘语言。'],
      ['You may type your email instead of your user name.', 'Anda boleh menaip e-mel sebagai ganti nama pengguna.', '可以用邮箱代替用户名。'],
      ['Press Forgot password to choose a new one. Staff without an email ask their owner.', 'Tekan Lupa kata laluan untuk memilih yang baharu. Staf tanpa e-mel meminta pemilik.', '点"忘记密码"设置新密码。没有邮箱的员工请找老板。']],
    /^(Current password is wrong|Password is wrong|Wrong (email|username|user name)|Type your password|No business uses this address|The code is right, but no owner|Google did not accept|This Google account|That Google account|Sign in with your password)/, 'sign-in-problems'),
  r('new-password', 'signin', ['The new password or user name cannot be used', 'Kata laluan atau nama pengguna baharu tidak boleh digunakan', '新密码或用户名无法使用'],
    ['It is easy to guess, or somebody already has it.', 'Ia mudah diteka, atau sudah digunakan orang lain.', '它太容易被猜到，或已被别人使用。'], [
      ['For a password, put three or four words together that do not belong together.', 'Untuk kata laluan, gabungkan tiga atau empat perkataan yang tiada kaitan.', '密码可用三四个互不相关的词组成。'],
      ['For a user name, add your shop or a number.', 'Untuk nama pengguna, tambah nama kedai atau nombor.', '用户名可加上店名或数字。']],
    /^(That password is too common|The password cannot be the same|That username is already|Somebody else in your business uses|That is your address already|That email already has an account|That person already has an account)/, 'create-an-account'),
  r('too-many-tries', 'signin', ['Too many tries, so you have to wait', 'Terlalu banyak cubaan, jadi anda perlu menunggu', '尝试次数过多，需要等待'],
    ['LARIS counts tries, so that nobody can guess a password or flood a page. The count is emptied by itself.', 'LARIS mengira cubaan supaya tiada sesiapa boleh meneka kata laluan atau membanjiri halaman. Kiraan dikosongkan dengan sendirinya.', 'LARIS 会统计尝试次数，防止有人猜密码或大量提交。计数会自动清零。'], [
      ['Wait as long as the message says. If it names no time, wait 15 minutes. Trying sooner can make it longer.', 'Tunggu selama yang dinyatakan. Jika tiada masa disebut, tunggu 15 minit. Mencuba lebih awal boleh memanjangkannya.', '按提示的时间等待；没有写明时间则等 15 分钟。过早重试可能会延长等待。'],
      ['Did you not try anything? Somebody else may have. Turn on two-step sign-in and look at Devices and sessions under Account.', 'Anda tidak mencuba apa-apa? Mungkin orang lain. Hidupkan log masuk dua langkah dan lihat Peranti dan sesi di bawah Akaun.', '不是您尝试的？可能是别人。请开启两步登录，并在"账户"查看"设备和会话"。'],
      ['Is it your own program with a key? Let it ask less often and wait when LARIS says 429.', 'Program anda sendiri dengan kunci? Biar ia bertanya lebih jarang dan tunggu apabila LARIS menjawab 429.', '是您自己的程序在使用密钥？请降低请求频率，收到 429 时先等待。']],
    /^(Too many (?!people)|Slow down|at most \{\} requests a minute|This invitation was sent again too often|You can check 6 times|You can send 3 licence|at most (60|200) |Too many requests)/, 'sign-in-problems'),
  r('code-not-right', 'signin', ['The code is not right or is too old', 'Kod tidak betul atau sudah lama', '验证码不正确或已过期'],
    ['Each code works for a short time and once. A newer code makes the older one useless, and an authenticator app needs the right time on the phone.', 'Setiap kod berfungsi sekejap dan sekali sahaja. Kod baharu membatalkan kod lama, dan aplikasi pengesah memerlukan masa telefon yang betul.', '每个验证码只在短时间内有效，且只能用一次。新码会使旧码失效；验证器应用需要手机时间准确。'], [
      ['Use the code from the newest email or message, and type it without spaces.', 'Guna kod daripada e-mel atau mesej terbaharu, dan taip tanpa ruang.', '使用最新邮件或消息中的验证码，输入时不要加空格。'],
      ['For an authenticator app, set the time of the phone to automatic.', 'Untuk aplikasi pengesah, tetapkan masa telefon kepada automatik.', '如使用验证器应用，请把手机时间设为自动。'],
      ['Ask for a new code if it still does not fit. You can also use one of your recovery codes.', 'Minta kod baharu jika masih tidak sepadan. Anda juga boleh menggunakan kod pemulihan.', '仍不正确就重新获取验证码，也可使用恢复码。']],
    /^(That code|This code is not valid|Enter the code from your|We e-mailed a code|A code was just sent|We could not e-mail a code|The phone's clock|That QR code is used up|This code is not in use|That is not this business's recovery|To change this, type a recovery code|That link is no longer good)/, 'email-code-missing'),
  r('approve-on-phone', 'signin', ['The approval on the phone did not work', 'Kelulusan di telefon tidak berjaya', '手机批准未成功'],
    ['The request was refused, ran out of time, or the phone is not paired with this account any more.', 'Permintaan ditolak, tamat masa, atau telefon tidak lagi dipasangkan dengan akaun ini.', '请求被拒绝、已超时，或手机已不再与此账户配对。'], [
      ['Sign in again and open the LARIS app right away. Compare the number on both screens before you approve.', 'Log masuk semula dan terus buka aplikasi LARIS. Bandingkan nombor pada kedua-dua skrin sebelum meluluskan.', '重新登录并立即打开 LARIS 应用。批准前请核对两个屏幕上的数字。'],
      ['If the phone is not recognised, pair it again under Account.', 'Jika telefon tidak dikenali, pasangkan semula di bawah Akaun.', '如果手机未被识别，请在"账户"重新配对。'],
      ['If you refused a request you did not start, change your password now.', 'Jika anda menolak permintaan yang bukan anda mulakan, tukar kata laluan sekarang.', '如果您拒绝了并非自己发起的请求，请立即更改密码。']],
    /^(Open the LARIS app on your phone|Pair a phone first|The phone could not|The sign-in was refused|It was refused on the phone|That sign-in|The request ran out|That request is gone|This is the only phone|This phone|phone not found|verification failed|Confirm that it is you|session not found)/, 'android-approve'),
  r('approved-device', 'signin', ['This device or network is not approved', 'Peranti atau rangkaian ini belum diluluskan', '此设备或网络未获批准'],
    ['The owner lets only known devices or network addresses sign in.', 'Pemilik hanya membenarkan peranti atau alamat rangkaian yang dikenali.', '老板只允许已知设备或网络地址登录。'], [
      ['Ask the owner to open Settings, Approved devices, and approve the newest entry.', 'Minta pemilik membuka Tetapan, Peranti diluluskan, dan meluluskan entri terbaharu.', '请老板打开"设置"、"已批准设备"，批准最新一项。'],
      ['A new browser, or one whose data was cleared, counts as a new device.', 'Pelayar baharu, atau yang datanya dikosongkan, dikira sebagai peranti baharu.', '新浏览器或清除过数据的浏览器都算新设备。'],
      ['The owner has no device left? They confirm by email and come back in.', 'Pemilik tiada peranti lagi? Mereka sahkan melalui e-mel untuk masuk semula.', '老板没有可用设备？可通过邮箱确认后重新进入。']],
    /(approved devices|Approved devices|this device is new|The owner refused this device|device you are using|devices per person|approved network|each line must be an IP|your own address \(\{\}\) is not|^Confirm your email address first, under Account|first one approved)/, 'approved-devices'),
  r('two-step', 'signin', ['Two-step sign-in has to be on, or cannot be switched off', 'Log masuk dua langkah perlu dihidupkan, atau tidak boleh dimatikan', '必须开启两步登录，或无法关闭'],
    ['Your business asks everybody for a second step, or the last way you have would be gone.', 'Perniagaan anda meminta langkah kedua daripada semua orang, atau cara terakhir anda akan hilang.', '您的商家要求每个人都使用第二步验证，或者关闭后您将没有其他方式。'], [
      ['Open Account, Two-step sign-in, and set up one way: LARIS on your phone, an authenticator app or a code by email.', 'Buka Akaun, Log masuk dua langkah, dan sediakan satu cara: LARIS di telefon, aplikasi pengesah atau kod e-mel.', '打开"账户"、"两步登录"，设置一种方式：手机上的 LARIS、验证器应用或邮件验证码。'],
      ['Keep the recovery codes on paper. They let you in without the phone.', 'Simpan kod pemulihan di atas kertas. Ia membolehkan anda masuk tanpa telefon.', '把恢复码写在纸上保存，没有手机时可用它登录。'],
      ['To switch one way off, switch another one on first.', 'Untuk mematikan satu cara, hidupkan cara lain dahulu.', '要关闭一种方式，请先开启另一种。']],
    /(two-step sign-in|Two-step sign-in|Switch your own off from the Account)/, 'two-step-sign-in'),
  r('passkey', 'signin', ['A passkey does not work', 'Kunci laluan tidak berfungsi', '通行密钥无法使用'],
    ['A passkey belongs to one web address and one device or password manager.', 'Kunci laluan terikat pada satu alamat web dan satu peranti atau pengurus kata laluan.', '通行密钥只属于一个网址，以及一台设备或一个密码管理器。'], [
      ['Sign in with your password, then add the passkey again under Account.', 'Log masuk dengan kata laluan, kemudian tambah kunci laluan semula di bawah Akaun.', '先用密码登录，再在"账户"重新添加通行密钥。'],
      ['Passkeys made on laris.larmkx.com do not work on larisniaga.com. Remove the old one.', 'Kunci laluan yang dibuat di laris.larmkx.com tidak berfungsi di larisniaga.com. Buang yang lama.', '在 laris.larmkx.com 创建的通行密钥不能用于 larisniaga.com，请删除旧的。']],
    /passkey|Passkey/, 'passkeys'),
  r('invitation', 'signin', ['An invitation or link no longer works', 'Jemputan atau pautan tidak lagi berfungsi', '邀请或链接已失效'],
    ['Links in emails and chats end after some days, work once, or were replaced by a newer one.', 'Pautan dalam e-mel dan sembang tamat selepas beberapa hari, berfungsi sekali, atau telah diganti.', '邮件和聊天中的链接几天后会过期、只能使用一次，或已被新链接取代。'], [
      ['Look for a newer email or message with a link.', 'Cari e-mel atau mesej yang lebih baharu dengan pautan.', '找找是否有更新的邮件或消息。'],
      ['Ask whoever sent it for a new one. For an invitation the owner presses Send again under Team.', 'Minta yang baharu daripada pengirimnya. Untuk jemputan, pemilik menekan Hantar semula di bawah Pasukan.', '请发送者重新发一个。邀请可由老板在"团队"中点"再次发送"。'],
      ['Copy the whole address: some chats cut long links.', 'Salin seluruh alamat: sesetengah aplikasi sembang memotong pautan panjang.', '请复制完整网址：有些聊天应用会截断长链接。']],
    /^(This link|Only a pending|invitation not found|A reset for this address|This reset is not|This took too long|Start again|missing or invalid key|This upload address|This quotation has already been decided|this quote is past its validity|That time has just|This page belongs|This page is not available|This is not here|That conflicts.*never|A quote was already sent on this link|This one was already answered)/, 'invite-your-team'),
  r('not-allowed', 'signin', ['Your role may not do this', 'Peranan anda tidak dibenarkan melakukan ini', '您的角色没有此权限'],
    ['The owner decides what each role may see and do. Some things stay with the owner for good.', 'Pemilik menentukan apa yang boleh dilihat dan dibuat oleh setiap peranan. Sesetengah perkara kekal pada pemilik.', '每个角色能看什么、做什么由老板决定，有些操作始终只归老板。'], [
      ['Ask the owner to do it, or to tick it for your role under Roles.', 'Minta pemilik melakukannya, atau menandakannya untuk peranan anda di bawah Peranan.', '请老板操作，或在"角色"中为您的角色勾选该项。'],
      ['After a change, reload the page once.', 'Selepas perubahan, muat semula halaman sekali.', '更改后请重新加载页面。'],
      ['With a key or an AI tool: an owner opens Connect to external platforms and allows it there.', 'Dengan kunci atau alat AI: pemilik membuka Sambung ke platform luar dan membenarkannya di sana.', '如使用密钥或 AI 工具：请老板打开"连接外部平台"并在那里允许。']],
    /(An AI tool has its own limits|only the owner|owner role required|your role|^role \{\}|is not an owner|needs the owner|only the owner|^you (are not|cannot) |not waiting for your sign-off|someone else must approve|approver|An API token cannot|This key may not|Sign in to LARIS to do this|an AI tool can never|The owner role cannot|System roles|must be at least one active owner|People still hold this role|only an approver|These limits|these limits are|You would lock yourself|an active person|must be an active person|assignee|that delegation is not|no such delegation|no such role|role not found|a role needs|A role with|choose one of your staff roles|user not found|unknown user)/, 'invite-your-team'),
  r('verify-email', 'signin', ['LARIS needs an email address of you that is confirmed', 'LARIS memerlukan e-mel anda yang telah disahkan', 'LARIS 需要您已验证的邮箱'],
    ['A licence, a reply or a way back into the account goes to that address, so LARIS first has to know that it is yours.', 'Lesen, jawapan atau cara kembali ke akaun dihantar ke alamat itu, jadi LARIS perlu tahu ia milik anda.', '许可证、答复或找回账户的方式都会发到该邮箱，所以要先确认它属于您。'], [
      ['Open Account, add your email and type the code we send.', 'Buka Akaun, tambah e-mel anda dan taip kod yang kami hantar.', '打开"账户"，添加邮箱并输入我们发送的验证码。'],
      ['Nothing arrives? Look in spam, and check the spelling.', 'Tiada apa-apa tiba? Lihat dalam spam, dan semak ejaan.', '没收到？请查看垃圾邮件并检查拼写。']],
    /^(?!Billplz).*(verified email|verify an e-mail|needs an email address so we|Confirm your email|no owner with a verified|No owner with this verified)/, 'your-email'),

  // ---- plans and licence
  r('read-only', 'plan', ['Changes are paused, and you can only read', 'Perubahan dijeda, dan anda hanya boleh membaca', '更改已暂停，目前只能查看'],
    ['The licence ran out, was withdrawn or is not for this installation, or the LARIS team limited the account. Your records stay, and you can download them.', 'Lesen tamat, ditarik balik atau bukan untuk pemasangan ini, atau pasukan LARIS mengehadkan akaun. Rekod anda kekal dan boleh dimuat turun.', '许可证已过期、被撤回或不适用于此安装，或 LARIS 团队限制了账户。您的记录仍在，并可下载。'], [
      ['Open Licence. It says what is wrong and what you can press.', 'Buka Lesen. Ia menyatakan apa yang salah dan apa yang boleh ditekan.', '打开"许可证"，那里说明问题和可用的操作。'],
      askOwner,
      ['Is there a notice of the LARIS team? It has a button to answer.', 'Ada notis daripada pasukan LARIS? Ia mempunyai butang untuk menjawab.', '如有 LARIS 团队的通知，可用其中的按钮回复。']],
    /(read-only|withdrew this licence|expired or was withdrawn|licence key is needed|There is no licence waiting|This licence|That licence|No such licence|no licence to revoke|does not enforce licences|Your LARIS account is|good standing|Warn the owner first|Write the reason: the owner|Activate your licence key|The server cannot confirm today's date|LARIS could not confirm)/, 'changes-not-saved'),
  r('monthly-limit', 'plan', ['The number of your plan for this month is used up', 'Jumlah pelan anda untuk bulan ini sudah habis', '本月套餐用量已用完'],
    ['Every plan has numbers for a month: AI messages, photo reads, lookups and quotes. They start again on the 1st.', 'Setiap pelan mempunyai jumlah bulanan: mesej AI, bacaan foto, carian dan sebut harga. Ia bermula semula pada 1 hari bulan.', '每个套餐都有每月用量：AI 消息、照片识别、查询和报价。每月 1 日重新计算。'], [
      ['See what is left under Settings, AI activity, and on the Licence page.', 'Lihat baki di bawah Tetapan, Aktiviti AI, dan di halaman Lesen.', '在"设置"、"AI 活动"和"许可证"页面查看剩余用量。'],
      ['Typing by hand is never limited. Only the quotes of the Free plan are counted.', 'Menaip sendiri tidak dihadkan. Hanya sebut harga pelan Free dikira.', '手动输入不受限制，只有 Free 套餐的报价会计数。'],
      ['A larger plan has more, and starts at once.', 'Pelan lebih besar memberi lebih banyak, dan bermula serta-merta.', '更高套餐用量更多，立即生效。']],
    /(allowance|includes \{\} quotes a month|Your plan allows \{\} answers)/, 'plans-and-limits'),
  r('plan-limit', 'plan', ['Your plan does not include this, or a limit is reached', 'Pelan anda tidak termasuk ini, atau had telah dicapai', '您的套餐不包含此项，或已达上限'],
    ['A plan has a number of people, pages and places. Some parts are switched off by the owner or are not in the licence.', 'Pelan mempunyai bilangan orang, halaman dan tempat. Sesetengah bahagian dimatikan oleh pemilik atau tiada dalam lesen.', '套餐限定了人数、页面和名额。有些部分被老板关闭，或不在许可证内。'], [
      ['Look at Licence: it lists what your plan has and what you use.', 'Lihat Lesen: ia menyenaraikan kandungan pelan anda dan penggunaannya.', '查看"许可证"：列有套餐内容和使用情况。'],
      ['Free a place: deactivate people who left, or remove what you no longer need.', 'Kosongkan tempat: nyahaktifkan orang yang sudah berhenti, atau buang yang tidak diperlukan.', '腾出名额：停用已离开的人，或删除不再需要的内容。'],
      ['Or choose a larger plan. The owner does that under Licence.', 'Atau pilih pelan lebih besar. Pemilik melakukannya di bawah Lesen.', '或选择更高套餐，由老板在"许可证"中操作。']],
    /(Your plan|covers \{\} users|Your licence covers|That plan covers|this installation|places on the|LARIS is full|no room for another business|Free plan|already on this plan|no paid plan to change|No such plan|Extra photo reads|is not in your licence|switched off for your business|buying from overseas is|One connection covers|You have 10 bots|loyalty points are switched off|No such feature|does not hand out addresses)/, 'plans-and-limits'),

  // ---- websites and forms
  r('form-cannot-publish', 'online', ['A form or website cannot be published yet', 'Borang atau laman web belum boleh diterbitkan', '表单或网站还不能发布'],
    ['Something is missing, or it asks for what nobody should type into a web page.', 'Ada yang belum lengkap, atau ia meminta sesuatu yang tidak patut ditaip di laman web.', '还有内容未填，或要求了不该在网页上输入的信息。'], [
      ['Press Publish once more: the editor opens the place that needs you.', 'Tekan Terbitkan sekali lagi: editor membuka tempat yang perlu dibetulkan.', '再点一次"发布"：编辑器会打开需要处理的地方。'],
      ['Take out every question for a password, PIN, one-time code or card number. LARIS never publishes those.', 'Buang setiap soalan tentang kata laluan, PIN, kod sekali guna atau nombor kad. LARIS tidak akan menerbitkannya.', '删除所有索要密码、PIN、一次性验证码或银行卡号的问题，LARIS 不会发布这类内容。'],
      ['Prefer to send it half finished? Use the draft link under Share.', 'Mahu tunjukkan sebelum siap? Guna pautan draf di bawah Kongsi.', '想先给人看半成品？请用"分享"中的草稿链接。']],
    /^(Question \{\}|A form may not|Add a question, or|two questions|the same choice|Only one question|Publish the form first|The website is not finished|One section of the page|At most \{\} forms|At most \{\} save points|form not found|answer not found|save point not found|Customers see this version|Customers see these files|Form \{\} in the file|The file could not be read as a form|A file with forms|a picture on the page|a WhatsApp button|add a banner|show at least one|the text and button colours|shop not found|at most \{\} pictures)/, 'laris-forms'),
  r('own-website-files', 'online', ['Your own website files are not accepted', 'Fail laman web anda tidak diterima', '您自己的网站文件不被接受'],
    ['A website of your own has to be plain web files within the limits, with its start page at the top.', 'Laman web sendiri mestilah fail web biasa dalam had yang ditetapkan, dengan halaman mula di peringkat teratas.', '自己的网站必须是限额内的普通网页文件，首页放在最上层。'], [
      ['Zip the files themselves, not the folder around them, so that index.html lies at the top.', 'Zip fail itu sendiri, bukan folder luarnya, supaya index.html berada di atas.', '请直接压缩文件本身，不要连外层文件夹一起，让 index.html 位于最上层。'],
      ['Make pictures smaller, for example 1600 pixels wide as WebP or JPEG.', 'Kecilkan gambar, contohnya lebar 1600 piksel sebagai WebP atau JPEG.', '缩小图片，例如宽 1600 像素的 WebP 或 JPEG。'],
      ['PHP and WordPress do not run here. Export plain HTML.', 'PHP dan WordPress tidak berjalan di sini. Eksport HTML biasa.', '这里不能运行 PHP 或 WordPress，请导出普通 HTML。']],
    /(zip|index\.html|at most \{\} files|one of the files is over|^the file is over 10 MB|picture over 6 MB|upload your website first|send files with a path|does not fit in the storage|A shop website may not)/, 'own-shop-website'),

  // ---- e-invoice
  r('lhdn-busy', 'lhdn', ['LHDN did not answer, or asks us to wait', 'LHDN tidak menjawab, atau meminta kami menunggu', 'LHDN 没有响应，或要求稍候'],
    ['MyInvois is a service of LHDN. It is sometimes slow or closed for work, and it takes only so many questions a minute.', 'MyInvois ialah perkhidmatan LHDN. Kadangkala ia perlahan atau diselenggara, dan hanya menerima sebilangan permintaan seminit.', 'MyInvois 是 LHDN 的服务，有时较慢或正在维护，每分钟只接受有限次数的请求。'], [
      ['Wait ten minutes and press the button once more. An invoice is not sent twice: LHDN refuses the same one.', 'Tunggu sepuluh minit dan tekan butang sekali lagi. Invois tidak dihantar dua kali: LHDN menolak yang sama.', '等十分钟再点一次按钮。发票不会重复提交，LHDN 会拒绝相同的单据。'],
      ['Look at the status of MyInvois in the LHDN portal if it lasts longer than a day.', 'Lihat status MyInvois di portal LHDN jika berlanjutan lebih sehari.', '如超过一天仍未恢复，请到 LHDN 门户查看 MyInvois 状态。']],
    /^(LHDN (could not|login failed|allows only|asked us|status check|already received|MyInvois could|has no such))/, 'invoices-and-myinvois'),
  r('lhdn-set-up', 'lhdn', ['E-invoice is not set up yet', 'E-invois belum disediakan', '电子发票尚未设置'],
    ['LHDN asks for your tax number, your business activity and your address, and you have to let LARIS send for you.', 'LHDN memerlukan nombor cukai, aktiviti perniagaan dan alamat anda, dan anda perlu membenarkan LARIS menghantar bagi pihak anda.', 'LHDN 需要您的税号、业务活动和地址，并且您要授权 LARIS 代为提交。'], [
      ['Open Settings, E-invoice, and fill in every line: TIN, SSM number, MSIC code, state, postcode, city.', 'Buka Tetapan, E-invois, dan isi setiap baris: TIN, nombor SSM, kod MSIC, negeri, poskod, bandar.', '打开"设置"、"电子发票"，填写每一项：TIN、SSM 号码、MSIC 代码、州属、邮编、城市。'],
      ['In the MyInvois portal, add LARIS as an intermediary.', 'Dalam portal MyInvois, tambah LARIS sebagai perantara.', '在 MyInvois 门户中把 LARIS 添加为中介。'],
      ['Until then your ordinary invoices work as always.', 'Sementara itu, invois biasa anda berfungsi seperti biasa.', '在此之前，普通发票照常使用。']],
    /(Sending to LHDN is not|e-invoice details|Your business: |LHDN refused the login|did not let LARIS send|Save your TIN|Save the customer's TIN|Choose your SST taxable|taxable period|SST-registered|digit export code)/, 'invoices-and-myinvois'),
  r('lhdn-refused', 'lhdn', ['LHDN would refuse this document', 'LHDN akan menolak dokumen ini', 'LHDN 会拒绝此单据'],
    ['A detail of the customer, the supplier or the sums is missing or does not fit the rules of LHDN.', 'Butiran pelanggan, pembekal atau jumlah tiada atau tidak menepati peraturan LHDN.', '顾客、供应商或金额的某项资料缺失，或不符合 LHDN 的规则。'], [
      ['Read which detail the message names, and repair it in Customers or in the Address book.', 'Baca butiran yang dinamakan, dan betulkan dalam Pelanggan atau Buku alamat.', '查看提示中指出的资料，在"客户"或"通讯录"中修正。'],
      ['A customer without a TIN goes into the consolidated e-invoice after the month has ended.', 'Pelanggan tanpa TIN dimasukkan dalam e-invois gabungan selepas bulan berakhir.', '没有 TIN 的顾客在月底后并入汇总电子发票。'],
      ['If the sums do not agree, do not send it. Report it to us with the number of the invoice.', 'Jika jumlah tidak sama, jangan hantar. Laporkan kepada kami dengan nombor invois.', '如果金额不一致，请不要提交，并把发票号码告诉我们。']],
    /(LHDN|e-invoice|E-invoice|The customer: |TIN|self-billed|customs clearance|no unsent invoices|\{\}: \{\} is missing|the document has no lines)/, 'invoices-and-myinvois'),

  // ---- payments
  r('billplz-stripe', 'money', ['Paying online is not connected, or the service refused', 'Bayaran dalam talian belum disambung, atau ditolak', '在线付款未连接，或被拒绝'],
    ['The money goes through Billplz, a service of its own. It needs your keys, a payer who can be reached, and https.', 'Wang melalui Billplz, perkhidmatan berasingan. Ia memerlukan kunci anda, pembayar yang boleh dihubungi, dan https.', '款项通过独立的 Billplz 服务处理，需要您的密钥、可联系的付款人以及 https。'], [
      ['If it says it could not be reached, wait a minute and press again. Nobody was charged.', 'Jika tidak dapat dihubungi, tunggu seminit dan tekan lagi. Tiada sesiapa dicaj.', '如果提示无法连接，等一分钟再点。没有人被扣款。'],
      ['The owner checks both keys under Settings, Getting paid. A sandbox key does not work for real money.', 'Pemilik menyemak kedua-dua kunci di bawah Tetapan, Terima bayaran. Kunci sandbox tidak berfungsi untuk wang sebenar.', '老板在"设置"、"收款"检查两个密钥。沙盒密钥不能用于真实收款。'],
      ['Add an email or phone number to the customer.', 'Tambah e-mel atau nombor telefon pada pelanggan.', '为顾客添加邮箱或电话。']],
    /(Billplz|Stripe|payment page could not|Online payment is not|Copy both keys|no deposit link)/, 'take-deposits-billplz'),
  r('payment-qr', 'money', ['Your payment QR is not accepted', 'QR bayaran anda tidak diterima', '您的收款二维码不被接受'],
    ['LARIS reads the code before it keeps it, so that customers never pay to the wrong place.', 'LARIS membaca kod itu sebelum menyimpannya supaya pelanggan tidak membayar ke tempat yang salah.', 'LARIS 在保存前会读取二维码，避免顾客付错地方。'], [
      ['Use the DuitNow QR your bank gives you to print and keep, not the one for a single payment.', 'Guna QR DuitNow yang diberi bank untuk dicetak, bukan yang untuk satu bayaran.', '请使用银行给您打印保存的 DuitNow 二维码，而非单次付款用的。'],
      ['Take the picture straight on, in good light, with the whole square. A screenshot is best.', 'Ambil gambar tepat dari depan, cahaya cukup, seluruh petak kelihatan. Tangkapan skrin paling baik.', '正面拍摄、光线充足、完整显示二维码。截图效果最好。']],
    /(QR|checksum does not match|field is cut short|amount must be between RM0\.01)/, 'get-paid-by-qr'),
  r('supplier-bill', 'money', ['A supplier bill cannot be saved or paid like this', 'Bil pembekal tidak boleh disimpan atau dibayar begini', '供应商账单无法这样保存或付款'],
    ['The bill is there already, has payments, or its dates and amount do not fit.', 'Bil itu sudah ada, mempunyai bayaran, atau tarikh dan jumlahnya tidak sepadan.', '账单已存在、已有付款，或日期和金额不符。'], [
      ['Search for the number of the bill under Bills to pay before you type it again.', 'Cari nombor bil di bawah Bil untuk dibayar sebelum menaipnya semula.', '重新输入前，先在"应付账单"中搜索账单号码。'],
      ['Check both dates, and how much is still owed.', 'Semak kedua-dua tarikh, dan berapa yang masih terhutang.', '检查两个日期和尚欠金额。'],
      ['To change a bill with payments, take the payments back first.', 'Untuk mengubah bil yang ada bayaran, batalkan bayaran itu dahulu.', '要更改已有付款的账单，请先撤回付款。']],
    /(this bill|This bill|The bill's|supplier's bill|bill not found|due date is before the bill|so it has no bill|Choose a supplier from|supplier order not found|refund of that bill)/, 'bills-to-pay'),
  r('money-recorded', 'money', ['Money is already written down for this order', 'Wang sudah direkodkan untuk pesanan ini', '此订单已有收款记录'],
    ['LARIS never removes money quietly. A payment is taken back by its opposite, and only then can the order change.', 'LARIS tidak membuang rekod wang secara senyap. Bayaran dibalikkan dahulu, kemudian pesanan boleh diubah.', 'LARIS 不会悄悄删除款项记录。必须先冲销付款，订单才能更改。'], [
      ['Open the order and look at its payments.', 'Buka pesanan dan lihat bayarannya.', '打开订单查看付款。'],
      ['Reverse the payment that is wrong, with the reason. In the desktop app and the phone app this is next to the payment.', 'Balikkan bayaran yang salah, dengan sebabnya. Dalam aplikasi desktop dan telefon ia di sebelah bayaran.', '冲销错误的付款并写明原因。在桌面版和手机应用中，按钮就在付款旁边。'],
      ['Then change, void or cancel the order.', 'Kemudian ubah, batalkan dokumen atau pesanan itu.', '然后再更改、作废或取消订单。']],
    /(money has been|still owed on this order|already paid|payment not found|reversal|Nothing is due|deposit|has been paid, so|not paid more than they owe|paid_on|You already told the shop|no such running cost|running cost is|spent_on|credit hold|The amount has changed|receipt is voided)/, 'get-paid-by-qr'),

  // ---- AI
  r('ai-off', 'ai', ['The AI is switched off or needs your agreement', 'AI dimatikan atau memerlukan persetujuan anda', 'AI 已关闭或需要您同意'],
    ['LARIS gives nothing to an AI before the owner has read the notice and agreed.', 'LARIS tidak memberi apa-apa kepada AI sebelum pemilik membaca notis dan bersetuju.', '在老板阅读说明并同意之前，LARIS 不会向 AI 提供任何内容。'], [
      ['The owner opens Settings, AI, reads the notice and ticks the box.', 'Pemilik membuka Tetapan, AI, membaca notis dan menandakan kotak.', '老板打开"设置"、"AI"，阅读说明并勾选。'],
      ['For Claude, Codex and other tools, also switch on Guide plus my data.', 'Untuk Claude, Codex dan alat lain, hidupkan juga Panduan serta data saya.', '使用 Claude、Codex 等工具时，还需开启"指南加我的数据"。'],
      ['Everything else in LARIS works without the AI.', 'Semua yang lain dalam LARIS berfungsi tanpa AI.', 'LARIS 的其他功能无需 AI 也能使用。']],
    /(AI settings|AI notice|Agree to AI|AI is not switched on|AI guide|not agreed to AI|owner has paused this connection|reached its end date|no longer an owner there|not an MCP key|photo reading is not set up)/, 'ai-tools'),
  r('ai-service', 'ai', ['The AI did not answer', 'AI tidak menjawab', 'AI 没有响应'],
    ['The AI runs as a service of its own. It may be busy, or your own AI server is not reachable.', 'AI berjalan sebagai perkhidmatan berasingan. Ia mungkin sibuk, atau pelayan AI anda tidak dapat dihubungi.', 'AI 是独立运行的服务，可能正忙，或您自己的 AI 服务器无法连接。'], [
      ['Try again in a minute. Nothing was saved.', 'Cuba lagi dalam seminit. Tiada apa-apa disimpan.', '一分钟后再试。没有保存任何内容。'],
      ['In a hurry? Type the lines yourself. It always works.', 'Tergesa-gesa? Taip sendiri barisnya. Cara itu sentiasa berfungsi.', '着急的话可以自己输入各行，随时可用。'],
      ['With your own AI server: check its address, the model name and the key in AI settings.', 'Dengan pelayan AI sendiri: semak alamat, nama model dan kunci dalam tetapan AI.', '如使用自己的 AI 服务器，请在 AI 设置中检查地址、模型名称和密钥。']],
    /(AI cannot read|AI service|AI server|vision service|The question is too long|saved key cannot be read|could not price|That address could not be found|Write your question)/, 'enterprise-ai'),
  r('photo-unreadable', 'ai', ['A photo or paper could not be read', 'Foto atau dokumen tidak dapat dibaca', '照片或单据无法识别'],
    ['The writing is too small, too dark, bent, or LARIS found no item with a quantity.', 'Tulisan terlalu kecil, gelap atau melengkung, atau LARIS tidak menemui barang dengan kuantiti.', '文字太小、太暗或弯曲，或 LARIS 没有找到带数量的项目。'], [
      ['Lay the paper flat, take it from above in daylight, and let it fill the picture.', 'Letakkan kertas rata, ambil dari atas pada cahaya siang, dan penuhkan gambar.', '把纸放平，在日光下从正上方拍摄，让纸张占满画面。'],
      ['Send the file itself instead of a picture of the screen, if you have it.', 'Hantar fail asal, bukan gambar skrin, jika ada.', '如有原文件，请直接发送，不要拍屏幕。'],
      ['Or type the lines by hand.', 'Atau taip barisnya sendiri.', '或手动输入各行。']],
    /(no (text|line items|price was|picture)|could not read the (document|receipt|slip)|could not find an item|paper could not be read|photo cannot be read|key the (lines|products)|has no text to read|PDF has no text layer|has no cut-out|photo removed|too much detail|The link does not.*never)/, 'error-messages'),

  // ---- files
  r('file-too-big', 'files', ['The file is too big', 'Fail terlalu besar', '文件太大'],
    ['Every upload has a limit, so that one file cannot stop LARIS for others.', 'Setiap muat naik mempunyai had supaya satu fail tidak mengganggu orang lain.', '每次上传都有大小限制，避免一个文件影响其他人。'], [
      ['Make a photo smaller: send it through WhatsApp to yourself, or take a screenshot of it.', 'Kecilkan foto: hantar kepada diri sendiri melalui WhatsApp, atau ambil tangkapan skrin.', '缩小照片：用 WhatsApp 发给自己，或截图。'],
      ['Split a long list into two files.', 'Bahagikan senarai panjang kepada dua fail.', '把长清单分成两个文件。'],
      ['For a 3D model, lower the number of triangles in your drawing program.', 'Untuk model 3D, kurangkan bilangan segi tiga dalam program lukisan anda.', '3D 模型请在绘图软件中减少三角面数量。']],
    /(over \d+ ?(MB|KB)|over \{\} KB|too large|larger than|more than 50 MB|under \{\} MB|payload|Request body|files at most|more than \{\} triangles|triangles; the|at most \{\} (x|px)|request body|storage limit|report is full)/, 'error-messages'),
  r('file-kind', 'files', ['LARIS cannot open this kind of file', 'LARIS tidak dapat membuka jenis fail ini', 'LARIS 无法打开这种文件'],
    ['The name may say one kind and the file be another, or it is an old or protected one.', 'Nama fail mungkin menyatakan satu jenis tetapi kandungannya lain, atau ia lama atau dilindungi.', '文件名与实际类型可能不符，或文件较旧、受保护。'], [
      ['Open it in the program it came from and save it again as the kind the message asks for.', 'Buka dalam program asalnya dan simpan semula dalam jenis yang diminta.', '用原来的软件打开，再另存为提示要求的格式。'],
      ['Photos: PNG, JPEG or WebP. Lists: .xlsx or .csv, not .xls. Papers: .docx, not .doc or .docm.', 'Foto: PNG, JPEG atau WebP. Senarai: .xlsx atau .csv, bukan .xls. Dokumen: .docx, bukan .doc atau .docm.', '照片：PNG、JPEG 或 WebP。清单：.xlsx 或 .csv，不要 .xls。文档：.docx，不要 .doc 或 .docm。'],
      ['iPhone photos in HEIC: take a screenshot and send that.', 'Foto iPhone dalam HEIC: ambil tangkapan skrin dan hantar.', 'iPhone 的 HEIC 照片：请截图后发送。']],
    /(Only PDF, PNG|send a |Send a PNG|upload a|must be a (PNG|JPEG)|must be a PNG|cannot read \{\}|picture must be|photo must be|PNG image|Word|macros|template points|STL|vertex|no volume|unsafe part|part of the file|is damaged|could not be opened|could not read that|This file is empty|send text|vCard|no such file|the mark|a cut-out|supplier documents: send)/, 'document-templates'),
  r('import-list', 'files', ['A list cannot be imported', 'Senarai tidak dapat diimport', '清单无法导入'],
    ['LARIS needs one row with the names of the columns on top, and the records below it.', 'LARIS memerlukan satu baris nama lajur di atas, dan rekod di bawahnya.', 'LARIS 需要第一行是列名，下面才是记录。'], [
      ['Delete titles and empty rows above the column names.', 'Padam tajuk dan baris kosong di atas nama lajur.', '删除列名上方的标题和空行。'],
      ['Keep one table in the first sheet, and save it as .xlsx or .csv.', 'Simpan satu jadual dalam helaian pertama, sebagai .xlsx atau .csv.', '第一个工作表只保留一个表格，并存为 .xlsx 或 .csv。'],
      ['An import can be undone for 24 hours. After that, remove what is wrong by hand.', 'Import boleh dibatalkan dalam 24 jam. Selepas itu, buang yang salah secara manual.', '导入后 24 小时内可撤销，之后请手动删除错误内容。']],
    /(header row|no rows|has no rows|no contacts found|no entries match|import|first line must be|column|no Name column|choose some entries)/, 'first-things-to-set-up'),

  // ---- chats
  r('telegram-bot', 'chats', ['The Telegram bot cannot be connected', 'Bot Telegram tidak dapat disambungkan', 'Telegram 机器人无法连接'],
    ['A bot belongs to one business, and its token is a secret that BotFather can change.', 'Satu bot milik satu perniagaan, dan tokennya ialah rahsia yang boleh ditukar oleh BotFather.', '一个机器人只属于一家商家，令牌是机密，可由 BotFather 更换。'], [
      ['Let the LARIS bot make one for you: Settings, Channels. Nothing to copy.', 'Biar bot LARIS membuatnya: Tetapan, Saluran. Tiada apa perlu disalin.', '让 LARIS 机器人替您创建："设置"、"渠道"，无需复制。'],
      ['With a bot of your own, copy the whole token from BotFather, with the numbers and the colon.', 'Dengan bot sendiri, salin seluruh token daripada BotFather, termasuk nombor dan titik bertindih.', '使用自己的机器人时，从 BotFather 复制完整令牌，包括数字和冒号。'],
      runs],
    /(Telegram|BotFather|bot token|That bot|this bot|LARIS bot|SECRET_KEY, so a bot|make a bot|no bot to)/, 'enterprise-chats'),
  r('whatsapp', 'chats', ['WhatsApp refuses the connection or the message', 'WhatsApp menolak sambungan atau mesej', 'WhatsApp 拒绝连接或消息'],
    ['Meta lets a business write freely only within 24 hours after the customer wrote, and it checks the number and the key.', 'Meta membenarkan perniagaan menulis bebas hanya dalam 24 jam selepas pelanggan menulis, dan menyemak nombor serta kunci.', 'Meta 只允许商家在顾客来信后 24 小时内自由回复，并会核对号码和密钥。'], [
      ['After 24 hours, call the customer or send an email.', 'Selepas 24 jam, hubungi pelanggan atau hantar e-mel.', '超过 24 小时，请致电或发送电邮。'],
      ['For the connection: one number in one WhatsApp Business account, with its old two-step PIN switched off at Meta.', 'Untuk sambungan: satu nombor dalam satu akaun WhatsApp Business, dengan PIN dua langkah lama dimatikan di Meta.', '连接时：一个 WhatsApp Business 账户中只有一个号码，并在 Meta 关闭旧的两步验证 PIN。'],
      ['Copy each key from the page the message names.', 'Salin setiap kunci daripada halaman yang dinamakan.', '从提示中指明的页面复制各个密钥。']],
    /(WhatsApp|Meta|app secret|access token|phone number ID|two-step verification from before)/, 'enterprise-chats'),
  r('cannot-reach-customer', 'chats', ['LARIS has no way to reach this person', 'LARIS tiada cara menghubungi orang ini', 'LARIS 没有此人的联系方式'],
    ['There is no phone number, email or chat in their record, or sending did not work.', 'Tiada nombor telefon, e-mel atau sembang dalam rekodnya, atau penghantaran gagal.', '其记录中没有电话、邮箱或聊天，或发送失败。'], [
      ['Open their record under Customers, Address book or Suppliers, and add a phone number or email.', 'Buka rekodnya di bawah Pelanggan, Buku alamat atau Pembekal, dan tambah telefon atau e-mel.', '在"客户"、"通讯录"或"供应商"中打开其记录，添加电话或邮箱。'],
      ['Sending failed? Press again in a minute. LARIS shows what was sent.', 'Penghantaran gagal? Tekan lagi dalam seminit. LARIS menunjukkan apa yang telah dihantar.', '发送失败？一分钟后再点。LARIS 会显示已发送的内容。']],
    /(no chat contact|did not write in a chat|no phone number on file|address on file|no email address on file|could not reach the customer|email to this person|email could not be sent|message was not sent|Give a phone number or an email|with a phone number or a|have no phone number or email|Phone alerts)/, 'email-code-missing'),

  // ---- connections
  r('bukku', 'links', ['Bukku does not take this document', 'Bukku tidak menerima dokumen ini', 'Bukku 不接受此单据'],
    ['Bukku keeps its own accounts, tax codes and numbers, and both sides have to agree.', 'Bukku mempunyai akaun, kod cukai dan nombor sendiri, dan kedua-dua pihak mesti sepadan.', 'Bukku 有自己的科目、税码和编号，两边必须一致。'], [
      ['Open Settings, Bukku, and choose the accounts and the SST code again.', 'Buka Tetapan, Bukku, dan pilih semula akaun serta kod SST.', '打开"设置"、"Bukku"，重新选择科目和 SST 代码。'],
      ['If the sums differ, the document is a draft in Bukku: check it and open it by hand.', 'Jika jumlah berbeza, dokumen itu draf dalam Bukku: semak dan buka secara manual.', '如金额不同，单据会以草稿存在 Bukku，请检查后手动开启。']],
    /Bukku/, 'send-to-bukku'),
  r('other-laris-shop', 'links', ['The link to another LARIS shop does not work', 'Pautan ke kedai LARIS lain tidak berfungsi', '与其他 LARIS 商店的连接不可用'],
    ['The customer makes the link in their LARIS and gives it to the supplier. It can end or be replaced at any time.', 'Pelanggan membuat pautan dalam LARIS mereka dan memberinya kepada pembekal. Ia boleh tamat atau diganti.', '链接由顾客在其 LARIS 中创建并交给供应商，随时可能结束或被替换。'], [
      ['Ask the other shop for a new link and copy the whole address.', 'Minta pautan baharu daripada kedai itu dan salin seluruh alamat.', '向对方商店索取新链接，并复制完整网址。'],
      ['Make sure you paste a link you were given, not your own.', 'Pastikan anda menampal pautan yang diberi, bukan milik sendiri.', '请粘贴别人给您的链接，而不是您自己的。']],
    /(their LARIS|supplier link|at their side|order is not in ringgit|directory|already chosen for this request|This need is|Applications are busy|needed-by date|each sector|choose a company)/, 'orders-from-another-shop'),
  r('exchange-rate-link', 'links', ['The exchange rate cannot be fetched', 'Kadar pertukaran tidak dapat diambil', '无法获取汇率'],
    ['The address has to start with https and answer with plain data, not with a web page.', 'Alamat mesti bermula dengan https dan menjawab dengan data, bukan laman web.', '网址必须以 https 开头，并返回数据而不是网页。'], [
      ['Use the rates of Bank Negara Malaysia, which need no link.', 'Guna kadar Bank Negara Malaysia, yang tidak memerlukan pautan.', '使用国家银行汇率，无需链接。'],
      ['Or type the rate by hand, with its date and where it came from.', 'Atau taip kadar sendiri, dengan tarikh dan sumbernya.', '或手动输入汇率，并注明日期和来源。']],
    /(^The link |Bank Negara|The rate could|number you chose is not|The answer is too long|no number in the answer|Paste the link|Read the link|The saved link|exchange rate|Use https:)/, 'error-messages'),
  r('program-key', 'links', ['Your program or command is not accepted', 'Program atau arahan anda tidak diterima', '您的程序或命令不被接受'],
    ['The request does not have the form the developer pages describe.', 'Permintaan tidak mengikut bentuk yang diterangkan di halaman pembangun.', '请求不符合开发者页面所描述的格式。'], [
      ['Compare it with the example on the developer pages, field by field.', 'Bandingkan dengan contoh di halaman pembangun, medan demi medan.', '请与开发者页面的示例逐项对照。'],
      ['Take the next part of a list with the cursor you were given, unchanged.', 'Ambil bahagian senarai seterusnya dengan kursor yang diberi, tanpa mengubahnya.', '获取列表下一页时，请原样使用返回的 cursor。']],
    /(cursor is|Extra inputs|Method Not Allowed|At most \{\} commands|no such command|A command can|already have a command|what the command is for|no such key|give the key a name|unknown document type|unknown trade)/, 'ai-tools'),

  // ---- papers
  r('number-format', 'papers', ['The number format of your papers does not work like this', 'Format nombor dokumen tidak boleh begini', '单据编号格式不可用'],
    ['Two papers must never have the same number, also after a new year or month.', 'Dua dokumen tidak boleh mempunyai nombor yang sama, termasuk selepas tahun atau bulan baharu.', '两张单据的编号绝不能相同，跨年或跨月后也一样。'], [
      ['Put the running number into the format once.', 'Masukkan nombor berjalan sekali dalam format.', '在格式中放入一次流水号。'],
      ['If it starts again every year or month, the year or the month has to be in it too.', 'Jika ia bermula semula setiap tahun atau bulan, tahun atau bulan itu mesti ada juga.', '如每年或每月重新开始，格式中也必须包含年份或月份。']],
    /(number format|running number|The format needs|the format needs|A number can have|Choose another next number|Use letters, digits, spaces)/, 'paper-numbers'),

  r('already-decided', 'papers', ['It was already answered, sent, signed or closed', 'Ia sudah dijawab, dihantar, ditandatangani atau ditutup', '已经答复、发送、签署或关闭'],
    ['Somebody, or you in another window, did it a moment ago. LARIS does it only once.', 'Seseorang, atau anda di tetingkap lain, telah melakukannya tadi. LARIS hanya melakukannya sekali.', '刚才有人或您在另一个窗口完成了。LARIS 只会执行一次。'], [
      reload,
      ['The Activity log shows who did what, and when.', 'Log aktiviti menunjukkan siapa buat apa, dan bila.', '"活动日志"显示谁在何时做了什么。']],
    /^(?!That (email|partner|person) )(?!Sign-up).*?(already (been|a |is |told|recorded|received|accepted|added|has|connected|one|open|in use|void|undone|redeemed|voided|linked|used)|already$|was already|closed$|is closed\.?$|nothing (waiting|to)|is waiting|waiting any more|no discount|no (open|pending) |proposal|There is no report|newer version|We have not answered|reply not found|offer not found|no template is uploaded|no suggested template|is finished|stage is|nothing to change|it is paused)/, 'error-messages'),
  r('order-of-steps', 'papers', ['Another step has to come first', 'Langkah lain perlu dibuat dahulu', '需要先完成另一步'],
    ['Papers build on each other: quote, acceptance, order, invoice, delivery order, credit note. LARIS keeps that order, so that the sums always agree.', 'Dokumen dibina satu demi satu: sebut harga, penerimaan, pesanan, invois, nota hantaran, nota kredit. LARIS mengekalkan turutan supaya jumlah sentiasa sepadan.', '单据依次生成：报价、接受、订单、发票、送货单、贷项单。LARIS 保持这个顺序，确保金额一致。'], [
      ['Open the order. The next step you can take is the filled button.', 'Buka pesanan. Langkah seterusnya ialah butang berisi warna.', '打开订单，实心按钮就是下一步。'],
      ['A sent quote is not changed but revised: press Revise, and the customer gets the new one.', 'Sebut harga yang dihantar tidak diubah tetapi disemak semula: tekan Semak semula dan pelanggan menerima yang baharu.', '已发送的报价不能直接修改，请点"修订"，顾客会收到新版本。'],
      ['To change an invoice, void it with the reason, or write a credit note.', 'Untuk mengubah invois, batalkannya dengan sebab, atau buat nota kredit.', '要更改发票，请写明原因作废，或开贷项单。']],
    /(^quote is|only an? |document is|cannot go from|can only be|only customer|only (a|one)|is not allowed|void it first|void them first|no order yet|has no amount|no proforma yet|not been sent|once it has been sent|has not passed|Sign for the delivery|no delivery order is signed|nothing ordered|everything ordered|cannot be turned into|cannot be removed|made against an invoice|made from is|to cancel all|is not in contract|Start the set-up|outcome of this shipment|quality check|customer quotes|not a customer quote|goods are received|supplier PO|not an overseas|still to come|only \{\} still|first$|first;|is \{\}; )/, 'invoices-and-myinvois'),
  r('price-missing', 'papers', ['LARIS has no price for this', 'LARIS tiada harga untuk ini', 'LARIS 没有此项的价格'],
    ['A price comes from your price rules or from a supplier. Without one LARIS does not guess.', 'Harga datang daripada peraturan harga anda atau pembekal. Tanpanya, LARIS tidak meneka.', '价格来自您的价格规则或供应商。没有时，LARIS 不会猜测。'], [
      ['Type the price into the quote yourself, if you need it now.', 'Taip harga dalam sebut harga sendiri jika perlu sekarang.', '急用时，直接在报价中输入价格。'],
      ['For next time, add the item under Settings, Prices, or add a supplier quote that has it.', 'Untuk lain kali, tambah barang di bawah Tetapan, Harga, atau tambah sebut harga pembekal.', '下次使用：在"设置"、"价格"添加该项目，或添加含该项目的供应商报价。'],
      ['Check the size and the unit: cm and mm are easy to mix up.', 'Semak saiz dan unit: cm dan mm mudah tertukar.', '检查尺寸和单位：cm 和 mm 容易混淆。']],
    /(price rule|current supplier (price|cost)|no cost|no priced lines|type a unit price|unit price|price step|such price|cost book|cost-book|3D printing rates|size \{\} is not|remove the prices|unknown unit|unknown product|width, height|material price|tiers need|two prices|item and the quantity|no confirmed product|under contract|minimum volume|is counted in|does not fit any|No printer|cannot print|comes in|We do not print|prints at|supplier is not|does not list this)/, 'plans-and-limits'),
  // ---- server and connection
  r('server-set-up', 'server', ['This server is not set up for that', 'Pelayan ini belum disediakan untuk itu', '此服务器尚未为此设置'],
    ['Some things need a public web address, https, a secret key or a service that only the person who runs the server can add.', 'Sesetengah perkara memerlukan alamat web awam, https, kunci rahsia atau perkhidmatan yang hanya boleh ditambah oleh pengurus pelayan.', '有些功能需要公开网址、https、密钥或服务，只有管理服务器的人才能添加。'], [
      runs,
      ['LARIS Enterprise: open the LARIS window, Health check. It names what is missing.', 'LARIS Enterprise: buka tetingkap LARIS, Health check. Ia menyatakan apa yang tiada.', 'LARIS Enterprise：打开 LARIS 窗口的"Health check"，它会指出缺少什么。']],
    /(this server|This server|This LARIS server|SECRET_KEY|APP_PUBLIC_URL|public address|https address|LICENSE_ISSUER_EMAIL|for this LARIS|program that makes the databases|database of its own|on this server|Sign-up is closed|The address could not be set up|Stores cannot|LARIS Cloud|your own server|LARIS service did not answer)/, 'enterprise-problems'),
  r('server-full', 'server', ['LARIS is short of space, memory or speed', 'LARIS kekurangan ruang, memori atau kelajuan', 'LARIS 的空间、内存或速度不足'],
    ['LARIS Enterprise watches what it uses and tells you before something stops.', 'LARIS Enterprise memantau penggunaannya dan memberitahu anda sebelum sesuatu berhenti.', 'LARIS Enterprise 会监测自身用量，并在出问题前提醒您。'], [
      ['Look at Usage and limits in the LARIS window, and raise the limit if the computer has room.', 'Lihat Penggunaan dan had dalam tetingkap LARIS, dan naikkan had jika komputer ada ruang.', '在 LARIS 窗口查看"用量和限制"，如电脑有余量可提高限制。'],
      ['Move old backups to another disk, and empty the bin of the computer.', 'Pindahkan sandaran lama ke cakera lain, dan kosongkan tong sampah komputer.', '把旧备份移到其他磁盘，并清空回收站。']],
    /(processor cores|memory it may|LARIS stores|free on the disk)/, 'enterprise-limits'),
  r('try-again', 'server', ['LARIS is busy or had a problem of its own', 'LARIS sibuk atau ada masalah sendiri', 'LARIS 正忙或自身出现问题'],
    ['It is not something you did. Often it is an update that takes a few seconds.', 'Ia bukan salah anda. Selalunya ia kemas kini yang mengambil beberapa saat.', '这不是您的问题，通常是几秒钟的更新。'], [
      again, status,
      ['Still there? Press Report a bug and send the reference shown with the message. We find the exact moment with it.', 'Masih ada? Tekan Lapor pepijat dan hantar rujukan yang dipaparkan. Kami mencari saat tepatnya dengan itu.', '仍然出现？请点"报告错误"并附上提示中的编号，我们可据此找到准确时间。']],
    /(Try again in|try again later|Try again later|Something went wrong|database is not reachable|LARIS was restarted|still locked|help desk|busy|Close this page|in a moment|That conflicts|conflicts with)/, 'cannot-reach-laris'),

  // ---- typing (last: these fit most sentences)
  r('not-found', 'typing', ['LARIS cannot find it', 'LARIS tidak menemuinya', 'LARIS 找不到'],
    ['It was deleted or joined with another record, or the link is old. Something of another business is never shown either.', 'Ia telah dipadam atau digabung dengan rekod lain, atau pautan sudah lama. Milik perniagaan lain juga tidak akan dipaparkan.', '它已被删除、与其他记录合并，或链接已旧。属于其他商家的内容也不会显示。'], [
      ['Go back to the list and open it from there.', 'Kembali ke senarai dan buka dari situ.', '返回列表，从那里打开。'],
      ['Search for the name or number with the search box on top.', 'Cari nama atau nombor dengan kotak carian di atas.', '用顶部搜索框查找名称或编号。'],
      ['Do you work for two businesses? Check at the top which one is open.', 'Bekerja untuk dua perniagaan? Semak di atas yang mana sedang dibuka.', '您为两家商家工作？请看顶部打开的是哪一家。']],
    /(not found|Not Found|Not found|^no such|^No such|^No ticket|is not one of|not on this order|does not belong|is not on the (list|order)|has no line|is not a supplier|not on the list|no open order|That choice is not)/, 'error-messages'),
  r('date', 'typing', ['The date or time does not fit', 'Tarikh atau masa tidak sesuai', '日期或时间不合适'],
    ['It lies in the past or too far ahead, or the end is before the start.', 'Ia pada masa lalu atau terlalu jauh, atau tarikh tamat sebelum mula.', '日期已过或太远，或结束早于开始。'], [
      ['Check the year first: it is the part that is most often wrong in January.', 'Semak tahun dahulu: itulah yang paling kerap salah pada bulan Januari.', '先检查年份：一月份最容易写错。'],
      ['Check the time zone of your business under Settings, Business, if days seem moved by one.', 'Semak zon waktu perniagaan di bawah Tetapan, Perniagaan, jika hari beranjak satu.', '如果日期差一天，请在"设置"、"商家"检查时区。']],
    /(^'to' must|\bdate|\bdates|month|year|time zone|calendar|period|days ahead|in the past|in the future|hour\(s\)|bookings|valid from today)/, 'error-messages'),
  r('name-taken', 'typing', ['It exists already, or there are too many', 'Ia sudah wujud, atau sudah terlalu banyak', '已经存在，或数量已满'],
    ['A name, number or address can be used once, and lists have a largest size.', 'Nama, nombor atau alamat hanya boleh digunakan sekali, dan senarai ada saiz maksimum.', '名称、号码或网址只能使用一次，列表也有最大数量。'], [
      ['Choose another name, or open the one that exists and change it.', 'Pilih nama lain, atau buka yang sedia ada dan ubah.', '换一个名称，或打开已有的进行修改。'],
      ['If the list is full, remove one you no longer use.', 'Jika senarai penuh, buang satu yang tidak lagi digunakan.', '如果列表已满，请删除一个不再使用的。'],
      ['Two records for the same customer? LARIS can join them: Customers, the same person.', 'Dua rekod untuk pelanggan yang sama? LARIS boleh menggabungkannya di bawah Pelanggan.', '同一顾客有两条记录？可在"客户"中合并。']],
    /^(?!String|List).*(taken|already|at most \{\}|At most|20 rules|100 ready|is the most|listed (twice|once)|Remove one|These two customers|Both customers|same row|entries$)/, 'first-things-to-set-up'),
  r('fill-in', 'typing', ['Something is missing or has the wrong form', 'Ada yang belum diisi atau bentuknya salah', '有内容未填或格式不对'],
    ['A box is empty, a number has letters in it, or a choice is not on the list. Nothing was saved yet.', 'Ada kotak kosong, nombor mengandungi huruf, atau pilihan tiada dalam senarai. Belum ada yang disimpan.', '有空白栏、数字里有字母，或选项不在列表中。内容尚未保存。'], [
      ['Look for the box with the red line: the message stands beside it.', 'Cari kotak bergaris merah: mesejnya di sebelahnya.', '查找带红线的输入框，提示就在旁边。'],
      ['Numbers: digits and one point, without RM and without spaces.', 'Nombor: digit dan satu titik, tanpa RM dan tanpa ruang.', '数字：只用数字和一个小数点，不要加 RM 或空格。'],
      ['Email addresses have an @ and no spaces. Phone numbers start with the country, like 60.', 'E-mel mempunyai @ tanpa ruang. Nombor telefon bermula dengan kod negara, seperti 60.', '邮箱含有 @ 且无空格；电话以国家代码开头，如 60。']],
    /(^(Input|String|List|Decimal|Field|Type|Say|say|Choose|choose|Write|Give|give|type|pick|Pick|Tick|Compare|Every|Read|describe|check|record|add|redeem|set |Set |Use )|must |cannot be|not a valid|does not look like|is needed|needs|need |not supported|Something you typed|Leave the|are needed|for a supplier|out lines|weights|on_time|supplier_id|Quantity|recipient|wording changed|belongs to|unknown Incoterm|no number in|not a catalog|points|the order was agreed|the enquiry leaves|an overseas|that currency|worked out from|does not know this|code is|size|not an email|at least|has no|That code|That does|The official|nothing|could not be read|is empty|internal export|quote itself)/, 'error-messages'),
]
/** Why a message comes: undefined for a word that is none. */
export const reasonOf = (en: string) => WORDS.test(en) ? undefined : REASONS.find(x => x.m.test(en))
export const slug = (en: string) => en.toLowerCase().replace(/\{\}/g, ' ').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 70).replace(/-$/, '')
/** A message with its values filled in, against the text with {} in their place. */
export const fits = (shape: string, said: string) => new RegExp(`^${shape.split('{}').map(s => s.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.*?')}$`, 'i').test(said.trim())
