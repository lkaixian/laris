// The editor: question types and order on the left, the real page in the middle, settings on the right. Under 1024px: one at a time.
import { useContext, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, api, download } from '../api'
import { Async, msg, useFetch } from '../ui'
import { Icon } from '../icons'
import { ConfirmDialog } from '../kit'
import { useToast } from '../Toast'
import { LANGS, t, useLang } from '../i18n'
import type { Lang, Text } from '../i18n'
import { CHECKS, MOST, NEEDS, TYPES, autosave, change, crossed, hasOptions, move, newId, parseOptions, question, redo, start, undo, unfinished, whichQuestion } from './logic'
import type { Autosave, Check, Design, Draft, Form, History, QType, Question } from './logic'
import { Canvas } from './Canvas'
import type { Live } from './Canvas'
import { Gone, Top, Who, isGone } from './Top'
import { Versions } from './Versions'
import type { IconName } from '../icons'
import { S } from './words'

// The draft, its undo steps and what is not sent yet live here, not in the screen: going to the list and back loses nothing.
interface Entry { meta: Form; h: History<Draft>; save: Autosave<Draft> }
const kept = new Map<string, Entry>()
addEventListener('beforeunload', e => { if ([...kept.values()].some(k => k.save.dirty())) e.preventDefault() })
export const drop = (id: string) => { kept.get(id)?.save.stop(); kept.delete(id) }
export const forgetUnsaved = () => [...kept.keys()].forEach(drop)
export const sendUnsaved = () => kept.forEach(k => { if (k.save.dirty()) void k.save.flush() })
addEventListener('laris:online', sendUnsaved)
function entryFor(f: Form): Entry {
  const old = kept.get(f.id)
  if (old?.save.dirty()) return old
  const entry: Entry = { meta: f, h: start(f.draft), save: autosave<Draft>(async draft => { entry.meta = await api<Form>('PUT', `/forms/${f.id}`, { draft }) }) }
  kept.set(f.id, entry)
  return entry
}

const NAME: Record<QType, Text> = { short: S.short, long: S.long, choice: S.choice, choices: S.choices, date: S.date, number: S.number, size: S.size, product: S.qtProduct, photo: S.photo }
const ICON: Record<QType, IconName> = { short: 'pencil', long: 'menu', choice: 'check', choices: 'tracker', date: 'clock', number: 'gauge', size: 'pipeline', product: 'store', photo: 'camera' }
const NOTE: Partial<Record<QType, Text>> = { product: S.productNote, size: S.sizeNote, photo: S.photoNote }
const narrow = () => matchMedia('(max-width: 1023px)').matches
type Pane = 'list' | 'set' | 'view'
const PANES: [Pane, Text][] = [['list', S.questions], ['set', S.settings], ['view', S.preview]]

export function Editor({ id, settings }: { id: string; settings: boolean }) {
  useLang()
  const s = useFetch<Form>(`/forms/${id}`)
  if (s.data) return <Work first={s.data} settings={settings} />
  return <><Top start={<a className="btn" href="#/">{t(S.forms)}</a>} /><main id="main" className="b-page">{isGone(s.err) ? <Gone /> : <Async s={s}>{null}</Async>}</main></>
}

type Panel = 'part' | 'form' | 'versions'
const PANELS: [Panel, Text][] = [['part', S.edit], ['form', S.formSettings], ['versions', S.versions]]

function Work({ first, settings }: { first: Form; settings: boolean }) {
  const org = useContext(Who)?.org.name ?? 'LARIS'
  const toast = useToast()
  const [entry] = useState(() => entryFor(first))
  const [, setN] = useState(0)
  const redraw = () => setN(n => n + 1)
  const [panel, setPanel] = useState<Panel>(settings ? 'form' : 'part')
  const [sel, setSel] = useState<string | null>('top')  // a question id, 'top', 'contact' or nothing
  const [tab, setTab] = useState<Pane>(settings ? 'set' : 'list')
  const [sharing, setSharing] = useState(false)
  const [busy, setBusy] = useState(false)
  const [said, setSaid] = useState('')
  const [over, setOver] = useState<number>()
  const drag = useRef<number>(undefined)
  const [live, setLive] = useState<Live>()  // a question is being dragged in the form: the list shows where it would be
  const toLabel = useRef(false)
  useEffect(() => {
    const off = entry.save.subscribe(redraw)
    return () => { off(); void entry.save.flush().then(ok => { if (!ok) toast.error(t(S.failed).replace('{0}', msg(entry.save.error))) }) }
  }, [entry])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (toLabel.current) { toLabel.current = false; document.getElementById('b-label')?.focus() } }, [sel, tab])

  const d = entry.h.now, meta = entry.meta, state = entry.save.state
  const gone = state === 'failed' && entry.save.error instanceof ApiError && entry.save.error.status === 404  // deleted on another device while it was open here
  useEffect(() => { if (gone) drop(first.id) }, [gone, first.id])
  const q = d.questions.find(x => x.id === sel)
  const put = (h: History<Draft>) => { if (h === entry.h) return; entry.h = h; entry.save.set(h.now); redraw() }
  const edit = (part: Partial<Draft>, key = '') => put(change(entry.h, { ...entry.h.now, ...part }, key))
  const editQ = (part: Partial<Question>, key = '') => edit({ questions: entry.h.now.questions.map(x => x.id === sel ? { ...x, ...part } : x) }, key && `${sel}.${key}`)
  const editPart = (part: string) => { setSel(part); setPanel('part'); setTab('set'); requestAnimationFrame(() => document.getElementById('b-label')?.focus()) }
  const pick = (part: string | null) => { setSel(part); setPanel('part'); if (narrow()) setTab('set') }
  const insert = (n: Question, at: number) => { edit({ questions: [...d.questions.slice(0, at), n, ...d.questions.slice(at)] }); toLabel.current = true; pick(n.id) }
  const shift = (from: number, to: number) => {
    const next = move(d.questions, from, to)
    if (next === d.questions) return
    const held = document.activeElement as HTMLElement
    edit({ questions: next })
    setSaid(t(S.moved).replace('{0}', String(to + 1)).replace('{1}', String(next.length)))
    requestAnimationFrame(() => held.focus())  // moving a row in the page takes the focus off it
  }
  const remove = () => {
    const i = d.questions.findIndex(x => x.id === sel), rest = d.questions.filter(x => x.id !== sel)
    edit({ questions: rest }); toLabel.current = true; setSel(rest[Math.min(i, rest.length - 1)]?.id ?? null)
  }
  const reload = async () => { entry.meta = await api<Form>('GET', `/forms/${first.id}`); redraw() }
  const publish = async () => {
    if (busy) return
    const bad = unfinished(entry.h.now)
    if (bad) { pick(bad.id); return toast.error(t(!bad.label.trim() ? S.needWords : crossed(bad) ? S.crossed : bad.many ? S.oneMany : S.needOptions)) }
    setBusy(true)
    try {
      if (!await entry.save.flush()) throw entry.save.error
      await api('POST', `/forms/${first.id}/publish`)
      await reload()
      setSharing(true)
    } catch (e) {
      toast.error(msg(e))
      const at = whichQuestion(e, entry.h.now.questions)
      if (at) pick(at)
    } finally { setBusy(false) }
  }
  if (gone) return <><Top start={<a className="btn" href="#/">{t(S.forms)}</a>} /><main id="main" className="b-page"><Gone /></main></>
  const status = state === 'failed' ? t(S.failed).replace('{0}', msg(entry.save.error))
    : [...(meta.published && (meta.changed || state !== 'saved') ? [t(S.changed)] : meta.published ? [t(S.published)] : [t(S.notPublished)]), state === 'saved' ? t(S.savedIn).replace('{0}', org) : t(S[state])].join(' · ')

  return (
    <div className="b-editor">
      <Top start={<><a className="btn gap-1" href="#/" aria-label={t(S.forms)}><Icon name="back" className="size-4" /><span className="b-wide">{t(S.forms)}</span></a>
        <div className="b-name">
          <h1 tabIndex={-1} className="truncate text-md font-semibold">{d.title || t(S.untitled)}</h1>
          <p role="status" className={`truncate text-sm ${state === 'failed' ? 'b-bad' : 'text-muted'}`} title={status}>{status}</p>
        </div></>}>
        {state === 'failed' && <button type="button" className="btn" onClick={() => void entry.save.flush()}>{t(S.retry)}</button>}
        <div className="b-actions">
          <button type="button" className="btn" disabled={!entry.h.past.length} onClick={() => put(undo(entry.h))}>{t(S.undo)}</button>
          <button type="button" className="btn" disabled={!entry.h.future.length} onClick={() => put(redo(entry.h))}>{t(S.redo)}</button>
          <button type="button" className="btn" disabled={!meta.published} onClick={() => setSharing(true)}>{t(S.share)}</button>
          <button type="button" className="tool-quote b-publish" aria-disabled={busy || undefined} onClick={() => void publish()}>{t(busy ? S.publishing : S.publish)}</button>
        </div>
      </Top>
      <div className="b-tabs" role="group" aria-label={t(S.settings)}>{PANES.map(([p, name]) => <button key={p} type="button" aria-pressed={tab === p} onClick={() => setTab(p)}>{t(name)}</button>)}</div>
      <main id="main" className="b-cols">
        <section className="card b-pane" data-shown={tab === 'list'} aria-label={t(S.questions)}>
          <h2 className="b-h">{t(S.add)}</h2>
          <div className="b-add">{TYPES.map(k => <button key={k} type="button" className="btn" disabled={d.questions.length >= MOST} onClick={() => insert(question(k, d.questions), q ? d.questions.indexOf(q) + 1 : d.questions.length)}><Icon name={ICON[k]} className="size-4 shrink-0" /><span>{t(NAME[k])}</span></button>)}</div>
          {d.questions.length >= MOST && <p className="text-sm text-muted">{t(S.full)}</p>}
          <h2 className="b-h mt-4">{t(S.questions)}</h2>
          <button type="button" className="b-item" aria-current={sel === 'top' || undefined} onClick={() => pick('top')}>{t(S.titleAndIntro)}</button>
          {d.to_enquiry && <button type="button" className="b-item" aria-current={sel === 'contact' || undefined} onClick={() => pick('contact')}>{t(S.contact)}</button>}
          {!d.questions.length && <p className="text-sm text-muted">{t(S.noQuestions)}</p>}
          <ol className="b-questions">{(live ? move(d.questions, live.from, live.to) : d.questions).map((x, i) => {
            const name = x.label || t(S.noLabel)
            return (
              <li key={x.id} draggable data-over={over === i || undefined} data-live={live?.to === i || undefined}
                onDragStart={e => { drag.current = i; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', x.id) }}
                onDragOver={e => { if (drag.current !== undefined) { e.preventDefault(); setOver(i) } }}
                onDrop={e => { e.preventDefault(); if (drag.current !== undefined) shift(drag.current, i) }}
                onDragEnd={() => { drag.current = undefined; setOver(undefined) }}>
                <button type="button" className="b-item" aria-current={sel === x.id || undefined} onClick={() => pick(x.id)}
                  onKeyDown={e => { const step = e.altKey ? (e.key === 'ArrowUp' ? -1 : e.key === 'ArrowDown' ? 1 : 0) : 0; if (step) { e.preventDefault(); shift(i, i + step) } }}>
                  <span className="flex items-center gap-1.5 text-xs text-muted"><Icon name={ICON[x.type]} className="size-3.5" />{t(NAME[x.type])}</span><span className="truncate">{name}</span>
                </button>
                <button type="button" className="b-move" aria-label={t(S.up).replace('{0}', name)} aria-disabled={!i || undefined} onClick={() => shift(i, i - 1)}><Icon name="down" className="size-4 rotate-180" /></button>
                <button type="button" className="b-move" aria-label={t(S.down).replace('{0}', name)} aria-disabled={i === d.questions.length - 1 || undefined} onClick={() => shift(i, i + 1)}><Icon name="down" className="size-4" /></button>
              </li>
            )
          })}</ol>
          {d.questions.length > 1 && <p className="text-xs text-muted">{t(S.moveHint)}</p>}
          <p className="sr-only" role="status">{said}</p>
        </section>
        <Canvas draft={d} sel={sel} onPick={pick} onEdit={editPart} onMove={shift} onLive={setLive} shown={tab === 'view'} />
        <section className="card b-pane b-set" data-shown={tab === 'set'} aria-label={t(S.settings)}>
          <div className="seg b-panels" role="group" aria-label={t(S.settings)}>{PANELS.map(([p, name]) => <button key={p} type="button" className={`seg-btn ${panel === p ? 'on' : ''}`} aria-pressed={panel === p} onClick={() => setPanel(p)}>{t(name)}</button>)}</div>
          {panel === 'versions' ? <Versions id={first.id} stamp={meta.updated_at} flush={() => entry.save.flush()} take={draft => put(change(entry.h, draft))} />
            : panel === 'form' ? <><FormSettings d={d} edit={edit} designs={meta.designs} /><AsFile f={meta} /><Rules key={`${meta.keep_days}.${meta.day_max}`} f={meta} saved={f => { entry.meta = f; redraw() }} /></>
            : q ? <QuestionSettings key={q.id} q={q} edit={editQ} code={<Code d={d} edit={edit} />} remove={remove} duplicate={d.questions.length < MOST ? () => insert({ ...q, id: newId(d.questions), ...(q.options ? { options: [...q.options] } : {}) }, d.questions.indexOf(q) + 1) : undefined} />
            : sel === 'contact' && d.to_enquiry ? <ContactSettings d={d} edit={edit} /> : <TopSettings d={d} edit={edit} />}
        </section>
      </main>
      {sharing && <Share entry={entry} reload={reload} onClose={() => setSharing(false)} />}
    </div>
  )
}

const Field = ({ label, note, children }: { label: string; note?: string; children: ReactNode }) =>
  <label className="grid gap-1 text-sm"><span className="font-semibold">{label}</span>{children}{note && <span className="text-muted">{note}</span>}</label>
const Tick = ({ on, set, children }: { on: boolean; set: (v: boolean) => void; children: ReactNode }) =>
  <label className="flex min-h-11 items-center gap-2 text-sm font-semibold"><input type="checkbox" className="size-5 shrink-0 accent-(--accent)" checked={on} onChange={e => set(e.target.checked)} />{children}</label>

/** The words around the questions. */
function TopSettings({ d, edit }: { d: Draft; edit: (part: Partial<Draft>, key?: string) => void }) {
  return <>
    <h2 className="b-h">{t(S.titleAndIntro)}</h2>
    <Field label={t(S.title)}><input id="b-label" className="input" value={d.title} maxLength={120} onChange={e => edit({ title: e.target.value }, 'title')} /></Field>
    <Field label={t(S.intro)}><textarea className="input py-2" rows={3} maxLength={1000} value={d.intro} onChange={e => edit({ intro: e.target.value }, 'intro')} /></Field>
    <Field label={t(S.button)} note={t(S.usual)}><input className="input" maxLength={40} value={d.button} onChange={e => edit({ button: e.target.value }, 'button')} /></Field>
    <Field label={t(S.thanks)} note={t(S.usual)}><textarea className="input py-2" rows={3} maxLength={1000} value={d.thanks} onChange={e => edit({ thanks: e.target.value }, 'thanks')} /></Field>
  </>
}

const Code = ({ d, edit }: { d: Draft; edit: (part: Partial<Draft>, key?: string) => void }) =>
  <Field label={t(S.code)} note={t(S.codeNote)}><span className="flex items-center gap-2"><b aria-hidden="true">+</b><input className="input w-24" inputMode="numeric" maxLength={4} placeholder="60" value={d.code} onChange={e => edit({ code: e.target.value.replace(/[^0-9]/g, '') }, 'code')} /></span></Field>

const NEED: Record<typeof NEEDS[number], Text> = { either: S.needEither, phone: S.needPhone, email: S.needEmail, both: S.needBoth }
function ContactSettings({ d, edit }: { d: Draft; edit: (part: Partial<Draft>, key?: string) => void }) {
  return <>
    <h2 className="b-h">{t(S.contact)}</h2>
    <Field label={t(S.need)} note={t(S.needNote)}><select id="b-label" className="input" value={d.need} onChange={e => edit({ need: e.target.value as Draft['need'] })}>{NEEDS.map(x => <option key={x} value={x}>{t(NEED[x])}</option>)}</select></Field>
    <Code d={d} edit={edit} />
  </>
}

function FormSettings({ d, edit, designs }: { designs: Design[]; d: Draft; edit: (part: Partial<Draft>, key?: string) => void }) {
  return <>
    <Field label={t(S.formLang)}><select className="input" value={d.lang} onChange={e => edit({ lang: e.target.value as Lang })}>{LANGS.map(([v, name]) => <option key={v} value={v}>{name}</option>)}</select></Field>
    <div role="group" aria-label={t(S.design)} className="grid gap-2"><span className="text-sm font-semibold">{t(S.design)}</span>
      <div className="b-designs">{[{ id: '', name: S.plain, colors: { background: '#ffffff', text: '#111111', accent: d.design ? '#0b6b4a' : d.accent } }, { id: 'shop', name: S.shopLook, colors: null }, ...designs].map(x =>
        <button key={x.id} type="button" aria-pressed={d.design === x.id} onClick={() => edit({ design: x.id, ...(x.colors ? { accent: x.colors.accent } : {}) })}>
          {x.colors ? <span aria-hidden="true" className="b-sw" style={{ background: x.colors.background, color: x.colors.text }}>Aa<i style={{ background: x.colors.accent }} /></span> : <span aria-hidden="true" className="b-sw"><Icon name="store" /></span>}
          {t(x.name)}
        </button>)}</div>
      {d.design === 'shop' && <p className="text-sm text-muted">{t(S.shopLookP)}</p>}
    </div>
    {d.design !== 'shop' && <Field label={t(S.accent)}><input type="color" className="input h-11 w-24 p-1" value={d.accent} onChange={e => edit({ accent: e.target.value }, 'accent')} /></Field>}
    <Tick on={d.show_logo} set={v => edit({ show_logo: v })}>{t(S.logo)}</Tick>
    <div><Tick on={d.to_enquiry} set={v => edit({ to_enquiry: v })}>{t(S.enquiry)}</Tick><p className="text-sm text-muted">{t(d.to_enquiry ? S.enquiryOn : S.enquiryOff)}</p></div>
  </>
}

/** The saved draft as a file, without any answer. */
function AsFile({ f }: { f: Form }) {
  const toast = useToast()
  return <div className="grid gap-2 border-t border-line pt-4">
    <h2 className="b-h">{t(S.fileH)}</h2>
    <p className="text-sm text-muted">{t(S.fileSays)}</p>
    <div className="flex flex-wrap gap-2">{([['xlsx', 'Excel'], ['json', 'JSON'], ['yaml', 'YAML']] as const).map(([kind, name]) =>
      <button key={kind} type="button" className="btn" onClick={() => void download(`/forms/${f.id}/file?format=${kind}`, `${f.draft.title || 'form'}.${kind}`).catch(e => toast.error(msg(e)))}>{name}</button>)}</div>
  </div>
}

/** How long answers stay and how many a day may come. Not part of the draft: it counts at once, and undo does not touch it. */
function Rules({ f, saved }: { f: Form; saved: (f: Form) => void }) {
  const toast = useToast()
  const [keep, setKeep] = useState(String(f.keep_days ?? '')), [day, setDay] = useState(String(f.day_max ?? ''))
  const [busy, setBusy] = useState(false), [ask, setAsk] = useState(false)
  const keep_days = keep ? Number(keep) : null, day_max = day ? Number(day) : null
  const send = async () => {
    setAsk(false); setBusy(true)
    try { saved(await api<Form>('PUT', `/forms/${f.id}/rules`, { keep_days, day_max })); toast(t(S.saved)) } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  return (
    <form className="grid gap-3 border-t border-line pt-4" onSubmit={e => { e.preventDefault(); if (busy) return; if (keep_days && keep_days < (f.keep_days ?? Infinity)) setAsk(true); else void send() }}>
      <h2 className="b-h">{t(S.rulesH)}</h2>
      <p className="text-sm text-muted">{t(S.rulesP)}</p>
      <Field label={t(S.keep)} note={t(S.keepNote)}><input className="input" type="number" inputMode="numeric" min={1} max={3650} step={1} value={keep} onChange={e => setKeep(e.target.value)} /></Field>
      <Field label={t(S.dayMax)} note={f.plan_max === null ? t(S.dayMaxFree) : t(S.dayMaxPlan).replace('{0}', String(f.plan_max))}><input className="input" type="number" inputMode="numeric" min={1} max={f.plan_max ?? 1000000} step={1} value={day} onChange={e => setDay(e.target.value)} /></Field>
      <div><button className="btn" disabled={busy || (keep_days === f.keep_days && day_max === f.day_max)}>{t(S.rulesSave)}</button></div>
      <ConfirmDialog open={ask} danger title={t(S.keepH).replace('{0}', keep)} body={t(S.keepP)} confirmLabel={t(S.rulesSave)} onCancel={() => setAsk(false)} onConfirm={() => void send()} />
    </form>
  )
}

const CHECK: Record<Check, Text> = { '': S.anyText, digits: S.onlyDigits, email: S.isEmail, phone: S.isPhone, link: S.isLink }
function QuestionSettings({ q, edit, code, remove, duplicate }: { q: Question; code: ReactNode; edit: (part: Partial<Question>, key?: string) => void; remove: () => void; duplicate?: () => void }) {
  const note = NOTE[q.type]
  return <>
    <h2 className="b-h">{t(NAME[q.type])}</h2>
    {note && <p className="text-sm text-muted">{t(note)}</p>}
    <Field label={t(S.label)}><textarea id="b-label" className="input py-2" rows={2} maxLength={200} value={q.label} onChange={e => edit({ label: e.target.value.replace(/\n/g, ' ') }, 'label')} /></Field>
    <Field label={t(S.help)}><textarea className="input py-2" rows={2} maxLength={300} value={q.help} onChange={e => edit({ help: e.target.value }, 'help')} /></Field>
    <Tick on={q.required} set={v => edit({ required: v })}>{t(S.required)}</Tick>
    {q.type === 'product' && <div><Tick on={!!q.many} set={v => edit({ many: v })}>{t(S.many)}</Tick><p className="text-sm text-muted">{t(S.manyNote)}</p></div>}
    {hasOptions(q.type) && <Options label={t(S.options)} note={t(S.optionsNote)} value={q.options ?? []} onChange={options => edit({ options }, 'options')} />}
    {q.type === 'short' && <Field label={t(S.check)}><select className="input" value={q.check ?? ''} onChange={e => edit({ check: e.target.value as Check })}>{CHECKS.map(x => <option key={x} value={x}>{t(CHECK[x])}</option>)}</select></Field>}
    {q.check === 'phone' && code}
    {(q.type === 'long' || q.type === 'short' && q.check !== 'phone') && <Options key={q.check} rows={3} label={t(q.check === 'email' ? S.mustEnd : S.must)} note={t(q.check === 'email' ? S.mustEndNote : S.mustNote)} value={q.must ?? []}
      onChange={must => edit({ must: must.slice(0, 20).map(x => x.slice(0, 50)) }, 'must')} />}
    {q.type === 'number' && <div className="grid grid-cols-2 gap-3">{(['min', 'max'] as const).map(k => <Field key={k} label={t(k === 'min' ? S.least : S.most)}><input className="input" type="number" step="any" value={q[k] ?? ''}
      onChange={e => edit({ [k]: e.target.value === '' ? null : Number(e.target.value) }, k)} /></Field>)}</div>}
    {crossed(q) && <p role="alert" className="text-sm text-warn">{t(S.crossed)}</p>}
    <div className="flex flex-wrap gap-2">
      {duplicate && <button type="button" className="btn" onClick={duplicate}>{t(S.dup)}</button>}
      <button type="button" className="btn btn-danger" onClick={remove}>{t(S.delQ)}</button>
    </div>
  </>
}

/** What is typed stays as typed (an empty new line too); the draft gets the clean list. */
function Options({ label, note, rows = 6, value, onChange }: { label: string; note: string; rows?: number; value: string[]; onChange: (v: string[]) => void }) {
  const same = (a: string[], b: string[]) => JSON.stringify(a) === JSON.stringify(b)
  const [text, setText] = useState(() => value.join('\n'))
  const [seen, setSeen] = useState(value)
  if (seen !== value) { setSeen(value); if (!same(parseOptions(text), value)) setText(value.join('\n')) }  // undo and redo change it from outside
  return <Field label={label} note={note}><textarea className="input py-2" rows={rows} value={text}
    onChange={e => { setText(e.target.value); const next = parseOptions(e.target.value); if (!same(next, value)) onChange(next) }} /></Field>
}

function Share({ entry, reload, onClose }: { entry: Entry; reload: () => Promise<void>; onClose: () => void }) {
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const f = entry.meta
  const qr = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(f.qr_svg)
  // toasts are behind a modal dialog, so what happened is said in the dialog itself
  const copy = (text: string) => void Promise.resolve().then(() => navigator.clipboard.writeText(text)).then(() => setNote(t(S.copied)), () => setNote(t(S.copyFail).replace('{0}', text)))
  const turn = async (open: boolean) => {
    setBusy(true); setNote('')
    try { await api('POST', `/forms/${f.id}/open`, { open }); await reload() } catch (e) { setNote(msg(e)) } finally { setBusy(false) }
  }
  return (
    <dialog ref={d => { if (d && !d.open) d.showModal() }} className="b-dialog" aria-labelledby="sh-h" onClose={onClose}>
      <h2 id="sh-h" className="text-lg font-semibold">{t(S.share)}</h2>
      <p className="text-sm text-muted">{t(f.changed ? S.changed : S.nowLive)}</p>
      <label className="flex min-h-11 items-center gap-2 font-semibold"><input type="checkbox" role="switch" className="size-5 accent-(--accent)" checked={f.open} disabled={busy} onChange={e => void turn(e.target.checked)} />{t(S.takes)}</label>
      <Field label={t(S.address)}><input className="input" readOnly value={f.url} onFocus={e => e.target.select()} /></Field>
      <div className="flex flex-wrap gap-2"><button type="button" className="btn" onClick={() => copy(f.url)}>{t(S.copy)}</button>
        <a className="btn" href={`https://wa.me/?text=${encodeURIComponent(`${entry.h.now.title || t(S.untitled)}\n${f.url}`)}`} target="_blank" rel="noreferrer">{t(S.whatsapp)}</a></div>
      <img src={qr} alt={t(S.qr)} width={180} height={180} className="bg-white" />
      <div><a className="link" href={qr} download={`form-${f.slug}-qr.svg`}>{t(S.qrGet)}</a></div>
      <Field label={t(S.embed)}><textarea className="input py-2 font-mono" rows={3} readOnly value={f.embed} onFocus={e => e.target.select()} /></Field>
      <div><button type="button" className="btn" onClick={() => copy(f.embed)}>{t(S.copy)}</button></div>
      <p role="status" className="min-h-5 break-all text-sm">{note}</p>
      <form method="dialog" className="flex justify-end"><button className="btn btn-primary">{t(S.close)}</button></form>
    </dialog>
  )
}
