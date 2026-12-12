import { useSyncExternalStore } from 'react'

// Four languages: English, Bahasa Melayu, Chinese (simplified, as used in Malaysia) and Tamil.
// Older text pairs carry only { en, ms }: in Chinese or Tamil they show in English until someone adds zh and ta.
// The shell, menus, status labels and the Jobs, Follow-ups, Schedule, Activity and Assistant screens are fully translated (strings.ts).
export type Lang = 'en' | 'ms' | 'zh' | 'ta'
export interface Text { en: string; ms: string; zh?: string; ta?: string }
export const LANGS: [Lang, string, string][] = [['en', 'English', 'en-MY'], ['ms', 'Bahasa Melayu', 'ms-MY'], ['zh', '中文', 'zh-Hans-MY'], ['ta', 'தமிழ்', 'ta-MY']]

const KEY = 'laris.lang'
const isLang = (v: unknown): v is Lang => v === 'en' || v === 'ms' || v === 'zh' || v === 'ta'
const read = (): Lang => { try { const v = localStorage.getItem(KEY); return isLang(v) ? v : 'en' } catch { return 'en' } }
let lang: Lang = read()
const subs = new Set<() => void>()
if (typeof document !== 'undefined') document.documentElement.lang = lang

export const setLang = (l: Lang) => {
  lang = l
  try { localStorage.setItem(KEY, l) } catch { /* storage blocked: lasts for this visit */ }
  document.documentElement.lang = l
  subs.forEach(f => f())
}
export const getLang = () => lang
export const useLang = () => [useSyncExternalStore(cb => { subs.add(cb); return () => { subs.delete(cb) } }, () => lang), setLang] as const
// Any { en, ms, zh?, ta? } value in the current (or given) language, English when that language is missing.
export const pick = <T,>(e: { en: T; ms: T; zh?: T; ta?: T }, l: Lang = lang): T => e[l] ?? e.en
export const t = (e: Text, l: Lang = lang) => pick(e, l)
// The locale for dates and numbers in the chosen language.
export const locale = (l: Lang = lang) => LANGS.find(x => x[0] === l)?.[2] ?? 'en-MY'

// The nine JS-SEZ readiness checks (src/readiness.py) by name, in all four languages: shared by the partner screen and the cohort card. Tamil is a first draft for a native reader to check.
export const CHECK_NAME: Record<string, Text> = {
  sst: { en: 'SST registration', ms: 'Pendaftaran SST', zh: 'SST 登记', ta: 'SST பதிவு' },
  einvoice: { en: 'E-invoice details', ms: 'Butiran e-invois', zh: '电子发票资料', ta: 'மின்-விலைப்பட்டியல் விவரங்கள்' },
  quote_speed: { en: 'Quote turnaround', ms: 'Masa siapkan sebut harga', zh: '报价速度', ta: 'விலைப்புள்ளி வேகம்' },
  on_time: { en: 'On-time delivery', ms: 'Penghantaran tepat masa', zh: '准时交付', ta: 'நேரத்தில் விநியோகம்' },
  chain: { en: 'Complete paperwork', ms: 'Dokumen lengkap', zh: '文件齐全', ta: 'முழுமையான ஆவணங்கள்' },
  terms: { en: 'Payment terms', ms: 'Terma bayaran', zh: '付款条款', ta: 'கட்டண விதிமுறைகள்' },
  pdpa: { en: 'Data protection contact', ms: 'Hubungan perlindungan data', zh: '数据保护联系人', ta: 'தரவு பாதுகாப்பு தொடர்பு' },
  waste: { en: 'Waste log', ms: 'Log sisa', zh: '废料记录', ta: 'கழிவுப் பதிவு' },
  sgd: { en: 'Quoting in SGD', ms: 'Sebut harga dalam SGD', zh: '以新币报价', ta: 'SGD இல் விலைப்புள்ளி' },
}


// Shared wording of the "Government compliance" features (LHDN checks, SST worksheet, the Government page). Tamil is a first draft for a native reader to check.
export const GOV: Record<string, Text> = {
  verified: { en: 'Verified by LHDN on {0}', ms: 'Disahkan oleh LHDN pada {0}', zh: '已由 LHDN 于 {0} 核实', ta: '{0} அன்று LHDN சரிபார்த்தது' },
  sandbox: { en: 'test environment only', ms: 'persekitaran ujian sahaja', zh: '仅测试环境', ta: 'சோதனைச் சூழல் மட்டும்' },
  notChecked: { en: 'Not checked with LHDN yet', ms: 'Belum disemak dengan LHDN', zh: '尚未向 LHDN 核实', ta: 'LHDN இடம் இன்னும் சரிபார்க்கவில்லை' },
  notFound: { en: 'LHDN could not match these numbers (checked {0})', ms: 'LHDN tidak dapat memadankan nombor ini (disemak {0})', zh: 'LHDN 无法匹配这些号码（{0} 核实）', ta: 'LHDN இந்த எண்களைப் பொருத்த முடியவில்லை ({0})' },
  invalid: { en: 'LHDN could not read these numbers (checked {0})', ms: 'LHDN tidak dapat membaca nombor ini (disemak {0})', zh: 'LHDN 无法识别这些号码（{0} 核实）', ta: 'LHDN இந்த எண்களைப் படிக்க முடியவில்லை ({0})' },
  check: { en: 'Check with LHDN', ms: 'Semak dengan LHDN', zh: '向 LHDN 核实', ta: 'LHDN இடம் சரிபார்' },
  again: { en: 'Check again', ms: 'Semak semula', zh: '再次核实', ta: 'மீண்டும் சரிபார்' },
  connect: { en: 'Connect MyInvois to verify', ms: 'Sambung MyInvois untuk mengesahkan', zh: '连接 MyInvois 后才能核实', ta: 'சரிபார்க்க MyInvois ஐ இணைக்கவும்' },
  needTin: { en: 'Add the tax number (TIN) first', ms: 'Tambah nombor cukai (TIN) dahulu', zh: '请先填写税号（TIN）', ta: 'முதலில் வரி எண் (TIN) சேர்க்கவும்' },
  needBrn: { en: 'Add the SSM registration number first', ms: 'Tambah nombor pendaftaran SSM dahulu', zh: '请先填写 SSM 注册号', ta: 'முதலில் SSM பதிவு எண் சேர்க்கவும்' },
  saved: { en: 'Already checked in the last 24 hours: this is the saved answer.', ms: 'Sudah disemak dalam 24 jam lepas: ini jawapan yang disimpan.', zh: '24 小时内已核实：这是已保存的结果。', ta: 'கடந்த 24 மணி நேரத்தில் சரிபார்க்கப்பட்டது: இது சேமித்த பதில்.' },
  sstTitle: { en: 'SST return worksheet', ms: 'Lembaran kerja penyata SST', zh: 'SST 申报工作表', ta: 'SST படிவ வேலைத்தாள்' },
  sstLabel: { en: 'Prepared from LARIS records for you to file on MySST yourself. Check with your tax agent.', ms: 'Disediakan daripada rekod LARIS untuk anda failkan sendiri di MySST. Semak dengan ejen cukai anda.', zh: '根据 LARIS 记录编制，请自行在 MySST 申报。请向您的税务代理核对。', ta: 'LARIS பதிவுகளிலிருந்து தயாரிக்கப்பட்டது; MySST இல் நீங்களே தாக்கல் செய்யுங்கள். உங்கள் வரி முகவரிடம் சரிபார்க்கவும்.' },
  sstLayout: { en: 'The grouping follows the meaning of each figure. The field layout of the official form is TO VERIFY.', ms: 'Pengumpulan mengikut maksud setiap angka. Susun atur medan borang rasmi PERLU DISEMAK.', zh: '分组按各数字的含义。官方表格的栏位布局有待核实（TO VERIFY）。', ta: 'தொகுப்பு ஒவ்வொரு எண்ணின் பொருளைப் பின்பற்றுகிறது. அதிகாரப்பூர்வ படிவ அமைப்பு சரிபார்க்கப்பட வேண்டும் (TO VERIFY).' },
  sstCycle: { en: 'Which two months does your SST period cover?', ms: 'Tempoh SST anda meliputi dua bulan yang mana?', zh: '您的 SST 课税期是哪两个月一期？', ta: 'உங்கள் SST காலம் எந்த இரு மாதங்கள்?' },
  sstCycle1: { en: 'January-February, March-April, ...', ms: 'Januari-Februari, Mac-April, ...', zh: '1-2 月、3-4 月……', ta: 'ஜனவரி-பிப்ரவரி, மார்ச்-ஏப்ரல், ...' },
  sstCycle2: { en: 'February-March, April-May, ...', ms: 'Februari-Mac, April-Mei, ...', zh: '2-3 月、4-5 月……', ta: 'பிப்ரவரி-மார்ச், ஏப்ரல்-மே, ...' },
  sstPeriod: { en: 'Taxable period', ms: 'Tempoh bercukai', zh: '课税期', ta: 'வரி காலம்' },
  sstDue: { en: 'Due {0}', ms: 'Tarikh akhir {0}', zh: '截止 {0}', ta: 'கடைசி நாள் {0}' },
  sstNext: { en: 'Next filing deadline: {0}. We email you 7 days before.', ms: 'Tarikh akhir seterusnya: {0}. Kami e-mel anda 7 hari sebelum itu.', zh: '下一个申报截止日：{0}。我们会提前 7 天发邮件提醒。', ta: 'அடுத்த கடைசி நாள்: {0}. 7 நாட்களுக்கு முன் மின்னஞ்சல் அனுப்புவோம்.' },
  sstTaxable: { en: 'Taxable sales', ms: 'Jualan bercukai', zh: '应税销售额', ta: 'வரிக்குட்பட்ட விற்பனை' },
  sstCharged: { en: 'SST charged', ms: 'SST dikenakan', zh: '已收 SST', ta: 'விதித்த SST' },
  sstNotTaxed: { en: 'Sales without SST (exempt or not taxed)', ms: 'Jualan tanpa SST (dikecualikan atau tidak dikenakan)', zh: '无 SST 的销售（豁免或不课税）', ta: 'SST இல்லாத விற்பனை' },
  sstCredit: { en: 'Credit notes taken off', ms: 'Nota kredit ditolak', zh: '已扣除的贷项通知单', ta: 'கழித்த கடன் குறிப்புகள்' },
  sstPayable: { en: 'SST to declare', ms: 'SST untuk diisytihar', zh: '应申报 SST', ta: 'அறிவிக்க வேண்டிய SST' },
  sstRate: { en: 'Rate', ms: 'Kadar', zh: '税率', ta: 'விகிதம்' },
  sstDocs: { en: 'Invoices behind this figure', ms: 'Invois di sebalik angka ini', zh: '此数字对应的发票', ta: 'இந்த எண்ணுக்குப் பின்னுள்ள விலைப்பட்டியல்கள்' },
  sstEmpty: { en: 'No invoices in this period.', ms: 'Tiada invois dalam tempoh ini.', zh: '此期间没有发票。', ta: 'இந்த காலத்தில் விலைப்பட்டியல் இல்லை.' },
  sstLast: { en: 'Last prepared {0}', ms: 'Terakhir disediakan {0}', zh: '上次编制 {0}', ta: 'கடைசியாக தயாரித்தது {0}' },
  sstCsv: { en: 'Download CSV', ms: 'Muat turun CSV', zh: '下载 CSV', ta: 'CSV பதிவிறக்கு' },
  sstPdf: { en: 'Download PDF', ms: 'Muat turun PDF', zh: '下载 PDF', ta: 'PDF பதிவிறக்கு' },
  sstNo: { en: 'Your business is not marked as SST registered, so there is nothing to prepare.', ms: 'Perniagaan anda tidak ditandakan berdaftar SST, jadi tiada yang perlu disediakan.', zh: '您的企业未标记为 SST 注册，无需编制。', ta: 'உங்கள் வணிகம் SST பதிவு செய்யப்பட்டதாகக் குறிக்கப்படவில்லை.' },
  govTitle: { en: 'Government', ms: 'Kerajaan', zh: '政府合规', ta: 'அரசு இணக்கம்' },
  govDesc: { en: 'What LARIS checks with LHDN, and what it only prepares for you to file yourself.', ms: 'Apa yang LARIS semak dengan LHDN, dan apa yang hanya disediakan untuk anda failkan sendiri.', zh: 'LARIS 向 LHDN 核实的事项，以及只为您编制、由您自行申报的事项。', ta: 'LARIS LHDN உடன் சரிபார்ப்பவை, மற்றும் நீங்களே தாக்கல் செய்ய தயாரிப்பவை.' },
  warn: { en: 'Before you send:', ms: 'Sebelum anda hantar:', zh: '发送前请注意：', ta: 'அனுப்பும் முன்:' },
}
