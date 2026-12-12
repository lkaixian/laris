import { useEffect, useState } from 'react'
import { api } from './api'
import { msg, PageHeader, useFetch } from './ui'
import { useToast } from './Toast'
import { NAME } from './Features'
import { issuerOn, useIssuerProbe } from './Licence'
import { PRICE } from './Pricing'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// First steps for a new owner (#/start): a few questions, a suggested plan they can change, then buy, enter a key or look around (src/api/plan_finder.py).
export const SALES = 'larismalaysiaofficial@gmail.com'
type Plan = 'free' | 'starter' | 'standard' | 'pro' | 'custom'
interface Profile { people?: number; quotes?: number; income?: string | null; needs?: string[]; recommended?: Plan; chosen?: Plan | null }
export const PLAN_NAME: Record<Plan, string> = { free: 'LARIS Free', starter: 'LARIS Lite', standard: 'LARIS Standard', pro: 'LARIS Pro', custom: 'Custom' }
const FOR: Record<Plan, Text> = {
  free: { en: 'One person, up to 20 quotes a month', ms: 'Seorang, sehingga 20 sebut harga sebulan', zh: '一人，每月最多 20 份报价' },
  starter: { en: 'A small team of up to 3', ms: 'Pasukan kecil sehingga 3 orang', zh: '最多 3 人的小团队' },
  standard: { en: 'Up to 10 people, with job board and roles', ms: 'Sehingga 10 orang, dengan papan kerja dan peranan', zh: '最多 10 人，含工作看板与角色' },
  pro: { en: 'Up to 25 people, with suppliers and the assistant', ms: 'Sehingga 25 orang, dengan pembekal dan pembantu', zh: '最多 25 人，含供应商与助手' },
  custom: { en: 'More than 25 people or several branches', ms: 'Lebih 25 orang atau beberapa cawangan', zh: '超过 25 人或多家分店' },
}
const price = (p: Plan) => p === 'free' ? 'RM 0' : p === 'custom' ? t({ en: 'Ask us', ms: 'Tanya kami', zh: '请联系我们' }) : `RM ${PRICE.month[p]} ${t({ en: '/ month', ms: '/ bulan', zh: '/ 月' })}`

export function FindPlan({ onDone, onReadOnly }: { onDone: () => void; onReadOnly?: () => void }) {
  useLang()
  useIssuerProbe()
  const operator = issuerOn()  // the platform operator's own workspace needs no plan
  useEffect(() => { if (operator) location.replace('#/issuer') }, [operator])
  const saved = useFetch<{ profile: Profile | null }>('/license/profile')
  const toast = useToast()
  const [p, setP] = useState<Profile>()  // set once answered
  const [edit, setEdit] = useState(false)
  const [people, setPeople] = useState('')
  const [quotes, setQuotes] = useState('')
  const [income, setIncome] = useState('')
  const [needs, setNeeds] = useState<string[]>([])
  const profile = p ?? saved.data?.profile ?? undefined
  const answered = !!profile?.recommended && !edit
  const run = async (f: () => Promise<{ profile: Profile }>) => {
    try { const r = await f(); setP(r.profile); setEdit(false); dispatchEvent(new Event('laris:perms')); onDone() } catch (e) { toast.error(msg(e)) }
  }
  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    void run(() => api('POST', '/license/profile', { people: Number(people), quotes: Number(quotes), income: income || null, needs }))
  }
  const choose = (chosen: Plan | null) => run(() => api('PUT', '/license/profile', { chosen }))
  const chosen = profile?.chosen ?? profile?.recommended
  const num = (label: Text, v: string, set: (s: string) => void, min: number) => (
    <label className="grid gap-1 text-sm font-semibold">{t(label)}<input className="input w-40 font-normal" type="number" inputMode="numeric" min={min} max={10000} required value={v} onChange={e => set(e.target.value)} /></label>
  )
  return (
    <>
      <PageHeader title={t({ en: 'Find your plan', ms: 'Cari pelan anda', zh: '找到适合您的套餐' })} description={t({ en: 'Four quick questions. You can change everything later.', ms: 'Empat soalan ringkas. Semua boleh diubah kemudian.', zh: '四个简单问题，之后都可以修改。' })} />
      {!answered ? (
        <form className="card grid max-w-xl gap-4" onSubmit={submit}>
          {num({ en: 'How many people will use LARIS?', ms: 'Berapa orang akan guna LARIS?', zh: '多少人使用 LARIS？' }, people, setPeople, 1)}
          {num({ en: 'About how many quotes do you send a month?', ms: 'Kira-kira berapa sebut harga anda hantar sebulan?', zh: '每月大约发送多少份报价？' }, quotes, setQuotes, 0)}
          <label className="grid gap-1 text-sm font-semibold">{t({ en: 'Yearly sales (optional)', ms: 'Jualan tahunan (pilihan)', zh: '年营业额（可选）' })}
            <select className="input font-normal" value={income} onChange={e => setIncome(e.target.value)}>
              <option value="">{t({ en: 'Prefer not to say', ms: 'Tidak mahu nyatakan', zh: '不便透露' })}</option>
              <option value="under_300k">{t({ en: 'Under RM 300,000', ms: 'Bawah RM 300,000', zh: '低于 RM 300,000' })}</option>
              <option value="300k_3m">RM 300,000 – 3,000,000</option>
              <option value="over_3m">{t({ en: 'Over RM 3,000,000', ms: 'Lebih RM 3,000,000', zh: '超过 RM 3,000,000' })}</option>
            </select></label>
          <fieldset><legend className="text-sm font-semibold">{t({ en: 'Besides quotes and customers, what do you need? Leave the rest unticked and it stays out of your way.', ms: 'Selain sebut harga dan pelanggan, apa yang anda perlukan? Yang tidak ditanda tidak akan dipaparkan.', zh: '除了报价和客户，您还需要什么？未勾选的功能不会显示。' })}</legend>
            <div className="mt-1 grid sm:grid-cols-2">{Object.keys(NAME).map(k => (
              <label key={k} className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-4" checked={needs.includes(k)} onChange={e => setNeeds(e.target.checked ? [...needs, k] : needs.filter(x => x !== k))} />{t(NAME[k])}</label>
            ))}</div></fieldset>
          <div className="flex flex-wrap gap-2"><button type="submit" className="btn btn-primary">{t({ en: 'Show my plan', ms: 'Tunjuk pelan saya', zh: '查看推荐套餐' })}</button>
            <button type="button" className="btn" onClick={() => { void choose(null); if (onReadOnly) location.hash = '#/licence' }}>{t({ en: 'Skip', ms: 'Langkau', zh: '跳过' })}</button></div>
        </form>
      ) : chosen && (
        <div className="grid max-w-2xl gap-4">
          <ul className="grid gap-2 sm:grid-cols-2" aria-label={t({ en: 'Plans', ms: 'Pelan', zh: '套餐' })}>
            {(Object.keys(PLAN_NAME) as Plan[]).map(k => (
              <li key={k}><button type="button" aria-pressed={k === chosen} onClick={() => void choose(k)} className={`card w-full cursor-pointer text-left ${k === chosen ? 'border-2 border-accent' : ''}`}>
                <span className="flex flex-wrap items-center gap-2"><b>{PLAN_NAME[k]}</b>{k === profile?.recommended && <span className="badge">{t({ en: 'Suggested for you', ms: 'Dicadangkan', zh: '为您推荐' })}</span>}</span>
                <span className="block text-sm text-muted">{t(FOR[k])}</span><span className="block font-semibold">{price(k)}</span>
              </button></li>
            ))}
          </ul>
          <div className="flex flex-wrap gap-2">
            {chosen === 'custom'
              ? <a className="btn btn-primary min-h-11" href={`mailto:${SALES}?subject=${encodeURIComponent('LARIS custom plan')}`}>{t({ en: 'Contact Us', ms: 'Hubungi Kami', zh: '联系我们' })}</a>
              : <a className="btn btn-primary min-h-11" href="#/purchase">{chosen === 'free' ? t({ en: 'Request Free plan', ms: 'Mohon pelan Percuma', zh: '申请免费套餐' }) : t({ en: 'Get this plan', ms: 'Dapatkan pelan ini', zh: '获取此套餐' })}</a>}
            <a className="btn min-h-11" href="#/licence">{t({ en: 'I have a licence key', ms: 'Saya ada kunci lesen', zh: '我有许可证密钥' })}</a>
            {onReadOnly && <button type="button" className="btn min-h-11" onClick={() => { onReadOnly(); location.hash = '#/home' }}>{t({ en: 'Look around first (read-only)', ms: 'Lihat dahulu (baca sahaja)', zh: '先看看（只读）' })}</button>}
          </div>
          <button type="button" className="link justify-self-start text-sm" onClick={() => { setPeople(String(profile?.people ?? '')); setQuotes(String(profile?.quotes ?? '')); setIncome(profile?.income ?? ''); setNeeds(profile?.needs ?? []); setEdit(true) }}>{t({ en: 'Change my answers', ms: 'Ubah jawapan saya', zh: '修改回答' })}</button>
        </div>
      )}
    </>
  )
}
