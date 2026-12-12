import { download } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { GOV, locale, t, useLang } from './i18n'

// The financing evidence pack (GET /api/jssez/financing-pack, src/finpack.py): the business's own figures for a lender, plus funding schemes shown for information only.
interface Pack { schemes: { name: string; provider: string; offer: string; source: string; checked: string }[] }

export function FinancingPack() {
  useLang()
  const toast = useToast()
  const s = useFetch<Pack>('/jssez/financing-pack?format=json')
  return <section className="card grid gap-3"><h2 className="text-lg font-semibold">{t(GOV.finTitle)}</h2><p className="text-sm text-muted">{t(GOV.finDesc)}</p>
    <p><button className="btn" onClick={() => void download(`/jssez/financing-pack?lang=${locale().slice(0, 2)}`, 'financing-pack.pdf').catch(e => toast.error(msg(e)))}>{t(GOV.finGet)}</button></p>
    <Async s={s}>{s.data && <div className="grid gap-1 text-sm"><h3 className="font-medium">{t(GOV.finSchemes)}</h3><p className="text-muted">{t(GOV.finNote)}</p>
      <ul className="grid list-disc gap-1 pl-5">{s.data.schemes.map(x => <li key={x.name}><b>{x.name}</b> ({x.provider}): {x.offer}. <span className="text-muted">{x.source}, {x.checked}</span></li>)}</ul></div>}</Async></section>
}
