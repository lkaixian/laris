// LARIS Builder (web/builder.html): forms and the website, its own full screen at /builder, without the staff app. docs/FORMS.md, docs/WEBSITES.md.
import { createRoot } from 'react-dom/client'
import { useEffect, useRef, useState } from 'react'
import '../theme.css'
import '../glass.css'
import '../ocean.css'
import './builder.css'
import { MOCK, authConfig, can, getAccount, getRole, getToken, resolveMe, setRole } from '../api'
import type { Me } from '../api'
import { guardFetch, sandboxOn } from '../sandbox'
import { askTabs } from '../tabs'
import { applyBrand, initSkin } from '../skin'
import { ErrorBoundary } from '../ErrorBoundary'
import { ToastProvider } from '../Toast'
import { ConfirmYou } from '../ConfirmYou'
import IdleGuard from '../Idle'
import { OfflineBanner, Skeleton, focusTop, msg } from '../ui'
import { langChosen, showLang, t, useLang } from '../i18n'
import { Forms } from './Forms'
import { Editor } from './Editor'
import { Start } from './Start'
import { Website } from './Site'
import { forgetUnsaved, sendUnsaved } from './unsaved'
import { OWN } from '../own'
import { Answers } from './Answers'
import { Top, Who } from './Top'
import { S } from './words'

const signedOutInMock = MOCK && new URLSearchParams(location.search).has('signedout')  // mock only: to look at the sign-in page

/** The whole page is a native modal dialog: what is underneath stays as it was, unsaved work too, and nothing in it can be reached. */
function SignIn() {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { ref.current?.showModal() }, [])
  return (
    <dialog ref={ref} className="b-signin" aria-labelledby="si-h" onCancel={e => e.preventDefault()} onClose={() => ref.current?.showModal()}>
      <div>
        <p className="b-brand"><img src="/brand/laris-mark.png" alt="" width={36} height={36} /><span><b>LARIS</b> Builder</span></p>
        <h1 id="si-h" className="text-2xl font-semibold">{t(S.signInH)}</h1>
        <p className="text-muted">{t(S.signInP)}</p>
        {/* #/login and not #/: a server with its own home page sends a signed-out visitor at #/ to that page */}
        <p><a className="btn btn-primary" href="/#/login" target="_blank" rel="noopener">{t(S.signIn)}</a></p>
      </div>
    </dialog>
  )
}

function Pages({ me }: { me: Me }) {
  const [hash, setHash] = useState(location.hash)
  useEffect(() => {
    const h = () => {
      if (location.hash.startsWith('#/report')) location.assign('/' + location.hash)  // "Report this" on an error card: that page is in LARIS
      else setHash(location.hash)
    }
    addEventListener('hashchange', h); return () => removeEventListener('hashchange', h)
  }, [])
  const first = useRef(hash)
  useEffect(() => { if (hash !== first.current) { first.current = ''; focusTop() } }, [hash])
  const owner = me.role === 'owner'
  const [, id, what] = /^#\/form\/([^/?]+)(?:\/(answers|settings))?/.exec(hash) ?? []
  if (!owner && !can('manage_contacts')) return <><Top /><main id="main" className="b-page"><h1 className="text-xl font-semibold">{t(S.product)}</h1><p>{t(S.ownerOnly)} {t(S.noAccess)}</p><p><a className="link" href="/#/home">{t(S.backLaris)}</a></p></main></>
  if (id && what === 'answers') return <Answers key={id} id={id} owner={owner} />
  if (id && owner) return <Editor key={id} id={id} settings={what === 'settings'} />
  if (hash.startsWith('#/website') && owner) return <Website />
  if (hash.startsWith('#/form')) return <Forms owner={owner} fresh={hash.startsWith('#/forms/new')} />
  return <Start owner={owner} />
}

function Builder() {
  const [lang] = useLang()
  const [out, setOut] = useState<boolean>()  // undefined: not known yet
  const [me, setMe] = useState<Me>()
  const [err, setErr] = useState('')
  const who = useRef('')
  const enter = () => {
    setErr('')
    const role = getRole()
    void resolveMe(role).then(m => { if (m.role === role) return m; setRole(m.role); return resolveMe(m.role) }).then(m => {
      if (who.current && who.current !== m.id) forgetUnsaved()  // another person signed in: nothing of the last one stays
      who.current = m.id
      setMe(m); applyBrand(m.org); setOut(false); sendUnsaved()
      if (m.language && !langChosen()) showLang(m.language)
    }, e => { setErr(msg(e)); setOut(!MOCK && !getToken()) })
  }
  useEffect(() => {
    if (signedOutInMock) setOut(true)
    else authConfig().then(c => {
      if (!c.login_required || getToken()) enter()
      else if (location.hash || OWN) setOut(true)
      else location.replace('/#/product/builder')  // somebody who only heard of it: what it is, and where to sign in
    }, enter)
    const gone = () => setOut(true)
    addEventListener('laris:signedout', gone); addEventListener('laris:signedin', enter)
    return () => { removeEventListener('laris:signedout', gone); removeEventListener('laris:signedin', enter) }
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { document.title = t(S.product) }, [lang])
  return <>
    <div className="b-banner"><OfflineBanner /></div>
    {me ? <Who key={me.id} value={me}><Pages me={me} /></Who>
      : err && !out ? <main id="main" className="b-page"><p role="alert" className="text-warn">{err}</p><p><button type="button" className="btn" onClick={enter}>{t(S.retry)}</button></p></main>
        : !out && <main id="main" className="b-page"><Skeleton /></main>}
    {out && <SignIn />}
    {!out && !MOCK && getAccount() && <IdleGuard />}
  </>
}

initSkin()
document.addEventListener('visibilitychange', () => { if (document.hidden) sendUnsaved() })  // a phone may close a tab it does not show
if (sandboxOn()) guardFetch(window)
else await askTabs(() => !!getToken())

createRoot(document.getElementById('root')!, { onCaughtError: () => undefined }).render(<ErrorBoundary level="root"><ToastProvider><Builder /><ConfirmYou /></ToastProvider></ErrorBoundary>)
