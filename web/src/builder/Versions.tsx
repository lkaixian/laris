// Save points of a form or the website: made by hand with a name, and by itself at every publishing (docs/FORMS.md, docs/WEBSITES.md).
import { useEffect, useState } from 'react'
import { api } from '../api'
import { Async, msg, useFetch } from '../ui'
import { ConfirmDialog } from '../kit'
import { useToast } from '../Toast'
import { t } from '../i18n'
import { when } from './Forms'
import { S } from './words'

interface Version { number: number; name: string; at: string; by: string; published_at: string | null; live: boolean; added: string[]; removed: string[]; changed: string[]; moved: boolean; other: boolean }
interface List { versions: Version[]; current: number | null }  // current: the save point the form is exactly like now

export function Versions<D>({ path, stamp, flush, take, name: called = x => x }: { path: string; stamp: string; flush: () => Promise<boolean>; take: (d: D) => void; name?: (x: string) => string }) {
  const toast = useToast()
  const s = useFetch<List>(`${path}/versions`)
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const [doomed, setDoomed] = useState<Version>()
  useEffect(() => { if (s.data) s.reload() }, [stamp])  // eslint-disable-line react-hooks/exhaustive-deps
  const act = async (f: () => Promise<unknown>) => {
    if (busy) return
    setBusy(true)
    try { if (await flush()) { await f(); s.reload() } } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  const title = (v: Version) => v.name || t(S.publishedPoint)
  const back = (v: Version) => act(async () => {
    const now = await api<List>('GET', `${path}/versions`)
    if (now.current === null) await api('POST', `${path}/versions`, { name: t(S.beforeBack).replace('{0}', String(v.number)) })  // what is there now is kept first
    take((await api<{ draft: D }>('GET', `${path}/versions/${v.number}`)).draft)
    toast(t(S.wentBack).replace('{0}', String(v.number)))
  })
  return <>
    <p className="text-sm text-muted">{t(S.versionsP)}</p>
    <form className="grid gap-2" onSubmit={e => { e.preventDefault(); if (name.trim()) void act(async () => { await api('POST', `${path}/versions`, { name: name.trim() }); setName(''); toast(t(S.pointMade)) }) }}>
      <label className="grid gap-1 text-sm"><span className="font-semibold">{t(S.pointName)}</span><input className="input" value={name} maxLength={80} placeholder={t(S.pointEg)} onChange={e => setName(e.target.value)} /></label>
      <div><button className="btn btn-primary" disabled={!name.trim()} aria-disabled={busy || undefined}>{t(S.pointMake)}</button></div>
    </form>
    <Async s={s}>
      {s.data && !s.data.versions.length && <p className="text-sm text-muted">{t(S.noPoints)}</p>}
      <ol className="grid gap-3">{s.data?.versions.map(v => {
        const did: [string, string[]][] = [[t(S.vAdded), v.added], [t(S.vRemoved), v.removed], [t(S.vChanged), v.changed]]
        return (
          <li key={v.number} className="b-version">
            <p className="font-semibold break-words">{v.number}. {title(v)}</p>
            <p className="text-xs text-muted">{[when(v.at), v.by].filter(Boolean).join(' · ')}</p>
            {(v.live || s.data!.current === v.number) && <p className="flex flex-wrap gap-1">{v.live && <span className="badge">{t(S.vLive)}</span>}{s.data!.current === v.number && <span className="badge">{t(S.vHere)}</span>}</p>}
            <ul className="text-sm">{did.filter(([, x]) => x.length).map(([word, x]) => <li key={word} className="break-words"><span className="text-muted">{word}</span> {x.map(called).join(', ')}</li>)}
              {v.moved && <li className="text-muted">{t(S.vMoved)}</li>}{v.other && <li className="text-muted">{t(S.vOther)}</li>}</ul>
            <div className="flex flex-wrap gap-2">
              {s.data!.current !== v.number && <button type="button" className="btn" aria-disabled={busy || undefined} aria-label={`${t(S.goBack)}: ${v.number}. ${title(v)}`} onClick={() => void back(v)}>{t(S.goBack)}</button>}
              {!v.live && <button type="button" className="btn btn-quiet text-warn" aria-label={`${t(S.del)}: ${v.number}. ${title(v)}`} onClick={() => setDoomed(v)}>{t(S.del)}</button>}
            </div>
          </li>
        )
      })}</ol>
    </Async>
    <ConfirmDialog open={!!doomed} danger title={t(S.delPointH)} body={t(S.delPointP)} confirmLabel={t(S.del)} onCancel={() => setDoomed(undefined)}
      onConfirm={() => { const v = doomed!; setDoomed(undefined); void act(() => api('DELETE', `${path}/versions/${v.number}`)) }} />
  </>
}
