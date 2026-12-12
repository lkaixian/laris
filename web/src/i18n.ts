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
  warn: { en: 'Before you send:', ms: 'Sebelum anda hantar:', zh: '发送前请注意：', ta: 'அனுப்பும் முன்:' },
}
