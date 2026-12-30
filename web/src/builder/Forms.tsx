// The list of forms, and the ready ones a new form can start from.
import { useState } from 'react'
import { api } from '../api'
import { Async, EmptyState, msg, useFetch } from '../ui'
import { ConfirmDialog } from '../kit'
import { useToast } from '../Toast'
import { LANGS, getLang, locale, setLang, t, useLang } from '../i18n'
import type { Lang, Text } from '../i18n'
import { tz } from '../zone'
import { question } from './logic'
import type { Draft, Form, QType, Question, Summary } from './logic'
import { drop } from './Editor'
import { S } from './words'

export const when = (iso: string) => new Date(iso).toLocaleString(locale(), { timeZone: tz(), dateStyle: 'medium', timeStyle: 'short' })
export function useCopy() {
  const toast = useToast()
  return (text: string) => Promise.resolve().then(() => navigator.clipboard.writeText(text)).then(() => toast(t(S.copied)), () => toast.error(t(S.copyFail).replace('{0}', text)))
}

// The ready ones are only drafts, written in the language the owner is reading now.
type Ready = [QType, Text, boolean?, Text[]?]
const READY: { name: Text; to_enquiry: boolean; questions: Ready[] }[] = [
  { name: S.blank, to_enquiry: true, questions: [] },
  { name: S.order, to_enquiry: true, questions: [['product', S.qProduct, true], ['number', S.qQty, true], ['size', S.qSize], ['date', S.qWhen], ['photo', S.qPhoto], ['long', S.qNotes]] },
  { name: S.appointment, to_enquiry: true, questions: [['short', S.qAbout, true], ['date', S.qDay, true], ['choice', S.qHalf, false, [S.morning, S.afternoon]], ['long', S.qNotes]] },
  { name: S.feedback, to_enquiry: false, questions: [['choice', S.qHow, true, [S.veryGood, S.good, S.notGood]], ['long', S.qWell], ['long', S.qBetter]] },
]
function draftFrom(r: typeof READY[number], lang: Lang): Draft {
  const questions: Question[] = []
  for (const [type, label, required, options] of r.questions) questions.push({ ...question(type, questions, t(label), options?.map(o => t(o))), required: !!required })
  return { title: r.questions.length ? t(r.name) : '', intro: '', thanks: '', button: '', lang, accent: '#0b6b4a', show_logo: true, to_enquiry: r.to_enquiry, questions }
}

export function Forms({ owner }: { owner: boolean }) {
  useLang()
  const toast = useToast()
  const copy = useCopy()
  const s = useFetch<{ forms: Summary[] }>('/forms')
  const [picking, setPicking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [doomed, setDoomed] = useState<Summary>()
  const forms = s.data?.forms ?? []
  const make = async (r: typeof READY[number]) => {
    if (busy) return
    setBusy(true)
    try { location.hash = `#/form/${(await api<Form>('POST', '/forms', { draft: draftFrom(r, getLang()) })).id}` }
    catch (e) { setPicking(false); toast.error(msg(e)) } finally { setBusy(false) }
  }
  const remove = async (f: Summary) => {
    setDoomed(undefined)
    try { await api('DELETE', `/forms/${f.id}`); drop(f.id); s.reload() } catch (e) { toast.error(msg(e)) }
  }
  const newButton = <button type="button" className="btn btn-primary" onClick={() => setPicking(true)}>{t(S.newForm)}</button>
  return <>
    <header className="b-bar">
      <strong className="text-md">{t(S.product)}</strong>
      <span className="flex-1" />
      <select className="input" aria-label={t(S.language)} value={getLang()} onChange={e => { const l = e.target.value as Lang; setLang(l); void api('PUT', '/me/language', { language: l }).catch(() => undefined) }}>
        {LANGS.map(([v, name]) => <option key={v} value={v}>{name}</option>)}
      </select>
      <a className="btn btn-quiet" href="/#/home">{t(S.backLaris)}</a>
    </header>
    <main id="main" className="b-page">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 tabIndex={-1} className="text-2xl font-semibold">{t(S.forms)}</h1>
        {owner && newButton}
      </div>
      {!owner && <p className="text-muted">{t(S.ownerOnly)}</p>}
      <Async s={s}>
        {forms.length ? <ul className="b-list">{forms.map(f => {
          const name = f.title || t(S.untitled)
          return (
            <li key={f.id}>
              <div className="min-w-0">
                <h2 className="text-md font-semibold break-words"><a className="hover:underline" href={`#/form/${f.id}${owner ? '' : '/answers'}`}>{name}</a></h2>
                <p className="text-sm text-muted">{[t(!f.published ? S.notPublished : f.open ? S.isOpen : S.isClosed), ...(f.published && f.changed ? [t(S.changed)] : []),
                  t(S.answersN).replace('{0}', String(f.answers)), t(S.lastChange).replace('{0}', when(f.updated_at))].join(' · ')}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <a className="btn" href={`#/form/${f.id}/answers`}>{t(S.answers)}</a>
                {f.published && <button type="button" className="btn" onClick={() => void copy(f.url)}>{t(S.copyLink)}</button>}
                {f.published && <a className="btn" href={f.url} target="_blank" rel="noreferrer">{t(S.openForm)}</a>}
                {owner && <button type="button" className="btn btn-quiet text-warn" aria-label={`${t(S.del)}: ${name}`} onClick={() => setDoomed(f)}>{t(S.del)}</button>}
              </div>
            </li>
          )
        })}</ul> : <EmptyState title={t(S.noForms)} hint={owner ? t(S.noFormsHint) : undefined} action={owner ? { label: t(S.newForm), onClick: () => setPicking(true) } : undefined} />}
      </Async>
    </main>
    {picking && <dialog ref={d => { if (d && !d.open) d.showModal() }} className="b-dialog" aria-labelledby="nf-h" onClose={() => setPicking(false)}>
      <h2 id="nf-h" className="text-lg font-semibold">{t(S.newForm)}</h2>
      <p className="text-muted">{t(S.startFrom)}</p>
      <div className="grid gap-2">{READY.map(r => <button key={r.name.en} type="button" className="btn justify-start" aria-disabled={busy || undefined} onClick={() => void make(r)}>{t(r.name)}</button>)}</div>
      <form method="dialog" className="flex justify-end"><button className="btn btn-quiet">{t(S.close)}</button></form>
    </dialog>}
    <ConfirmDialog open={!!doomed} danger title={t(S.delFormH)} confirmLabel={t(S.del)} onCancel={() => setDoomed(undefined)} onConfirm={() => doomed && void remove(doomed)}
      body={doomed && t(S.delFormP).replace('{0}', doomed.title || t(S.untitled)).replace('{1}', String(doomed.answers))} />
  </>
}
