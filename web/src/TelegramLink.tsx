import { useEffect, useRef, useState } from 'react'
import { api, ApiError } from './api'
import { msg, useFetch, useLookAgain } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { when } from './ticketKit'

interface Link { url: string; code: string; expires_at: string }

export const linkError = (e: unknown) => e instanceof ApiError && e.code === 'helper_not_configured'
  ? t({ en: 'Connect your business\'s Telegram bot first: Settings, Channels. You and your staff are linked through it.', ms: 'Sambungkan bot Telegram perniagaan anda dahulu: Tetapan, Saluran. Anda dan kakitangan dipautkan melaluinya.', zh: '请先连接您商家的 Telegram 机器人：设置 > 渠道。您和员工将通过它关联。', ta: 'முதலில் உங்கள் வணிகத்தின் Telegram bot ஐ இணைக்கவும்: அமைப்புகள், சேனல்கள். நீங்களும் ஊழியர்களும் அதன் மூலம் இணைக்கப்படுவீர்கள்.' }) : msg(e)

// Modal with the one-time link. Escape closes, Tab stays inside, focus returns to the button that opened it.
function LinkDialog({ link, who, onClose }: { link: Link; who: string; onClose: () => void }) {
  useLang()
  const box = useRef<HTMLDivElement>(null)
  const field = useRef<HTMLInputElement>(null)
  const [copied, setCopied] = useState('')
  useEffect(() => {
    const from = document.activeElement as HTMLElement | null
    box.current?.querySelector<HTMLElement>('button')?.focus()
    return () => from?.focus()
  }, [])
  const keys = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); return onClose() }
    if (e.key !== 'Tab') return
    const b = box.current!.querySelectorAll<HTMLElement>('button')
    const first = b[0], end = b[b.length - 1]
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); end.focus() }
    else if (!e.shiftKey && document.activeElement === end) { e.preventDefault(); first.focus() }
  }
  const copy = async () => {
    try { await navigator.clipboard.writeText(link.url); setCopied(t({ en: 'Link copied.', ms: 'Pautan disalin.', zh: '链接已复制。', ta: 'இணைப்பு நகலெடுக்கப்பட்டது.' })) }
    catch { field.current?.select(); setCopied(t({ en: 'Could not copy automatically. The link is selected: press Ctrl+C (or hold and tap Copy on a phone).', ms: 'Tidak dapat menyalin secara automatik. Pautan telah dipilih: tekan Ctrl+C (atau tekan lama dan ketik Salin pada telefon).', zh: '无法自动复制。链接已选中：请按 Ctrl+C（手机上请长按并点“复制”）。', ta: 'தானாக நகலெடுக்க முடியவில்லை. இணைப்பு தேர்ந்தெடுக்கப்பட்டுள்ளது: Ctrl+C அழுத்தவும் (தொலைபேசியில் அழுத்திப் பிடித்து நகலெடு என்பதைத் தட்டவும்).' })) }
  }
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-ink/50 p-4" onKeyDown={keys}>
      <div ref={box} role="dialog" aria-modal="true" aria-labelledby="tl-t" aria-describedby="tl-d" className="card max-h-full w-full max-w-md overflow-y-auto shadow-lg">
        <h2 id="tl-t" className="text-lg font-semibold">{t({ en: `Link Telegram for ${who}`, ms: `Pautkan Telegram untuk ${who}`, zh: `为 ${who} 链接 Telegram`, ta: `${who} க்கு Telegram ஐ இணை` })}</h2>
        <p id="tl-d" className="mt-1 text-sm">{t({ en: 'Valid for 15 minutes. Open it on the phone that has Telegram, then press Start.', ms: 'Sah selama 15 minit. Buka pada telefon yang mempunyai Telegram, kemudian tekan Start.', zh: '15 分钟内有效。请在装有 Telegram 的手机上打开，然后点 Start。', ta: '15 நிமிடங்களுக்குச் செல்லும். Telegram உள்ள தொலைபேசியில் திறந்து Start ஐ அழுத்தவும்.' })}</p>
        <label className="mt-3 flex flex-col gap-1 text-sm font-semibold">{t({ en: 'One-time link', ms: 'Pautan sekali guna', zh: '一次性链接', ta: 'ஒருமுறை இணைப்பு' })}
          <input ref={field} readOnly className="input font-normal" value={link.url} onFocus={e => e.currentTarget.select()} /></label>
        <p className="mt-3 text-sm font-semibold">{t({ en: 'Code', ms: 'Kod', zh: '验证码', ta: 'குறியீடு' })}</p>
        <p className="break-all text-3xl font-semibold tracking-widest" data-testid="tg-code">{link.code}</p>
        <p role="status" className="mt-2 min-h-5 text-sm text-muted">{copied}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <button type="button" className="btn btn-primary" onClick={copy}>{t({ en: 'Copy link', ms: 'Salin pautan', zh: '复制链接', ta: 'இணைப்பை நகலெடு' })}</button>
          <button type="button" className="btn" onClick={onClose}>{t({ en: 'Close', ms: 'Tutup', zh: '关闭', ta: 'மூடு' })}</button>
        </div>
      </div>
    </div>
  )
}

// "Link Telegram" (and "Unlink" with a confirm) for one person. base: '/users/<id>' for the owner managing someone, '/me' for yourself.
// linked: true shows Unlink only; false shows Link only; undefined (own account, status unknown) shows both.
export function TelegramLinkControls({ base, who, linked, onChange }: { base: string; who: string; linked?: boolean; onChange?: () => void }) {
  useLang()
  const [link, setLink] = useState<Link>()
  const [busy, setBusy] = useState(false)
  const [ask, setAsk] = useState(false)
  const [err, setErr] = useState('')
  const toast = useToast()
  const url = `${base}/telegram-link`
  const go = async (fn: () => Promise<void>) => {
    if (busy) return
    setBusy(true); setErr('')
    try { await fn() } catch (e) { setErr(linkError(e)) } finally { setBusy(false) }
  }
  return (
    <>
      {linked !== true && <button type="button" className="btn" aria-disabled={busy || undefined}
        onClick={() => go(async () => setLink(await api<Link>('POST', url)))}>{busy ? t({ en: 'Working...', ms: 'Sedang diproses...', zh: '处理中...', ta: 'செயல்படுகிறது...' }) : t({ en: 'Link Telegram', ms: 'Pautkan Telegram', zh: '链接 Telegram', ta: 'Telegram ஐ இணை' })}<span className="sr-only"> {t({ en: `for ${who}`, ms: `untuk ${who}`, zh: `（${who}）`, ta: `${who} க்கு` })}</span></button>}
      {linked !== false && (ask ? (
        <span className="flex flex-wrap items-center gap-2" role="group" aria-label={t({ en: `Confirm unlinking Telegram for ${who}`, ms: `Sahkan nyahpautan Telegram untuk ${who}`, zh: `确认取消 ${who} 的 Telegram 链接`, ta: `${who} க்கான Telegram இணைப்பை நீக்குவதை உறுதிப்படுத்தவும்` })}>
          <span className="text-sm font-semibold">{t({ en: `Unlink Telegram for ${who}?`, ms: `Nyahpautkan Telegram untuk ${who}?`, zh: `取消 ${who} 的 Telegram 链接？`, ta: `${who} க்கான Telegram இணைப்பை நீக்கவா?` })}</span>
          <button type="button" className="btn btn-danger" autoFocus aria-disabled={busy || undefined}
            onClick={() => go(async () => { await api('DELETE', url); setAsk(false); toast(t({ en: 'Telegram unlinked.', ms: 'Telegram dinyahpautkan.', zh: '已取消 Telegram 链接。', ta: 'Telegram இணைப்பு நீக்கப்பட்டது.' })); onChange?.() })}>{t({ en: 'Yes, unlink', ms: 'Ya, nyahpautkan', zh: '是，取消链接', ta: 'ஆம், இணைப்பை நீக்கு' })}</button>
          <button type="button" className="btn" onClick={() => setAsk(false)}>{t({ en: 'Cancel', ms: 'Batal', zh: '取消', ta: 'ரத்து செய்' })}</button>
        </span>
      ) : <button type="button" className="btn" onClick={() => setAsk(true)}>{t({ en: 'Unlink', ms: 'Nyahpaut', zh: '取消链接', ta: 'இணைப்பை நீக்கு' })}<span className="sr-only"> {t({ en: `Telegram for ${who}`, ms: `Telegram untuk ${who}`, zh: `（${who} 的 Telegram）`, ta: `${who} க்கான Telegram` })}</span></button>)}
      {err && <p role="alert" className="basis-full text-sm text-warn">{err}</p>}
      {link && <LinkDialog link={link} who={who} onClose={() => { setLink(undefined); onChange?.() }} />}
    </>
  )
}

const MINE = {
  how: { en: 'Keep it linked', ms: 'Kekalkan pautan', zh: '保持链接', ta: 'இணைப்பை வைத்திரு' },
  ever: { en: 'Until I unlink it', ms: 'Sehingga saya menyahpautnya', zh: '直到我取消', ta: 'நான் நீக்கும் வரை' },
  h168: { en: 'For 7 days', ms: 'Selama 7 hari', zh: '7 天', ta: '7 நாட்களுக்கு' },
  h24: { en: 'For 1 day', ms: 'Selama 1 hari', zh: '1 天', ta: '1 நாளுக்கு' },
  h1: { en: 'For 1 hour', ms: 'Selama 1 jam', zh: '1 小时', ta: '1 மணிநேரத்திற்கு' },
  link: { en: 'Link my Telegram', ms: 'Pautkan Telegram saya', zh: '链接我的 Telegram', ta: 'என் Telegram ஐ இணை' },
  opens: { en: '(opens Telegram)', ms: '(membuka Telegram)', zh: '（打开 Telegram）', ta: '(Telegram ஐத் திறக்கும்)' },
  wait: { en: 'Press Start in Telegram. This page changes when it is linked.', ms: 'Tekan Start dalam Telegram. Halaman ini berubah apabila ia dipautkan.', zh: '请在 Telegram 中点 Start。链接后本页会自动更新。', ta: 'Telegram இல் Start ஐ அழுத்தவும். இணைந்ததும் இந்தப் பக்கம் மாறும்.' },
  again: { en: 'Open it again', ms: 'Buka semula', zh: '再次打开', ta: 'மீண்டும் திற' },
  other: { en: 'Telegram is on another device', ms: 'Telegram pada peranti lain', zh: 'Telegram 在另一台设备上', ta: 'Telegram வேறு சாதனத்தில் உள்ளது' },
  on: { en: 'Linked', ms: 'Dipautkan', zh: '已链接', ta: 'இணைக்கப்பட்டது' },
  off: { en: 'Not linked', ms: 'Belum dipautkan', zh: '未链接', ta: 'இணைக்கப்படவில்லை' },
  until: { en: 'until {d}', ms: 'sehingga {d}', zh: '至 {d}', ta: '{d} வரை' },
  done: { en: 'Telegram linked.', ms: 'Telegram dipautkan.', zh: 'Telegram 已链接。', ta: 'Telegram இணைக்கப்பட்டது.' },
  me: { en: 'yourself', ms: 'diri anda', zh: '你自己', ta: 'நீங்களே' },
} satisfies Record<string, Text>

// Your own Telegram: linked or not and until when, link it (for good or for a while), unlink it. On the Account page and on Settings, Channels.
export function MyTelegram({ onChange }: { onChange?: () => void }) {
  useLang()
  const s = useFetch<{ linked: boolean; until: string | null; bot: string | null }>('/me/telegram-link')
  const [hours, setHours] = useState('')
  const [link, setLink] = useState<Link>()
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const box = useRef<HTMLDivElement>(null)
  const toast = useToast()
  const linked = s.data?.linked
  useLookAgain(s.reload, link ? 4000 : 0)  // also when it was linked or unlinked in Telegram meanwhile
  useEffect(() => { if (s.data && location.hash.startsWith('#/account/telegram')) box.current?.scrollIntoView({ block: 'center' }) }, [!s.data]) // eslint-disable-line react-hooks/exhaustive-deps -- the button of the LARIS bot leads here
  useEffect(() => {
    if (!link) return
    if (linked) { setLink(undefined); setShow(false); toast(t(MINE.done)); onChange?.(); return }
    const to = setTimeout(() => setLink(undefined), 15 * 60_000)  // the one-time link lives for 15 minutes
    return () => clearTimeout(to)
  }, [link, linked]) // eslint-disable-line react-hooks/exhaustive-deps
  const go = async () => {
    if (busy) return
    const w = window.open('', '_blank')  // opened by the press itself, or the browser blocks it
    if (w) w.opener = null
    setErr(''); setBusy(true)
    try { const x = await api<Link>('POST', '/me/telegram-link', hours ? { hours: Number(hours) } : undefined); setLink(x); if (w) w.location.href = x.url }
    catch (e) { w?.close(); setErr(linkError(e)) }
    finally { setBusy(false) }
  }
  return (
    <div ref={box} className="grid gap-3">
      {s.error ? <p role="alert" className="text-sm text-warn">{s.error}</p> : !s.data ? <div aria-busy="true" className="skeleton h-11" /> : <>
        <p className="flex flex-wrap items-center gap-2 text-sm"><span className="badge">{t(linked ? MINE.on : MINE.off)}</span>
          {s.data.until && <span>{t(MINE.until).replace('{d}', when(s.data.until))}</span>}
          {s.data.bot && <a className="link" href={`https://t.me/${s.data.bot}`} target="_blank" rel="noreferrer">@{s.data.bot}<span className="sr-only"> {t(MINE.opens)}</span></a>}</p>
        {linked ? <div className="flex flex-wrap items-center gap-2"><TelegramLinkControls base="/me" who={t(MINE.me)} linked onChange={() => { s.reload(); onChange?.() }} /></div> : <>
          <div className="flex flex-wrap items-end gap-3">
            <label className="flex flex-col gap-1 text-sm font-semibold">{t(MINE.how)}
              <select className="input font-normal" value={hours} onChange={e => setHours(e.target.value)}>
                <option value="">{t(MINE.ever)}</option><option value="168">{t(MINE.h168)}</option><option value="24">{t(MINE.h24)}</option><option value="1">{t(MINE.h1)}</option>
              </select></label>
            <button type="button" className="btn btn-primary" aria-disabled={busy || undefined} onClick={() => void go()}>{t(MINE.link)}<span className="sr-only"> {t(MINE.opens)}</span></button>
          </div>
          {link && <div className="grid gap-1 text-sm"><p role="status">{t(MINE.wait)}</p>
            <p className="flex flex-wrap gap-x-4"><a className="link min-h-11 content-center" href={link.url} target="_blank" rel="noopener noreferrer">{t(MINE.again)}</a>
              <button type="button" className="link min-h-11" onClick={() => setShow(true)}>{t(MINE.other)}</button></p></div>}
        </>}
      </>}
      {err && <p role="alert" className="text-sm text-warn">{err}</p>}
      {link && show && <LinkDialog link={link} who={t(MINE.me)} onClose={() => setShow(false)} />}
    </div>
  )
}
