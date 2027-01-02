// The list of forms, and the ready ones a new form can start from.
import { useContext, useState } from 'react'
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
const READY: { name: Text; says: Text; icon: IconName; to_enquiry: boolean; questions: Ready[] }[] = [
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

export function Forms({ owner }: { owner: boolean }) {
  useLang()
  const toast = useToast()
  const copy = useCopy()
  const me = useContext(Who)
  const s = useFetch<{ forms: Summary[] }>('/forms')
  const [busy, setBusy] = useState(false)
  const [doomed, setDoomed] = useState<Summary>()
  const forms = s.data?.forms ?? []
  const make = async (draft: Draft) => {
    if (busy) return
    setBusy(true)
    try { location.hash = `#/form/${(await api<Form>('POST', '/forms', { draft })).id}` }
    catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  const takeIn = async (file: File) => {
    if (busy) return
    setBusy(true)
    const body = new FormData()
    body.append('file', file)
    try {
      const { forms: made } = await api<{ forms: { id: string }[] }>('POST', '/forms/import', body)
      if (made.length === 1) location.hash = `#/form/${made[0].id}`
      else { toast(t(S.fileMade).replace('{0}', String(made.length))); s.reload() }
    } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  const remove = async (f: Summary) => {
    setDoomed(undefined)
    try { await api('DELETE', `/forms/${f.id}`); drop(f.id); s.reload() } catch (e) { toast.error(msg(e)) }
  }
  return <>
    <Top>
      <select className="input b-lang" aria-label={t(S.language)} value={getLang()} onChange={e => { const l = e.target.value as Lang; setLang(l); void api('PUT', '/me/language', { language: l }).catch(() => undefined) }}>
        {LANGS.map(([v, name]) => <option key={v} value={v}>{name}</option>)}
      </select>
      <a className="btn b-wide" href="/#/home">{t(S.backLaris)}</a>
    </Top>
    <main id="main" className="b-page">
      <div><h1 tabIndex={-1} className="text-2xl font-semibold">{t(S.forms)}</h1><p className="text-muted">{t(owner ? S.formsP : S.ownerOnly)}{owner && <><br />{t(S.savedWhere).replace('{0}', me?.org.name ?? 'LARIS')}</>}</p></div>
      {owner && <section className="grid gap-3" aria-labelledby="nf-h">
        <h2 id="nf-h" className="text-md font-semibold">{t(S.newForm)}</h2>
        <div className="b-tiles">{READY.map(r => (
          <button key={r.name.en} type="button" className="card b-tile" aria-disabled={busy || undefined} onClick={() => void make(draftFrom(r, getLang()))}>
            <span className="glass-icon"><Icon name={r.icon} /></span><span className="min-w-0"><b>{t(r.name)}</b><small>{t(r.says)}</small></span>
          </button>
        ))}
          <label className="card b-tile b-file"><input type="file" accept=".json,.yaml,.yml,.xlsx" className="sr-only" disabled={busy} onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) void takeIn(f) }} />
            <span className="glass-icon"><Icon name="upload" /></span><span className="min-w-0"><b>{t(S.fileIn)}</b><small>{t(S.fileInP)}</small></span></label>
        </div>
        <p className="text-sm text-muted">{t(S.fileHow)} <a className="link" href="/#/developers/form-files" target="_blank" rel="noopener">{t(S.fileHowL)}</a></p>
      </section>}
      <section className="grid gap-3" aria-labelledby="mf-h">
        <h2 id="mf-h" className="text-md font-semibold">{t(S.yourForms)}</h2>
        <Async s={s}>
          {forms.length ? <ul className="b-cards">{forms.map(f => {
            const name = f.title || t(S.untitled)
            return (
              <li key={f.id} className="card b-card">
                <div className="min-w-0">
                  <h3 className="text-md font-semibold break-words"><a className="hover:underline" href={`#/form/${f.id}${owner ? '' : '/answers'}`}>{name}</a></h3>
                  <p className="mt-1 flex flex-wrap gap-2"><span className="badge">{t(!f.published ? S.notPublished : f.open ? S.isOpen : S.isClosed)}</span>{f.published && f.changed && <span className="badge badge-warn">{t(S.changed)}</span>}</p>
                  <p className="mt-2 text-sm text-muted">{t(S.lastChange).replace('{0}', when(f.updated_at))}</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {owner && <a className="btn btn-primary gap-2" href={`#/form/${f.id}`} aria-label={`${t(S.edit)}: ${name}`}><Icon name="pencil" className="size-4" />{t(S.edit)}</a>}
                  {owner && <a className="btn gap-2" href={`#/form/${f.id}/settings`} aria-label={`${t(S.formSettings)}: ${name}`}><Icon name="settings" className="size-4" />{t(S.settings)}</a>}
                  <a className="btn gap-2" href={`#/form/${f.id}/answers`}><Icon name="inbox" className="size-4" />{t(S.answersN).replace('{0}', String(f.answers))}</a>
                  {f.published && <button type="button" className="btn" onClick={() => void copy(f.url)}>{t(S.copyLink)}</button>}
                  {f.published && <a className="btn" href={f.url} target="_blank" rel="noreferrer">{t(S.openForm)}</a>}
                  {owner && <button type="button" className="btn btn-quiet text-warn" aria-label={`${t(S.del)}: ${name}`} onClick={() => setDoomed(f)}>{t(S.del)}</button>}
                </div>
              </li>
            )
          })}</ul> : <EmptyState title={t(S.noForms)} hint={owner ? t(S.noFormsHint) : undefined} />}
        </Async>
      </section>
      <section className="card grid gap-3" aria-labelledby="ln-h">
        <h2 id="ln-h" className="flex items-center gap-2 text-md font-semibold"><Icon name="plug" className="size-5" />{t(S.linked).replace('{0}', me?.org.name ?? 'LARIS')}</h2>
        <ul className="b-links">{([['store', S.linkShop, '/#/online-shop'], ['inbox', S.linkInbox, '/#/inbox'], ['contacts', S.linkCustomers, '/#/customers']] as const).map(([icon, says, href]) =>
          <li key={href}><a href={href}><Icon name={icon} className="size-5 shrink-0" /><span>{t(says)}</span></a></li>)}</ul>
      </section>
    </main>
    <ConfirmDialog open={!!doomed} danger title={t(S.delFormH)} confirmLabel={t(S.del)} onCancel={() => setDoomed(undefined)} onConfirm={() => doomed && void remove(doomed)}
      body={doomed && t(S.delFormP).replace('{0}', doomed.title || t(S.untitled)).replace('{1}', String(doomed.answers))} />
  </>
}
