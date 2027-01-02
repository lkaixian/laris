// The parts of Builder with no screen in them (logic.test.ts). Shapes as in docs/FORMS.md.
import type { Lang, Text } from '../i18n'

export const TYPES = ['short', 'long', 'choice', 'choices', 'date', 'number', 'size', 'product', 'photo'] as const
export type QType = typeof TYPES[number]
export const CHECKS = ['', 'digits', 'email', 'phone', 'link'] as const
export type Check = typeof CHECKS[number]
export const NEEDS = ['either', 'phone', 'email', 'both'] as const
export interface Question { id: string; type: QType; label: string; help: string; required: boolean; options?: string[]; check?: Check; must?: string[]; min?: number | null; max?: number | null; many?: boolean }
export interface Draft { title: string; intro: string; thanks: string; button: string; lang: Lang; accent: string; design: string; show_logo: boolean; to_enquiry: boolean; need: typeof NEEDS[number]; code: string; questions: Question[] }
export interface Summary { id: string; title: string; slug: string; url: string; open: boolean; published: boolean; changed: boolean; answers: number; updated_at: string }
export interface Design { id: string; name: Text; colors: { background: string; text: string; accent: string } }
export interface Form extends Omit<Summary, 'title'> { designs: Design[]; version: number | null; updated_at: string; embed: string; qr_svg: string; draft: Draft; keep_days: number | null; day_max: number | null; plan_max: number | null }
export interface Answer { id: string; at: string; enquiry_id: string | null; name: string | null; version: number | null; party_id?: string | null; customer?: string | null; ask_same?: boolean; items: { id: string; label: string; type: QType; value: string; files?: string[] }[] }
export const MOST = 40

export const hasOptions = (t: QType) => t === 'choice' || t === 'choices'

export function newId(taken: { id: string }[], random = Math.random): string {
  for (;;) {
    const id = random().toString(36).slice(2, 8)
    if (id.length >= 4 && !taken.some(q => q.id === id)) return id
  }
}

export const question = (type: QType, taken: { id: string }[], label = '', options: string[] = []): Question =>
  ({ id: newId(taken), type, label, help: '', required: false, ...(hasOptions(type) ? { options } : {}) })

/** The same list when the move makes no sense. */
export function move<T>(list: T[], from: number, to: number): T[] {
  if (from === to || from < 0 || to < 0 || from >= list.length || to >= list.length) return list
  const out = [...list]
  out.splice(to, 0, ...out.splice(from, 1))
  return out
}

/** Where a dragged thing lands: `mids` are the middles of all of them, `y` the middle of the one in the hand, which was number `from`. */
export const dropAt = (mids: number[], y: number, from: number) => mids.filter((m, i) => i !== from && m < y).length

/** One option per line: up to 30, each up to 100 characters, no empty lines, no doubles. */
export const parseOptions = (text: string): string[] => [...new Set(text.split('\n').map(x => x.trim().slice(0, 100).trim()).filter(Boolean))].slice(0, 30)

/** The first question that publishing would refuse. */
export const crossed = (q: Question) => q.min != null && q.max != null && q.min > q.max
export const unfinished = (d: Draft) => d.questions.find((q, i) => !q.label.trim() || (hasOptions(q.type) && !q.options?.length) || crossed(q) || secondMany(d.questions, i))
/** Only one question may ask how many of each product. */
export const secondMany = (qs: Question[], i: number) => !!qs[i].many && qs.slice(0, i).some(q => q.many)

/** Which question a server error is about, when it says so (an id, "questions.2" counted from 0, or "question 3" counted from 1). */
export function whichQuestion(e: unknown, qs: Question[]): string | undefined {
  const x = e as { message?: string; fields?: { field: string; message: string }[] } | undefined
  const text = [x?.message, ...(x?.fields ?? []).flatMap(f => [f.field, f.message])].join(' ')
  const from0 = /questions[.\[](\d+)/i.exec(text), from1 = /question (\d+)/i.exec(text)
  return qs.find(q => new RegExp(`\\b${q.id}\\b`).test(text))?.id ?? (from0 ? qs[+from0[1]]?.id : from1 ? qs[+from1[1] - 1]?.id : undefined)
}

// ---- undo and redo. Changes with the same key, close together (typing in one box), are one step.
export interface History<T> { past: T[]; now: T; future: T[]; key: string; at: number }
export const start = <T,>(now: T): History<T> => ({ past: [], now, future: [], key: '', at: 0 })
export function change<T>(h: History<T>, now: T, key = '', time = Date.now()): History<T> {
  const join = !!key && key === h.key && time - h.at <= 1500
  return { past: join ? h.past : [...h.past.slice(-99), h.now], now, future: [], key, at: time }
}
export const undo = <T,>(h: History<T>): History<T> => h.past.length ? { past: h.past.slice(0, -1), now: h.past.at(-1)!, future: [h.now, ...h.future], key: '', at: 0 } : h
export const redo = <T,>(h: History<T>): History<T> => h.future.length ? { past: [...h.past, h.now], now: h.future[0], future: h.future.slice(1), key: '', at: 0 } : h

/** Answers of one customer together, where the newest of them stands: one person is one card, also after two customers were joined. */
export function byCustomer(answers: Answer[]): Answer[][] {
  const people = new Map<string, Answer[]>()
  for (const a of answers) { const k = a.party_id || a.id, g = people.get(k); if (g) g.push(a); else people.set(k, [a]) }
  return [...people.values()]
}

// ---- autosave: a moment after the last change, one request at a time. What could not be sent is kept until it can be.
export type SaveState = 'saved' | 'unsaved' | 'saving' | 'failed'
export function autosave<T>(send: (v: T) => Promise<unknown>, wait = 1000) {
  let next: { v: T } | undefined, running: Promise<boolean> | undefined, timer: ReturnType<typeof setTimeout> | undefined
  const subs = new Set<() => void>()
  const tell = (s: SaveState) => { me.state = s; subs.forEach(f => f()) }
  const run = () => running ??= (async () => {
    clearTimeout(timer)
    while (next) {
      const job = next
      tell('saving')
      try { await send(job.v) } catch (e) { me.error = e; tell('failed'); return false }
      if (next === job) next = undefined
    }
    tell('saved')
    return true
  })().finally(() => { running = undefined })
  const me = {
    state: 'saved' as SaveState,
    error: undefined as unknown,
    dirty: () => next !== undefined,
    set(v: T) { next = { v }; clearTimeout(timer); if (!running) tell('unsaved'); timer = setTimeout(() => void run(), wait) },
    /** Send now; true when nothing is left unsaved. */
    async flush() { while (next) if (!await run()) return false; return true },
    stop() { clearTimeout(timer); next = undefined },
    subscribe(f: () => void) { subs.add(f); return () => { subs.delete(f) } },
  }
  return me
}
export type Autosave<T> = ReturnType<typeof autosave<T>>
