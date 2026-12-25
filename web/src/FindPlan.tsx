import { useEffect, useState } from 'react'
import { api } from './api'
import { msg, PageHeader, Skeleton, useFetch } from './ui'
import { useToast } from './Toast'
import { NAME } from './Features'
import { issuerOn, useIssuerProbe } from './Licence'
import { FREE_PTS, PLANS, PRICE, S } from './Pricing'
import { Icon } from './icons'
import { ContactUs } from './ContactUs'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// First steps for a new owner (#/start): a few questions, a suggested plan they can change, then buy, enter a key or look around (src/api/plan_finder.py).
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

// The answers are ranges: a tap instead of typing. The server gets the top of the range (src/api/plan_finder.py recommend()).
type Range = [top: number, name: Text]
const PEOPLE: Range[] = [[1, { en: 'Just me', ms: 'Saya seorang', zh: '只有我' }], [3, { en: '2 to 3 people', ms: '2 hingga 3 orang', zh: '2 至 3 人' }], [10, { en: '4 to 10 people', ms: '4 hingga 10 orang', zh: '4 至 10 人' }],
  [25, { en: '11 to 25 people', ms: '11 hingga 25 orang', zh: '11 至 25 人' }], [26, { en: 'More than 25 people', ms: 'Lebih 25 orang', zh: '超过 25 人' }]]
const QUOTES: Range[] = [[20, { en: 'Up to 20 quotes a month', ms: 'Hingga 20 sebut harga sebulan', zh: '每月最多 20 份报价' }], [100, { en: '21 to 100 quotes a month', ms: '21 hingga 100 sebut harga sebulan', zh: '每月 21 至 100 份报价' }],
  [500, { en: 'More than 100 quotes a month', ms: 'Lebih 100 sebut harga sebulan', zh: '每月超过 100 份报价' }]]
const SALES_A_YEAR: [string, Text][] = [['', { en: 'Prefer not to say', ms: 'Tidak mahu nyatakan', zh: '不便透露' }], ['under_300k', { en: 'Under RM 300,000', ms: 'Bawah RM 300,000', zh: '低于 RM 300,000' }],
  ['300k_3m', { en: 'RM 300,000 to 3 million', ms: 'RM 300,000 hingga 3 juta', zh: 'RM 30 万至 300 万' }], ['over_3m', { en: 'Over RM 3 million', ms: 'Lebih RM 3 juta', zh: '超过 RM 300 万' }]]
const range = (r: Range[], n?: number) => n === undefined ? undefined : r.find(([top]) => n <= top) ?? r[r.length - 1]
const SEATS: Record<Plan, number> = { free: 1, starter: 3, standard: 10, pro: 25, custom: Infinity }

/** What the person told us that this plan does not cover. The same limits as recommend() on the server. */
function gaps(k: Plan, p: Profile): Text[] {
  const needs = p.needs ?? [], order = Object.keys(PLAN_NAME).indexOf(k), n = SEATS[k]
  return [
    (p.people ?? 1) > n && { en: `It covers ${n} ${n === 1 ? 'person' : 'people'}, and you need more.`, ms: `Ia untuk ${n} orang, dan anda perlukan lebih.`, zh: `仅含 ${n} 人，您需要更多。` },
    k === 'free' && (p.quotes ?? 0) > 20 && { en: 'It sends 20 quotes a month, and you send more.', ms: 'Ia menghantar 20 sebut harga sebulan, dan anda menghantar lebih.', zh: '每月只能发送 20 份报价，您发送得更多。' },
    order < 2 && needs.includes('jobs') && { en: 'The job board starts with LARIS Standard.', ms: 'Papan kerja bermula dengan LARIS Standard.', zh: '工作看板从 LARIS Standard 起提供。' },
    order < 3 && (needs.includes('suppliers') || needs.includes('assistant')) && { en: 'Suppliers and the assistant come with LARIS Pro.', ms: 'Pembekal dan pembantu disertakan dengan LARIS Pro.', zh: '供应商与助手包含在 LARIS Pro 中。' },
  ].filter(x => !!x)
}

function Question({ n, label, note, wide, children }: { n: number; label: Text; note?: Text; wide?: string; children: React.ReactNode }) {
  return <fieldset className={wide}><legend className="font-semibold">{n}. {t(label)}</legend>{note && <p className="mt-0.5 text-sm text-muted">{t(note)}</p>}{children}</fieldset>
}

export function FindPlan({ onReadOnly }: { onReadOnly?: () => void }) {
  useLang()
  useIssuerProbe()
  const operator = issuerOn()  // the platform operator's own workspace needs no plan
  useEffect(() => { if (operator) location.replace('#/issuer') }, [operator])
  const saved = useFetch<{ profile: Profile | null }>('/license/profile')
  const toast = useToast()
  const [p, setP] = useState<Profile>()  // set once answered
  const [edit, setEdit] = useState(false)
  const [people, setPeople] = useState<number>()
  const [quotes, setQuotes] = useState<number>()
  const [income, setIncome] = useState('')
  const [needs, setNeeds] = useState<string[]>([])
  const profile = p ?? saved.data?.profile ?? undefined
  const answered = !!profile?.recommended && !edit
  const run = async (f: () => Promise<{ profile: Profile }>) => {
    try { const r = await f(); setP(r.profile); setEdit(false); dispatchEvent(new Event('laris:perms')) } catch (e) { toast.error(msg(e)); return false }
    return true
  }
  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    void run(() => api('POST', '/license/profile', { people, quotes, income: income || null, needs })).then(ok => { if (ok) { scrollTo(0, 0); document.querySelector<HTMLElement>('main h1')?.focus({ preventScroll: true }) } })
  }
  const choose = async (chosen: Plan | null) => {
    const before = p
    if (chosen && profile) setP({ ...profile, chosen })  // marked at once, put back if it was not saved
    try { await api('PUT', '/license/profile', { chosen }) } catch (e) { setP(before); toast.error(msg(e)) }
    dispatchEvent(new Event('laris:perms'))
  }
  const again = () => { setPeople(range(PEOPLE, profile?.people)?.[0]); setQuotes(range(QUOTES, profile?.quotes)?.[0]); setIncome(profile?.income ?? ''); setNeeds(profile?.needs ?? []); setEdit(true) }
  const chosen = profile?.chosen ?? profile?.recommended
  const radio = (group: string, key: string | number, name: Text, on: boolean, set: () => void, required = false) => (
    <label key={key} className="pick"><input type="radio" className="size-4 shrink-0" name={group} required={required} checked={on} onChange={set} />{t(name)}</label>)
  const key = <a className="btn min-h-11" href="#/licence">{t({ en: 'I have a licence key', ms: 'Saya ada kunci lesen', zh: '我有许可证密钥' })}</a>
  if (saved.loading && !profile) return <Skeleton rows={4} shape="cards" />
  if (!answered) return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title={t({ en: 'Find your plan', ms: 'Cari pelan anda', zh: '找到适合您的套餐' })} description={t({ en: 'Four quick questions. You can change everything later.', ms: 'Empat soalan ringkas. Semua boleh diubah kemudian.', zh: '四个简单问题，之后都可以修改。' })} />
      <form className="card grid gap-x-10 gap-y-8 p-5 md:p-7 lg:grid-cols-2" onSubmit={submit}>
        <Question n={1} label={{ en: 'How many people will use LARIS?', ms: 'Berapa orang akan guna LARIS?', zh: '多少人使用 LARIS？' }}>
          <div className="mt-3 grid gap-2">{PEOPLE.map(([v, name]) => radio('people', v, name, people === v, () => setPeople(v), true))}</div></Question>
        <div className="grid content-start gap-8">
          <Question n={2} label={{ en: 'How many quotes do you send?', ms: 'Berapa sebut harga anda hantar?', zh: '您发送多少份报价？' }}>
            <div className="mt-3 grid gap-2">{QUOTES.map(([v, name]) => radio('quotes', v, name, quotes === v, () => setQuotes(v), true))}</div></Question>
          <Question n={3} label={{ en: 'Yearly sales (optional)', ms: 'Jualan tahunan (pilihan)', zh: '年营业额（可选）' }}>
            <select className="input mt-3 w-full" value={income} onChange={e => setIncome(e.target.value)} aria-label={t({ en: 'Yearly sales', ms: 'Jualan tahunan', zh: '年营业额' })}>{SALES_A_YEAR.map(([v, name]) => <option key={v} value={v}>{t(name)}</option>)}</select></Question>
        </div>
        <Question n={4} wide="lg:col-span-2" label={{ en: 'Besides quotes and customers, what do you need?', ms: 'Selain sebut harga dan pelanggan, apa yang anda perlukan?', zh: '除了报价和客户，您还需要什么？' }}
          note={{ en: 'What you leave unticked stays out of your way. You can switch it on later in Settings.', ms: 'Yang tidak ditanda tidak akan dipaparkan. Anda boleh menghidupkannya kemudian di Tetapan.', zh: '未勾选的功能不会显示，之后可在设置中开启。' }}>
          <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{Object.keys(NAME).map(k => (
            <label key={k} className="pick"><input type="checkbox" className="size-4 shrink-0" checked={needs.includes(k)} onChange={e => setNeeds(e.target.checked ? [...needs, k] : needs.filter(x => x !== k))} />{t(NAME[k])}</label>))}</div></Question>
        <div className="flex flex-wrap items-center gap-2 lg:col-span-2">
          <button type="submit" className="btn btn-primary min-h-11">{t({ en: 'Show my plan', ms: 'Tunjuk pelan saya', zh: '查看推荐套餐' })}</button>
          {key}
          {profile?.recommended ? <button type="button" className="btn min-h-11" onClick={() => setEdit(false)}>{t({ en: 'Back to the plans', ms: 'Kembali ke pelan', zh: '返回套餐' })}</button>
            : <button type="button" className="btn min-h-11" onClick={() => { void choose(null); if (onReadOnly) location.hash = '#/licence' }}>{t({ en: 'Skip', ms: 'Langkau', zh: '跳过' })}</button>}
        </div>
      </form>
    </div>)
  if (!chosen || !profile) return null
  const rec = profile.recommended!, short = gaps(chosen, profile), more = PLANS.find(x => x.key === chosen)
  const said = [range(PEOPLE, profile.people), range(QUOTES, profile.quotes)].flatMap(r => r ? [t(r[1])] : [])
  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader title={t({ en: 'Find your plan', ms: 'Cari pelan anda', zh: '找到适合您的套餐' })} description={t({ en: `We suggest ${PLAN_NAME[rec]}. Pick another one if it suits you better.`, ms: `Kami cadangkan ${PLAN_NAME[rec]}. Pilih yang lain jika lebih sesuai.`, zh: `我们推荐 ${PLAN_NAME[rec]}。您也可以选择其他套餐。` })} />
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)]">
        <fieldset>
          <legend className="sr-only">{t({ en: 'Plans', ms: 'Pelan', zh: '套餐' })}</legend>
          <div className="grid gap-2.5">{(Object.keys(PLAN_NAME) as Plan[]).map(k => (
            <label key={k} className="pick pick-plan">
              <input type="radio" className="size-5 shrink-0" name="plan" checked={k === chosen} onChange={() => void choose(k)} />
              <span className="min-w-0 flex-1"><span className="flex flex-wrap items-center gap-x-2 gap-y-1"><b>{PLAN_NAME[k]}</b>{k === rec && <span className="badge">{t({ en: 'Suggested for you', ms: 'Dicadangkan', zh: '为您推荐' })}</span>}</span>
                <span className="block text-sm font-normal text-muted">{t(FOR[k])}</span></span>
              <span className="shrink-0 text-right font-semibold tabular-nums">{price(k)}</span>
            </label>))}</div>
        </fieldset>
        <section aria-labelledby="fp-h" aria-live="polite" className="card grid gap-4 p-5 md:p-6 lg:sticky lg:top-6">
          <div><h2 id="fp-h" className="text-lg font-semibold">{PLAN_NAME[chosen]}</h2><p className="mt-1 text-3xl font-bold tabular-nums">{price(chosen)}</p>
            {more && <p className="mt-1 text-sm text-muted">{t({ en: 'For the whole business, before SST.', ms: 'Untuk seluruh perniagaan, sebelum SST.', zh: '按整个企业计费，未含 SST。' })}</p>}</div>
          {short.length > 0 ? <div className="rounded-ui bg-warn-bg p-3 text-sm text-warn"><p className="font-semibold">{t({ en: 'Smaller than what you told us', ms: 'Lebih kecil daripada yang anda nyatakan', zh: '低于您所说的需求' })}</p><ul className="mt-1 grid gap-1">{short.map(x => <li key={x.en}>{t(x)}</li>)}</ul></div>
            : said.length > 0 && <p className="text-sm"><b>{t({ en: 'Fits your answers:', ms: 'Sesuai dengan jawapan anda:', zh: '符合您的回答：' })}</b> {said.join(', ')}.</p>}
          {chosen === 'custom' ? <p className="text-sm">{t({ en: 'Tell us what you need and we make the plan with you. It can also run on your own server.', ms: 'Beritahu keperluan anda dan kami sediakan pelan bersama anda. Ia juga boleh berjalan di pelayan anda sendiri.', zh: '告诉我们您的需求，我们与您一起定制。也可以运行在您自己的服务器上。' })} <a className="link" href="#/enterprise">LARIS Enterprise</a></p>
            : <div className="text-sm">{(chosen === 'standard' || chosen === 'pro') && <p className="mb-2 text-muted">{t(S.upsHint)}</p>}
              <ul className="grid gap-2">{(more?.pts ?? FREE_PTS).map(x => <li key={x.en} className="flex items-start gap-2"><Icon name="check" className="mt-0.5 size-4 shrink-0" />{t(x)}</li>)}</ul></div>}
          {chosen === 'custom' ? <ContactUs subject="LARIS custom plan" />
            : <a className="btn btn-primary min-h-11 w-full" href="#/purchase">{chosen === 'free' ? t({ en: 'Request the Free plan', ms: 'Mohon pelan Percuma', zh: '申请免费套餐' }) : t({ en: `Get ${PLAN_NAME[chosen]}`, ms: `Dapatkan ${PLAN_NAME[chosen]}`, zh: `获取 ${PLAN_NAME[chosen]}` })}</a>}
        </section>
      </div>
      <div className="mt-6 flex flex-wrap gap-2">
        {key}
        {onReadOnly && <button type="button" className="btn min-h-11" onClick={() => { onReadOnly(); location.hash = '#/home' }}>{t({ en: 'Look around first (read-only)', ms: 'Lihat dahulu (baca sahaja)', zh: '先看看（只读）' })}</button>}
        <button type="button" className="btn min-h-11" onClick={again}>{t({ en: 'Change my answers', ms: 'Ubah jawapan saya', zh: '修改回答' })}</button>
      </div>
    </div>
  )
}
