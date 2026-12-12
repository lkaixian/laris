import { api } from './api'
import { ActionError, useAction, useFetch } from './ui'
import { GOV, locale, t, useLang } from './i18n'
import { useFlags } from './flags'

// "Verified by LHDN on <date>" next to a TIN (src/api/gov.py). LHDN is asked only when the button is pressed; the server keeps the answer and repeats it for 24 hours.
interface View { connected: boolean; can_check: boolean; missing: string[]; environment: 'sandbox' | 'production'; state: 'not_checked' | 'valid' | 'not_found' | 'invalid_input'
  check: { message: string; checked_on: string; environment: string; cached: boolean } | null }

export function TinVerify({ path, reloadKey = 0 }: { path: string; reloadKey?: number }) {
  useLang()
  const on = useFlags().verify
  const s = useFetch<View>(on ? (reloadKey ? `${path}?k=${reloadKey}` : path) : null)
  const a = useAction()
  const v = s.data
  if (!on) return null
  if (!v) return s.error ? <p role="alert" className="text-sm text-warn">{s.error}</p> : null
  const date = v.check ? new Date(v.check.checked_on + 'T00:00:00').toLocaleDateString(locale()) : ''
  const ok = v.state === 'valid'
  const note = ok ? t(GOV.verified).replace('{0}', date) : v.state === 'not_found' ? t(GOV.notFound).replace('{0}', date) : v.state === 'invalid_input' ? t(GOV.invalid).replace('{0}', date) : t(GOV.notChecked)
  const run = () => a.run(async () => { await api('POST', path); s.reload() })
  const why = !v.connected ? t(GOV.connect) : !v.can_check ? t(v.missing.includes('tin') ? GOV.needTin : GOV.needBrn) : ''
  return (
    <div className="grid gap-1 text-sm">
      <p className="flex flex-wrap items-center gap-2">
        <span className={`chip ${ok ? 'chip-accepted' : v.state === 'not_checked' ? 'chip-sent' : 'chip-rejected'}`}>{ok ? '✓ ' : ''}{note}</span>
        {v.check && v.check.environment === 'sandbox' && <span className="text-muted">({t(GOV.sandbox)})</span>}
        {!why && <button type="button" className="btn btn-sm" disabled={a.busy} onClick={() => void run()}>{t(v.state === 'not_checked' ? GOV.check : GOV.again)}</button>}
      </p>
      {why && <p className="text-muted">{why}</p>}
      {v.check?.cached && <p className="text-muted">{t(GOV.saved)}</p>}
      <ActionError err={a.err} onRetry={run} label={t(GOV.again)} />
    </div>
  )
}
