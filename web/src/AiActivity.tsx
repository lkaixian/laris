import { useState } from 'react'
import { Async, useFetch } from './ui'
import { locale, t, useLang } from './i18n'
import { OWN } from './own'
import type { Text } from './i18n'

/* What the AI did (src/api/ai_activity.py). The owner sees every call in the business, anyone else only their own.
   Counts and timings only: the question, the answer and the hidden values are never stored. */
interface Call { at: string; kind: string; provider: string; ok: boolean; ms: number; masked: Record<string, number>; person: string | null }
interface Activity {
  scope: 'all' | 'own'; days: number
  totals: { calls: number; failed: number; median_ms: number; masked: Record<string, number> }
  by_kind: Record<string, number>; recent: Call[]; more?: boolean
}

const S = {
  title: { en: 'AI activity', ms: 'Aktiviti AI', zh: 'AI 活动', ta: 'AI செயல்பாடு' },
  all: { en: 'Every AI call in your business, last 30 days.', ms: 'Setiap panggilan AI dalam perniagaan anda, 30 hari lepas.', zh: '贵公司所有的 AI 调用，最近 30 天。', ta: 'உங்கள் வணிகத்தின் அனைத்து AI அழைப்புகள், கடந்த 30 நாட்கள்.' },
  own: { en: 'Your own AI calls, last 30 days.', ms: 'Panggilan AI anda sendiri, 30 hari lepas.', zh: '您自己的 AI 调用，最近 30 天。', ta: 'உங்கள் சொந்த AI அழைப்புகள், கடந்த 30 நாட்கள்.' },
  note: { en: 'Only counts and times are kept. Your questions and the answers are not stored.', ms: 'Hanya kiraan dan masa disimpan. Soalan dan jawapan anda tidak disimpan.', zh: '只保留次数和时间。您的问题和答案不会被存储。', ta: 'எண்ணிக்கையும் நேரமும் மட்டுமே வைக்கப்படும். உங்கள் கேள்விகளும் பதில்களும் சேமிக்கப்படாது.' },
  ownAi: { en: 'AI in LARIS', ms: 'AI dalam LARIS', zh: 'LARIS 内的 AI', ta: 'LARIS இல் AI' }, tools: { en: 'Lookups by your AI tools', ms: 'Carian oleh alat AI anda', zh: '您的 AI 工具查询', ta: 'உங்கள் AI கருவிகளின் தேடல்கள்' }, failed: { en: 'Failed', ms: 'Gagal', zh: '失败', ta: 'தோல்வி' }, median: { en: 'Typical time', ms: 'Masa biasa', zh: '一般耗时', ta: 'வழக்கமான நேரம்' },
  hidden: { en: 'Values hidden from the AI', ms: 'Nilai disembunyikan daripada AI', zh: '对 AI 隐藏的内容', ta: 'AI இடமிருந்து மறைக்கப்பட்ட மதிப்புகள்' },
  when: { en: 'When', ms: 'Bila', zh: '时间', ta: 'எப்போது' }, what: { en: 'What', ms: 'Apa', zh: '内容', ta: 'என்ன' }, who: { en: 'Who', ms: 'Siapa', zh: '人员', ta: 'யார்' }, result: { en: 'Result', ms: 'Hasil', zh: '结果', ta: 'முடிவு' },
  ok: { en: 'Answered', ms: 'Dijawab', zh: '已回答', ta: 'பதிலளிக்கப்பட்டது' }, bad: { en: 'Failed', ms: 'Gagal', zh: '失败', ta: 'தோல்வி' }, none: { en: 'none', ms: 'tiada', zh: '无', ta: 'எதுவுமில்லை' },
  auto: { en: 'Customer chat', ms: 'Sembang pelanggan', zh: '客户聊天', ta: 'வாடிக்கையாளர் அரட்டை' }, tool: { en: 'AI tool key', ms: 'Kunci alat AI', zh: 'AI 工具密钥', ta: 'AI கருவி விசை' },
  allKinds: { en: 'All kinds', ms: 'Semua jenis', zh: '所有类型', ta: 'எல்லா வகைகளும்' }, onlyFailed: { en: 'Failed only', ms: 'Gagal sahaja', zh: '只看失败', ta: 'தோல்வியடைந்தவை மட்டும்' },
  showMore: { en: 'Show more', ms: 'Tunjuk lagi', zh: '显示更多', ta: 'மேலும் காட்டு' }, noMatch: { en: 'No calls match this filter.', ms: 'Tiada panggilan sepadan dengan penapis ini.', zh: '没有符合此筛选的调用。', ta: 'இந்த வடிகட்டிக்குப் பொருந்தும் அழைப்புகள் இல்லை.' },
  emptyT: { en: 'No AI calls yet', ms: 'Belum ada panggilan AI', zh: '还没有 AI 调用', ta: 'இன்னும் AI அழைப்புகள் இல்லை' },
  emptyH: { en: 'A row appears here each time the AI reads a message, a document or a question.', ms: 'Satu baris muncul di sini setiap kali AI membaca mesej, dokumen atau soalan.', zh: '每当 AI 读取一条消息、一份文件或一个问题时，这里就会出现一行。', ta: 'AI ஒரு செய்தி, ஆவணம் அல்லது கேள்வியைப் படிக்கும் ஒவ்வொரு முறையும் இங்கே ஒரு வரி தோன்றும்.' },
} satisfies Record<string, Text>
const KIND: Record<string, Text> = {
  enquiry: { en: 'Customer enquiry', ms: 'Pertanyaan pelanggan', zh: '客户询价', ta: 'வாடிக்கையாளர் விசாரணை' }, supplier_doc: { en: 'Supplier document', ms: 'Dokumen pembekal', zh: '供应商文件', ta: 'சப்ளையர் ஆவணம்' },
  rfq_reply: { en: 'Supplier reply to an ask', ms: 'Balasan pembekal', zh: '供应商对询价的回复', ta: 'விசாரணைக்கு சப்ளையர் பதில்' }, availability: { en: 'Stock question', ms: 'Soalan stok', zh: '库存问题', ta: 'இருப்பு கேள்வி' },
  assistant: { en: 'Assistant', ms: 'Pembantu', zh: '助手', ta: 'உதவியாளர்' }, guide: { en: 'Guide', ms: 'Panduan', zh: '指引', ta: 'வழிகாட்டி' },
  ask: { en: 'Assistant, reading records', ms: 'Pembantu, membaca rekod', zh: '助手，读取记录', ta: 'உதவியாளர், பதிவுகளைப் படித்தல்' }, mcp: { en: 'AI tool search (MCP)', ms: 'Carian alat AI (MCP)', zh: 'AI 工具搜索 (MCP)', ta: 'AI கருவித் தேடல் (MCP)' },
}
const MASK: Record<string, Text> = {
  EMAIL: { en: 'email', ms: 'emel', zh: '电邮', ta: 'மின்னஞ்சல்' }, PHONE: { en: 'phone', ms: 'telefon', zh: '电话', ta: 'தொலைபேசி' }, ID: { en: 'ID number', ms: 'nombor ID', zh: '身份证号码', ta: 'அடையாள எண்' },
  CARD: { en: 'card', ms: 'kad', zh: '银行卡', ta: 'அட்டை' }, ACCT: { en: 'bank account', ms: 'akaun bank', zh: '银行账户', ta: 'வங்கிக் கணக்கு' }, NAME: { en: 'name', ms: 'nama', zh: '姓名', ta: 'பெயர்' },
}

interface Usage { plan: string | null; limited: boolean; resets_at: string; ai: { used: number; limit: number | null }; tools?: { used: number; limit: number | null }; voice?: { used: number; limit: number | null; seconds: number; notes: number }; photos: { used: number; limit: number | null; monthly?: number; saved?: number; bought?: number } }
const PLAN_NAME: Record<string, string> = { starter: 'LARIS Lite', standard: 'LARIS Standard', pro: 'LARIS Pro' }  // the names on the Pricing page
const U = {
  h: { en: 'This month on your plan', ms: 'Bulan ini pada pelan anda', zh: '本月套餐用量', ta: 'இந்த மாதம் உங்கள் திட்டத்தில்' },
  ai: { en: 'AI messages', ms: 'Mesej AI', zh: 'AI 消息', ta: 'AI செய்திகள்' },
  tools: { en: 'Lookups by your own AI tools (Claude, ChatGPT)', ms: 'Carian oleh alat AI anda sendiri (Claude, ChatGPT)', zh: '您自己的 AI 工具的查询（Claude、ChatGPT）', ta: 'உங்கள் சொந்த AI கருவிகளின் தேடல்கள் (Claude, ChatGPT)' },
  photos: { en: 'Photo reads', ms: 'Bacaan foto', zh: '照片识别', ta: 'படம் வாசிப்பு' },
  voice: { en: 'Customers’ voice notes', ms: 'Nota suara pelanggan', zh: '客户语音留言', ta: 'வாடிக்கையாளர் குரல் பதிவுகள்' },
  resets: { en: 'Resets on', ms: 'Ditetapkan semula pada', zh: '重置于', ta: 'மீட்டமைவு' },
  full: { en: 'Used up for this month. A higher plan has a bigger allowance.', ms: 'Telah habis untuk bulan ini. Pelan yang lebih tinggi mempunyai had lebih besar.', zh: '本月额度已用完。更高的套餐额度更大。', ta: 'இந்த மாத அளவு முடிந்துவிட்டது. உயர்ந்த திட்டத்தில் அதிக அளவு உண்டு.' },
  saved: { en: 'saved', ms: 'disimpan', zh: '已保留', ta: 'சேமித்தவை' }, bought: { en: 'bought', ms: 'dibeli', zh: '已购买', ta: 'வாங்கியவை' }, left: { en: 'Left for photos after the monthly number:', ms: 'Baki untuk foto selepas had bulanan:', zh: '每月额度之外的剩余照片次数：', ta: 'மாத எண்ணிக்கைக்குப் பிறகு படங்களுக்கு மீதம்:' },
  more: { en: 'See plans', ms: 'Lihat pelan', zh: '查看套餐', ta: 'திட்டங்களைப் பார்' },
} satisfies Record<string, Text>

// "1 min 20 s of 500 min, 3 voice notes": to the second, because one short note would still read 0 minutes
const heard = (v: { limit: number | null; seconds: number; notes: number }): Text => {
  const m = Math.floor(v.seconds / 60).toLocaleString(), s = v.seconds % 60, of = (v.limit ?? 0).toLocaleString(), n = v.notes.toLocaleString()
  return { en: `${m} min ${s} s of ${of} min, ${n} voice ${v.notes === 1 ? 'note' : 'notes'}`, ms: `${m} minit ${s} saat daripada ${of} minit, ${n} nota suara`, zh: `${m} 分 ${s} 秒，共 ${of} 分钟，${n} 条语音`, ta: `${of} நிமிடத்தில் ${m} நிமி ${s} வி, ${n} குரல் பதிவுகள்` }
}

// Weekly allowance bars (src/ai_quota.py). Nothing shows when no licence is enforced, because then nothing is limited.
export function UsageBars() {
  const [lang] = useLang()
  const s = useFetch<Usage>('/ai/usage')
  const d = s.data
  if (!d?.limited) return null
  const rows = [[U.ai, d.ai], ...(d.tools ? [[U.tools, d.tools] as const] : []), [U.photos, d.photos], ...(d.voice ? [[U.voice, d.voice] as const] : [])] as const
  const full = rows.some(([, m]) => m.limit !== null && m.used >= m.limit)
  return (
    <section className="grid gap-3 rounded-ui bg-tint p-3" aria-labelledby="ai-use-h">
      <h3 id="ai-use-h" className="flex flex-wrap items-center gap-2 font-semibold">{t(U.h, lang)}{d.plan && <span className="badge">{PLAN_NAME[d.plan] ?? d.plan}</span>}</h3>
      {rows.map(([label, m]) => m.limit === null ? null : (
        <div key={label.en}>
          <div className="flex flex-wrap justify-between gap-x-3 text-sm"><span>{t(label, lang)}</span><span className="tabular-nums">{m === d.voice ? t(heard(d.voice), lang) : `${m.used.toLocaleString()} / ${m.limit.toLocaleString()}`}</span></div>
          <progress className="mt-1 h-2 w-full" value={Math.min(m.used, m.limit)} max={m.limit} aria-label={t(label, lang)} />
        </div>))}
      {(d.photos.saved || d.photos.bought) ? <p className="text-sm text-muted">{t(U.left, lang)} {([['saved', d.photos.saved], ['bought', d.photos.bought]] as const).filter(([, n]) => n).map(([k, n]) => `${n!.toLocaleString()} ${t(U[k], lang)}`).join(', ')}.</p> : null}
      <p className="text-sm text-muted">{full ? <>{t(U.full, lang)} <a className="link" href={OWN ? '#/licence' : '#/pricing'}>{t(U.more, lang)}</a>. </> : null}{t(U.resets, lang)} {new Date(d.resets_at).toLocaleDateString(locale(lang), { day: 'numeric', month: 'long' })}.</p>
    </section>
  )
}

export function AiActivity() {
  const [lang] = useLang()
  const [kind, setKind] = useState('')
  const [failedOnly, setFailedOnly] = useState(false)
  const [limit, setLimit] = useState(100)
  const s = useFetch<Activity>(`/ai/activity?limit=${limit}${kind ? `&kind=${encodeURIComponent(kind)}` : ''}${failedOnly ? '&failed=true' : ''}`)
  const hide = (m: Record<string, number>) => Object.entries(m).map(([k, n]) => `${n} ${k in MASK ? t(MASK[k], lang) : k.toLowerCase()}`).join(', ') || t(S.none, lang)
  const d = s.data
  return (
    <section className="card grid gap-3" aria-labelledby="ai-act-h">
      <div>
        <h2 id="ai-act-h" className="text-md font-semibold">{t(S.title, lang)}</h2>
        <p className="text-sm text-muted">{d ? t(d.scope === 'all' ? S.all : S.own, lang) : ''} {t(S.note, lang)}</p>
      </div>
      <UsageBars />
      <Async s={s} empty={d?.totals.calls === 0} emptyText={t(S.emptyT, lang)} emptyHint={t(S.emptyH, lang)} rows={3}>
        {d && (<>
          <dl className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
            {([[S.ownAi, String(d.totals.calls - (d.by_kind.mcp ?? 0))], ...(d.by_kind.mcp ? [[S.tools, String(d.by_kind.mcp)] as const] : []), [S.failed, String(d.totals.failed)], [S.median, `${d.totals.median_ms} ms`], [S.hidden, hide(d.totals.masked)]] as const).map(([k, v]) => (
              <div key={k.en} className="rounded-ui bg-tint p-3"><dt className="text-sm text-muted">{t(k, lang)}</dt><dd className="text-md font-semibold">{v}</dd></div>
            ))}
          </dl>
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 text-sm"><span className="sr-only">{t(S.what, lang)}</span>
              <select className="input" value={kind} onChange={e => { setKind(e.target.value); setLimit(100) }}>
                <option value="">{t(S.allKinds, lang)}</option>
                {Object.keys(d.by_kind).map(k => <option key={k} value={k}>{k in KIND ? t(KIND[k], lang) : k}</option>)}
              </select></label>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={failedOnly} onChange={e => { setFailedOnly(e.target.checked); setLimit(100) }} />{t(S.onlyFailed, lang)}</label>
          </div>
          {d.recent.length === 0 && <p className="text-sm text-muted">{t(S.noMatch, lang)}</p>}
          <div className="scroll-table" tabIndex={0} role="region" aria-label={t(S.title, lang)}>
            <table className="w-full min-w-[34rem] text-left text-sm">
              <thead><tr className="text-muted">
                <th scope="col" className="py-1 pr-3 font-semibold">{t(S.when, lang)}</th><th scope="col" className="py-1 pr-3 font-semibold">{t(S.what, lang)}</th>
                {d.scope === 'all' && <th scope="col" className="py-1 pr-3 font-semibold">{t(S.who, lang)}</th>}
                <th scope="col" className="py-1 pr-3 font-semibold">{t(S.result, lang)}</th><th scope="col" className="py-1 font-semibold">{t(S.hidden, lang)}</th>
              </tr></thead>
              <tbody>
                {d.recent.map((c, i) => (
                  <tr key={i} className="border-t border-soft align-top">
                    <td className="py-1.5 pr-3 tabular-nums">{new Date(c.at).toLocaleString(locale(lang))}</td>
                    <td className="py-1.5 pr-3">{c.kind in KIND ? t(KIND[c.kind], lang) : c.kind}</td>
                    {d.scope === 'all' && <td className="py-1.5 pr-3">{c.person ?? t(c.kind === 'mcp' ? S.tool : S.auto, lang)}</td>}
                    <td className="py-1.5 pr-3">{t(c.ok ? S.ok : S.bad, lang)} <span className="text-muted tabular-nums">{c.ms} ms</span></td>
                    <td className="py-1.5">{hide(c.masked)}</td>
                  </tr>))}
              </tbody>
            </table>
          </div>
          {d.more && <div><button type="button" className="btn" onClick={() => setLimit(l => l + 100)}>{t(S.showMore, lang)}</button></div>}
        </>)}
      </Async>
    </section>
  )
}
