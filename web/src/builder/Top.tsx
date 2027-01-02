// The bar on every page of Builder: LARIS's own (ocean.css), with whose business this is and who is signed in.
import { createContext, useContext } from 'react'
import type { ReactNode } from 'react'
import { ApiError } from '../api'
import type { Me } from '../api'
import { Avatar, OrgMark } from '../ui'
import { t } from '../i18n'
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

export function Top({ start, name = 'LARIS Forms', children }: { start?: ReactNode; name?: string; children?: ReactNode }) {
  const me = useContext(Who)
  return (
    <header className="glass-pane sticky top-0 z-30 b-top">
      <div>
        {start ?? <a href="/#/home" className="b-brand" aria-label={t(S.backLaris)}><img src="/brand/laris-mark.png" alt="" width={30} height={30} /><span><b>LARIS</b>{name.replace('LARIS', '')}</span></a>}
        <span className="flex-1" />
        {children}
        {me && <a href="/#/account" className="b-me" title={t(S.signedInAs).replace('{0}', me.name).replace('{1}', me.org.name)}>
          <span className="b-org"><OrgMark org={me.org} /></span><Avatar name={me.name} photo={me.photo} /><span className="sr-only">{t(S.signedInAs).replace('{0}', me.name).replace('{1}', me.org.name)}</span>
        </a>}
      </div>
    </header>
  )
}
