import { useState } from 'react'
import { api } from './api'
import { ActionError, useAction, useFetch } from './ui'
import { useToast } from './Toast'
import { locale, t, useLang } from './i18n'
import type { Text } from './i18n'

// Settings > Getting paid: the business's OWN Billplz account for customer deposits (src/api/deposits.py). LARIS keeps the keys encrypted and never the money.
interface Conf { configured: boolean; sandbox?: boolean; notice_ok_at?: string | null; notice_bad_at?: string | null }
const S = {
  h: { en: 'Billplz: online banking, cards and e-wallets', ms: 'Billplz: perbankan dalam talian, kad dan e-dompet', zh: 'Billplz：网上银行、银行卡和电子钱包', ta: 'Billplz: ஆன்லைன் வங்கி, அட்டைகள், மின்-பணப்பைகள்' },
  lead: { en: 'When a customer accepts your quote, LARIS sends the proforma with a Billplz pay link for the deposit by email or Telegram, and records the payment when Billplz confirms it. The customer pays with online banking (FPX), or with cards and e-wallets if Billplz has switched them on for you. The money goes straight to your own Billplz account; LARIS never holds it.', ms: 'Apabila pelanggan menerima sebut harga anda, LARIS menghantar proforma dengan pautan bayaran Billplz untuk deposit melalui e-mel atau Telegram, dan merekod bayaran apabila Billplz mengesahkannya. Pelanggan membayar melalui perbankan dalam talian (FPX), atau kad dan e-dompet jika Billplz telah menghidupkannya untuk anda. Wang terus masuk ke akaun Billplz anda sendiri; LARIS tidak memegangnya.', zh: '客户接受报价后，LARIS 会通过电子邮件或 Telegram 发送形式发票和订金的 Billplz 付款链接，并在 Billplz 确认后记录付款。客户可用网上银行（FPX）付款；若 Billplz 已为您开通，也可用银行卡和电子钱包。款项直接进入您自己的 Billplz 账户，LARIS 不经手资金。', ta: 'வாடிக்கையாளர் உங்கள் விலைப்புள்ளியை ஏற்றதும், LARIS முன்பணத்திற்கான Billplz கட்டண இணைப்புடன் proforma வை மின்னஞ்சல் அல்லது Telegram மூலம் அனுப்பி, Billplz உறுதிப்படுத்தியதும் கட்டணத்தைப் பதிவு செய்யும். வாடிக்கையாளர் இணைய வங்கி (FPX) மூலம் செலுத்துவார்; Billplz உங்களுக்கு இயக்கியிருந்தால் அட்டை, மின் பணப்பையும் பயன்படுத்தலாம். பணம் நேரடியாக உங்கள் சொந்த Billplz கணக்கிற்குச் செல்லும்; LARIS அதை வைத்திருக்காது.' },
  where: { en: 'Both keys are in Billplz under Settings, Keys & Integration. Turn on X Signature Callback there too.', ms: 'Kedua-dua kunci ada di Billplz pada Settings, Keys & Integration. Hidupkan juga X Signature Callback di situ.', zh: '两个密钥都在 Billplz 的 Settings、Keys & Integration 里。请在那里同时开启 X Signature Callback。', ta: 'இரண்டு விசைகளும் Billplz இல் Settings, Keys & Integration பகுதியில் உள்ளன. அங்கேயே X Signature Callback ஐயும் இயக்குங்கள்.' },
  key: { en: 'API secret key', ms: 'Kunci rahsia API', zh: 'API 密钥', ta: 'API ரகசிய விசை' },
  keyHint: { en: 'It is tried with Billplz first, then kept encrypted.', ms: 'Ia dicuba dengan Billplz dahulu, kemudian disimpan secara disulitkan.', zh: '会先向 Billplz 验证，再加密保存。', ta: 'முதலில் Billplz உடன் சோதிக்கப்பட்டு, பிறகு மறையாக்கி வைக்கப்படும்.' },
  xs: { en: 'X Signature key', ms: 'Kunci X Signature', zh: 'X Signature 密钥', ta: 'X Signature விசை' },
  xsHint: { en: 'Proves that a payment notice really came from Billplz. It can only be checked when the first payment arrives.', ms: 'Membuktikan notis bayaran benar-benar daripada Billplz. Ia hanya dapat disemak apabila bayaran pertama tiba.', zh: '用来证明付款通知确实来自 Billplz。要等第一笔付款到达时才能验证。', ta: 'கட்டண அறிவிப்பு உண்மையில் Billplz இலிருந்து வந்தது என்பதை நிரூபிக்கும். முதல் கட்டணம் வரும்போதுதான் இதைச் சரிபார்க்க முடியும்.' },
  sandbox: { en: 'These are sandbox (test) keys: no real money moves', ms: 'Ini kunci sandbox (ujian): tiada wang sebenar bergerak', zh: '这是沙盒（测试）密钥：不会有真实资金流动', ta: 'இவை sandbox (சோதனை) விசைகள்: உண்மைப் பணம் நகராது' },
  save: { en: 'Save and test', ms: 'Simpan dan uji', zh: '保存并测试', ta: 'சேமித்துச் சோதி' },
  off: { en: 'Disconnect Billplz', ms: 'Putuskan Billplz', zh: '断开 Billplz', ta: 'Billplz ஐ துண்டி' },
  offNote: { en: 'Unpaid deposit links will stop working.', ms: 'Pautan deposit yang belum dibayar akan berhenti berfungsi.', zh: '尚未付款的订金链接将失效。', ta: 'செலுத்தப்படாத முன்பண இணைப்புகள் வேலை செய்யாது.' },
  on: { en: 'Connected', ms: 'Disambung', zh: '已连接', ta: 'இணைக்கப்பட்டது' },
  test: { en: 'sandbox: no real money moves', ms: 'sandbox: tiada wang sebenar bergerak', zh: '沙盒：不会有真实资金流动', ta: 'sandbox: உண்மைப் பணம் நகராது' },
  live: { en: 'live: real money', ms: 'sebenar: wang sebenar', zh: '正式：真实资金', ta: 'நேரடி: உண்மைப் பணம்' },
  none: { en: 'No payment notice has arrived yet.', ms: 'Belum ada notis bayaran tiba.', zh: '尚未收到任何付款通知。', ta: 'இன்னும் கட்டண அறிவிப்பு எதுவும் வரவில்லை.' },
  good: { en: 'Last payment notice accepted', ms: 'Notis bayaran terakhir diterima', zh: '最近一次付款通知已接受', ta: 'கடைசி கட்டண அறிவிப்பு ஏற்கப்பட்டது' },
  bad: { en: 'The last payment notice was refused: its signature did not match. Paste the X Signature key again. Until then, press Check now on the order.', ms: 'Notis bayaran terakhir ditolak: tandatangannya tidak sepadan. Tampal semula kunci X Signature. Sementara itu, tekan Semak sekarang pada pesanan.', zh: '最近一次付款通知被拒绝：签名不符。请重新粘贴 X Signature 密钥。在此之前，可在订单上点“立即检查”。', ta: 'கடைசி கட்டண அறிவிப்பு மறுக்கப்பட்டது: கையொப்பம் பொருந்தவில்லை. X Signature விசையை மீண்டும் ஒட்டுங்கள். அதுவரை ஆர்டரில் “இப்போது சரிபார்” ஐ அழுத்துங்கள்.' },
  saved: { en: 'Billplz connected.', ms: 'Billplz disambung.', zh: 'Billplz 已连接。', ta: 'Billplz இணைக்கப்பட்டது.' },
  gone: { en: 'Billplz disconnected.', ms: 'Billplz diputuskan.', zh: 'Billplz 已断开。', ta: 'Billplz துண்டிக்கப்பட்டது.' },
} satisfies Record<string, Text>

export function BillplzCard() {
  useLang()
  const s = useFetch<Conf>('/settings/billplz')
  const toast = useToast()
  const a = useAction()
  const [key, setKey] = useState('')
  const [xs, setXs] = useState('')
  const [sandbox, setSandbox] = useState(false)
  const [confirmOff, setConfirmOff] = useState(false)
  const d = s.data
  const ready = !!key.trim() && !!xs.trim()
  const save = () => a.run(async () => { await api('PUT', '/settings/billplz', { api_key: key.trim(), x_signature: xs.trim(), sandbox }); setKey(''); setXs(''); s.reload(); toast(t(S.saved)) })
  const disconnect = () => a.run(async () => { await api('DELETE', '/settings/billplz'); setConfirmOff(false); s.reload(); toast(t(S.gone)) })
  const bad = d?.notice_bad_at && (!d.notice_ok_at || d.notice_bad_at > d.notice_ok_at)
  const box = (label: Text, hint: Text, value: string, set: (v: string) => void) => (
    <label className="grid gap-1 text-sm font-semibold">{t(label)}
      <input className="input w-full font-normal" type="password" autoComplete="off" spellCheck={false} value={value} onChange={e => set(e.target.value)} placeholder={d?.configured ? '••••••••••••' : ''} />
      <span className="text-xs font-normal text-muted">{t(hint)}</span></label>)
  return (
    <section className="card mt-8 max-w-xl" aria-labelledby="billplz-h" data-guide="billplz-card">
      <h2 id="billplz-h" className="text-md font-semibold">{t(S.h)}</h2>
      <p className="mb-3 text-sm text-muted">{t(S.lead)}</p>
      {s.error ? <p role="alert" className="text-sm text-warn">{s.error}</p> : d && (<>
        {d.configured && <p className="mb-3 flex flex-wrap items-center gap-2 text-sm"><span className="badge">{t(S.on)}</span><span className="text-muted">{t(d.sandbox ? S.test : S.live)}</span></p>}
        {d.configured && (bad ? <p role="alert" className="mb-3 text-sm text-warn">{t(S.bad)}</p>
          : <p className="mb-3 text-sm text-muted">{d.notice_ok_at ? `${t(S.good)}: ${new Date(d.notice_ok_at).toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' })}` : t(S.none)}</p>)}
        <form className="grid gap-3" onSubmit={e => { e.preventDefault(); if (ready) save() }}>
          <p className="text-sm">{t(S.where)}</p>
          {box(S.key, S.keyHint, key, setKey)}
          {box(S.xs, S.xsHint, xs, setXs)}
          <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 shrink-0" checked={sandbox} onChange={e => setSandbox(e.target.checked)} />{t(S.sandbox)}</label>
          <div className="flex flex-wrap items-center gap-2">
            <button type="submit" className="btn btn-primary" aria-disabled={a.busy || !ready || undefined}>{t(S.save)}</button>
            {d.configured && (confirmOff
              ? <><span className="text-sm text-warn">{t(S.offNote)}</span><button type="button" className="btn btn-danger" onClick={disconnect}>{t(S.off)}</button><button type="button" className="btn" onClick={() => setConfirmOff(false)}>{t({ en: 'Cancel', ms: 'Batal', zh: '取消', ta: 'ரத்து செய்' })}</button></>
              : <button type="button" className="btn" onClick={() => setConfirmOff(true)}>{t(S.off)}</button>)}
          </div>
          <ActionError err={a.err} onRetry={save} label={t({ en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயற்சி' })} />
        </form>
      </>)}
    </section>
  )
}
