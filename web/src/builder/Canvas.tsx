// The form in the middle of the editor: the server's own page at its full height in a frame, and over it one box for each part of it.
// Everything that is pressed or dragged is in this page, not in the frame: no script and no event is needed inside it (Safari gives none there).
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'
import { api, imageUrl } from '../api'
import { msg } from '../ui'
import { Icon } from '../icons'
import { t } from '../i18n'
import { dropAt } from './logic'
import type { Draft } from './logic'
import { S } from './words'

interface Box { id: string; top: number; left: number; width: number; height: number }
export interface Live { from: number; to: number }
const pictures = new Map<string, Promise<string>>()
const pictureOf = (path: string) => { let p = pictures.get(path); if (!p) { p = imageUrl(path); p.catch(() => pictures.delete(path)); pictures.set(path, p) } return p }
// scrolling="no" on the frame: it is as tall as its page, but for a moment after a change of width it is not, and a scroll bar would make the page narrower while it is measured
const GAP = 20  // between two questions of the page (.q in src/api/forms.py)

export function Canvas({ draft, sel, onPick, onEdit, onMove, onLive, shown }: {
  draft: Draft; sel: string | null; shown: boolean
  onPick: (part: string) => void; onEdit: (part: string) => void; onMove: (from: number, to: number) => void; onLive: (l?: Live) => void
}) {
  const stage = useRef<HTMLDivElement>(null), frame = useRef<HTMLIFrameElement>(null), over = useRef<HTMLDivElement>(null)
  const [first, setFirst] = useState<string>()
  const [err, setErr] = useState('')
  const [again, setAgain] = useState(0)
  const [wide, setWide] = useState(() => matchMedia('(min-width: 80rem)').matches)  // below that the middle column is too small for it
  const [room, setRoom] = useState({ w: 0, h: 0 })
  const [boxes, setBoxes] = useState<Box[]>([])
  const [tall, setTall] = useState(0)
  const [dragging, setDragging] = useState(false)
  const latest = useRef(''), turn = useRef(0), ready = useRef(false)
  const held = useRef<{ from: number; to: number; id: string; x: number; y: number; at: number; now: number; moved: boolean; timer: number } | null>(null)
  const dragged = useRef(false)
  const doc = () => ready.current ? frame.current?.contentDocument ?? null : null
  const part = (id: string) => doc()?.querySelector<HTMLElement>(`[data-part="${id}"]`)
  const width = wide ? 1000 : 390, k = Math.min(1, room.w / width) || 1

  const measure = () => {
    const d = doc()
    if (!d?.body) return
    setBoxes([...d.querySelectorAll('[data-part]')].map(el => { const r = el.getBoundingClientRect(); return { id: el.getAttribute('data-part')!, top: r.top, left: r.left, width: r.width, height: r.height } }))
    setTall(d.body.offsetHeight)
  }
  /** Questions moved or removed show at once; the server's page follows a moment later. */
  const arrange = () => {
    const form = doc()?.querySelector('form'), end = form?.querySelector('.hp')
    if (!form || !end) return
    const ids = new Set(draft.questions.map(q => q.id))
    form.querySelectorAll('[data-part]').forEach(el => { const id = el.getAttribute('data-part')!; if (id !== 'contact' && !ids.has(id)) el.remove() })
    for (const q of draft.questions) { const el = part(q.id); if (el) form.insertBefore(el, end) }
    measure()
  }
  const paint = () => {
    const d = doc()
    if (!d?.body || held.current?.moved) return  // not under somebody's hand: letting go paints it
    const next = new DOMParser().parseFromString(latest.current, 'text/html')
    for (const a of next.documentElement.attributes) d.documentElement.setAttribute(a.name, a.value)
    if (d.head.innerHTML !== next.head.innerHTML) d.head.innerHTML = next.head.innerHTML
    d.body.replaceWith(d.importNode(next.body, true))
    dress()
  }
  const dress = () => {
    const d = doc()!
    d.body.inert = true  // it is for looking at: the boxes over it are what a keyboard reaches
    d.querySelectorAll('img').forEach(img => {
      img.loading = 'eager'
      const src = img.dataset.src
      if (src) void pictureOf(src).then(url => { img.src = url; return img.decode() }).then(measure, () => undefined)
      else void img.decode().then(measure, () => undefined)
    })
    arrange()
  }
  const load = () => { ready.current = true; if (latest.current !== first) paint(); else dress() }

  useEffect(() => {
    const mine = ++turn.current
    const timer = setTimeout(() => void api<{ html: string }>('POST', '/forms/preview', { draft }).then(r => {
      if (mine !== turn.current) return  // an answer to an older draft
      setErr(''); latest.current = r.html
      if (ready.current) paint(); else setFirst(f => f ?? r.html)
    }, e => { if (mine === turn.current) setErr(msg(e)) }), latest.current ? 400 : 0)
    return () => clearTimeout(timer)
  }, [draft, again])  // eslint-disable-line react-hooks/exhaustive-deps
  const order = draft.questions.map(q => q.id).join()
  useLayoutEffect(arrange, [order])  // eslint-disable-line react-hooks/exhaustive-deps
  useLayoutEffect(measure, [wide, room.w, tall])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const o = new ResizeObserver(([e]) => { const { width: w, height: h } = e.contentRect; if (w) setRoom({ w, h }) })
    if (stage.current) o.observe(stage.current)
    return () => o.disconnect()
  }, [])
  useEffect(() => {  // chosen in the list: bring it into sight
    const b = boxes.find(x => x.id === sel), s = stage.current
    if (b && s && (b.top * k < s.scrollTop || (b.top + Math.min(b.height, 80)) * k > s.scrollTop + s.clientHeight)) s.scrollTo({ top: b.top * k - 40 })
  }, [sel, shown])  // eslint-disable-line react-hooks/exhaustive-deps

  // ---- dragging: the other questions make room as you go, and so does the list beside it
  const place = () => {
    const h = held.current
    if (!h || !over.current) return
    const y = (h.now - over.current.getBoundingClientRect().top) / k
    const qs = draft.questions.map(q => boxes.find(b => b.id === q.id))
    const mine = qs[h.from]
    if (!mine) return
    // compared by the middle of what is held, so a tall question moves as easily as a short one
    const to = dropAt(qs.map(b => b ? b.top + b.height / 2 : 0), mine.top + mine.height / 2 + y - h.at, h.from)
    draft.questions.forEach((q, i) => {
      const el = part(q.id)
      if (!el) return
      const step = i === h.from ? y - h.at : i > h.from && i <= to ? -(mine.height + GAP) : i < h.from && i >= to ? mine.height + GAP : 0
      el.style.transform = step ? `translateY(${step}px)` : ''
      el.style.transition = i === h.from || matchMedia('(prefers-reduced-motion: reduce)').matches ? '' : 'transform .15s'
      if (i === h.from) { el.style.opacity = '.75'; el.style.position = 'relative'; el.style.zIndex = '1' }
    })
    if (to !== h.to) { h.to = to; onLive({ from: h.from, to }) }
  }
  const letGo = (keep: boolean) => {
    const h = held.current
    if (!h) return
    held.current = null; clearInterval(h.timer); removeEventListener('keydown', cancel, true)
    if (!h.moved) return
    draft.questions.forEach(q => part(q.id)?.removeAttribute('style'))
    setDragging(false); onLive(undefined)
    if (keep && h.to !== h.from) onMove(h.from, h.to)
    paint()
  }
  const cancel = (e: globalThis.KeyboardEvent) => { if (e.key === 'Escape') { e.preventDefault(); letGo(false) } }
  const down = (e: PointerEvent, id: string) => {
    dragged.current = false
    const from = draft.questions.findIndex(q => q.id === id)
    if (from < 0 || e.button || !over.current) return
    e.currentTarget.setPointerCapture(e.pointerId)
    held.current = { from, to: from, id, x: e.clientX, y: e.clientY, at: (e.clientY - over.current.getBoundingClientRect().top) / k, now: e.clientY, moved: false, timer: 0 }
  }
  const go = (e: PointerEvent) => {
    const h = held.current
    if (!h) return
    h.now = e.clientY
    if (!h.moved) {
      if (Math.hypot(e.clientX - h.x, e.clientY - h.y) < 6) return
      h.moved = dragged.current = true; setDragging(true); addEventListener('keydown', cancel, true); onLive({ from: h.from, to: h.from })
      h.timer = window.setInterval(() => {  // near the top or bottom edge the page scrolls along
        const s = stage.current!, r = s.getBoundingClientRect(), by = h.now < r.top + 50 ? -14 : h.now > r.bottom - 50 ? 14 : 0
        if (by) { s.scrollTop += by; place() }
      }, 16)
    }
    place()
  }
  const hand = (id: string) => ({ onPointerDown: (e: PointerEvent) => down(e, id), onPointerMove: go, onPointerUp: () => letGo(true), onPointerCancel: () => letGo(false) })
  const keys = (e: KeyboardEvent, i: number) => { const step = e.key === 'ArrowUp' ? -1 : e.key === 'ArrowDown' ? 1 : 0; if (step) { e.preventDefault(); onMove(i, i + step) } }

  // Beside the page when there is room for it, else on the corner of the part
  const edge = (b: Box) => wide ? Math.max(0, b.left - 24) * k : 0
  const beside = boxes.length > 0 && (room.w - width * k) / 2 + edge(boxes[0]) >= 100
  const name = (id: string) => id === 'top' ? t(S.titleAndIntro) : id === 'contact' ? t(S.contact) : draft.questions.find(q => q.id === id)?.label || t(S.noLabel)
  return (
    <section className="b-view" data-shown={shown} aria-label={t(S.preview)}>
      <div className="flex flex-wrap items-center justify-center gap-3">
        <div className="seg" role="group" aria-label={t(S.preview)}>{([[false, S.phone, 'phone'], [true, S.computer, 'monitor']] as const).map(([v, text, icon]) =>
          <button key={String(v)} type="button" className={`seg-btn inline-flex items-center gap-2 ${wide === v ? 'on' : ''}`} aria-pressed={wide === v} onClick={() => setWide(v)}><Icon name={icon} className="size-4" />{t(text)}</button>)}</div>
        <p className="b-hint">{t(S.canvasHint)}</p>
      </div>
      {err && <p role="alert" className="flex flex-wrap items-center gap-2 text-sm text-warn">{t(S.noPreview).replace('{0}', err)}<button type="button" className="btn" onClick={() => setAgain(n => n + 1)}>{t(S.retry)}</button></p>}
      <div ref={stage} className="b-stage">
        {first !== undefined && <div className="b-paper" style={{ width: width * k, height: Math.max(tall * k, room.h - 4) }}>
          <iframe ref={frame} title={t(S.preview)} tabIndex={-1} aria-hidden="true" scrolling="no" sandbox="allow-same-origin" srcDoc={first} onLoad={load} style={{ width, height: Math.max(tall, (room.h - 4) / k), transform: `scale(${k})` }} />
          <div ref={over} className="b-over" data-dragging={dragging || undefined}>{boxes.map(b => {
            const i = draft.questions.findIndex(q => q.id === b.id), isQ = i >= 0
            if (!isQ && b.id !== 'top' && b.id !== 'contact') return null
            const right = width * k - (b.left + b.width) * k
            return (
              <div key={b.id} className="b-part" data-on={sel === b.id || undefined} data-q={isQ || undefined} data-contact={b.id === 'contact' || undefined} style={{ top: b.top * k - 6, left: b.left * k - 8, width: b.width * k + 16, height: b.height * k + 12 }}>
                <div className="b-touch" {...(isQ ? { ...hand(b.id), onPointerDown: (e: PointerEvent) => { if (e.pointerType === 'mouse') down(e, b.id); else dragged.current = false } } : {})} onClick={() => { if (!dragged.current) onPick(b.id) }} />
                <div className={beside ? 'b-tools beside' : 'b-tools'} style={beside ? { left: `calc(100% + ${(wide ? Math.max(0, right - edge(b)) + 16 * k : right) + 4}px)` } : undefined}>
                  {isQ && !beside && <Grip label={t(S.drag).replace('{0}', name(b.id))} hand={hand(b.id)} onKeyDown={e => keys(e, i)} />}
                  <button type="button" className="b-tool" aria-label={`${t(S.edit)}: ${name(b.id)}`} onClick={() => onEdit(b.id)}><Icon name="pencil" className="size-4" />{beside && <span className="b-word">{t(S.edit)}</span>}</button>
                </div>
                {isQ && beside && <div className="b-tools beside" style={{ right: `calc(100% + ${(b.left * k - edge(b)) - 4}px)` }}><Grip label={t(S.drag).replace('{0}', name(b.id))} hand={hand(b.id)} onKeyDown={e => keys(e, i)} /></div>}
              </div>
            )
          })}</div>
        </div>}
      </div>
    </section>
  )
}

const Grip = ({ label, hand, onKeyDown }: { label: string; hand: object; onKeyDown: (e: KeyboardEvent) => void }) =>
  <button type="button" className="b-tool b-grip" aria-label={label} title={t(S.dragHint)} {...hand} onKeyDown={onKeyDown}><Icon name="grip" className="size-4" /></button>
