import { Fragment, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { SITE_NAV, SiteFooter, SiteHeader } from './SiteChrome'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { useToast } from './Toast'
import { DocTable } from './DocTable'
import { Icon } from './icons'
import type { IconName } from './icons'
import { S } from './developers/text'
import { ANSWER, ASK, FIRST, FOUND, JS, LANGUAGES, LISTS, MESSAGE, ORDERS, PRICE_SERVER, PY, RECEIVER, RECIPES, SEARCH } from './developers/code'
import { OWN } from './own'
import type { Language } from './developers/code'

// Public pages for people who connect their own programs: #/developers and #/developers/<page>. Words in developers/text.ts, samples in developers/code.ts.
// Reading this as: a reference for the person a shop owner asks to connect something, in the ocean and white glass look, dial ENERGY 2 / RHYTHM 2 / MOTION 1.
// The overview answers "which one do I need"; every other page does one job, with the words beside the code they explain.

// Comments, text and keywords get a colour of their own; copying still copies the plain text.
const TOKENS = /((?<=^|\s)(?:#|\/\/) .*)|("(?:[^"\\\n]|\\.)*"|'[^'\n]*')|\b(import|from|def|return|const|function|await|if|throw|curl|claude|true|false)\b/gm
const painted = (code: string) => code.split(TOKENS).map((x, i) => x && (i % 4 ? <span key={i} className={['', 'tk-note', 'tk-text', 'tk-word'][i % 4]}>{x}</span> : <Fragment key={i}>{x}</Fragment>))

function Code({ children, name }: { children: string; name: string }) {
  const toast = useToast()
  const copy = () => { try { void navigator.clipboard.writeText(children).then(() => toast(t(S.copied)), () => toast(t(S.noCopy))) } catch { toast(t(S.noCopy)) } }
  return (
    <div className="dev-code">
      <div className="dev-code-top"><span>{name}</span><button type="button" onClick={copy} aria-label={`${t(S.copy)}: ${name}`}>{t(S.copy)}</button></div>
      <pre tabIndex={0} aria-label={name}><code>{painted(children)}</code></pre>
    </div>
  )
}

const C = ({ children }: { children: string }) => <code>{children}</code>

// Who talks to whom, left to right.
const Flow = ({ nodes }: { nodes: [IconName | null, string][] }) => (
  <ol className="dev-flow">{nodes.map(([icon, name]) => <li key={name}>{icon ? <Icon name={icon} className="size-4 shrink-0" /> : <img src="/brand/laris-mark.png" alt="" className="h-4 w-auto" />}{name}</li>)}</ol>
)

function Segments<V extends string>({ label, name, of, value, set }: { label: string; name: string; of: readonly (readonly [V, string])[]; value: V; set: (v: V) => void }) {
  return (
    <div className="ent-seg" role="radiogroup" aria-label={label}>
      {of.map(([v, n]) => <label key={v}><input type="radio" name={name} checked={value === v} onChange={() => set(v)} /><span>{n}</span></label>)}
    </div>
  )
}

// The same sum the server does (src/outbound.py), so a developer can compare their own code with it. Browsers only offer it on https and localhost.
function SignatureTest() {
  const [secret, setSecret] = useState('made-up-secret'), [body, setBody] = useState(MESSAGE), [out, setOut] = useState('')
  useEffect(() => {
    if (!secret) { setOut(''); return }
    let on = true
    const b = new TextEncoder()
    void crypto.subtle.importKey('raw', b.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']).then(k => crypto.subtle.sign('HMAC', k, b.encode(body)))
      .then(x => { if (on) setOut('sha256=' + [...new Uint8Array(x)].map(n => n.toString(16).padStart(2, '0')).join('')) })
    return () => { on = false }
  }, [secret, body])
  return (
    <div className="dev-try">
      <h3>{t(S.test)}</h3><p>{t(S.test1)}</p>
      <label><span>{t(S.secret)}</span><input className="input min-h-11" value={secret} maxLength={200} autoComplete="off" spellCheck={false} onChange={e => setSecret(e.target.value)} /></label>
      <label><span>{t(S.body)}</span><textarea className="input" rows={3} value={body} maxLength={4000} spellCheck={false} onChange={e => setBody(e.target.value)} /></label>
      <Code name="X-Laris-Signature">{out || '...'}</Code>
    </div>
  )
}

type Ctx = { host: string; languages: ReactNode; code: Language; setCode: (l: Language) => void }
type Page = { id: string; name: Text; lead: Text; body: (c: Ctx) => ReactNode }
const Part = ({ id, h, children, side }: { id: string; h: Text; children: ReactNode; side?: ReactNode }) => (
  <section aria-labelledby={'dev-' + id} className={`dev-part ${side ? 'dev-two' : ''}`}>
    <div className="dev-words"><h2 id={'dev-' + id}>{t(h)}</h2>{children}</div>
    {side && <div className="dev-side">{side}</div>}
  </section>
)
const List = ({ of }: { of: Text[] }) => <ul>{of.map(x => <li key={x.en}>{t(x)}</li>)}</ul>
const Fields = ({ rows }: { rows: [string, Text][] }) => <DocTable head={[t(S.field), t(S.what)]} rows={rows.map(([k, v]) => [<C>{k}</C>, t(v)])} />
const Call = ({ how, path }: { how: 'GET' | 'POST'; path: string }) => <p className="flex flex-wrap items-center gap-3"><span className={how === 'GET' ? 'dev-get' : 'dev-post'}>{how}</span><C>{path}</C></p>

const LARIS: [null, string] = [null, 'LARIS']
const WAYS = (): [string, Text, Text, [IconName | null, string][]][] => [
  ['prices', S.calls, S.p1, [['settings', t(S.nYou)], LARIS, ['revenue', t(S.nPrice)]]],
  ['read', S.read, S.p4, [['settings', t(S.nYou)], ['check', t(S.nOwner)], LARIS]],
  ['events', S.events, S.p2, [LARIS, ['lock', t(S.nSigned)], ['bell', t(S.nSrv)]]],
  ['ai', S.ai, S.p3, [['ask', t(S.nAi)], ['check', t(S.nOwner)], LARIS]],
]
const Go = ({ to, children }: { to: string; children: ReactNode }) => <a className="link" href={`#/developers/${to}`}>{children}</a>

const Overview = () => (<>
  <Part id="need" h={S.need}>
    <DocTable head={[t(S.want), t(S.use), t(S.bring)]} rows={[[t(S.p1), <Go to="prices">{t(S.calls)}</Go>, t(S.b1)], [t(S.p4), <Go to="read">{t(S.read)}</Go>, t(S.b4)], [t(S.p2), <Go to="events">{t(S.events)}</Go>, t(S.b2)], [t(S.p3), <Go to="ai">{t(S.ai)}</Go>, t(S.b3)]]} />
  </Part>
  <Part id="leaves" h={S.leaves}>
    <p>{t(S.leaves1)}</p>
    <DocTable head={[t(S.way), t(S.gives), t(S.never)]} rows={[[t(S.calls), t(S.g1), t(S.n1)], [t(S.read), t(S.g4), t(S.n4)], [t(S.events), t(S.g2), t(S.n2)], [t(S.ai), t(S.g3), t(S.n3)]]} />
  </Part>
  <Part id="all" h={S.all}>
    <ul className="dev-index">{PAGES.map(p => <li key={p.id}><a href={`#/developers/${p.id}`}><span className="font-semibold">{t(p.name)}</span><span className="text-muted">{t(p.lead)}</span></a></li>)}</ul>
  </Part>
</>)

function Connect({ host }: { host: string }) {
  const [tool, setTool] = useState<'cc' | 'ag' | 'other'>('cc')
  return (<>
    <Segments label={t(S.pick)} name="dev-tool" of={[['cc', 'Claude Code'], ['ag', 'Antigravity'], ['other', t(S.other)]]} value={tool} set={setTool} />
    {tool === 'cc' ? <><Code name="Claude Code">{`claude mcp add --transport http --scope user \\
  laris ${host}/api/mcp`}</Code><p>{t(S.cc)}</p></>
      : tool === 'ag' ? <><p>{t(S.ag)}</p><Code name="mcp_config.json">{`{ "mcpServers": { "laris": {\n  "serverUrl": "${host}/api/mcp"\n} } }`}</Code></>
        : <><p>{t(S.other1)}</p><Code name="MCP">{`${host}/api/mcp\n\n# without a browser:\nAuthorization: Bearer YOUR_API_KEY`}</Code></>}
  </>)
}

const PAGES: Page[] = [
  { id: 'start', name: S.start, lead: S.startP, body: ({ host, languages, code }) => (<>
    <Part id="key" h={S.getKey} side={<><Code name={t(S.addr)}>{host}</Code><p className="text-sm text-muted">{t(S.addr1)}</p></>}>
      <ol className="dev-steps">{[S.k1, S.k2, S.k3, S.k4].map(k => <li key={k.en}>{t(k)}</li>)}</ol>
      <p>{t(S.start2)}</p>
      <p><a className="btn btn-primary min-h-11" href="#/api-access">{t(S.open)}</a></p>
    </Part>
    <Part id="first" h={S.first} side={<>{languages}<Code name={code}>{FIRST(host)[code]}</Code></>}>
      <p>{t(S.first1)}</p><Code name={t(S.answer)}>{RECIPES}</Code>
    </Part>
    <Part id="care" h={S.care}>
      <DocTable head={[t(S.can), t(S.then)]} rows={[[S.c1, S.t1], [S.c2, S.t2], [S.c3, S.t3], [S.c4, S.t4]].map(r => r.map(x => t(x)))} />
      <p>{t(S.care1)}</p>
    </Part>
  </>) },
  { id: 'prices', name: S.calls, lead: S.p1, body: ({ host, languages, code }) => (<>
    <Part id="call" h={S.cPrice} side={<>{languages}<Code name={code}>{ASK(host)[code]}</Code><Code name={t(S.answer)}>{ANSWER}</Code></>}>
      <Call how="POST" path="/api/v1/quote-price" />
      <p>{t(S.calls1)}</p>
      <h3>{t(S.send)}</h3>
      <Fields rows={[['items', S.q1], ['items[].recipe_key', S.q2], ['items[].qty', S.q3], ['customer', S.q4]]} />
      <p>{t(S.q5)}</p>
      <h3>{t(S.back)}</h3>
      <Fields rows={[['lines', S.a1], ['lines[].unit_price', S.a2], ['lines[].line_total', S.a3], ['total', S.a4], ['currency', S.a8], ['needs_review', S.a5], ['below_margin_floor', S.a6], ['ai_used', S.a7]]} />
    </Part>
    <Part id="recipes" h={S.cRecipes} side={<Code name={t(S.answer)}>{RECIPES}</Code>}>
      <Call how="GET" path="/api/v1/recipes" />
      <Fields rows={[['recipe_key', S.f1], ['description', S.f2], ['uom', S.f3], ['fixed_rate', S.f4]]} />
    </Part>
    <Part id="good" h={S.good}><List of={[S.h1, S.h2, S.h3]} /></Part>
  </>) },
  { id: 'read', name: S.read, lead: S.p4, body: ({ host, languages, code }) => (<>
    <Part id="lists" h={S.lists} side={<>{languages}<Code name={code}>{LISTS(host)[code]}</Code><Code name={t(S.answer)}>{ORDERS}</Code></>}>
      <p>{t(S.read1)}</p>
      <DocTable head={[t(S.lists), t(S.back), t(S.filter)]} rows={[[<C>/api/v1/orders</C>, t(S.rOrd), <C>status, since</C>], [<C>/api/v1/papers</C>, t(S.rPap), <C>kind, order_id, since</C>], [<C>/api/v1/customers</C>, t(S.rCus), <C>q</C>], [<C>/api/v1/key</C>, t(S.rKey), '']]} />
      <p className="dev-safe"><Icon name="lock" className="mt-0.5 size-5 shrink-0" /><span>{t(S.care2)}</span></p>
    </Part>
    <Part id="more" h={S.more}><p>{t(S.more1)}</p><p>{t(S.more2)}</p><p><Go to="events">{t(S.events)}</Go></p></Part>
    <Part id="map" h={S.map} side={<Code name="OpenAPI">{`${host}/api/v1/openapi.json`}</Code>}><p>{t(S.map1)}</p></Part>
  </>) },
  { id: 'events', name: S.events, lead: S.p2, body: ({ code, setCode }) => (<>
    <Part id="list" h={S.ev}>
      <p>{t(S.events1)}</p>
      <DocTable head={[t(S.ev), t(S.when)]} rows={[
        [<C>job.created</C>, t(S.eNew)], [<C>job.done</C>, t(S.eDone)],
        [<><C>proforma.issued</C> <C>delivery_order.issued</C> <C>invoice.issued</C> <C>receipt.issued</C> <C>credit_note.issued</C></>, t(S.eDoc)],
        [<C>payment.recorded</C>, t(S.ePay)], [<C>delivery.signed</C>, t(S.eSign)]]} />
    </Part>
    <Part id="sent" h={S.sent} side={<Code name={t(S.sent)}>{`POST\nX-Laris-Signature: sha256=<hex>\nContent-Type: application/json\n\n${MESSAGE.replace(/, /g, ',\n ')}`}</Code>}>
      <Fields rows={[['event', S.m1], ['id', S.m2], ['ref', S.m3], ['at', S.m4]]} />
    </Part>
    <Part id="try" h={S.try}><p>{t(S.try1)}</p></Part>
    <Part id="rules" h={S.rules}><List of={[S.r1, S.r2, S.r3, S.r4, S.r5]} /></Part>
    <Part id="sign" h={S.nSigned} side={'subtle' in crypto ? <SignatureTest /> : undefined}>
      <p>{t(S.events3)}</p>
      <Segments label={t(S.lang)} name="dev-sign" of={[['Python', 'Python'], ['Node.js', 'Node.js']]} value={code === 'Node.js' ? 'Node.js' : 'Python'} set={setCode} />
      <Code name={code === 'Node.js' ? 'Node.js' : 'Python'}>{code === 'Node.js' ? JS : PY}</Code>
    </Part>
  </>) },
  { id: 'ai', name: S.ai, lead: S.p3, body: ({ host }) => (<>
    <Part id="connect" h={S.conn} side={<Connect host={host} />}>
      <p>{t(S.ai1)}</p><p>{t(S.ai2)}</p>
      <p className="dev-safe"><Icon name="lock" className="mt-0.5 size-5 shrink-0" /><span>{t(S.safe)}</span></p>
    </Part>
    <Part id="tools" h={S.toolsH} side={<><Code name="search">{SEARCH}</Code><Code name={t(S.answer)}>{FOUND}</Code></>}>
      <DocTable head={[t(S.tool), t(S.send), t(S.back)]} rows={[[<C>search</C>, t(S.z1), t(S.tSearch)], [<C>list_products</C>, t(S.z0), t(S.tList)], [<C>price_items</C>, t(S.z2), t(S.tPrice)], [<C>list_orders</C>, t(S.z3), t(S.tOrders)], [<C>list_businesses</C>, t(S.z0), t(S.tMany)]]} />
    </Part>
    <Part id="owner" h={S.decide}><DocTable head={[t(S.setting), t(S.what)]} rows={[[S.o1, S.o1p], [S.o2, S.o2p], [S.o3, S.o3p], [S.o4, S.o4p]].map(r => r.map(x => t(x)))} /></Part>
    <Part id="build" h={S.build}><DocTable head={[t(S.setting), t(S.what)]} rows={[[t(S.w1), t(S.w1p)], [t(S.w2), '2025-06-18, 2025-03-26, 2024-11-05'], [t(S.w3), t(S.w3p)], [t(S.w4), <C>/.well-known/oauth-protected-resource/api/mcp</C>], [t(S.w5), t(S.w5p)]]} /></Part>
  </>) },
  { id: 'plugin', name: S.plugin, lead: S.pluginP, body: ({ host }) => (<>
    <Part id="install" h={S.install} side={<><Code name="Claude Code">{'/plugin marketplace add lkaixian/laris\n/plugin install laris@laris'}</Code><p>{t(S.cc)}</p><Code name="Antigravity">{'git clone https://github.com/lkaixian/laris\nagy plugin install laris/plugins/laris'}</Code><p>{t(S.pl2)}</p><Code name="Claude">{`${host}/api/mcp`}</Code></>}>
      <p>{t(S.pl1)}</p><p>{t(S.ai1)}</p>
      <h3>{t(S.asks)}</h3><List of={[S.s1, S.s2, S.s3]} />
      <p><a className="btn min-h-11" href="https://github.com/lkaixian/laris/tree/master/plugins/laris" target="_blank" rel="noreferrer">{t(S.src)}</a></p>
    </Part>
    <Part id="mine" h={S.mine}><p>{t(S.mine1)}</p><DocTable head={[t(S.setting), t(S.what)]} rows={[[S.my1, S.my1p], [S.my2, S.my2p], [S.my3, S.my3p], [S.my4, S.my4p]].map(r => r.map(x => t(x)))} />
      <p><a className="btn min-h-11" href="#/api-access">{t(S.open)}</a></p></Part>
    <Part id="own" h={S.own}><p>{t(S.pl3)}</p><p><Go to="ai">{t(S.ai)}</Go></p></Part>
  </>) },
  { id: 'examples', name: S.examples, lead: S.examplesP, body: ({ host }) => (<>
    <Part id="website" h={S.e1} side={<Code name="price.mjs">{PRICE_SERVER(host)}</Code>}>
      <Flow nodes={[['home', t(S.nPage)], ['settings', t(S.nSrv)], LARIS]} />
      <p>{t(S.e1p)}</p><Code name="GET /?product=signboard_60x30&qty=2">{'{ "total": "170.00" }'}</Code><p>{t(S.e1n)}</p>
    </Part>
    <Part id="keep" h={S.e2} side={<Code name="events.py">{RECEIVER}</Code>}>
      <Flow nodes={[LARIS, ['settings', t(S.nSrv)], ['check', 'events.jsonl']]} />
      <p>{t(S.e2p)}</p><p>{t(S.e2n)}</p>
    </Part>
  </>) },
  { id: 'errors', name: S.limits, lead: S.errorsP, body: () => (<>
    <Part id="shape" h={S.back} side={<Code name="JSON">{'{\n  "error": {\n    "code": "unknown_recipe",\n    "message": "unknown recipe_key: nope",\n    "request_id": "a806a0438d9c",\n    "retryable": false,\n    "unknown": ["nope"]\n  }\n}'}</Code>}>
      <p>{t(S.shape)}</p>
      <Fields rows={[['code', S.y1], ['message', S.y2], ['request_id', S.y3], ['retryable', S.y4], ['retry_after', S.y5]]} />
    </Part>
    <Part id="codes" h={S.codes}><DocTable head={[t(S.code), t(S.mean)]} rows={([['401 bad_key', S.xKey], ['403 not_allowed', S.xNot], ['403 ip_blocked', S.xIp], ['403 not_an_mcp_key', S.xMcp], ['403 ai_consent_required', S.xAi], ['403 paused, expired', S.xOff], ['413 too_large', S.xBig], ['422 unknown_recipe', S.xRec], ['422 invalid_request', S.xBad], ['429 slow_down', S.xSlow], ['5xx', S.x5]] as [string, Text][]).map(([c, m]) => [<C>{c}</C>, t(m)])} /></Part>
    <Part id="limits" h={S.lim}><DocTable head={[t(S.limit), t(S.what)]} rows={[[t(S.l1), t(S.l1v)], [t(S.l2), '16 KB'], [t(S.l3), '50'], [t(S.l4), t(S.l4v)], [t(S.l5), t(S.l5v)], [t(S.l6), '20']]} /></Part>
  </>) },
  { id: 'rely', name: S.rest, lead: S.restP, body: () => (<>
    <Part id="same" h={S.meant}><p>{t(S.rest1)}</p><List of={[S.v1, S.v2, S.v3]} /><p><a className="btn min-h-11" href="#/report">{t(S.ask)}</a></p></Part>
    {!OWN && <Part id="own" h={S.own}><p>{t(S.own1)}</p><p><a className="link" href="#/enterprise">LARIS Enterprise</a></p></Part>}
    <Part id="weak" h={S.weak}><p>{t(S.weak1)}</p></Part>
  </>) },
]

export function Developers({ arg, dark, setDark }: { arg?: string; dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang()
  const [code, setCode] = useState<Language>('curl')
  const top = useRef<HTMLHeadingElement>(null), came = useRef(false)
  const n = PAGES.findIndex(p => p.id === arg), page = PAGES[n], after = PAGES[n + 1]
  const title = page ? page.name : S.title
  useEffect(() => { document.title = 'LARIS · ' + t(title, lang) }, [title, lang])
  useEffect(() => {  // from one of these pages to another: start at its title
    if (came.current) { scrollTo(0, 0); top.current?.focus({ preventScroll: true }) }
    came.current = true
  }, [arg])
  const languages = <Segments label={t(S.lang)} name="dev-lang" of={LANGUAGES.map(l => [l, l] as const)} value={code} set={setCode} />
  const links = [{ id: '', name: S.over }, ...PAGES].map(p => <a key={p.id} className="sup-link min-h-11" href={'#/developers' + (p.id && '/' + p.id)} aria-current={(page?.id ?? '') === p.id ? 'page' : undefined}>{t(p.name)}</a>)
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="support" />
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-7xl px-4 py-8 outline-none md:py-10">
        {!page && <div className="pub-band mb-8 grid gap-10 p-6 md:p-12 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:items-center">
          <div>
            <p className="mb-2"><a className="inline-flex min-h-11 items-center font-semibold underline underline-offset-4 hover:text-[#7fe3ff]" href="#/support?at=developers">{t(S.support)}</a></p>
            <h1 ref={top} tabIndex={-1} className="text-balance text-3xl font-bold leading-tight tracking-tight outline-none [overflow-wrap:anywhere] md:text-5xl [&:lang(ta)]:text-2xl">{t(S.title)}</h1>
            <p className="mt-4 max-w-xl text-md text-[#d5e4ee] md:text-lg">{t(S.lead)}</p>
            <p className="mt-7"><a className="lp-btn lp-btn-white" href="#/developers/start">{t(S.start)}</a></p>
          </div>
          <nav aria-label={t(S.ways)}>
            <ul className="dev-ways">{WAYS().map(([id, name, what, nodes]) => (
              <li key={id}><a href={`#/developers/${id}`}>
                <span className="flex items-center justify-between gap-3 text-md font-semibold">{t(name)}<Icon name="right" className="size-5 shrink-0" /></span>
                <span className="mt-1 block text-base text-[#d5e4ee]">{t(what)}</span>
                <Flow nodes={nodes} /></a></li>))}</ul>
          </nav>
        </div>}
        <div className="gap-8 xl:grid xl:grid-cols-[13rem_minmax(0,1fr)]">
          <details key={arg} className="dev-menu xl:hidden"><summary>{t(S.contents)}<Icon name="down" className="size-5 shrink-0" /></summary><nav aria-label={t(S.contents)} className="grid gap-1 sm:grid-cols-2">{links}</nav></details>
          <nav aria-label={t(S.contents)} className="hidden xl:sticky xl:top-24 xl:grid xl:gap-1 xl:self-start">{links}</nav>
          <div className="ent dev-sheet">
            {page && <header className="dev-head"><p className="flex items-center gap-2 text-sm"><a className="link inline-flex min-h-11 items-center" href="#/support?at=developers">{t(S.support)}</a><span aria-hidden>/</span><a className="link inline-flex min-h-11 items-center" href="#/developers">{t(S.title)}</a></p>
              <h1 ref={top} tabIndex={-1} className="mt-2 text-balance text-3xl font-bold leading-tight tracking-tight outline-none md:text-4xl [&:lang(ta)]:text-2xl">{t(page.name)}</h1>
              <p className="mt-3 max-w-2xl text-md text-muted">{t(page.lead)}</p></header>}
            {page ? page.body({ host: location.origin, languages, code, setCode }) : <Overview />}
            {after && page && <p className="dev-next"><a href={`#/developers/${after.id}`}><span className="text-sm text-muted">{t(S.next)}</span><span className="flex items-center gap-2 text-md font-semibold">{t(after.name)}<Icon name="right" className="size-5" /></span></a></p>}
          </div>
        </div>
      </main>
      <SiteFooter />
    </div>
  )
}
