// The bar on every page of Builder: LARIS's own (ocean.css), with whose business this is and who is signed in.
import { createContext, useContext } from 'react'
import type { ReactNode } from 'react'
import type { Me } from '../api'
import { Avatar, OrgMark } from '../ui'
import { t } from '../i18n'
import { S } from './words'

export const Who = createContext<Me | undefined>(undefined)

export function Top({ start, children }: { start?: ReactNode; children?: ReactNode }) {
  const me = useContext(Who)
  return (
    <header className="glass-pane sticky top-0 z-30 b-top">
      <div>
        {start ?? <a href="/#/home" className="b-brand" aria-label={t(S.backLaris)}><img src="/brand/laris-mark.png" alt="" width={30} height={30} /><span><b>LARIS</b> Builder</span></a>}
        <span className="flex-1" />
        {children}
        {me && <a href="/#/account" className="b-me" title={t(S.signedInAs).replace('{0}', me.name).replace('{1}', me.org.name)}>
          <span className="b-org"><OrgMark org={me.org} /></span><Avatar name={me.name} photo={me.photo} /><span className="sr-only">{t(S.signedInAs).replace('{0}', me.name).replace('{1}', me.org.name)}</span>
        </a>}
      </div>
    </header>
  )
}
