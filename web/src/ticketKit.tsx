import type { CSSProperties, ReactNode } from 'react'
import { locale, t } from './i18n'
import type { Text } from './i18n'
import { Icon } from './icons'

// Shared by the report page (Report.tsx) and the team's desk (Desk.tsx).
export type App = 'web' | 'desktop' | 'android' | 'enterprise' | 'other'
export type Status = 'open' | 'waiting' | 'closed'
export interface Ticket {
  id?: string; no: number; app: App; version: string | null; kind: Kind; title: string; reference: string | null; status: Status; created_at: string; updated_at: string
  email?: string | null; lang?: string; tags?: string[]; known_tags?: string[]; answers_by_email: boolean; answers_by_telegram?: boolean; helped?: boolean | null
  messages: { id: number; author: 'sender' | 'team' | 'note'; body: string; by_mail?: boolean; created_at: string }[]
  files: { id: string; name: string; picture: boolean; size: number; created_at: string }[]
}
export type Kind = 'problem' | 'question' | 'idea'
export const APPS: [App, Text][] = [
  ['web', { en: 'Website', ms: 'Laman web', zh: '网页版', ta: 'வலைத்தளம்' }], ['desktop', { en: 'Desktop app', ms: 'Aplikasi desktop', zh: '桌面版', ta: 'டெஸ்க்டாப் செயலி' }],
  ['android', { en: 'Android app', ms: 'Aplikasi Android', zh: '安卓应用', ta: 'Android செயலி' }], ['enterprise', { en: 'LARIS Enterprise', ms: 'LARIS Enterprise' }],
  ['other', { en: 'Something else', ms: 'Lain-lain', zh: '其他', ta: 'வேறு' }],
]
export const KINDS: [Kind, Text][] = [
  ['problem', { en: 'A problem', ms: 'Masalah', zh: '问题', ta: 'சிக்கல்' }], ['question', { en: 'A question', ms: 'Soalan', zh: '疑问', ta: 'கேள்வி' }], ['idea', { en: 'An idea', ms: 'Cadangan', zh: '建议', ta: 'யோசனை' }],
]
export const nameOf = <K extends string>(list: [K, Text][], k: K) => t(list.find(x => x[0] === k)![1])
export const when = (s: string) => new Date(s).toLocaleString(locale(), { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' })

// A tag, like a label on GitHub: the same word has the same colour everywhere, so nobody has to choose one.
export const hue = (s: string): CSSProperties => ({ ['--h' as string]: [...s].reduce((n, c) => (n * 31 + c.codePointAt(0)!) % 360, 7) })
export const Tag = ({ name }: { name: string }) => <span className="tk-tag" style={hue(name)}>{name}</span>

// One choice out of a few, as native radio buttons.
export const Choice = <K extends string>({ legend, name, list, value, onChange }: { legend: string; name: string; list: [K, Text][]; value: K; onChange: (k: K) => void }) => (
  <fieldset className="min-w-0"><legend className="mb-2 text-base font-semibold">{legend}</legend>
    <div className="tk-seg">{list.map(([k, l]) => <label key={k}><input type="radio" name={name} value={k} checked={value === k} onChange={() => onChange(k)} /><span>{t(l)}</span></label>)}</div>
  </fieldset>
)

export function Thread({ x, id, who }: { x: Ticket; id: string; who: (a: 'sender' | 'team' | 'note') => string }) {
  return (
    <>
      <ol className="grid gap-4">
        {x.messages.map(m => (
          <li key={m.id} className={`tk-msg tk-${m.author}`}>
            <p className="flex flex-wrap items-baseline gap-x-3 text-sm"><strong>{who(m.author)}</strong>{m.by_mail && <span className="text-muted">{t({ en: 'by email', ms: 'melalui e-mel', zh: '通过电子邮件', ta: 'மின்னஞ்சல் மூலம்' })}</span>}<time className="text-muted" dateTime={m.created_at}>{when(m.created_at)}</time></p>
            <p className="mt-1.5 whitespace-pre-wrap text-base [overflow-wrap:anywhere]">{m.body}</p>
          </li>
        ))}
      </ol>
      {x.files.length > 0 && (
        <ul className="mt-5 flex flex-wrap gap-3">
          {x.files.map(f => (
            <li key={f.id}><a className="tk-file" href={`/api/tickets/${id}/files/${f.id}`} target="_blank" rel="noreferrer">
              {f.picture ? <img src={`/api/tickets/${id}/files/${f.id}`} alt="" loading="lazy" /> : <Icon name="inbox" className="size-6 shrink-0" />}
              <span className="min-w-0 [overflow-wrap:anywhere]">{f.name}<span className="block text-sm text-muted">{Math.max(1, Math.round(f.size / 1024))} KB</span></span></a></li>
          ))}
        </ul>
      )}
    </>
  )
}

export const Problem = ({ children }: { children: ReactNode }) => <p role="alert" className="flex items-start gap-2 rounded-ui border border-warn bg-warn-bg p-3 text-base text-warn"><Icon name="warn" className="mt-0.5 size-5 shrink-0" /><span>{children}</span></p>
