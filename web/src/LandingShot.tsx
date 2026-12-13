import { useRef } from 'react'
import { Icon } from './icons'
import { t } from './i18n'

// A real screen of the app with sample data (web/public/shots, 960x600, all made by scripts/landing_shots.cjs at one scale). Click to see it larger.
const NOTE = { en: 'Real screen, sample data', ms: 'Skrin sebenar, data contoh', zh: '真实界面，示例数据', ta: 'உண்மையான திரை, மாதிரித் தரவு' }
const CLOSE = { en: 'Close', ms: 'Tutup', zh: '关闭', ta: 'மூடு' }
const ZOOM = { en: 'Click to enlarge', ms: 'Klik untuk besarkan', zh: '点击放大', ta: 'பெரிதாக்க அழுத்தவும்' }

// The window frame both sizes share: three dots and the page name, so every picture sits in the same box.
const Frame = ({ title, children }: { title: string; children: React.ReactNode }) => (
  <span className="lp-shot-frame block overflow-hidden rounded-xl bg-[#0b2033] ring-1 ring-black/10">
    <span aria-hidden="true" className="flex items-center gap-1.5 bg-white/90 px-2.5 py-1.5"><i className="size-2 rounded-full bg-[#ff5f57]" /><i className="size-2 rounded-full bg-[#febc2e]" /><i className="size-2 rounded-full bg-[#28c840]" /><span className="ml-1.5 truncate text-[10px] font-semibold not-italic text-[#3c4a56]">{title}</span></span>
    {children}
  </span>
)

export function Shot({ name, title, className = '' }: { name: string; title: string; className?: string }) {
  const dlg = useRef<HTMLDialogElement>(null)
  const src = `./shots/${name}.webp`
  return (
    <>
      <button type="button" className={'lp-shot group relative block w-full cursor-zoom-in text-left ' + className} onClick={() => dlg.current?.showModal()} aria-label={`${title}: ${t(NOTE)}. ${t(ZOOM)}`}>
        <Frame title={title}><img src={src} alt="" width="960" height="600" loading="lazy" decoding="async" className="block aspect-[16/10] w-full object-cover object-top transition-transform duration-500 group-hover:scale-[1.04]" /></Frame>
        <span aria-hidden="true" className="lp-shot-cue absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-full bg-[#121417] px-2.5 py-1 text-[11px] font-semibold text-white shadow-lg"><Icon name="search" className="size-3" />{t(ZOOM)}</span>
      </button>
      <dialog ref={dlg} aria-label={title} onClick={e => { if (e.target === dlg.current) dlg.current?.close() }} className="lp-shot-dlg m-auto w-[min(96vw,64rem)] rounded-3xl bg-white p-3 text-[#121417] backdrop:bg-[#021626]/80 backdrop:backdrop-blur-sm">
        <Frame title={title}><img src={src} alt={`${title}: ${t(NOTE)}`} width="960" height="600" loading="lazy" className="block aspect-[16/10] w-full object-cover object-top" /></Frame>
        <p className="mt-3 flex items-center justify-between gap-3 px-1 text-sm"><span><strong>{title}</strong> · {t(NOTE)}</span><button type="button" autoFocus onClick={() => dlg.current?.close()} className="inline-flex min-h-11 items-center rounded-full bg-[#121417] px-5 font-semibold text-white hover:bg-[#2a2f36] focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-[#0a4aa0]">{t(CLOSE)}</button></p>
      </dialog>
    </>
  )
}
