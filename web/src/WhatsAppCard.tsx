import { useState } from 'react'
import { Copy } from './AiTools'
import { api } from './api'
import { GoogleCancelled, smallWindow } from './google'
import { t } from './i18n'
import type { Text } from './i18n'
import { ConfirmDialog } from './kit'
import { useToast } from './Toast'
import { Hint, msg } from './ui'

export interface WhatsApp { connected: boolean; can_receive: boolean; signup?: boolean; ours?: boolean; readable?: boolean; phone_number_id?: string; number?: string; name?: string | null; heard_at?: string | null; callback?: string | null; verify_token?: string | null }
export type Fetched = { data?: WhatsApp | null; error?: string | null; reload: () => void }

const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  title: x('Your WhatsApp Business account', 'Akaun WhatsApp Business anda', '您的 WhatsApp Business 账户', 'உங்கள் WhatsApp Business கணக்கு'),
  about: x('Customers write to your own number, and LARIS answers from it. Meta charges you directly for the messages it bills.', 'Pelanggan menulis ke nombor anda sendiri, dan LARIS menjawab daripadanya. Meta mengenakan caj terus kepada anda untuk mesej yang dicajnya.', '客户发消息到您自己的号码，LARIS 用该号码回复。Meta 对计费的消息直接向您收费。', 'வாடிக்கையாளர்கள் உங்கள் சொந்த எண்ணுக்கு எழுதுவார்கள், LARIS அதிலிருந்து பதிலளிக்கும். கட்டணமுள்ள செய்திகளுக்கு Meta நேரடியாக உங்களிடம் கட்டணம் வசூலிக்கும்.'),
  easy: x('Connect with Facebook', 'Sambung dengan Facebook', '用 Facebook 连接', 'Facebook மூலம் இணை'),
  easyHint: x('A window of Meta opens. Sign in, choose your business and your number, and it is done: nothing to copy.', 'Tetingkap Meta akan dibuka. Log masuk, pilih perniagaan dan nombor anda, dan siap: tiada apa yang perlu disalin.', '将打开 Meta 的窗口。登录，选择您的商家和号码即可，无需复制任何内容。', 'Meta சாளரம் திறக்கும். உள்நுழைந்து, உங்கள் வணிகத்தையும் எண்ணையும் தேர்ந்தெடுத்தால் முடிந்தது: எதையும் நகலெடுக்க வேண்டாம்.'),
  easyWait: x('Finish in the window of Meta...', 'Selesaikan dalam tetingkap Meta...', '请在 Meta 窗口中完成...', 'Meta சாளரத்தில் முடிக்கவும்...'),
  hard: x('I have my own app at Meta', 'Saya ada aplikasi sendiri di Meta', '我在 Meta 有自己的应用', 'எனக்கு Meta-வில் சொந்தச் செயலி உள்ளது'),
  quiet: x('Connected. Nothing has come in yet: send this number a message from another phone to try it.', 'Bersambung. Belum ada mesej masuk: hantar mesej ke nombor ini daripada telefon lain untuk mencubanya.', '已连接，尚未收到消息：用另一部手机给此号码发条消息试试。', 'இணைக்கப்பட்டது. இன்னும் எதுவும் வரவில்லை: வேறு தொலைபேசியிலிருந்து இந்த எண்ணுக்குச் செய்தி அனுப்பிப் பாருங்கள்.'),
  answers: x('LARIS answers new messages on this number by itself.', 'LARIS menjawab mesej baharu pada nombor ini secara automatik.', 'LARIS 会自动回复此号码的新消息。', 'இந்த எண்ணில் வரும் புதிய செய்திகளுக்கு LARIS தானாகப் பதிலளிக்கும்.'),
  s1: x('At developers.facebook.com, make an app for your business and add WhatsApp to it.', 'Di developers.facebook.com, buat aplikasi untuk perniagaan anda dan tambah WhatsApp padanya.', '在 developers.facebook.com 为您的商家创建应用，并添加 WhatsApp。', 'developers.facebook.com இல் உங்கள் வணிகத்திற்கு ஒரு செயலியை உருவாக்கி, அதில் WhatsApp ஐச் சேர்க்கவும்.'),
  s2: x('Copy the phone number ID, and make a permanent access token (a system user token). The one Meta shows first stops after a day.', 'Salin ID nombor telefon, dan buat token akses kekal (token system user). Token yang Meta tunjukkan dahulu tamat selepas sehari.', '复制电话号码 ID，并创建永久访问令牌（system user 令牌）。Meta 最初显示的令牌一天后失效。', 'தொலைபேசி எண் ID ஐ நகலெடுத்து, நிரந்தர அணுகல் டோக்கனை (system user token) உருவாக்கவும். Meta முதலில் காட்டுவது ஒரு நாளில் காலாவதியாகும்.'),
  s3: x('The app secret is under App settings, Basic.', 'Rahsia aplikasi ada di bawah App settings, Basic.', '应用密钥在 App settings 的 Basic 中。', 'செயலி ரகசியம் App settings, Basic என்பதில் உள்ளது.'),
  id: x('Phone number ID', 'ID nombor telefon', '电话号码 ID', 'தொலைபேசி எண் ID'), idHint: x('Digits only. It is not the phone number itself.', 'Digit sahaja. Ia bukan nombor telefon itu sendiri.', '只包含数字，不是电话号码本身。', 'எண்கள் மட்டும். இது தொலைபேசி எண் அல்ல.'),
  token: x('Access token', 'Token akses', '访问令牌', 'அணுகல் டோக்கன்'), secret: x('App secret', 'Rahsia aplikasi', '应用密钥', 'செயலி ரகசியம்'),
  kept: x('Both are stored encrypted and never shown again.', 'Kedua-duanya disimpan secara tersulit dan tidak dipaparkan lagi.', '两者均加密保存，不会再次显示。', 'இரண்டும் மறைகுறியாக்கப்பட்டுச் சேமிக்கப்படும், மீண்டும் காட்டப்படாது.'),
  go: x('Connect WhatsApp', 'Sambungkan WhatsApp', '连接 WhatsApp', 'WhatsApp ஐ இணை'), wait: x('Asking WhatsApp...', 'Menyemak dengan WhatsApp...', '正在向 WhatsApp 核对...', 'WhatsApp இடம் கேட்கிறது...'),
  done: x('WhatsApp connected.', 'WhatsApp disambungkan.', 'WhatsApp 已连接。', 'WhatsApp இணைக்கப்பட்டது.'), gone: x('WhatsApp disconnected.', 'Sambungan WhatsApp diputuskan.', 'WhatsApp 已断开连接。', 'WhatsApp துண்டிக்கப்பட்டது.'),
  works: x('Messages arrive', 'Mesej diterima', '可接收消息', 'செய்திகள் வருகின்றன'), sends: x('Sends only', 'Hantar sahaja', '仅可发送', 'அனுப்ப மட்டும்'), one: x('One step left', 'Tinggal satu langkah', '还差一步', 'இன்னும் ஒரு படி'),
  noKey: x('The saved token cannot be read any more. Connect the account again.', 'Token yang disimpan tidak dapat dibaca lagi. Sambungkan akaun itu semula.', '已保存的令牌无法读取。请重新连接账户。', 'சேமித்த டோக்கனைப் படிக்க முடியவில்லை. கணக்கை மீண்டும் இணைக்கவும்.'),
  local: x('LARIS can send, but messages cannot come in yet: Meta delivers them only to a public web address, and this LARIS has none. Whoever runs the server can give it one in LARIS Enterprise.', 'LARIS boleh menghantar, tetapi mesej belum boleh masuk: Meta hanya menghantarnya ke alamat web awam, dan LARIS ini tiada satu pun. Orang yang mengurus pelayan boleh memberikannya dalam LARIS Enterprise.', 'LARIS 可以发送，但暂时收不到消息：Meta 只发送到公开网址，而此 LARIS 没有。管理服务器的人可在 LARIS Enterprise 中设置。', 'LARIS அனுப்பலாம், ஆனால் செய்திகள் இன்னும் வர முடியாது: Meta பொது இணைய முகவரிக்கு மட்டுமே அனுப்பும், இந்த LARIS க்கு அது இல்லை. சேவையகத்தை நடத்துபவர் LARIS Enterprise இல் அதை வழங்கலாம்.'),
  hook: x('At Meta, open your app, WhatsApp, Configuration. Enter these two, then subscribe to messages.', 'Di Meta, buka aplikasi anda, WhatsApp, Configuration. Masukkan dua ini, kemudian langgan messages.', '在 Meta 打开您的应用 > WhatsApp > Configuration，填入以下两项，然后订阅 messages。', 'Meta-வில் உங்கள் செயலி, WhatsApp, Configuration ஐத் திறக்கவும். இவ்விரண்டையும் உள்ளிட்டு, messages க்குச் சந்தா சேரவும்.'),
  address: x('Callback URL', 'Callback URL', 'Callback URL', 'Callback URL'), verify: x('Verify token', 'Verify token', 'Verify token', 'Verify token'),
  look: x('I did this, look again', 'Sudah, semak semula', '已完成，重新检查', 'செய்துவிட்டேன், மீண்டும் பார்'), again: x('The addresses for Meta', 'Alamat untuk Meta', '供 Meta 使用的地址', 'Meta க்கான முகவரிகள்'),
  off: x('Disconnect', 'Putuskan sambungan', '断开连接', 'துண்டி'), sure: x('Disconnect WhatsApp?', 'Putuskan sambungan WhatsApp?', '断开 WhatsApp 连接？', 'WhatsApp ஐத் துண்டிக்கவா?'),
  sureText: x('Customers who write to this number get no answer from LARIS, and the token is deleted here. Your account at Meta stays.', 'Pelanggan yang menulis ke nombor ini tidak akan mendapat jawapan daripada LARIS, dan token dipadam di sini. Akaun anda di Meta kekal.', '客户发到此号码的消息将不再得到 LARIS 的回复，此处的令牌会被删除。您在 Meta 的账户保留。', 'இந்த எண்ணுக்கு எழுதும் வாடிக்கையாளர்களுக்கு LARIS பதிலளிக்காது, டோக்கன் இங்கே நீக்கப்படும். Meta-வில் உங்கள் கணக்கு இருக்கும்.'),
  loading: x('Loading...', 'Memuatkan...', '加载中...', 'ஏற்றுகிறது...'), retry: x('Retry loading', 'Cuba muat semula', '重新加载', 'மீண்டும் ஏற்று'),
}

/** Settings > Channels: the business's own WhatsApp Business account (owner only). */
export function WhatsAppCard({ s }: { s: Fetched }) {
  const toast = useToast()
  const [v, setV] = useState({ phone_number_id: '', token: '', app_secret: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [ask, setAsk] = useState(false)
  const w = s.data
  const act = async (path: string, body: unknown, done: Text) => {
    if (busy) return
    setErr(''); setBusy(true)
    try { await api('POST', path, body); setV({ phone_number_id: '', token: '', app_secret: '' }); toast(t(done)); s.reload() } catch (e) { setErr(msg(e)) } finally { setBusy(false); setAsk(false) }
  }
  const easy = async () => {
    if (busy) return
    setErr(''); setBusy(true)
    let d
    try { d = await smallWindow('/whatsapp.html', 'laris-whatsapp', m => typeof m.code === 'string' && typeof m.waba_id === 'string') } catch (e) { if (!(e instanceof GoogleCancelled)) setErr(msg(e)); return setBusy(false) }
    try { await api('POST', '/settings/whatsapp/signup', { code: d.code, waba_id: d.waba_id, phone_number_id: d.phone_number_id ?? null }); toast(t(S.done)); s.reload() } catch (e) { setErr(msg(e)) } finally { setBusy(false) }
  }
  const field = (k: keyof typeof v, label: Text, hint?: Text) => (
    <label className="flex flex-col gap-1 text-sm font-semibold">{t(label)}
      <input className="input font-normal" type={k === 'phone_number_id' ? 'text' : 'password'} inputMode={k === 'phone_number_id' ? 'numeric' : undefined} autoComplete="off" autoCapitalize="none" spellCheck={false} maxLength={1000}
        value={v[k]} aria-describedby={[hint && `wab-${k}`, err && 'wab-err'].filter(Boolean).join(' ') || undefined} onChange={e => { setV({ ...v, [k]: e.target.value }); setErr('') }} />
      {hint && <Hint id={`wab-${k}`}>{t(hint)}</Hint>}</label>)
  const full = v.phone_number_id.trim() && v.token.trim() && v.app_secret.trim()
  const own = (
    <form className="grid gap-3" onSubmit={e => { e.preventDefault(); if (full) act('/settings/whatsapp/connect', { phone_number_id: v.phone_number_id.trim(), token: v.token.trim(), app_secret: v.app_secret.trim() }, S.done) }}>
      <ol className="list-decimal pl-5 text-sm"><li>{t(S.s1)}</li><li>{t(S.s2)}</li><li>{t(S.s3)}</li></ol>
      {field('phone_number_id', S.id, S.idHint)}{field('token', S.token)}{field('app_secret', S.secret, S.kept)}
      {err && !w?.signup && <p id="wab-err" role="alert" className="text-sm text-warn">{err}</p>}
      <div><button type="submit" className="btn btn-primary" aria-disabled={busy || !full || undefined}>{t(busy ? S.wait : S.go)}</button></div>
    </form>)
  const form = !w?.signup ? own : (
    <div className="grid gap-3">
      <div><button type="button" className="btn btn-primary" aria-disabled={busy || undefined} aria-describedby="wab-easy" onClick={easy}>{t(busy ? S.easyWait : S.easy)}</button></div>
      <Hint id="wab-easy">{t(S.easyHint)}</Hint>
      {err && <p role="alert" className="text-sm text-warn">{err}</p>}
      <details><summary className="cursor-pointer text-sm font-semibold">{t(S.hard)}</summary><div className="mt-3">{own}</div></details>
    </div>)
  const meta = w?.callback && w.verify_token && <div className="grid gap-3"><p className="text-sm">{t(S.hook)}</p><Copy label={t(S.address)} text={w.callback} /><Copy label={t(S.verify)} text={w.verify_token} /></div>
  return (
    <section className="card mt-8 max-w-xl" aria-labelledby="wab" data-guide="st-channels">
      <h2 id="wab" className="text-md font-semibold">{t(S.title)}</h2>
      <p className="mb-3 text-sm text-muted">{t(S.about)}</p>
      {s.error ? <div role="alert" className="text-sm text-warn"><p>{s.error}</p><button type="button" className="btn mt-2" onClick={s.reload}>{t(S.retry)}</button></div>
        : !w ? <div role="status" aria-busy="true" className="skeleton h-16"><span className="sr-only">{t(S.loading)}</span></div>
          : !w.connected ? form : (
            <div className="grid gap-3">
              <p className="flex flex-wrap items-center gap-2"><span className="font-semibold">{w.number}</span>{w.name && <span className="text-sm text-muted">{w.name}</span>}
                {w.readable && (w.heard_at || !w.ours) && <span className={w.heard_at && w.can_receive ? 'badge' : 'badge badge-warn'}>{t(!w.can_receive ? S.sends : w.heard_at ? S.works : S.one)}</span>}</p>
              {!w.readable ? <><p className="text-sm text-warn">{t(S.noKey)}</p>{form}</>
                : !w.can_receive ? <p className="text-sm">{t(S.local)}</p>
                  : w.ours ? <p className="text-sm">{t(w.heard_at ? S.answers : S.quiet)}</p>
                  : w.heard_at ? <details><summary className="cursor-pointer text-sm font-semibold">{t(S.again)}</summary><div className="mt-3">{meta}</div></details>
                    : <>{meta}<div><button type="button" className="btn btn-primary" onClick={s.reload}>{t(S.look)}</button></div></>}
              {w.readable && err && <p role="alert" className="text-sm text-warn">{err}</p>}
              <div><button type="button" className="btn" onClick={() => setAsk(true)}>{t(S.off)}</button></div>
            </div>)}
      <ConfirmDialog open={ask} danger title={t(S.sure)} confirmLabel={t(S.off)} body={t(S.sureText)} onCancel={() => setAsk(false)} onConfirm={() => act('/settings/whatsapp/disconnect', undefined, S.gone)} />
    </section>)
}
