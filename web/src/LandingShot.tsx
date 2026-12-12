import { useRef } from 'react'
import { t } from './i18n'

// A real screen of the app with sample data (web/public/shots, 960x600). Click to see it larger.
const NOTE = { en: 'Real screen, sample data', ms: 'Skrin sebenar, data contoh', zh: '真实界面，示例数据', ta: 'உண்மையான திரை, மாதிரித் தரவு' }
const CLOSE = { en: 'Close', ms: 'Tutup', zh: '关闭', ta: 'மூடு' }

export function Shot({ name, title, className = '' }: { name: string; title: string; className?: string }) {
  const dlg = useRef<HTMLDialogElement>(null)
  const src = `./shots/${name}.webp`
  return (
    <>
      <button type="button" className={'block w-full cursor-zoom-in overflow-hidden rounded-xl border border-black/10 ' + className} onClick={() => dlg.current?.showModal()}>
        <img src={src} alt={`${title}: ${t(NOTE)}`} width="960" height="600" loading="lazy" decoding="async" className="block h-auto w-full" />
      </button>
      <dialog ref={dlg} aria-label={title} onClick={() => dlg.current?.close()} className="m-auto w-[min(96vw,60rem)] rounded-2xl bg-white p-3 text-[#121417] backdrop:bg-black/70">
        <img src={src} alt="" loading="lazy" width="960" height="600" className="block h-auto w-full rounded-xl" />
        <p className="mt-2 flex items-center justify-between gap-3 text-sm"><span><strong>{title}</strong> · {t(NOTE)}</span><button type="button" autoFocus className="rounded-full bg-[#121417] px-4 py-2 font-semibold text-white">{t(CLOSE)}</button></p>
      </dialog>
    </>
  )
}
