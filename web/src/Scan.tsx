import { useEffect, useRef, useState } from 'react'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Barcode / QR scanning with the browser's own BarcodeDetector (Chrome on Android; not iPhone Safari or Firefox) and the camera, which needs
// HTTPS and the camera=(self) Permissions-Policy src/app.py sends. A typed code (or a USB scanner, which types) always works.
const S = {
  code: { en: 'Barcode or item key', ms: 'Kod bar atau kunci item', zh: '条码或物品代码', ta: 'பார்கோடு அல்லது பொருள் குறியீடு' },
  find: { en: 'Find', ms: 'Cari', zh: '查找', ta: 'தேடு' }, scan: { en: 'Scan with camera', ms: 'Imbas dengan kamera', zh: '用相机扫码', ta: 'கேமராவில் ஸ்கேன்' },
  stop: { en: 'Stop camera', ms: 'Henti kamera', zh: '关闭相机', ta: 'கேமராவை நிறுத்து' },
  unsupported: { en: 'This browser cannot scan. Type the code instead.', ms: 'Pelayar ini tidak boleh mengimbas. Taip kod itu.', zh: '此浏览器无法扫码，请手动输入。', ta: 'இந்த உலாவியால் ஸ்கேன் செய்ய முடியாது. குறியீட்டைத் தட்டச்சு செய்யவும்.' },
  blocked: { en: 'The camera could not be opened. Type the code instead.', ms: 'Kamera tidak dapat dibuka. Taip kod itu.', zh: '无法打开相机，请手动输入。', ta: 'கேமராவைத் திறக்க முடியவில்லை. குறியீட்டைத் தட்டச்சு செய்யவும்.' },
} satisfies Record<string, Text>

type Detector = new () => { detect: (v: HTMLVideoElement) => Promise<{ rawValue: string }[]> }
const detector = () => (window as unknown as { BarcodeDetector?: Detector }).BarcodeDetector

export function Scan({ onCode }: { onCode: (code: string) => void }) {
  useLang()
  const [typed, setTyped] = useState('')
  const [on, setOn] = useState(false)
  const [error, setError] = useState<keyof typeof S>()
  const video = useRef<HTMLVideoElement>(null)
  const found = useRef(onCode)
  found.current = onCode
  useEffect(() => {
    const D = detector()
    if (!on || !D) return
    let stream: MediaStream | undefined, timer = 0, gone = false
    navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } }).then(async s => {
      stream = s
      if (gone || !video.current) return s.getTracks().forEach(x => x.stop())
      video.current.srcObject = s
      await video.current.play()
      const d = new D()
      const look = async () => {
        const [hit] = await d.detect(video.current!).catch(() => [])
        if (gone) return
        if (hit) { found.current(hit.rawValue); setTyped(hit.rawValue); setOn(false) } else timer = window.setTimeout(look, 250)
      }
      void look()
    }).catch(() => { setError('blocked'); setOn(false) })
    return () => { gone = true; clearTimeout(timer); stream?.getTracks().forEach(x => x.stop()) }
  }, [on])
  return (
    <div className="card mb-4 grid gap-2">
      <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); onCode(typed.trim()) }}>
        <label className="grid gap-1 text-sm"><span>{t(S.code)}</span><input className="input w-56" value={typed} maxLength={100} onChange={e => { setTyped(e.target.value); if (!e.target.value) onCode('') }} /></label>
        <button type="submit" className="btn">{t(S.find)}</button>
        <button type="button" className="btn" onClick={() => { setError(detector() ? undefined : 'unsupported'); setOn(!on && !!detector()) }}>{t(on ? S.stop : S.scan)}</button>
      </form>
      {error && <p role="status" className="text-muted text-sm">{t(S[error])}</p>}
      {on && <video ref={video} muted playsInline className="w-full max-w-sm rounded" />}
    </div>
  )
}
