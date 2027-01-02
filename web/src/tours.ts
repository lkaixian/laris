import type { Text } from './i18n'

// Pure data and rules for the guided tour (engine: Tour.tsx, question card: FirstRun.tsx). No React, no network.
export type TourKind = 'owner' | 'staff'
export type OnbState = 'new' | 'in_progress' | 'done' | 'skipped' | 'later'
export interface Onb { tour: TourKind; state: OnbState; step: number; later_count: number }
export interface OnbPatch { state: Exclude<OnbState, 'new'>; step?: number; tour?: TourKind }

export interface Step {
  id: string
  title: Text
  body: Text
  /** Element to highlight: CSS selectors separated by " || ", the first one that is on screen wins. No sel = centred card. */
  sel?: string
  /** Hash route to open before the step is shown. */
  route?: string
  /** "Do it" step: moves on when the person opens this route, or clicks the highlighted element. */
  doRoute?: string
  doClick?: boolean
  /** Click this once when the target is not on screen yet (a tab that is not open, say). */
  reveal?: () => HTMLElement | null | undefined
  /** Show the card centred instead of skipping the step when the target is missing. */
  soft?: boolean
  /** Permission the person must hold, else the step is dropped. */
  need?: string
  link?: { href: string; label: Text }
  /** Step shows the "Type one in" button (only built when no bot is connected). */
  sim?: boolean
  /** Closing "Set up your customer bot now?" card (only built when no bot is connected). */
  bot?: boolean
}

export const routeOf = (h: string) => (h.split('/')[1] || 'home').split('?')[0]

const nav = (r: string) => `nav[aria-label="Main"] a[href="#/${r}"]`

const help: Step = {
  id: 'help',
  title: { en: 'Need help later?', ms: 'Perlukan bantuan nanti?', zh: '以后需要帮助？', ta: 'பிறகு உதவி வேண்டுமா?' },
  body: { en: 'Need help later? Open Support in your account menu, or press the ? next to any menu item. Press Ctrl+K (Cmd+K on a Mac) any time to find anything.',
    ms: 'Perlukan bantuan nanti? Buka Sokongan di menu akaun anda, atau tekan ? di sebelah mana-mana item menu. Tekan Ctrl+K (Cmd+K pada Mac) bila-bila masa untuk mencari apa sahaja.', zh: '以后需要帮助时，在账户菜单打开“支持”，或点菜单项旁的 ?。随时按 Ctrl+K（Mac 为 Cmd+K）搜索任何内容。', ta: 'பிறகு உதவி வேண்டுமானால் கணக்கு மெனுவில் ஆதரவைத் திறக்கவும், அல்லது மெனு உருப்படியின் அருகிலுள்ள ? ஐ அழுத்தவும். எதையும் தேட எப்போது வேண்டுமானாலும் Ctrl+K (Mac இல் Cmd+K) அழுத்தவும்.' },
  link: { href: '#/support', label: { en: 'Open Support', ms: 'Buka Sokongan', zh: '打开支持', ta: 'ஆதரவைத் திற' } },
}

const OWNER: Step[] = [
  { id: 'home', route: 'home', sel: '#main h1',
    title: { en: 'Your day at a glance', ms: 'Ringkasan hari anda', zh: '一眼看清今天', ta: 'இன்றைய நிலை ஒரே பார்வையில்' },
    body: { en: 'Home shows what needs a person: documents to review, open quotes and replies you are waiting for. Every number is a link to its list.',
      ms: 'Laman Utama menunjukkan perkara yang perlukan perhatian anda: dokumen untuk disemak, sebut harga terbuka dan balasan yang ditunggu. Setiap nombor ialah pautan ke senarainya.', zh: '首页显示需要处理的事项：待审核单据、未结报价和等待中的回复。每个数字都能点进对应列表。', ta: 'ஒருவர் கவனிக்க வேண்டியதை முகப்பு காட்டுகிறது: சரிபார்க்க வேண்டிய ஆவணங்கள், நிலுவை மேற்கோள்கள், காத்திருக்கும் பதில்கள். ஒவ்வொரு எண்ணும் அதன் பட்டியலுக்கு இணைப்பு.' } },
  { id: 'settings', sel: nav('settings'), doRoute: 'settings',
    title: { en: 'Open Settings', ms: 'Buka Tetapan', zh: '打开设置', ta: 'அமைப்புகளைத் திற' },
    body: { en: 'Click Settings. Set your business name, logo, margin floor and the details printed on your quotes.',
      ms: 'Klik “Tetapan”. Tetapkan nama perniagaan, logo, margin minimum dan butiran yang dicetak pada sebut harga anda.', zh: '点击“设置”。设置公司名称、标志、最低利润率和报价单上打印的资料。', ta: '“அமைப்புகள்” ஐ அழுத்தவும். வணிகப் பெயர், லோகோ, குறைந்தபட்ச மார்ஜின், மேற்கோளில் அச்சிடப்படும் விவரங்களை அமைக்கவும்.' } },
  { id: 'channels', route: 'settings', sel: '[data-tour="bot-create"] || [data-tour="bot-card"]', doClick: true,
    reveal: () => document.querySelector<HTMLElement>('[data-guide="st-tabs"] [data-tab="channels"]'),
    title: { en: 'Connect your customer bot', ms: 'Sambungkan bot pelanggan anda', zh: '连接客户机器人', ta: 'வாடிக்கையாளர் பாட்டை இணைக்கவும்' },
    body: { en: 'Customers message this Telegram bot to ask for quotes. Press Create my bot in Telegram, tap Create there, then come back.',
      ms: 'Pelanggan menghantar mesej kepada bot Telegram ini untuk meminta sebut harga. Tekan “Cipta bot saya dalam Telegram”, tekan Create di sana, kemudian kembali ke sini.', zh: '客户给这个 Telegram 机器人发消息询价。点“在 Telegram 中创建我的机器人”，在那里再点 Create，然后回到这里。', ta: 'வாடிக்கையாளர்கள் மேற்கோள் கேட்க இந்த Telegram பாட்டுக்குச் செய்தி அனுப்புவார்கள். “Telegram இல் என் bot ஐ உருவாக்கு” ஐ அழுத்தி, அங்கே Create ஐத் தட்டி, பிறகு திரும்பி வாருங்கள்.' } },
  { id: 'team', route: 'team', sel: '[data-guide="tm-invite"]',
    title: { en: 'Invite your team', ms: 'Jemput pasukan anda', zh: '邀请团队', ta: 'உங்கள் குழுவை அழைக்கவும்' },
    body: { en: 'Invite staff by email. When they have joined, press Link Telegram beside their name so they can send photos and price lists from their phone.',
      ms: 'Jemput kakitangan melalui e-mel. Selepas mereka menyertai, tekan “Pautkan Telegram” di sebelah nama mereka supaya mereka boleh menghantar gambar dan senarai harga dari telefon.', zh: '用邮箱邀请员工。他们加入后，点姓名旁的“链接 Telegram”，他们就能用手机发送照片和价目表。', ta: 'ஊழியர்களை மின்னஞ்சல் மூலம் அழைக்கவும். அவர்கள் சேர்ந்ததும் பெயருக்கு அருகிலுள்ள “Telegram ஐ இணை” ஐ அழுத்தவும்; அவர்கள் தொலைபேசியிலிருந்து படங்களையும் விலைப் பட்டியல்களையும் அனுப்பலாம்.' } },
  { id: 'tryit', route: 'tracker', sel: '#Sent', sim: true,
    title: { en: 'Try it', ms: 'Cuba sekarang', zh: '试一试', ta: 'முயன்று பாருங்கள்' },
    body: { en: 'Send "50 kg PLA, how much?" to your bot. LARIS reads it and drafts a quote in this Sent column. No bot yet? Type one in instead.',
      ms: 'Hantar "50 kg PLA, berapa harga?" kepada bot anda. LARIS membacanya dan menyediakan draf sebut harga dalam lajur “Dihantar” ini. Belum ada bot? Taip sahaja di sini.', zh: '向您的机器人发送“50 kg PLA，多少钱？”。LARIS 会读懂并在“已发送”栏生成报价草稿。还没有机器人？直接在这里输入即可。', ta: 'உங்கள் பாட்டுக்கு "50 kg PLA, how much?" என அனுப்புங்கள். LARIS அதைப் படித்து இந்த “அனுப்பப்பட்டவை” நெடுவரிசையில் மேற்கோள் வரைவை உருவாக்கும். பாட் இன்னும் இல்லையா? இங்கேயே தட்டச்சு செய்யுங்கள்.' } },
  { id: 'draft', sel: '#Sent ~ ul a.row || #Sent', doRoute: 'doc',
    title: { en: 'Open the draft quote', ms: 'Buka draf sebut harga', zh: '打开报价草稿', ta: 'வரைவு மேற்கோளைத் திற' },
    body: { en: 'Open a draft to see its lines, the prices taken from your cost book and the margin check.',
      ms: 'Buka satu draf untuk melihat barisannya, harga daripada buku kos anda dan semakan margin.', zh: '打开草稿查看明细、来自成本簿的价格和利润检查。', ta: 'வரைவைத் திறந்து அதன் வரிகள், செலவுப் புத்தகத்திலிருந்து எடுத்த விலைகள், மார்ஜின் சரிபார்ப்பைப் பாருங்கள்.' } },
  { id: 'approve', sel: 'section[aria-labelledby="actions"]', soft: true, need: 'approve_quotes',
    title: { en: 'Approve, then send', ms: 'Luluskan, kemudian hantar', zh: '先批准，再发送', ta: 'முதலில் ஒப்புதல், பிறகு அனுப்பு' },
    body: { en: 'In the “Next step” box press “Approve quote”, then “Send quote to customer”. The owner chooses who may approve, under Roles.',
      ms: 'Dalam kotak “Langkah seterusnya” tekan “Lulus sebut harga”, kemudian “Hantar sebut harga kepada pelanggan”. Pemilik menentukan siapa boleh meluluskan, di bawah Peranan.', zh: '在“下一步”框点“批准报价”，再点“把报价发给客户”。由店主在“角色”中指定谁可以批准。', ta: '“அடுத்த படி” பெட்டியில் “விலைப்புள்ளியை அங்கீகரி”, பிறகு “விலைப்புள்ளியை வாடிக்கையாளருக்கு அனுப்பு” ஐ அழுத்தவும். யார் ஒப்புதல் அளிக்கலாம் என்பதை உரிமையாளர் “பங்குகள்” பகுதியில் தேர்வு செய்வார்.' } },
  { id: 'follow', sel: `${nav('track')} || ${nav('followups')} || ${nav('jobs')}`,
    title: { en: 'Follow it through', ms: 'Ikuti sehingga selesai', zh: '跟进到底', ta: 'இறுதி வரை பின்தொடரவும்' },
    body: { en: 'Progress and delays follows each item, Follow-ups lists quotes with no reply, and Jobs takes over after a customer says yes.',
      ms: '“Kemajuan dan kelewatan” mengikuti setiap item, “Susulan” menyenaraikan sebut harga tanpa balasan, dan “Kerja” mengambil alih selepas pelanggan setuju.', zh: '“进度与延误”跟踪每个项目，“跟进”列出未回复的报价，客户同意后由“工单”接手。', ta: '“முன்னேற்றமும் தாமதமும்” ஒவ்வொரு உருப்படியையும் பின்தொடர்கிறது, “பின்தொடர்வுகள்” பதில் வராத மேற்கோள்களைப் பட்டியலிடுகிறது, வாடிக்கையாளர் ஒப்புக்கொண்ட பின் “வேலைகள்” பொறுப்பேற்கிறது.' } },
  help,
  { id: 'bot', bot: true,
    title: { en: 'Set up your customer bot now?', ms: 'Sediakan bot pelanggan anda sekarang?', zh: '现在设置客户机器人吗？', ta: 'இப்போது வாடிக்கையாளர் பாட்டை அமைக்கவா?' },
    body: { en: 'You have no customer bot yet. It takes one tap in Telegram and LARIS fills in the name for you.',
      ms: 'Anda belum ada bot pelanggan. Hanya satu ketikan di Telegram dan LARIS mengisi nama untuk anda.', zh: '您还没有客户机器人。在 Telegram 点一下即可，名称由 LARIS 填好。', ta: 'உங்களிடம் இன்னும் வாடிக்கையாளர் பாட் இல்லை. Telegram இல் ஒரு தட்டு போதும்; பெயரை LARIS நிரப்பும்.' } },
]

const STAFF: Step[] = [
  { id: 'welcome', route: 'home', sel: '[aria-label="Quick actions"]', soft: true,
    title: { en: 'Welcome', ms: 'Selamat datang', zh: '欢迎', ta: 'வரவேற்கிறோம்' },
    body: { en: 'You read supplier quotes, fix flagged lines and ask suppliers for prices. Approval, costs and margins stay with the owner.',
      ms: 'Anda membaca sebut harga pembekal, membetulkan baris yang ditanda dan meminta harga daripada pembekal. Kelulusan, kos dan margin kekal dengan pemilik.', zh: '您负责读取供应商报价、修正被标记的行、向供应商询价。批准、成本和利润由老板掌管。', ta: 'நீங்கள் சப்ளையர் மேற்கோள்களைப் படித்து, குறியிடப்பட்ட வரிகளைத் திருத்தி, சப்ளையர்களிடம் விலை கேட்கிறீர்கள். ஒப்புதல், செலவு, மார்ஜின் ஆகியவை உரிமையாளரிடம் இருக்கும்.' } },
  { id: 'link', route: 'account', sel: '[data-tour="account-telegram"]',
    title: { en: 'Link your Telegram', ms: 'Pautkan Telegram anda', zh: '绑定 Telegram', ta: 'உங்கள் Telegram ஐ இணைக்கவும்' },
    body: { en: 'Press Link my Telegram, open the link on your phone and press Start. Then you can send files to LARIS from Telegram.',
      ms: 'Tekan “Pautkan Telegram saya”, buka pautan di telefon anda dan tekan Start. Selepas itu anda boleh menghantar fail kepada LARIS dari Telegram.', zh: '点“链接我的 Telegram”，在手机上打开链接并按 Start，之后就能从 Telegram 向 LARIS 发送文件。', ta: '“என் Telegram ஐ இணை” ஐ அழுத்தி, தொலைபேசியில் இணைப்பைத் திறந்து Start ஐ அழுத்தவும். பிறகு Telegram இலிருந்து LARIS க்குக் கோப்புகளை அனுப்பலாம்.' } },
  { id: 'price', route: 'home', sel: '[aria-label="Quick actions"] a[href="#/tracker/upload"]', doRoute: 'tracker', need: 'upload_documents',
    title: { en: 'Add a price', ms: 'Tambah harga', zh: '添加价格', ta: 'விலையைச் சேர்' },
    body: { en: 'Send a supplier PDF or photo to the bot, or press Upload quote here. A product photo with the caption /catalog goes to Catalog photos.',
      ms: 'Hantar PDF atau gambar pembekal kepada bot, atau tekan “Muat naik sebut harga” di sini. Gambar produk dengan kapsyen /catalog masuk ke “Foto katalog”.', zh: '把供应商的 PDF 或照片发给机器人，或点“上传报价”。带 /catalog 说明的产品照片会进入“目录照片”。', ta: 'சப்ளையர் PDF அல்லது படத்தை பாட்டுக்கு அனுப்புங்கள், அல்லது இங்கே “மேற்கோளைப் பதிவேற்று” ஐ அழுத்துங்கள். /catalog என்ற தலைப்புடன் அனுப்பும் பொருள் படம் “பட்டியல் படங்கள்” இல் சேரும்.' } },
  { id: 'review', route: 'home', sel: 'a[href="#/tracker/review"]', doRoute: 'tracker', need: 'upload_documents',
    title: { en: 'Documents to review', ms: 'Dokumen untuk disemak', zh: '待审核单据', ta: 'சரிபார்க்க வேண்டிய ஆவணங்கள்' },
    body: { en: 'Open “Waiting for review”, fix any flagged line, then save it. The document then waits for the owner.',
      ms: 'Buka “Menunggu semakan”, betulkan baris yang ditanda, kemudian simpan. Dokumen itu kemudian menunggu pemilik.', zh: '打开“待审核”，修正被标记的行并保存，单据随后等待老板处理。', ta: '“மதிப்பாய்வுக்காக” ஐத் திறந்து, குறியிடப்பட்ட வரியைத் திருத்திச் சேமிக்கவும். பிறகு ஆவணம் உரிமையாளருக்காகக் காத்திருக்கும்.' } },
  { id: 'ask', sel: nav('ask'), need: 'ask_suppliers',
    title: { en: 'Request quotes', ms: 'Minta sebut harga', zh: '询价', ta: 'விலை கேளுங்கள்' },
    body: { en: 'Photograph an item and ask your suppliers for a price in one go.',
      ms: 'Ambil gambar sesuatu item dan tanya harga daripada pembekal anda sekali gus.', zh: '拍下物品，一次向多个供应商询价。', ta: 'ஒரு பொருளைப் படம் எடுத்து, ஒரே முறையில் சப்ளையர்களிடம் விலை கேளுங்கள்.' } },
  help,
]

export interface Ctx { can: (k: string) => boolean; canOpen: (route: string) => boolean; bot: boolean }

/** Steps this person can really use: no permission, no closed page, no bot card when a bot exists. */
export function buildSteps(kind: TourKind, c: Ctx): Step[] {
  return (kind === 'owner' ? OWNER : STAFF)
    .filter(s => !(s.need && !c.can(s.need)) && ![s.route, s.doRoute].some(r => r && !c.canOpen(r)) && !(s.bot && c.bot))
    .map(s => (s.sim && c.bot ? { ...s, sim: false, sel: '#Sent' } : s.sim ? { ...s, sel: '[data-guide="tk-sim"] || #Sent' } : s))
}

export const kindFor = (owner: boolean, canCosts: boolean): TourKind => (owner || canCosts ? 'owner' : 'staff')

/** The question card: first-timers, and "ask me later" up to twice (the server turns the second later into skipped). */
export const firstRunVisible = (v: Onb) => v.state === 'new' || (v.state === 'later' && v.later_count < 2)
export const resumable = (v: Onb) => v.state === 'in_progress' && v.step > 0

/** Same transition the server applies, used for the instant UI update and the local fallback. */
export function applyOnb(cur: Onb, p: OnbPatch): Onb {
  const later = p.state === 'later'
  return { tour: p.tour ?? cur.tour, state: later && cur.later_count >= 1 ? 'skipped' : p.state, step: p.step ?? cur.step, later_count: cur.later_count + (later ? 1 : 0) }
}
