import { useEffect, useState } from 'react'
import { savePng, svgSrc } from './payPng'
import type { FormEvent } from 'react'
import { api } from './api'
import { ActionError, rm, useAction, useFetch, PageSetup } from './ui'
import { useToast } from './Toast'
import { BankFields } from './AddressBank'
import { BillplzCard } from './BillplzCard'
import { StripeCard } from './StripeCard'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Payment QRs (src/api/payment_qr.py): up to 5 of the business's own (Settings > Getting paid), one of them shown with the amount on an order, and up to 5 with the bank
// details for each supplier (the supplier's page). LARIS never receives or sends the money.
interface Code { id: string; label: string; merchant: string; bank: string; duitnow: boolean; fixed: boolean; as_is: boolean; text: string | null; svg: string }
interface Conf { configured: boolean; max: number; codes: Code[] }
interface Pay { bank_details: string | null; max: number; codes: Code[] }
interface Qr { svg: string; amount: string; amount_in_qr: boolean; reference: string; merchant: string; bank: string }
const S = {
  howH: { en: 'How customers pay you', ms: 'Cara pelanggan membayar anda', zh: '客户如何向您付款', ta: 'வாடிக்கையாளர்கள் உங்களுக்குப் பணம் செலுத்தும் முறை' },
  howP: { en: 'Your bank account or a QR code is enough, for deposits too.', ms: 'Akaun bank atau kod QR anda sudah memadai, untuk deposit juga.', zh: '有银行账户或二维码就够了，订金也一样。', ta: 'உங்கள் வங்கிக் கணக்கு அல்லது QR குறியீடு போதும், முன்பணத்துக்கும்.' },
  how1: { en: 'The customer sees your bank account and QR on the page of their order.', ms: 'Pelanggan melihat akaun bank dan QR anda pada halaman pesanan mereka.', zh: '客户在订单页面看到您的银行账户和二维码。', ta: 'வாடிக்கையாளர் தங்கள் ஆர்டர் பக்கத்தில் உங்கள் வங்கிக் கணக்கையும் QR ஐயும் காண்பார்.' },
  how2: { en: 'They pay, press "I have paid", and can add a picture of the slip.', ms: 'Mereka membayar, menekan "Saya sudah bayar", dan boleh menambah gambar resit.', zh: '客户付款后点“我已付款”，并可附上付款凭证照片。', ta: 'பணம் செலுத்தி "நான் செலுத்திவிட்டேன்" என்பதை அழுத்தி, ரசீதுப் படத்தையும் சேர்க்கலாம்.' },
  how3: { en: 'You look at your account and record the payment. LARIS makes the receipt.', ms: 'Anda menyemak akaun dan merekod bayaran. LARIS membuat resit.', zh: '您核对账户并记录付款，LARIS 开出收据。', ta: 'உங்கள் கணக்கைப் பார்த்து கட்டணத்தைப் பதிவு செய்யுங்கள். LARIS ரசீதை உருவாக்கும்.' },
  howBank: { en: 'Change your bank account', ms: 'Ubah akaun bank anda', zh: '更改银行账户', ta: 'வங்கிக் கணக்கை மாற்று' },
  linkH: { en: 'Pay links that record themselves (optional)', ms: 'Pautan bayaran yang merekod sendiri (pilihan)', zh: '自动记录的付款链接（可选）', ta: 'தானாகப் பதிவாகும் கட்டண இணைப்புகள் (விருப்பம்)' },
  linkP: { en: 'Only if you have an account with Billplz or Stripe: the customer pays the deposit online and LARIS records it for you. They charge their own fee.', ms: 'Hanya jika anda ada akaun Billplz atau Stripe: pelanggan membayar deposit dalam talian dan LARIS merekodnya untuk anda. Mereka mengenakan yuran sendiri.', zh: '仅在您有 Billplz 或 Stripe 账户时使用：客户在线付订金，LARIS 自动记录。对方会收取手续费。', ta: 'Billplz அல்லது Stripe கணக்கு இருந்தால் மட்டும்: வாடிக்கையாளர் முன்பணத்தை ஆன்லைனில் செலுத்துவார், LARIS பதிவு செய்யும். அவர்கள் தங்கள் கட்டணத்தை வசூலிப்பார்கள்.' },
  h: { en: 'Payment QR codes', ms: 'Kod QR bayaran', zh: '收款二维码', ta: 'கட்டண QR குறியீடுகள்' },
  lead: { en: 'Save up to {0} QR codes from your banks and e-wallets. An order can show any of them; a DuitNow QR also gets the amount and invoice number filled in. The money goes to your own account; record the payment on the order when it arrives.', ms: 'Simpan sehingga {0} kod QR daripada bank dan e-dompet anda. Pesanan boleh memaparkan mana-mana satu; QR DuitNow juga diisi dengan jumlah dan nombor invois. Wang masuk ke akaun anda sendiri; rekod bayaran pada pesanan apabila ia diterima.', zh: '最多可保存 {0} 个来自银行和电子钱包的二维码。订单可显示其中任何一个；DuitNow 二维码还会填入金额和发票号。款项进入您自己的账户；到账后请在订单上记录付款。', ta: 'உங்கள் வங்கிகள் மற்றும் மின்பணப்பைகளின் {0} QR குறியீடுகள் வரை சேமிக்கலாம். ஆர்டர் எதையும் காட்டலாம்; DuitNow QR இல் தொகையும் இன்வாய்ஸ் எண்ணும் நிரப்பப்படும். பணம் உங்கள் கணக்கிற்கே செல்லும்; வந்ததும் ஆர்டரில் பதிவு செய்யுங்கள்.' },
  where: { en: 'Use the lasting QR you can print from your bank or e-wallet (Maybank, CIMB, Touch \'n Go, Alipay and others), not a QR made for one payment.', ms: 'Guna QR kekal yang boleh dicetak daripada bank atau e-dompet anda (Touch \'n Go, Maybank, CIMB dan lain-lain), bukan QR untuk satu bayaran.', zh: '请使用银行或电子钱包（Touch \'n Go、Maybank、CIMB 等）可打印的长期二维码，不要用单次付款的二维码。', ta: 'உங்கள் வங்கி அல்லது மின்பணப்பையின் (Touch \'n Go, Maybank, CIMB போன்றவை) அச்சிடக்கூடிய நிரந்தர QR ஐப் பயன்படுத்துங்கள், ஒரே கட்டணத்துக்கான QR அல்ல.' },
  testFirst: { en: 'Before a customer uses it, open an order, show its QR and pay a small amount with your own banking app. Check the name and the amount.', ms: 'Sebelum pelanggan menggunakannya, buka satu pesanan, tunjuk QR dan bayar jumlah kecil dengan aplikasi bank anda sendiri. Semak nama dan jumlah.', zh: '给客户使用之前，请打开一个订单，显示二维码，用您自己的银行应用付一小笔钱，核对名称和金额。', ta: 'வாடிக்கையாளர் பயன்படுத்தும் முன், ஓர் ஆர்டரின் QR ஐக் காட்டி, உங்கள் வங்கிச் செயலியில் சிறு தொகை செலுத்திப் பெயரையும் தொகையையும் சரிபார்க்கவும்.' },
  file: { en: 'Picture of the QR (JPEG, PNG or WebP)', ms: 'Gambar QR (JPEG, PNG atau WebP)', zh: '二维码图片（JPEG、PNG 或 WebP）', ta: 'QR படம் (JPEG, PNG அல்லது WebP)' },
  label: { en: 'Name for this QR (optional)', ms: 'Nama untuk QR ini (pilihan)', zh: '此二维码的名称（可选）', ta: 'இந்த QR இன் பெயர் (விருப்பம்)' },
  labelHint: { en: 'For example: Shop counter, TNG wallet', ms: 'Contoh: Kaunter kedai, dompet TNG', zh: '例如：店面柜台、TNG 钱包', ta: 'எ.கா: கடை கவுண்டர், TNG பணப்பை' },
  addOther: { en: 'Add another QR', ms: 'Tambah QR lain', zh: '再添加一个二维码', ta: 'மற்றொரு QR சேர்' },
  saveQr: { en: 'Save QR', ms: 'Simpan QR', zh: '保存二维码', ta: 'QR ஐச் சேமி' },
  count: { en: '{0} of {1} saved', ms: '{0} daripada {1} disimpan', zh: '已保存 {0}/{1}', ta: '{1} இல் {0} சேமிக்கப்பட்டது' },
  full: { en: 'You have saved the most allowed. Remove one to add another.', ms: 'Had simpanan telah dicapai. Buang satu untuk menambah yang lain.', zh: '已达上限。请先移除一个再添加。', ta: 'அதிகபட்சம் சேமிக்கப்பட்டது. புதியதைச் சேர்க்க ஒன்றை நீக்குங்கள்.' },
  other: { en: 'Not a DuitNow QR. It is shown unchanged and the customer types the amount. It holds:', ms: 'Bukan QR DuitNow. Ia dipaparkan tanpa perubahan dan pelanggan menaip jumlah. Kandungannya:', zh: '非 DuitNow 二维码。将原样显示，由客户输入金额。内容为：', ta: 'DuitNow QR அல்ல. மாற்றமின்றிக் காட்டப்படும், வாடிக்கையாளர் தொகையைத் தட்டச்சு செய்வார். உள்ளடக்கம்:' },
  yuan: { en: 'A personal Alipay or WeChat Pay code is usually paid in yuan, not ringgit. Agree on the amount with the customer first, or ask your bank or payment provider for a merchant code paid in ringgit.', ms: 'Kod peribadi Alipay atau WeChat Pay biasanya dibayar dalam yuan, bukan ringgit. Setuju jumlahnya dengan pelanggan dahulu, atau minta kod peniaga yang dibayar dalam ringgit daripada bank atau penyedia bayaran anda.', zh: '个人支付宝或微信收款码通常以人民币付款，而非令吉。请先与客户确认金额，或向银行或支付服务商申请以令吉收款的商家码。', ta: 'தனிப்பட்ட Alipay அல்லது WeChat Pay குறியீடு பொதுவாக ரிங்கிட்டில் அல்ல, யுவானில் செலுத்தப்படும். முதலில் வாடிக்கையாளருடன் தொகையை உறுதி செய்யுங்கள், அல்லது ரிங்கிட்டில் பெறும் வணிகக் குறியீட்டை வங்கியிடம் கேளுங்கள்.' },
  which: { en: 'Which QR', ms: 'QR mana', zh: '选择二维码', ta: 'எந்த QR' },
  supH: { en: 'Paying this supplier', ms: 'Bayar pembekal ini', zh: '付款给此供应商', ta: 'இந்த சப்ளையருக்குப் பணம் செலுத்துதல்' },
  supLead: { en: 'Keep their bank account and up to {0} QR codes here, so whoever pays uses the right ones. LARIS does not send the money.', ms: 'Simpan akaun bank dan sehingga {0} kod QR mereka di sini supaya pembayar guna yang betul. LARIS tidak menghantar wang.', zh: '在此保存对方的银行账户和最多 {0} 个二维码，确保付款时用对。LARIS 不会代为汇款。', ta: 'அவர்களின் வங்கிக் கணக்கையும் {0} QR வரையும் இங்கே வைத்திருங்கள்; பணம் செலுத்துபவர் சரியானதைப் பயன்படுத்துவார். LARIS பணம் அனுப்பாது.' },
  fraud: { en: 'If a message asks you to change a supplier\'s bank account, call the supplier on a number you already know before you change it here.', ms: 'Jika ada mesej meminta anda menukar akaun bank pembekal, telefon pembekal di nombor yang anda sudah tahu sebelum menukarnya di sini.', zh: '若有讯息要求更改供应商的银行账户，请先用您已知的号码致电供应商核实，再在此更改。', ta: 'சப்ளையரின் வங்கிக் கணக்கை மாற்றச் சொல்லி செய்தி வந்தால், மாற்றும் முன் உங்களுக்கு ஏற்கனவே தெரிந்த எண்ணில் அழைத்து உறுதி செய்யுங்கள்.' },
  noBank: { en: 'No bank details saved. The owner can add them.', ms: 'Tiada butiran bank disimpan. Pemilik boleh menambahnya.', zh: '尚未保存银行资料，可由老板添加。', ta: 'வங்கி விவரங்கள் இல்லை. உரிமையாளர் சேர்க்கலாம்.' },
  saveBank: { en: 'Save bank details', ms: 'Simpan butiran bank', zh: '保存银行资料', ta: 'வங்கி விவரங்களைச் சேமி' },
  savedBank: { en: 'Bank details saved.', ms: 'Butiran bank disimpan.', zh: '银行资料已保存。', ta: 'வங்கி விவரங்கள் சேமிக்கப்பட்டன.' },
  reading: { en: 'Reading the QR', ms: 'Membaca QR', zh: '正在读取二维码', ta: 'QR படிக்கப்படுகிறது' },
  saved: { en: 'QR saved.', ms: 'QR disimpan.', zh: '二维码已保存。', ta: 'QR சேமிக்கப்பட்டது.' },
  asIs: { en: 'Show my bank\'s QR without the amount. Use this if a banking app refuses the QR on an order; the customer then types the amount.', ms: 'Tunjuk QR bank saya tanpa jumlah. Guna ini jika aplikasi bank menolak QR pada pesanan; pelanggan menaip jumlah sendiri.', zh: '显示不带金额的银行原二维码。如果银行应用拒绝订单上的二维码，请使用此选项；客户需自行输入金额。', ta: 'தொகை இல்லாமல் வங்கியின் QR ஐக் காட்டு. ஆர்டரின் QR ஐ வங்கிச் செயலி மறுத்தால் இதைப் பயன்படுத்துங்கள்; வாடிக்கையாளர் தொகையைத் தட்டச்சு செய்வார்.' },
  sealed: { en: 'Your bank sealed this QR, so LARIS cannot add the amount. The customer types it.', ms: 'Bank anda mengunci QR ini, jadi LARIS tidak boleh menambah jumlah. Pelanggan menaipnya.', zh: '您的银行锁定了此二维码，LARIS 无法加入金额，需由客户输入。', ta: 'வங்கி இந்த QR ஐப் பூட்டியுள்ளது, LARIS தொகையைச் சேர்க்க முடியாது. வாடிக்கையாளர் அதைத் தட்டச்சு செய்வார்.' },
  remove: { en: 'Remove', ms: 'Buang', zh: '移除', ta: 'நீக்கு' }, removed: { en: 'QR removed.', ms: 'QR dibuang.', zh: '二维码已移除。', ta: 'QR நீக்கப்பட்டது.' },
  amount: { en: 'Amount (RM), blank for the whole balance', ms: 'Jumlah (RM), kosongkan untuk seluruh baki', zh: '金额（RM），留空为全部余额', ta: 'தொகை (RM), காலியெனில் முழு மீதி' },
  show: { en: 'Show pay QR', ms: 'Tunjuk QR bayaran', zh: '显示付款二维码', ta: 'கட்டண QR காட்டு' },
  ref: { en: 'Reference', ms: 'Rujukan', zh: '参考号', ta: 'குறிப்பு எண்' },
  alt: { en: 'Payment QR code', ms: 'Kod QR bayaran', zh: '付款二维码', ta: 'கட்டண QR' },
  typeIt: { en: 'This QR has no amount in it. Ask the customer to type {0}.', ms: 'QR ini tiada jumlah. Minta pelanggan menaip {0}.', zh: '此二维码不含金额。请客户输入 {0}。', ta: 'இந்த QR இல் தொகை இல்லை. {0} என்று தட்டச்சு செய்யச் சொல்லுங்கள்.' },
  png: { en: 'Save as a picture', ms: 'Simpan sebagai gambar', zh: '保存为图片', ta: 'படமாகச் சேமி' },
  off: { en: 'No payment QR is saved yet.', ms: 'Belum ada QR bayaran disimpan.', zh: '尚未保存收款二维码。', ta: 'கட்டண QR இன்னும் சேமிக்கப்படவில்லை.' },
  setup: { en: 'Add a payment QR', ms: 'Tambah QR bayaran', zh: '添加收款二维码', ta: 'கட்டண QR சேர்' },
  again: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சி' },
} satisfies Record<string, Text>
const YUAN = /Alipay|WeChat/

// The saved QRs at `path`, and for the owner the form that adds one. `own`: the business's own, which an order can show with the amount in it.
function Codes({ path, codes, max, owner, own, reload }: { path: string; codes: Code[]; max: number; owner: boolean; own?: boolean; reload: () => void }) {
  const toast = useToast()
  const a = useAction()
  const act = (fn: () => Promise<unknown>, done: Text) => a.run(async () => { await fn(); reload(); toast(t(done)) })
  const add = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const f = e.currentTarget
    void act(async () => { await api('POST', path, new FormData(f)); f.reset() }, S.saved)
  }
  const form = (
      <form className="grid gap-3" onSubmit={add}>
        <label className="grid gap-1 text-sm font-semibold">{t(S.file)}<input type="file" name="photo" required accept="image/jpeg,image/png,image/webp" className="input py-2 font-normal" /></label>
        <label className="grid gap-1 text-sm font-semibold">{t(S.label)}<input name="label" maxLength={40} className="input font-normal" placeholder={t(S.labelHint)} /></label>
        <div><button type="submit" className="btn btn-primary" disabled={a.busy}>{t(S.saveQr)}</button></div>
      </form>)
  return <>
    {codes.length > 0 && <ul className="grid gap-3">{codes.map(c => (
      <li key={c.id} className="grid grid-cols-[auto_minmax(0,1fr)] gap-3 rounded-ui border border-soft p-3">
        <img className={`${own ? 'size-24' : 'size-40'} bg-white p-1`} alt={`${t(S.alt)}: ${c.label}`} src={svgSrc(c.svg)} />
        <div className="grid content-start gap-1 text-sm">
          <h3 className="font-semibold">{c.label}</h3>
          {(c.merchant || (c.bank && c.bank !== c.label)) && <p>{[c.merchant, c.bank].filter(Boolean).join(' · ')}</p>}
          {!c.duitnow && <p className="text-muted">{t(S.other)} <span className="break-all">{(c.text ?? '').slice(0, 120)}</span></p>}
          {own && YUAN.test(c.bank) && <p>{t(S.yuan)}</p>}
          {own && c.duitnow && (c.fixed ? <p className="text-muted">{t(S.sealed)}</p>
            : <label className="flex items-start gap-2"><input type="checkbox" className="mt-0.5 size-5 shrink-0 accent-(--accent)" checked={c.as_is} disabled={!owner || a.busy} onChange={e => { const v = e.target.checked; void act(() => api('PUT', `${path}/${c.id}`, { as_is: v }), S.saved) }} />{t(S.asIs)}</label>)}
          {owner && <div><button type="button" className="btn mt-1" aria-label={`${t(S.remove)}: ${c.label}`} disabled={a.busy} onClick={() => void act(() => api('DELETE', `${path}/${c.id}`), S.removed)}>{t(S.remove)}</button></div>}
        </div>
      </li>))}</ul>}
    {codes.length > 0 && <p className="text-sm text-muted">{t(S.count).replace('{0}', String(codes.length)).replace('{1}', String(max))}</p>}
    {owner && (codes.length >= max ? <p className="text-sm">{t(S.full)}</p> : codes.length ? <details><summary className="btn w-fit list-none">{t(S.addOther)}</summary><div className="mt-3">{form}</div></details> : form)}
    {a.busy && <p role="status" className="text-sm text-muted">{t(S.reading)}</p>}
    {a.err && <p role="alert" className="text-sm text-warn">{a.err.text}</p>}
  </>
}

export function DuitNowCard() {
  useLang()
  const s = useFetch<Conf>('/settings/duitnow')
  const d = s.data
  return (
    <section className="card grid content-start gap-3" aria-labelledby="duitnow-h">
      <h2 id="duitnow-h" className="text-md font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.lead).replace('{0}', String(d?.max ?? 5))}</p>
      {s.error ? <p role="alert" className="text-sm text-warn">{s.error}</p> : d && <>
        <Codes path="/settings/duitnow" codes={d.codes} max={d.max} owner own reload={s.reload} />
        <p className="text-sm text-muted">{t(d.configured ? S.testFirst : S.where)}</p>
      </>}
    </section>
  )
}

// Settings > Getting paid: the QR codes most shops use, then online payment for the ones that want it.
export function GettingPaid() {
  useLang()
  const b = useFetch<{ configured: boolean }>('/settings/billplz'), c = useFetch<{ configured: boolean }>('/settings/stripe')
  return <div className="mt-4 grid gap-4 [&_.card]:max-w-none">
    <section className="card" aria-labelledby="gp-h">
      <h2 id="gp-h" className="text-lg font-semibold">{t(S.howH)}</h2>
      <p className="text-sm text-muted">{t(S.howP)}</p>
      <ol className="mt-3 grid list-decimal gap-1 pl-5 text-sm">{[S.how1, S.how2, S.how3].map(x => <li key={x.en}>{t(x)}</li>)}</ol>
      <p className="mt-3 text-sm"><a className="link" href="#/settings/business">{t(S.howBank)}</a></p>
    </section>
    <DuitNowCard />
    <PageSetup key={String(!!(b.data?.configured || c.data?.configured))} open={!!(b.data?.configured || c.data?.configured)} title={t(S.linkH)} hint={t(S.linkP)} icon="revenue">
      <div className="grid items-start gap-6 lg:grid-cols-2 [&>.card]:mt-0"><BillplzCard /><StripeCard /></div>
    </PageSetup>
  </div>
}

// On a supplier's page, for people who may record payments. Only the owner changes it: a swapped bank account is how invoice fraud works.
export function SupplierPayCard({ id, owner }: { id: string; owner: boolean }) {
  useLang()
  const s = useFetch<Pay>(`/suppliers/${id}/payment`)
  const [bank, setBank] = useState<string>()
  const toast = useToast()
  const a = useAction()
  const d = s.data
  const save = () => a.run(async () => { await api('PUT', `/suppliers/${id}/payment`, { bank_details: bank ?? null }); s.reload(); toast(t(S.savedBank)) })
  return (
    <section className="card mt-3 grid max-w-2xl gap-3" aria-labelledby="suppay-h">
      <h2 id="suppay-h" className="font-semibold">{t(S.supH)}</h2>
      <p className="text-sm text-muted">{t(S.supLead).replace('{0}', String(d?.max ?? 5))}</p>
      {s.error ? <p role="alert" className="text-sm text-warn">{s.error}</p> : d && <>
        {owner ? <form className="grid gap-3" onSubmit={e => { e.preventDefault(); void save() }}>
          <BankFields value={d.bank_details ?? ''} onChange={setBank} supplier />
          <p className="text-sm">{t(S.fraud)}</p>
          <div><button type="submit" className="btn" disabled={a.busy || bank === undefined}>{t(S.saveBank)}</button></div>
          {a.err && <p role="alert" className="text-sm text-warn">{a.err.text}</p>}
        </form> : <p className="whitespace-pre-line text-sm">{d.bank_details || t(S.noBank)}</p>}
        <Codes path={`/suppliers/${id}/payment/codes`} codes={d.codes} max={d.max} owner={owner} reload={s.reload} />
      </>}
    </section>
  )
}

export function PayQrCard({ jobId, balance, owner }: { jobId: string; balance: string; owner: boolean }) {
  useLang()
  const s = useFetch<Conf>('/settings/duitnow')
  const a = useAction()
  const [amount, setAmount] = useState('')
  const [code, setCode] = useState('')
  const [qr, setQr] = useState<Qr>()
  useEffect(() => setQr(undefined), [balance])  // a payment was recorded: the old code asks for too much
  const show = () => a.run(async () => { setQr(undefined); setQr(await api<Qr>('GET', `/jobs/${jobId}/pay-qr?${new URLSearchParams({ ...(amount.trim() && { amount: amount.trim() }), ...(code && { code }) })}`)) })
  if (!s.data) return null
  return (
    <PageSetup title={t(S.h)} icon="camera">
      {!s.data.configured ? <p className="flex flex-wrap items-center gap-3 text-sm text-muted">{t(S.off)}{owner && <a className="btn" href="#/settings/payments">{t(S.setup)}</a>}</p> : <>
        <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void show() }}>
          <label className="grid gap-1 text-sm"><span>{t(S.amount)}</span><input className="input w-40" inputMode="decimal" value={amount} onChange={e => { setAmount(e.target.value); setQr(undefined) }} /></label>
          {s.data.codes.length > 1 && <label className="grid gap-1 text-sm"><span>{t(S.which)}</span><select className="input" value={code} onChange={e => { setCode(e.target.value); setQr(undefined) }}>{s.data.codes.map((c, i) => <option key={c.id} value={i ? c.id : ''}>{c.label}</option>)}</select></label>}
          <button type="submit" className="btn" disabled={a.busy}>{t(S.show)}</button>
        </form>
        {qr && <figure className="grid justify-items-start gap-1">
          <img className="size-60 bg-white p-2" alt={t(S.alt)} src={svgSrc(qr.svg)} />
          <figcaption className="text-sm"><b>{rm(qr.amount)}</b> · {[qr.merchant, qr.bank].filter(Boolean).join(' · ')} · {t(S.ref)} {qr.reference}</figcaption>
          {!qr.amount_in_qr && <p className="text-sm font-semibold">{t(S.typeIt).replace('{0}', rm(qr.amount))}</p>}
          {YUAN.test(qr.bank) && <p className="max-w-prose text-sm">{t(S.yuan)}</p>}
          <button type="button" className="btn mt-1" onClick={() => void savePng(qr)}>{t(S.png)}</button>
        </figure>}
        <ActionError err={a.err} onRetry={show} label={t(S.again)} />
      </>}
    </PageSetup>
  )
}
