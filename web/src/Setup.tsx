import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { api } from './api'
import { sandboxOn, setSandbox } from './sandbox'
import { ActionError, PageHeader, useAction, useFetch } from './ui'
import { t, useLang } from './i18n'
import { T, fill } from './Finance'

// The 10-minute setup: one question at a time, every step can be skipped. It saves through the same APIs as the pages it stands in for.
const S = {
  h: T('Set up in 10 minutes', 'Sedia dalam 10 minit', '10 分钟完成设置', '10 நிமிடத்தில் அமைப்பு'),
  lead: T('Skip anything you do not have yet.', 'Langkau apa yang anda belum ada.', '暂时没有的可以跳过。', 'இல்லாதவற்றைத் தவிர்க்கலாம்.'),
  step: T('Step {0} of {1}', 'Langkah {0} daripada {1}', '第 {0}/{1} 步', 'படி {0}/{1}'),
  next: T('Save and continue', 'Simpan dan teruskan', '保存并继续', 'சேமித்துத் தொடர்'), skip: T('Skip', 'Langkau', '跳过', 'தவிர்'), back: T('Back', 'Kembali', '返回', 'பின்செல்'), cont: T('Continue', 'Teruskan', '继续', 'தொடர்'),
  business: T('Your business', 'Perniagaan anda', '您的公司', 'உங்கள் வணிகம்'), name: T('Business name', 'Nama perniagaan', '公司名称', 'வணிகப் பெயர்'), ssm: T('SSM number', 'Nombor SSM', 'SSM 注册号', 'SSM எண்'),
  address: T('Address', 'Alamat', '地址', 'முகவரி'), phone: T('Phone', 'Telefon', '电话', 'தொலைபேசி'),
  docs: T('Your documents', 'Dokumen anda', '您的单据', 'உங்கள் ஆவணங்கள்'), lang: T('Language of quotes and invoices', 'Bahasa sebut harga dan invois', '报价单和发票语言', 'மேற்கோள், இன்வாய்ஸ் மொழி'),
  terms: T('Payment terms', 'Syarat bayaran', '付款条件', 'கட்டண விதிமுறை'), bank: T('Bank details', 'Butiran bank', '银行账户', 'வங்கி விவரம்'),
  customer: T('Your first customer', 'Pelanggan pertama', '第一位客户', 'முதல் வாடிக்கையாளர்'),
  costs: T('Your supplier prices', 'Harga pembekal anda', '供应商价格', 'சப்ளையர் விலைகள்'), costsHint: T('Import a price list, or upload a supplier quote. Quotes are priced from these.', 'Import senarai harga atau muat naik sebut harga pembekal. Sebut harga anda dikira daripadanya.', '导入价目表或上传供应商报价，您的报价以此计算。', 'விலைப் பட்டியலை இறக்குமதி செய்யவும் அல்லது சப்ளையர் மேற்கோளைப் பதிவேற்றவும்.'),
  team: T('Your team', 'Pasukan anda', '您的团队', 'உங்கள் குழு'), teamHint: T('Invite the people who help you and choose what each may see.', 'Jemput orang yang membantu anda dan pilih apa yang boleh dilihat.', '邀请同事，并设定各人可见内容。', 'உதவுபவர்களை அழைத்து, யார் என்ன பார்க்கலாம் என்று தேர்வு செய்யவும்.'),
  open: T('Open this page', 'Buka halaman ini', '打开页面', 'இப்பக்கத்தைத் திற'), done: T('You are ready. Make your first quote.', 'Anda sudah sedia. Buat sebut harga pertama.', '设置完成，开始做第一张报价吧。', 'தயார். முதல் மேற்கோளை உருவாக்குங்கள்.'),
  quote: T('Go to quotes', 'Ke sebut harga', '前往报价', 'மேற்கோள்களுக்கு'),
}
type Org = Record<string, string | null>

export function SetupWizard() {
  useLang()
  const s = useFetch<Org>('/settings')
  const a = useAction()
  const [step, setStep] = useState(0)
  const field = (name: string, label: ReturnType<typeof T>, extra: object = {}) => <label className="grid gap-1 text-sm">{t(label)}<input name={name} className="input" defaultValue={s.data?.[name] ?? ''} {...extra} /></label>
  const link = (href: string, hint: ReturnType<typeof T>) => <><p>{t(hint)}</p><div><a className="btn" href={href}>{t(S.open)}</a></div></>
  const steps: { title: ReturnType<typeof T>; body: ReactNode; save?: (v: Record<string, string>) => Promise<unknown> }[] = [
    { title: S.business, body: <>{field('display_name', S.name, { required: true, maxLength: 120 })}{field('ssm_no', S.ssm, { maxLength: 40 })}{field('address', S.address, { maxLength: 400 })}{field('issuer_phone', S.phone, { maxLength: 40 })}</>,
      save: v => api('POST', '/settings', v) },
    { title: S.docs, body: <>
      <label className="grid gap-1 text-sm">{t(S.lang)}<select name="doc_language" className="input" defaultValue={s.data?.doc_language ?? 'en'}><option value="en">English</option><option value="ms">Bahasa Melayu</option><option value="zh">中文</option><option value="ta">தமிழ்</option></select></label>
      {field('quote_payment_terms', S.terms, { maxLength: 500 })}{field('bank_details', S.bank, { maxLength: 400 })}</>, save: v => api('POST', '/settings', v) },
    { title: S.customer, body: <><label className="grid gap-1 text-sm">{t(S.name)}<input name="name" className="input" required maxLength={120} /></label><label className="grid gap-1 text-sm">{t(S.phone)}<input name="phone" className="input" maxLength={60} /></label></>,
      save: v => api('POST', '/contacts', { role: 'customer', name: v.name, contact: v.phone || null }) },
    { title: S.costs, body: link('#/suppliers', S.costsHint) },
    { title: S.team, body: link('#/team', S.teamHint) },
  ]
  const x = steps[step]
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const v = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    void a.run(async () => { await x.save?.(v); s.reload(); setStep(step + 1) })
  }
  return (
    <>
      <PageHeader title={t(S.h)} description={t(S.lead)} />
      {s.data && (x ? (
        <form key={step} onSubmit={submit} className="card grid max-w-xl gap-3">
          <p className="text-muted text-sm" role="status">{fill(S.step, String(step + 1), String(steps.length))}</p>
          <h2 className="text-lg font-semibold">{t(x.title)}</h2>
          {x.body}
          <div className="flex flex-wrap gap-2">
            <button className="btn btn-primary" disabled={a.busy}>{t(x.save ? S.next : S.cont)}</button>
            {x.save && <button type="button" className="btn" onClick={() => setStep(step + 1)}>{t(S.skip)}</button>}
            {step > 0 && <button type="button" className="btn" onClick={() => setStep(step - 1)}>{t(S.back)}</button>}
          </div>
          <ActionError err={a.err} onRetry={() => undefined} label="" />
        </form>
      ) : <div className="card grid max-w-xl gap-3"><p>{t(S.done)}</p><div><a className="btn btn-primary" href="#/tracker">{t(S.quote)}</a></div></div>)}
    </>
  )
}

const P = {
  banner: T('Practice mode: sample data only. Nothing here is saved or sent.', 'Mod latihan: data contoh sahaja. Tiada apa disimpan atau dihantar.', '练习模式：仅示例数据，任何操作都不会保存或发送。', 'பயிற்சி முறை: மாதிரித் தரவு மட்டும். எதுவும் சேமிக்கப்படாது, அனுப்பப்படாது.'),
  leave: T('Leave practice mode', 'Keluar mod latihan', '退出练习模式', 'பயிற்சி முறையிலிருந்து வெளியேறு'),
  enter: T('Practise with sample data', 'Berlatih dengan data contoh', '用示例数据练习', 'மாதிரித் தரவுடன் பயிற்சி செய்'),
}

export function SandboxBanner() {
  useLang()
  if (!sandboxOn()) return null
  return <div role="status" className="card mb-3 flex flex-wrap items-center gap-3 border-l-4 border-l-amber"><span className="flex-1 font-semibold">{t(P.banner)}</span><button type="button" className="btn btn-sm" onClick={() => setSandbox(false)}>{t(P.leave)}</button></div>
}

export function SandboxEntry() {
  useLang()
  return sandboxOn() ? null : <div className="mt-4"><button type="button" className="btn" onClick={() => setSandbox(true)}>{t(P.enter)}</button></div>
}
