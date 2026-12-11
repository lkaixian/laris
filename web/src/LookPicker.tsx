import { useEffect, useRef, useState } from 'react'
import { BACKDROPS, GLASSES, backdrop, glass, setBackdrop, setGlass } from './skin'
import { t } from './i18n'

const T = {
  title: { en: 'Background & glass', ms: 'Latar belakang & kaca', zh: '背景与玻璃', ta: 'பின்னணி & கண்ணாடி' },
  note: { en: 'Background and glass are chosen separately: 35 combinations', ms: 'Latar belakang dan kaca dipilih berasingan: 35 gabungan', zh: '背景与玻璃分开选择：共 35 种组合', ta: 'பின்னணியும் கண்ணாடியும் தனித்தனியாக: 35 இணைப்புகள்' },
  bg: { en: 'Background', ms: 'Latar belakang', zh: '背景', ta: 'பின்னணி' }, bgNote: { en: 'What shows through the glass', ms: 'Apa yang kelihatan menerusi kaca', zh: '透过玻璃显示的内容', ta: 'கண்ணாடி வழியாகத் தெரிவது' },
  gl: { en: 'Glass', ms: 'Kaca', zh: '玻璃', ta: 'கண்ணாடி' }, glNote: { en: 'Tint and transparency of the cards', ms: 'Warna dan kelutsinaran kad', zh: '卡片的色调与透明度', ta: 'அட்டைகளின் நிறமும் ஒளிபுகும் தன்மையும்' },
  open: { en: 'Background and glass', ms: 'Latar belakang dan kaca', zh: '背景与玻璃', ta: 'பின்னணி மற்றும் கண்ணாடி' }, close: { en: 'Close', ms: 'Tutup', zh: '关闭', ta: 'மூடு' },
}
const name = (s: string) => s[0].toUpperCase() + s.slice(1)

function Check() { return <span className="lk-check" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="#121417" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12l5 5 9-10" /></svg></span> }

// The "Background & glass" button for the top bar and the dialog it opens. Choices are kept on this device (skin.ts).
export function LookPicker() {
  const [open, setOpen] = useState(false)
  const [bg, setBg] = useState(backdrop)
  const [gl, setGl] = useState(glass)
  const btn = useRef<HTMLButtonElement>(null)
  const dlg = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    dlg.current?.focus()
    const k = (e: KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); btn.current?.focus() } }
    addEventListener('keydown', k); return () => removeEventListener('keydown', k)
  }, [open])
  return (
    <>
      <button ref={btn} type="button" className="btn size-11 px-0 md:size-10" aria-haspopup="dialog" aria-expanded={open} aria-label={t(T.open)} title={t(T.open)} onClick={() => setOpen(true)}>
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 3a9 9 0 1 0 0 18c1.2 0 2-.8 2-1.8 0-.5-.2-.9-.5-1.3-.3-.4-.5-.8-.5-1.3 0-1 .8-1.8 1.8-1.8H17a4 4 0 0 0 4-4C21 6.6 17 3 12 3z" /><circle cx="7.5" cy="11" r="1" /><circle cx="10" cy="7" r="1" /><circle cx="15" cy="7" r="1" /></svg>
      </button>
      {open && (
        <div className="lk-scrim" onMouseDown={e => { if (e.target === e.currentTarget) setOpen(false) }}>
          <div ref={dlg} role="dialog" aria-modal="true" aria-labelledby="lk-title" tabIndex={-1} className="lk-dialog">
            <div className="lk-top"><div><h2 id="lk-title">{t(T.title)}</h2><p>{t(T.note)}</p></div>
              <button type="button" className="lk-x" aria-label={t(T.close)} onClick={() => { setOpen(false); btn.current?.focus() }}>×</button></div>
            <h3>{t(T.bg)}</h3><p className="lk-sub">{t(T.bgNote)}</p>
            <div className="lk-row" role="group" aria-label={t(T.bg)}>
              {BACKDROPS.map(b => <button key={b} type="button" aria-pressed={bg === b} onClick={() => { setBg(b); setBackdrop(b) }}>
                <span className="lk-sw" style={{ background: `var(--sw-${b})` }}>{bg === b && <Check />}</span>{name(b)}</button>)}
            </div>
            <h3>{t(T.gl)}</h3><p className="lk-sub">{t(T.glNote)}</p>
            <div className="lk-row lk-row-7" role="group" aria-label={t(T.gl)}>
              {GLASSES.map(g => <button key={g} type="button" aria-pressed={gl === g} onClick={() => { setGl(g); setGlass(g) }}>
                <span className="lk-sw lk-gsw" style={{ ['--tint' as string]: `var(--sg-${g})` }}><i />{gl === g && <Check />}</span>{name(g)}</button>)}
            </div>
          </div>
        </div>
      )}
    </>
  )
}
