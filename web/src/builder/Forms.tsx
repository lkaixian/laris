// The list of forms, and the ready ones a new form can start from.
import { useContext, useState } from 'react'
import { api } from '../api'
import { Async, EmptyState, msg, useFetch } from '../ui'
import { ConfirmDialog, MoreMenu } from '../kit'
import { useToast } from '../Toast'
import { getLang, locale, t, useLang } from '../i18n'
import type { Lang, Text } from '../i18n'
import { tz } from '../zone'
import { question } from './logic'
import type { Draft, Form, QType, Question, Summary } from './logic'
import { drop } from './unsaved'
import { Top, Who } from './Top'
import { Icon } from '../icons'
import type { IconName } from '../icons'
import { S } from './words'

export const when = (iso: string) => new Date(iso).toLocaleString(locale(), { timeZone: tz(), dateStyle: 'medium', timeStyle: 'short' })
export function useCopy() {
  const toast = useToast()
  return (text: string) => Promise.resolve().then(() => navigator.clipboard.writeText(text)).then(() => toast(t(S.copied)), () => toast.error(t(S.copyFail).replace('{0}', text)))
}

// The ready ones are only drafts, written in the language the owner is reading now.
type Ready = [QType, Text, boolean?, Text[]?, Partial<Question>?]
export const READY: { name: Text; says: Text; icon: IconName; to_enquiry: boolean; questions: Ready[] }[] = [
  { name: S.blank, says: S.blankP, icon: 'plus', to_enquiry: true, questions: [] },
  { name: S.shopOrder, says: S.shopOrderP, icon: 'store', to_enquiry: true, questions: [['product', S.qWant, true, , { many: true }], ['date', S.qWhen], ['long', S.qNotes]] },
  { name: S.order, says: S.orderP, icon: 'quote', to_enquiry: true, questions: [['product', S.qProduct, true], ['number', S.qQty, true], ['size', S.qSize], ['date', S.qWhen], ['photo', S.qPhoto], ['long', S.qNotes]] },
  { name: S.appointment, says: S.appointmentP, icon: 'clock', to_enquiry: true, questions: [['short', S.qAbout, true], ['date', S.qDay, true], ['choice', S.qHalf, false, [S.morning, S.afternoon]], ['long', S.qNotes]] },
  { name: S.measure, says: S.measureP, icon: 'pipeline', to_enquiry: true, questions: [['long', S.qWhere, true], ['short', S.qAbout], ['date', S.qDay, true], ['choice', S.qHalf, false, [S.morning, S.afternoon]], ['size', S.qAboutSize], ['photo', S.qPlace], ['long', S.qNotes]] },
  { name: S.artwork, says: S.artworkP, icon: 'check', to_enquiry: true, questions: [['short', S.qOrderNo, true], ['choice', S.qApprove, true, [S.approveYes, S.approveNo]], ['long', S.qChange], ['photo', S.qShow]] },
  { name: S.feedback, says: S.feedbackP, icon: 'ask', to_enquiry: false, questions: [['choice', S.qHow, true, [S.veryGood, S.good, S.notGood]], ['long', S.qWell], ['long', S.qBetter]] },
]
function draftFrom(r: typeof READY[number], lang: Lang): Draft {
  const questions: Question[] = []
  for (const [type, label, required, options, more] of r.questions) questions.push({ ...question(type, questions, t(label), options?.map(o => t(o))), required: !!required, ...more })
  return { title: r.questions.length ? t(r.name) : '', intro: '', thanks: '', button: '', lang, accent: '#0b6b4a', design: '', show_logo: true, need: 'either', code: '60', to_enquiry: r.to_enquiry, questions }
}

/** Makes a form from a ready-made one and opens it. */
export function useMake() {
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  const make = async (r: typeof READY[number]) => {
    if (busy) return
    setBusy(true)
    try { location.hash = `#/form/${(await api<Form>('POST', '/forms', { draft: draftFrom(r, getLang()) })).id}` }
    catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  return { busy, make: (r: typeof READY[number]) => void make(r) }
}

export const Badges = ({ f }: { f: Summary }) => <span className="flex flex-wrap items-center gap-2"><span className="badge">{t(!f.published ? S.notPublished : f.open ? S.isOpen : S.isClosed)}</span>
  {f.published && f.changed && <span className="badge badge-warn">{t(S.changed)}</span>}<span className="text-sm text-muted">{t(S.lastChange).replace('{0}', when(f.updated_at))}</span></span>

/** What a new form can start from: each shows the questions it brings. */
function Gallery({ made }: { made: () => void }) {
  const toast = useToast()
  const { busy, make } = useMake()
  const [reading, setReading] = useState(false)
  const takeIn = async (file: File) => {
    if (reading) return
    setReading(true)
    const body = new FormData()
    body.append('file', file)
    try {
      const { forms: got } = await api<{ forms: { id: string }[] }>('POST', '/forms/import', body)
      if (got.length === 1) location.hash = `#/form/${got[0].id}`
      else { toast(t(S.fileMade).replace('{0}', String(got.length))); made() }
    } catch (e) { toast.error(msg(e)) } finally { setReading(false) }
  }
  const [blank, ...ready] = READY
  return <>
    <div className="grid gap-2">
      <div className="b-two">
        <button type="button" className="card b-pick" aria-disabled={busy || undefined} onClick={() => make(blank)}><Icon name="plus" className="size-5 shrink-0" /><span><b>{t(blank.name)}</b><small>{t(blank.says)}</small></span></button>
        <label className="card b-pick b-file"><input type="file" accept=".json,.yaml,.yml,.xlsx" className="sr-only" disabled={reading} onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) void takeIn(f) }} />
          <Icon name="upload" className="size-5 shrink-0" /><span><b>{t(S.fileIn)}</b><small>{t(S.fileInP)}</small></span></label>
      </div>
      <p className="text-sm text-muted">{t(S.fileHow)} <a className="link" href="/#/developers/form-files" target="_blank" rel="noopener">{t(S.fileHowL)}</a></p>
    </div>
    <section className="grid gap-3" aria-labelledby="rd-h"><h2 id="rd-h" className="text-lg font-semibold">{t(S.ready)}</h2>
      <div className="b-tiles">{ready.map(r => (
        <button key={r.name.en} type="button" className="card b-tile" aria-disabled={busy || undefined} onClick={() => make(r)}>
          <span className="b-tile-name"><Icon name={r.icon} className="size-5 shrink-0" /><b>{t(r.name)}</b></span><small>{t(r.says)}</small>
          <span className="b-tile-qs">{r.questions.slice(0, 4).map(([, label], i) => <span key={i}>{t(label)}</span>)}{r.questions.length > 4 && <span>+{r.questions.length - 4}</span>}</span>
        </button>
      ))}</div>
    </section>
  </>
}

/** `fresh` is the page where a new form starts; without forms the list shows it too. */
export function Forms({ owner, fresh }: { owner: boolean; fresh?: boolean }) {
  useLang()
  const toast = useToast()
  const copy = useCopy()
  const me = useContext(Who)
  const s = useFetch<{ forms: Summary[] }>('/forms')
  const [doomed, setDoomed] = useState<Summary>()
  const forms = s.data?.forms ?? []
  const made = () => { location.hash = '#/forms'; s.reload() }
  const remove = async (f: Summary) => {
    setDoomed(undefined)
    try { await api('DELETE', `/forms/${f.id}`); drop(f.id); s.reload() } catch (e) { toast.error(msg(e)) }
  }
  if (fresh && owner) return <><Top at="forms" /><main id="main" className="b-page">
    <div className="grid justify-items-start gap-1"><a className="b-up" href="#/forms"><Icon name="back" className="size-4" />{t(S.yourForms)}</a><h1 tabIndex={-1} className="text-2xl font-semibold">{t(S.newForm)}</h1><p className="text-muted">{t(S.newFormP)}</p></div>
    <Gallery made={made} /></main></>
  return <>
    <Top at="forms" />
    <main id="main" className="b-page">
      <div className="b-head"><div><h1 tabIndex={-1} className="text-2xl font-semibold">{t(S.yourForms)}</h1><p className="text-muted">{t(owner ? S.formsP : S.ownerOnly)}{owner && ` ${t(S.savedWhere).replace('{0}', me?.org.name ?? 'LARIS')}`}</p></div>
        {owner && forms.length > 0 && <a className="btn btn-primary gap-2" href="#/forms/new"><Icon name="plus" className="size-4" />{t(S.newForm)}</a>}</div>
      <Async s={s}>
        {forms.length ? <ul className="card b-lines">{forms.map(f => {
          const name = f.title || t(S.untitled)
          return (
            <li key={f.id}>
              <div className="min-w-0"><h2><a className="b-main-link" href={`#/form/${f.id}${owner ? '' : '/answers'}`}>{name}</a></h2><Badges f={f} /></div>
              <a className="b-count" href={`#/form/${f.id}/answers`} aria-label={`${name}, ${t(S.answersN).replace('{0}', String(f.answers))}`}><b>{f.answers}</b>{t(S.answers)}</a>
              <div className="b-row-acts">
                {owner && <a className="btn gap-2" href={`#/form/${f.id}`} aria-label={`${t(S.edit)}: ${name}`}><Icon name="pencil" className="size-4" />{t(S.edit)}</a>}
                {f.published && <button type="button" className="btn b-wide" aria-label={`${t(S.copyLink)}: ${name}`} onClick={() => void copy(f.url)}>{t(S.copyLink)}</button>}
                {(owner || f.published) && <MoreMenu>
                  {f.published && <button type="button" data-close className="sidelink b-slim w-full text-left" onClick={() => void copy(f.url)}>{t(S.copyLink)}</button>}
                  {f.published && <a className="sidelink" href={f.url} target="_blank" rel="noreferrer">{t(S.openForm)}</a>}
                  {owner && <a className="sidelink" href={`#/form/${f.id}/settings`}>{t(S.formSettings)}</a>}
                  {owner && <button type="button" data-close className="sidelink w-full text-left text-warn" onClick={() => setDoomed(f)}>{t(S.del)}</button>}</MoreMenu>}
              </div>
            </li>
          )
        })}</ul> : owner ? <p className="text-md">{t(S.noForms)} {t(S.noFormsHint)}</p> : <EmptyState title={t(S.noForms)} />}
      </Async>
      {owner && s.data && !forms.length && <Gallery made={made} />}
      <section aria-labelledby="ln-h">
        <h2 id="ln-h" className="b-h">{t(S.linked).replace('{0}', me?.org.name ?? 'LARIS')}</h2>
        <ul className="b-links">{([['store', S.linkShop, '/#/online-shop'], ['inbox', S.linkInbox, '/#/inbox'], ['contacts', S.linkCustomers, '/#/customers']] as const).map(([icon, says, href]) =>
          <li key={href}><a href={href}><Icon name={icon} className="size-5 shrink-0" /><span>{t(says)}</span></a></li>)}</ul>
      </section>
    </main>
    <ConfirmDialog open={!!doomed} danger title={t(S.delFormH)} confirmLabel={t(S.del)} onCancel={() => setDoomed(undefined)} onConfirm={() => doomed && void remove(doomed)}
      body={doomed && t(S.delFormP).replace('{0}', doomed.title || t(S.untitled)).replace('{1}', String(doomed.answers))} />
  </>
}
