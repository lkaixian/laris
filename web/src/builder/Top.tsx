// The bar on every page of Builder: LARIS's own (ocean.css), with whose business this is and who is signed in.
import { createContext, useContext, useRef } from 'react'
import type { ReactNode } from 'react'
import { ApiError, api } from '../api'
import type { Me } from '../api'
import { Avatar, OrgMark } from '../ui'
import { Icon } from '../icons'
import type { IconName } from '../icons'
import { LANGS, getLang, setLang, t } from '../i18n'
import type { Lang, Text } from '../i18n'
import { S } from './words'

export const Who = createContext<Me | undefined>(undefined)

/** A form that is not there (deleted, or of another business) is no error of LARIS: say so and show the way on. */
export function Gone() {
  const me = useContext(Who)
  return (
    <section className="card grid justify-items-start gap-3"><h1 tabIndex={-1} className="text-xl font-semibold">{t(S.goneH)}</h1>
      <p>{t(S.goneP).replace('{0}', me?.org.name ?? 'LARIS')}</p><a className="btn btn-primary" href="#/forms">{t(S.yourForms)}</a></section>
  )
}
export const isGone = (e: unknown) => e instanceof ApiError && (e.status === 404 || e.status === 422)  // 422: the address holds something that is no form id

const PLACES: [string, IconName, Text, boolean?][] = [['start', 'home', S.start], ['website', 'globe', S.website, true], ['forms', 'tracker', S.forms]]

/** `at` is for the pages between which one goes back and forth. The two editors have a way back and their own buttons instead. */
export function Top({ start, at, children }: { start?: ReactNode; at?: 'start' | 'forms'; children?: ReactNode }) {
  const me = useContext(Who)
  return (
    <header className="glass-pane sticky top-0 z-30 b-top">
      <div>
        {start ?? <a href="/#/home" className="b-brand" aria-label={t(S.backLaris)}><img src="/brand/laris-mark.png" alt="" width={30} height={30} /><span><b>LARIS</b> Builder</span></a>}
        {at && <nav className="b-nav" aria-label="LARIS Builder">{PLACES.filter(p => me?.role === 'owner' || !p[3]).map(([to, icon, name]) =>
          <a key={to} href={`#/${to}`} aria-current={at === to ? 'page' : undefined}><Icon name={icon} className="size-4" />{t(name)}</a>)}</nav>}
        <span className="flex-1" />
        {children}
        {at && <><select className="input b-lang" aria-label={t(S.language)} value={getLang()} onChange={e => { const l = e.target.value as Lang; setLang(l); void api('PUT', '/me/language', { language: l }).catch(() => undefined) }}>
          {LANGS.map(([v, name]) => <option key={v} value={v}>{name}</option>)}
        </select><a className="btn b-wide" href="/#/home">{t(S.backLaris)}</a></>}
        {me && <a href="/#/account" className="b-me" title={t(S.signedInAs).replace('{0}', me.name).replace('{1}', me.org.name)}>
          <span className="b-org"><OrgMark org={me.org} /></span><Avatar name={me.name} photo={me.photo} /><span className="sr-only">{t(S.signedInAs).replace('{0}', me.name).replace('{1}', me.org.name)}</span>
        </a>}
      </div>
    </header>
  )
}

/** Undo and redo, the same in both editors. */
export const Steps = ({ back, on }: { back?: () => void; on?: () => void }) => <>{([['undo', S.undo, back], ['redo', S.redo, on]] as const).map(([icon, name, go]) =>
  <button key={icon} type="button" className="btn b-icon" aria-label={t(name)} title={t(name)} disabled={!go} onClick={go}><Icon name={icon} className="size-4" /></button>)}</>

/** What can be added, behind one button: the list of what is there already stays in sight. Closes once something is picked. */
export function Adder({ label, open, children }: { label: string; open: boolean; children: ReactNode }) {
  const box = useRef<HTMLDetailsElement>(null)
  return (
    <details key={String(open)} ref={box} className="b-adder" open={open} onKeyDown={e => { if (e.key === 'Escape' && box.current?.open) { box.current.open = false; box.current.querySelector('summary')?.focus() } }}>
      <summary className="btn gap-2"><Icon name="plus" className="size-4" />{label}</summary>
      <div className="b-add" onClick={e => { if ((e.target as Element).closest('button') && box.current) box.current.open = false }}>{children}</div>
    </details>
  )
}
