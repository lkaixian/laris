// What customers sent, newest first.
import { useEffect, useState } from 'react'
import { api, download, imageUrl } from '../api'
import { Async, EmptyState, msg, useFetch } from '../ui'
import { Icon } from '../icons'
import { ConfirmDialog } from '../kit'
import { useToast } from '../Toast'
import { SamePerson } from '../SamePerson'
import { t, useLang } from '../i18n'
import { byCustomer } from './logic'
import type { Answer, Summary } from './logic'
import { when } from './Forms'
import { Gone, Top, isGone } from './Top'
import { S } from './words'

type Page = { answers: Answer[]; more: boolean; questions: { id: string; label: string }[] }
const FILES = [['xlsx', S.xlsx, S.xlsxP], ['csv', S.csv, S.csvP], ['pdf', S.pdf, S.pdfP], ['json', S.json, S.jsonP]] as const

export function Answers({ id, owner }: { id: string; owner: boolean }) {
  useLang()
  const toast = useToast()
  const forms = useFetch<{ forms: Summary[] }>('/forms')  // for the name: the list is open to whoever may read answers
  const title = forms.data?.forms.find(f => f.id === id)?.title || t(S.untitled)
  const [page, setPage] = useState<Page>()
  const [fail, setFail] = useState<unknown>()
  const [busy, setBusy] = useState(false)
  const [doomed, setDoomed] = useState<Answer>()
  const [quotes, setQuotes] = useState<Record<string, string>>({})  // answer id -> document id
  const [big, setBig] = useState<{ src: string; alt: string }>()
  const [round, setRound] = useState(0)  // the list was read again: so is the question whether two customers are one, which stands at the top of a customer's answers
  const [exporting, setExporting] = useState(false)
  const load = async (before?: string) => {
    setBusy(true); setFail(undefined)
    try {
      const next = await api<Page>('GET', `/forms/${id}/answers${before ? `?before=${encodeURIComponent(before)}` : ''}`)
      if (!before) setRound(n => n + 1)
      setPage(p => before && p ? { ...next, answers: [...p.answers, ...next.answers] } : next)
    } catch (e) { if (before) toast.error(msg(e)); else setFail(e) } finally { setBusy(false) }
  }
  useEffect(() => { void load() }, [id])  // eslint-disable-line react-hooks/exhaustive-deps
  const quote = async (a: Answer) => {
    try { const r = await api<{ doc_id: string }>('POST', `/inbox/${a.enquiry_id}/draft`); setQuotes(q => ({ ...q, [a.id]: r.doc_id })) } catch (e) { toast.error(msg(e)) }
  }
  const remove = async (a: Answer) => {
    setDoomed(undefined)
    try { await api('DELETE', `/forms/answers/${a.id}`); setPage(p => p && { ...p, answers: p.answers.filter(x => x.id !== a.id) }) } catch (e) { toast.error(msg(e)) }
  }
  const meta = (a: Answer) => <span className="text-sm text-muted">{a.version != null && `${t(S.versionN).replace('{0}', String(a.version))} · `}<time dateTime={a.at}>{when(a.at)}</time></span>
  const said = (a: Answer, page: Page) => <>
    <dl>{a.items.map((x, i) => (
      <div key={i}>
        <dt className="text-sm text-muted">{x.label}</dt>
        <dd className="whitespace-pre-wrap break-words">
          {x.files?.length ? <span className="flex flex-wrap gap-2">{x.files.map((file, n) => <Picture key={file} id={file} alt={t(S.picture).replace('{0}', String(n + 1)).replace('{1}', x.label)} open={setBig} />)}</span>
            : x.value || <span className="text-muted">{t(S.empty)}</span>}
        </dd>
      </div>
    ))}</dl>
    {(missing => missing.length > 0 && <p className="text-sm text-muted">{t(S.notAsked).replace('{0}', missing.map(q => q.label).join(', '))}</p>)(page.questions.filter(q => !a.items.some(i => i.id === q.id)))}
  </>
  const acts = (a: Answer) => (
    <div className="flex flex-wrap items-center gap-2">
      {a.enquiry_id && (quotes[a.id] ? <a className="btn btn-primary" href={`/#/doc/${quotes[a.id]}`} target="_blank" rel="noopener">{t(S.openQuote)}</a>
        : <button type="button" className="btn" onClick={() => void quote(a)}>{t(S.quote)}</button>)}
      <button type="button" className="btn btn-quiet text-warn" onClick={() => setDoomed(a)}>{t(S.del)}</button>
    </div>
  )
  return <>
    <Top at="forms" />
    <main id="main" className="b-page b-narrow">
      {isGone(fail) ? <Gone /> : <><div className="b-head"><div className="grid min-w-0 justify-items-start gap-1"><a className="b-up" href="#/forms"><Icon name="back" className="size-4" />{t(S.yourForms)}</a><h1 tabIndex={-1} className="break-words text-2xl font-semibold">{title}</h1><p className="text-muted">{t(S.answers)}</p></div>
        <div className="flex flex-wrap gap-2">{owner && <a className="btn gap-2" href={`#/form/${id}`}><Icon name="pencil" className="size-4" />{t(S.edit)}</a>}
          <button type="button" className="btn" disabled={!page?.answers.length} onClick={() => setExporting(true)}>{t(S.exportAs)}</button></div></div>
      <Async s={{ loading: !page && !fail, data: page, err: fail, error: fail ? msg(fail) : undefined, reload: () => void load() }}>
        {page && !page.answers.length && !page.more && <EmptyState title={t(S.noAnswers)} />}
        <ul className="grid gap-4">{page && byCustomer(page.answers).map(g => {
          const a = g[0], same = g.some(x => x.ask_same) && a.party_id && <SamePerson key={`${a.party_id}.${round}`} pid={a.party_id} changed={() => void load()} />
          const link = a.customer && a.party_id && <a className="link break-words" href={`/#/contact/${a.party_id}`} target="_blank" rel="noopener">{a.customer}</a>
          return g.length === 1 ? (
            <li key={a.id} className="card b-answer">
              <div className="flex flex-wrap items-baseline justify-between gap-2"><h2 className="text-md font-semibold break-words">{a.name || t(S.noName)}</h2>{meta(a)}</div>
              {said(a, page)}
              {link && <p className="text-sm"><span className="text-muted">{t(S.customer)}</span> {link}</p>}
              {same}
              {acts(a)}
            </li>
          ) : (
            <li key={a.party_id} className="card b-answer">
              <div className="flex flex-wrap items-baseline justify-between gap-2"><h2 className="text-md font-semibold">{link || a.name || t(S.noName)}</h2><span className="text-sm text-muted">{t(S.answersN).replace('{0}', String(g.length))}</span></div>
              {same}
              {g.map((x, n) => (
                <details key={x.id} className="b-one" open={n === 0}>
                  <summary><span className="font-semibold break-words">{x.name || t(S.noName)}</span> {meta(x)}</summary>
                  {said(x, page)}
                  {acts(x)}
                </details>
              ))}
            </li>
          )
        })}</ul>
        {page?.more && <div><button type="button" className="btn" disabled={busy} onClick={() => void load(page.answers.at(-1)?.at)}>{t(S.more)}</button></div>}
      </Async></>}
    </main>
    {exporting && <dialog ref={d => { if (d && !d.open) d.showModal() }} className="b-dialog" aria-labelledby="ex-h" onClose={() => setExporting(false)}>
      <h2 id="ex-h" className="text-lg font-semibold">{t(S.exportH)}</h2>
      <div className="grid gap-2">{FILES.map(([kind, name, says]) => <button key={kind} type="button" className="card b-pick" onClick={() => { setExporting(false); void download(`/forms/${id}/export?format=${kind}`, `${title}.${kind}`).catch(e => toast.error(msg(e))) }}>
        <span className="min-w-0"><b>{t(name)}</b><small>{t(says)}</small></span></button>)}</div>
      <form method="dialog" className="flex justify-end"><button className="btn">{t(S.close)}</button></form>
    </dialog>}
    {big && <dialog ref={d => { if (d && !d.open) d.showModal() }} className="b-dialog b-big" aria-label={big.alt} onClose={() => setBig(undefined)}>
      <img src={big.src} alt={big.alt} />
      <form method="dialog" className="flex justify-end"><button className="btn">{t(S.close)}</button></form>
    </dialog>}
    <ConfirmDialog open={!!doomed} danger title={t(S.delAnswerH)} body={t(S.delAnswerP)} confirmLabel={t(S.del)} onCancel={() => setDoomed(undefined)} onConfirm={() => doomed && void remove(doomed)} />
  </>
}

// Pictures need the sign-in, so an <img> cannot ask for them itself.
function Picture({ id, alt, open }: { id: string; alt: string; open: (p: { src: string; alt: string }) => void }) {
  const [src, setSrc] = useState<string | null>()
  useEffect(() => {
    let live = true, url = ''
    imageUrl(`/api/forms/files/${id}`).then(u => { url = u; if (live) setSrc(u); else URL.revokeObjectURL(u) }, () => { if (live) setSrc(null) })
    return () => { live = false; if (url.startsWith('blob:')) URL.revokeObjectURL(url) }
  }, [id])
  if (src === null) return <span className="text-sm text-warn">{t(S.noPicture)}</span>
  return <button type="button" className="b-pic" disabled={!src} onClick={() => src && open({ src, alt })}>{src ? <img src={src} alt={alt} /> : <span className="skeleton block size-full" />}</button>
}
