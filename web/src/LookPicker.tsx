import { useEffect, useRef, useState } from 'react'
import { BACKDROPS, GLASSES, backdrop, glass, hasBrand, ownLook, setBackdrop, setGlass, tryBrand } from './skin'
import type { Backdrop, Glass } from './skin'
import { t } from './i18n'

const T = {
  title: { en: 'Background & glass', ms: 'Latar belakang & kaca', zh: '背景与玻璃', ta: 'பின்னணி & கண்ணாடி' },
  note: { en: 'Background and glass are chosen separately', ms: 'Latar belakang dan kaca dipilih berasingan', zh: '背景与玻璃分开选择', ta: 'பின்னணியும் கண்ணாடியும் தனித்தனியாகத் தேர்ந்தெடுக்கப்படும்' },
  bg: { en: 'Background', ms: 'Latar belakang', zh: '背景', ta: 'பின்னணி' }, bgNote: { en: 'What shows through the glass', ms: 'Apa yang kelihatan menerusi kaca', zh: '透过玻璃显示的内容', ta: 'கண்ணாடி வழியாகத் தெரிவது' },
  gl: { en: 'Glass', ms: 'Kaca', zh: '玻璃', ta: 'கண்ணாடி' }, glNote: { en: 'Tint and transparency of the cards', ms: 'Warna dan kelutsinaran kad', zh: '卡片的色调与透明度', ta: 'அட்டைகளின் நிறமும் ஒளிபுகும் தன்மையும்' },
  open: { en: 'Background and glass', ms: 'Latar belakang dan kaca', zh: '背景与玻璃', ta: 'பின்னணி மற்றும் கண்ணாடி' }, close: { en: 'Close', ms: 'Tutup', zh: '关闭', ta: 'மூடு' },
}
const L = {
  brand: { en: 'Our colour', ms: 'Warna kami', zh: '我们的颜色', ta: 'எங்கள் நிறம்' },
  back: { en: 'Use our business\'s look', ms: 'Guna rupa perniagaan kami', zh: '使用本商家的外观', ta: 'எங்கள் வணிகத்தின் தோற்றத்தைப் பயன்படுத்து' },
  bgAll: { en: 'Background everybody starts with', ms: 'Latar belakang permulaan untuk semua', zh: '所有人的初始背景', ta: 'அனைவருக்கும் தொடக்கப் பின்னணி' },
  glAll: { en: 'Glass everybody starts with', ms: 'Kaca permulaan untuk semua', zh: '所有人的初始玻璃', ta: 'அனைவருக்கும் தொடக்கக் கண்ணாடி' },
  all: { en: 'Pick one to see it here before you save. Whoever chose their own look under General keeps it, you too.', ms: 'Pilih satu untuk melihatnya di sini sebelum menyimpan. Sesiapa yang memilih rupa sendiri di bawah Umum mengekalkannya, termasuk anda.', zh: '选择后即可在保存前预览。已在“常规”中自选外观的人（包括您）保持不变。', ta: 'ஒன்றைத் தேர்ந்தெடுத்தால் சேமிக்கும் முன் இங்கே காணலாம். பொது என்பதில் சொந்தத் தோற்றத்தைத் தேர்ந்தவர்களுக்கு (உங்களுக்கும்) அது மாறாது.' },
}
const name = (s: string) => (s === 'brand' ? t(L.brand) : s[0].toUpperCase() + s.slice(1))
const backdrops = (brand = hasBrand()) => BACKDROPS.filter(b => b !== 'brand' || brand)

function Swatches<T extends string>({ label, list, value, set, pre }: { label: string; list: readonly T[]; value: T | null; set: (v: T) => void; pre: string }) {
  return (
    <div role="group" aria-label={label}><span className="text-sm font-semibold">{label}</span>
      <div className="oc-pick">{list.map(x => <button key={x} type="button" aria-pressed={value === x} onClick={() => set(x)}><span className="sw" style={{ background: `var(--${pre}-${x})` }} />{name(x)}</button>)}</div></div>
  )
}

// Settings > General: this person's own background and glass, on this device.
export function LookChoice() {
  const [, again] = useState(0)
  const did = () => again(n => n + 1)
  return <>
    <Swatches label={t(T.bg)} list={backdrops()} value={backdrop()} set={b => { setBackdrop(b); did() }} pre="sw" />
    <Swatches label={t(T.gl)} list={GLASSES} value={glass()} set={g => { setGlass(g); did() }} pre="sg" />
    {ownLook() && <div><button type="button" className="btn" onClick={() => { setBackdrop(null); setGlass(null); did() }}>{t(L.back)}</button></div>}
  </>
}

// Settings > Business (owner): what everybody starts with. The whole page shows the choice at once; leaving without saving brings back what was saved.
export function BusinessLook({ color, bg, gl, set }: { color: string | null; bg: Backdrop | null; gl: Glass | null; set: (v: { app_backdrop?: Backdrop | null; app_glass?: Glass | null }) => void }) {
  const first = useRef([color, bg, gl])  // shown once something changes here: just opening the page must not swap the look this person chose for themselves
  useEffect(() => {
    if (first.current.every((v, i) => v === [color, bg, gl][i])) return tryBrand()
    tryBrand({ brand_color: color, app_backdrop: bg ?? undefined, app_glass: gl ?? undefined }); return () => tryBrand()
  }, [color, bg, gl])
  return <>
    <Swatches label={t(L.bgAll)} list={backdrops(!!color)} value={bg ?? 'ocean'} set={v => set({ app_backdrop: v === 'ocean' ? null : v })} pre="sw" />
    <Swatches label={t(L.glAll)} list={GLASSES} value={gl ?? 'white'} set={v => set({ app_glass: v === 'white' ? null : v })} pre="sg" />
    <p className="text-sm text-muted">{t(L.all)}</p>
  </>
}

function Check() { return <span className="lk-check" aria-hidden="true"><svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="#121417" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12l5 5 9-10" /></svg></span> }

// The "Background & glass" button for the top bar and the dialog it opens. Choices are kept on this device (skin.ts).
export function LookPicker() {
  const [open, setOpen] = useState(false)
  const [, again] = useState(0)
  const bg = backdrop(), gl = glass(), did = () => again(n => n + 1)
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
              {backdrops().map(b => <button key={b} type="button" aria-pressed={bg === b} onClick={() => { setBackdrop(b); did() }}>
                <span className="lk-sw" style={{ background: `var(--sw-${b})` }}>{bg === b && <Check />}</span>{name(b)}</button>)}
            </div>
            <h3>{t(T.gl)}</h3><p className="lk-sub">{t(T.glNote)}</p>
            <div className="lk-row lk-row-7" role="group" aria-label={t(T.gl)}>
              {GLASSES.map(g => <button key={g} type="button" aria-pressed={gl === g} onClick={() => { setGlass(g); did() }}>
                <span className="lk-sw lk-gsw" style={{ ['--tint' as string]: `var(--sg-${g})` }}><i />{gl === g && <Check />}</span>{name(g)}</button>)}
            </div>
            {ownLook() && <button type="button" className="btn mt-4" onClick={() => { setBackdrop(null); setGlass(null); did() }}>{t(L.back)}</button>}
          </div>
        </div>
      )}
    </>
  )
}
