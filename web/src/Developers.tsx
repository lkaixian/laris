import { Fragment, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { SITE_NAV, SiteFooter, SiteHeader } from './SiteChrome'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { Code, Segments } from './Code'
import { DocTable } from './DocTable'
import { Icon } from './icons'
import type { IconName } from './icons'
import { S } from './developers/text'
import { APIS, errorBody, RECIPES, request } from './developers/api'
import type { Api, Field } from './developers/api'
import { FIRST, FOUND, JS, LANGUAGES, LISTS, MESSAGE, PRICE_SERVER, PY, RECEIVER, SEARCH } from './developers/code'
import { CLAW, clawAdd, CODEX, codexAdd } from './aiLimits'
import { WORDS } from './templateWords'
import { SHOP_WORDS } from './shopWords'
import { OWN } from './own'
import type { Language } from './developers/code'

// Public pages for people who connect their own programs: #/developers and #/developers/<page>. Words in developers/text.ts, samples in developers/code.ts.
// Reading this as: a reference for the person a shop owner asks to connect something, in the ocean and white glass look, dial ENERGY 2 / RHYTHM 2 / MOTION 1.
// The overview answers "which one do I need"; every other page does one job, with the words beside the code they explain.

const C = ({ children }: { children: string }) => <code>{children}</code>

// Who talks to whom, left to right.
const Flow = ({ nodes }: { nodes: [IconName | null, string][] }) => (
  <ol className="dev-flow">{nodes.map(([icon, name]) => <li key={name}>{icon ? <Icon name={icon} className="size-4 shrink-0" /> : <img src="/brand/laris-mark.png" alt="" className="h-4 w-auto" />}{name}</li>)}</ol>
)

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
type Page = { id: string; name: Text; lead: Text; how?: Api['how']; under?: string; body: (c: Ctx) => ReactNode }  // under: the group page above it
const Part = ({ id, h, children, side }: { id: string; h: Text; children: ReactNode; side?: ReactNode }) => (
  <section aria-labelledby={'dev-' + id} className={`dev-part ${side ? 'dev-two' : ''}`}>
    <div className="dev-words"><h2 id={'dev-' + id}>{t(h)}</h2>{children}</div>
    {side && <div className="dev-side">{side}</div>}
  </section>
)
const List = ({ of }: { of: Text[] }) => <ul>{of.map(x => <li key={x.en}>{t(x)}</li>)}</ul>
const Fields = ({ rows }: { rows: [string, Text][] }) => <DocTable head={[t(S.field), t(S.what)]} rows={rows.map(([k, v]) => [<C>{k}</C>, t(v)])} />
const How = ({ how }: { how: Api['how'] }) => <span className={how === 'GET' ? 'dev-get' : 'dev-post'}>{how}</span>

// One field a line: name, type, whether it must be there, and what it means.
const Params = ({ h, rows, tags }: { h: Text; rows: Field[]; tags?: boolean }) => (<>
  <h3>{t(h)}</h3>
  <dl className="dev-fields">{rows.map(([name, type, what, need, values]) => (
    <div key={name}>
      <dt><C>{name}</C> <span className="text-muted">{type}</span>{tags && need && <span className={need === 'required' ? 'dev-must' : 'text-muted'}>{t(need === 'required' ? S.req : S.opt)}</span>}</dt>
      <dd>{t(S[what])}{values && <span className="dev-values"><span className="text-muted">{t(S.oneOf)}</span>{values.split(', ').map(v => <C key={v}>{v}</C>)}</span>}</dd>
    </div>))}</dl>
</>)

// The page of one call: what it takes on the left, the request and each answer on the right.
function Endpoint({ a, host, languages, code }: { a: Api } & Ctx) {
  const [status, setStatus] = useState('200')
  const bad = a.bad.find(([n]) => String(n) === status)
  return (
    <section className="dev-part dev-two" aria-label={t(S[a.name])}>
      <div className="dev-words">
        <p className="dev-url"><How how={a.how} /><code><span className="text-muted">{host}</span>{a.path}</code></p>
        {a.tick && <p className="dev-safe"><Icon name="lock" className="mt-0.5 size-5 shrink-0" /><span>{t(S.needTick)}</span></p>}
        <Params h={S.hdr} tags rows={[['X-API-Key', 'string', 'hKey', 'required']]} />
        {a.query && <Params h={S.inUrl} tags rows={a.query} />}
        {a.body && <><Params h={S.inBody} tags rows={a.body} /><p>{t(S.q5)}</p></>}
        <Params h={S.back} rows={a.back} />
      </div>
      <div className="dev-side">
        <h2 className="dev-h">{t(S.sReq)}</h2>{languages}
        <Code name={code}>{request(host, a)[code]}</Code>
        <h2 className="dev-h">{t(S.sRes)}</h2>
        <Segments label={t(S.sRes)} name="dev-status" of={['200', ...a.bad.map(([n]) => String(n))].map(n => [n, n] as const)} value={status} set={setStatus} />
        <Code name={bad ? `${bad[0]} ${bad[1]}` : '200 OK'}>{bad ? errorBody(bad) : a.answer}</Code>
        <p><Go to="errors">{t(S.codes)}</Go></p>
      </div>
    </section>
  )
}
const Cards = ({ of }: { of: string[] }) => <ul className="dev-cards">{APIS.filter(a => of.includes(a.id)).map(a => <li key={a.id}><a href={`#/developers/${a.id}`}><How how={a.how} /><span>{t(S[a.name])}</span><Icon name="right" className="ml-auto size-5 shrink-0" /></a></li>)}</ul>
const call = (id: string, under?: string): Page => { const a = APIS.find(x => x.id === id)!; return { id, under, how: a.how, name: S[a.name], lead: S[a.lead], body: c => <Endpoint key={id} a={a} {...c} /> } }
const PRICES = ['recipes', 'quote-price'], RECORDS = ['orders', 'papers', 'customers', 'form-answers']

const LARIS: [null, string] = [null, 'LARIS']
const WAYS = (): [string, Text, Text, [IconName | null, string][]][] => [
  ['prices', S.calls, S.p1, [['settings', t(S.nYou)], LARIS, ['revenue', t(S.nPrice)]]],
  ['read', S.read, S.p4, [['settings', t(S.nYou)], ['check', t(S.nOwner)], LARIS]],
  ['events', S.events, S.p2, [LARIS, ['lock', t(S.nSigned)], ['bell', t(S.nSrv)]]],
  ['ai', S.ai, S.p3, [['ask', t(S.nAi)], ['check', t(S.nOwner)], LARIS]],
]
// A form as a file (src/form_file.py); tests/test_form_file.py compares the names with the server's.
const FORM_JSON = `{
  "title": "Order",
  "questions": [
    {
      "type": "product",
      "label": "What would you like, and how many?",
      "required": true,
      "many": true
    },
    {
      "type": "choice",
      "label": "How will you get it?",
      "options": ["Pick up", "Delivery"]
    }
  ]
}`
const FORM_YAML = `title: Order
questions:
  - type: product
    label: What would you like, and how many?
    required: yes
    many: yes
  - type: choice
    label: How will you get it?
    options:
      - Pick up
      - Delivery`
const FORM_FIELDS: [string, Text, string][] = [['title', S.k_title, ''], ['intro', S.k_intro, ''], ['thanks', S.k_thanks, ''], ['button', S.k_button, ''], ['lang', S.k_lang, 'en, ms, zh, ta'], ['accent', S.k_accent, '#0b6b4a'], ['design', S.k_design, ''],
  ['show_logo', S.k_logo, 'true, false'], ['to_enquiry', S.k_enq, 'true, false'], ['need', S.k_need, 'either, phone, email, both'], ['code', S.k_code, '60']]
const QUESTION_FIELDS: [string, Text, string][] = [['type', S.k_type, 'short, long, choice, choices, date, number, size, product, photo'], ['label', S.k_label, ''], ['help', S.k_help, ''], ['required', S.k_required, 'true, false'],
  ['options', S.k_options, ''], ['many', S.k_many, 'true, false'], ['check', S.k_check, 'digits, email, phone, link'], ['must', S.k_must, ''], ['min', S.k_min, ''], ['max', S.k_max, ''], ['id', S.k_id, '']]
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
    {GROUPS.map((g, i) => <Fragment key={i}>{g.h && <h3>{t(g.h)}</h3>}<ul className="dev-index">{g.pages.filter(p => !p.under).map(p => <li key={p.id}><a href={`#/developers/${p.id}`}><span className="font-semibold">{t(p.name)}</span><span className="text-muted">{t(p.lead)}</span></a></li>)}</ul></Fragment>)}
  </Part>
</>)

function Connect({ host }: { host: string }) {
  const [tool, setTool] = useState<'cc' | 'ag' | 'cx' | 'oc' | 'other'>('cc')
  return (<>
    <Segments label={t(S.pick)} name="dev-tool" of={[['cc', 'Claude Code'], ['ag', 'Antigravity'], ['cx', 'Codex'], ['oc', 'OpenClaw'], ['other', t(S.other)]]} value={tool} set={setTool} />
    {tool === 'cc' ? <><Code name="Claude Code">{`claude mcp add --transport http --scope user \\
  laris ${host}/api/mcp`}</Code><p>{t(S.cc)}</p></>
      : tool === 'ag' ? <><p>{t(S.ag)}</p><Code name="mcp_config.json">{`{ "mcpServers": { "laris": {\n  "serverUrl": "${host}/api/mcp"\n} } }`}</Code></>
      : tool === 'cx' ? <><Code name="Codex">{codexAdd(`${host}/api/mcp`)}</Code><p>{t(CODEX)}</p></>
      : tool === 'oc' ? <><Code name="OpenClaw">{clawAdd(`${host}/api/mcp`)}</Code><p>{t(CLAW)}</p></>
        : <><p>{t(S.other1)}</p><Code name="MCP">{`${host}/api/mcp\n\n# without a browser:\nAuthorization: Bearer YOUR_API_KEY`}</Code></>}
  </>)
}

// English on purpose: it is what the AI reads.
const SITE_HTML = `<h1>{{shop.name}}</h1>
<a href="{{shop.enquiry}}">Send an enquiry</a>

<ul>
  <!-- products category="Signs" limit="6" -->
  <li>
    <img src="{{product.image}}" alt="">
    <h2>{{product.name}}</h2>
    <p>{{product.sizes}}</p>
    <a href="{{product.enquiry}}">Ask about this</a>
  </li>
  <!-- /products -->
</ul>`
const SITE_JS = `const { shop, products } =
  await (await fetch('laris/shop.json')).json()

for (const p of products)
  console.log(p.name, p.category, p.sizes,
              p.image, p.enquiry)`
const TEMPLATE_ASK = `Restyle the attached Word file to look like
the attached picture of my paper.

Rules:
- Keep it a plain .docx under 2 MB. No macros,
  embedded objects or links to other files.
- LARIS fills in the text in double braces.
  Use only these, spelled exactly like this:
${WORDS.map((w, i) => `${i % 2 ? ' ' : '\n  '}{{${w[0]}}}`).join('').slice(1)}
- Keep all {{line.…}} words in ONE table row.
  That row repeats for every item.
- Do not type sample names or amounts in place
  of a word in double braces.
- Tell me which of them you left out.`

const START: Page[] = [
  { id: 'start', name: S.start, lead: S.startP, body: ({ host, languages, code }) => (<>
    <Part id="key" h={S.getKey} side={<><Code name={t(S.addr)}>{host}</Code><p className="text-sm text-muted">{t(S.addr1)}</p></>}>
      <ol className="dev-steps">{[S.k1, S.k2, S.k3, S.k4].map(k => <li key={k.en}>{t(k)}</li>)}</ol>
      <p>{t(S.start2)}</p>
      <p><a className="btn btn-primary min-h-11" href="#/api-access">{t(S.open)}</a></p>
    </Part>
    <Part id="first" h={S.first} side={<>{languages}<Code name={code}>{FIRST(host)[code]}</Code></>}>
      <p>{t(S.first1)}</p><Code name={t(S.answer)}>{RECIPES}</Code>
    </Part>
  </>) },
  { id: 'auth', name: S.auth, lead: S.authP, body: ({ host }) => (<>
    <Part id="send" h={S.hdr} side={<><Code name="X-API-Key">{`curl ${host}/api/v1/key \\\n  -H "X-API-Key: YOUR_API_KEY"`}</Code><Code name="Authorization">{`curl ${host}/api/v1/key \\\n  -H "Authorization: Bearer YOUR_API_KEY"`}</Code></>}>
      <p>{t(S.auth1)}</p><p>{t(S.auth2)}</p><p>{t(S.start2)}</p>
    </Part>
    <Part id="may" h={S.may}>
      <DocTable head={[t(S.thePages), t(S.okWhen)]} rows={[[<Go to="prices">{t(S.calls)}</Go>, t(S.always)], ...RECORDS.map(id => { const a = APIS.find(x => x.id === id)!; return [<Go to={id}>{t(S[a.name])}</Go>, t(S.ticked)] })]} />
      <p>{t(S.may1)}</p>
    </Part>
    <Part id="care" h={S.care}>
      <DocTable head={[t(S.can), t(S.then)]} rows={[[S.c1, S.t1], [S.c2, S.t2], [S.c3, S.t3], [S.c4, S.t4]].map(r => r.map(x => t(x)))} />
      <p>{t(S.care1)}</p>
    </Part>
  </>) },
  { id: 'errors', name: S.errs, lead: S.errorsP, body: () => (<>
    <Part id="shape" h={S.back} side={<Code name="JSON">{'{\n  "error": {\n    "code": "unknown_recipe",\n    "message": "unknown recipe_key: nope",\n    "request_id": "a806a0438d9c",\n    "retryable": false,\n    "unknown": ["nope"]\n  }\n}'}</Code>}>
      <p>{t(S.shape)}</p>
      <Fields rows={[['code', S.y1], ['message', S.y2], ['request_id', S.y3], ['retryable', S.y4], ['retry_after', S.y5]]} />
    </Part>
    <Part id="codes" h={S.codes}><DocTable head={[t(S.code), t(S.mean)]} rows={([['401 bad_key', S.xKey], ['403 not_allowed', S.xNot], ['403 ip_blocked', S.xIp], ['403 not_an_mcp_key', S.xMcp], ['403 ai_consent_required', S.xAi], ['403 paused, expired', S.xOff], ['413 too_large', S.xBig], ['422 unknown_recipe', S.xRec], ['422 invalid_request', S.xBad], ['429 slow_down', S.xSlow], ['5xx', S.x5]] as [string, Text][]).map(([c, m]) => [<C>{c}</C>, t(m)])} /></Part>
  </>) },
  { id: 'limits', name: S.lim, lead: S.limsP, body: () => (<>
    <Part id="limits" h={S.what}><DocTable head={[t(S.limit), t(S.what)]} rows={[[t(S.l1), t(S.l1v)], [t(S.l2), '16 KB'], [t(S.l3), '50'], [t(S.l4), t(S.l4v)], [t(S.l5), t(S.l5v)], [t(S.l6), '20']]} /></Part>
    <Part id="wait" h={S.over1}><p>{t(S.over2)}</p><List of={[S.over3, S.over4, S.over5]} /></Part>
  </>) },
  { id: 'openapi', name: S.oas, lead: S.oasP, body: ({ host }) => (<>
    <Part id="map" h={S.map} side={<Code name="OpenAPI">{`${host}/api/v1/openapi.json`}</Code>}><p>{t(S.map1)}</p><p><a className="btn min-h-11" href="/api/v1/openapi.json" target="_blank" rel="noreferrer">openapi.json</a></p></Part>
    <Part id="tools" h={S.oasAi}><p>{t(S.oasAi1)}</p><p><Go to="ai">{t(S.ai)}</Go></p></Part>
  </>) },
]
const API: Page[] = [
  { id: 'prices', name: S.calls, lead: S.p1, body: () => (<>
    <Part id="call" h={S.thePages}><p>{t(S.calls1)}</p><Cards of={PRICES} /></Part>
    <Part id="good" h={S.good}><List of={[S.h1, S.h2, S.h3]} /></Part>
  </>) },
  ...PRICES.map(id => call(id, 'prices')),
  { id: 'read', name: S.read, lead: S.p4, body: ({ languages, code, host }) => (<>
    <Part id="lists" h={S.thePages}><p>{t(S.read1)}</p><Cards of={RECORDS} /><p className="dev-safe"><Icon name="lock" className="mt-0.5 size-5 shrink-0" /><span>{t(S.care2)}</span></p></Part>
    <Part id="more" h={S.more} side={<>{languages}<Code name={code}>{LISTS(host)[code]}</Code></>}><p>{t(S.more1)}</p><p>{t(S.more2)}</p><p><Go to="events">{t(S.events)}</Go></p></Part>
  </>) },
  ...RECORDS.map(id => call(id, 'read')),
  call('key'),
]
const MORE: Page[] = [
  { id: 'events', name: S.events, lead: S.p2, body: ({ code, setCode }) => (<>
    <Part id="list" h={S.ev}>
      <p>{t(S.events1)}</p>
      <DocTable head={[t(S.ev), t(S.when)]} rows={[
        [<C>enquiry.created</C>, t(S.eEnq)],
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
  { id: 'n8n', name: S.n8n, lead: S.n8nP, body: ({ host }) => (<>
    <Part id="files" h={S.n8nT}>
      <p>{t(S.n8nT1)}</p>
      <DocTable head={[t(S.n8nW), t(S.n8nF)]} rows={([[S.n8nA, 'laris-new-enquiry'], [S.n8nB, 'laris-payment-recorded'], [S.n8nC, 'laris-assistant']] as const).map(([what, f]) => [t(what), <a className="link" href={`/n8n/${f}.json`} download aria-label={`${t(S.n8nD)}: ${t(what)}`}>{f}.json</a>])} />
      <p><a className="btn min-h-11" href="#/support/n8n">{t(S.tplGuide)}</a></p>
    </Part>
    <Part id="nodes" h={S.n8nN}>
      <DocTable head={[t(S.want), t(S.n8nNode), t(S.n8nSet)]} rows={[
        [<Go to="events">{t(S.events)}</Go>, <C>Webhook, Crypto</C>, t(S.n8nS1)],
        [<Go to="read">{t(S.read)}</Go>, <C>HTTP Request</C>, t(S.n8nS2)],
        [<Go to="ai">{t(S.ai)}</Go>, <><C>MCP Client</C> <C>{`${host}/api/mcp`}</C></>, t(S.n8nS3)]]} />
    </Part>
    <Part id="know" h={S.n8nK}><List of={[S.n8nK1, S.n8nK2, S.n8nK3, S.n8nK4, S.n8nK5]} /></Part>
  </>) },
  { id: 'ai', name: S.ai, lead: S.p3, body: ({ host }) => (<>
    <Part id="connect" h={S.conn} side={<Connect host={host} />}>
      <p>{t(S.ai1)}</p><p>{t(S.ai2)}</p>
      <p><a className="btn min-h-11 h-auto" href="#/support/ai-tools">{t(S.aiHelp)}</a></p>
      <p className="dev-safe"><Icon name="lock" className="mt-0.5 size-5 shrink-0" /><span>{t(S.safe)}</span></p>
    </Part>
    <Part id="tools" h={S.toolsH} side={<><Code name="search">{SEARCH}</Code><Code name={t(S.answer)}>{FOUND}</Code></>}>
      <DocTable head={[t(S.tool), t(S.send), t(S.back)]} rows={[[<C>search</C>, t(S.z1), t(S.tSearch)], [<C>list_products</C>, t(S.z0), t(S.tList)], [<C>price_items</C>, t(S.z2), t(S.tPrice)], [<C>list_orders</C>, t(S.z3), t(S.tOrders)], [<C>list_businesses</C>, t(S.z0), t(S.tMany)],
        [<C>get_document_template</C>, <C>kind, start_from</C>, t(S.tGet)], [<C>save_document_template</C>, <C>kind, edits | xml</C>, t(S.tSave)],
        [<><C>list_forms</C> <C>get_form</C></>, <C>form_id</C>, t(S.tForms)], [<C>save_form</C>, <C>form, form_id</C>, t(S.tSaveForm)], [<C>list_form_answers</C>, <C>form_id, limit</C>, t(S.tAnswers)],
        [<><C>get_website</C> <C>save_website</C></>, <C>website</C>, t(S.tSite)], [<><C>get_website_files</C> <C>upload_website_files</C></>, <C>path | files, remove, start_empty</C>, t(S.tFiles)], [<C>website_upload_link</C>, <C>what</C>, t(S.tUpload)],
        [<C>publish_website</C>, <C>which</C>, t(S.tPublish)], [<C>share_website</C>, <C>what, on</C>, t(S.tShare)]]} />
      <p>{t(S.tTick)}</p>
    </Part>
    <Part id="hints" h={S.hintH}>
      <p>{t(S.hint1)}</p>
      <DocTable head={[t(S.tool), t(S.hintR), t(S.hintD), t(S.hintI), t(S.hintO)]} rows={[[<C>save_document_template</C>, t(S.hintS), t(S.no), t(S.yes), t(S.no)], [<C>save_form</C>, t(S.hintF), t(S.no), t(S.no), t(S.no)], [<><C>save_website</C> <C>upload_website_files</C></>, t(S.hintW), t(S.no), t(S.yes), t(S.no)], [<><C>publish_website</C> <C>share_website</C></>, t(S.hintP), t(S.yes), t(S.yes), t(S.yes)], [t(S.hintA), t(S.yes), t(S.no), t(S.yes), t(S.no)]]} />
    </Part>
    <Part id="owner" h={S.decide}><DocTable head={[t(S.setting), t(S.what)]} rows={[[S.o1, S.o1p], [S.o2, S.o2p], [S.o3, S.o3p], [S.o4, S.o4p]].map(r => r.map(x => t(x)))} /></Part>
    <Part id="build" h={S.build}><DocTable head={[t(S.setting), t(S.what)]} rows={[[t(S.w1), t(S.w1p)], [t(S.w2), '2025-06-18, 2025-03-26, 2024-11-05'], [t(S.w3), t(S.w3p)], [t(S.w4), <C>/.well-known/oauth-protected-resource/api/mcp</C>], [t(S.w5), t(S.w5p)]]} /></Part>
  </>) },
  { id: 'plugin', name: S.plugin, lead: S.pluginP, body: ({ host }) => (<>
    <Part id="install" h={S.install} side={<><Code name="Claude Code">{'/plugin marketplace add larisniaga/laris-plugin\n/plugin install laris@laris'}</Code><p>{t(S.cc)}</p><Code name="Antigravity">{'git clone https://github.com/larisniaga/laris-plugin\nagy plugin install laris-plugin'}</Code><Code name="Codex">{'codex plugin marketplace add larisniaga/laris-plugin\ncodex plugin add laris@laris\ncodex mcp login laris'}</Code><Code name="OpenClaw">{`openclaw plugins install laris --marketplace larisniaga/laris-plugin\n${clawAdd(`${host}/api/mcp`)}`}</Code><p>{t(CLAW)}</p><p>{t(S.pl2)}</p><Code name="Claude">{`${host}/api/mcp`}</Code></>}>
      <p>{t(S.pl1)}</p><p>{t(S.ai1)}</p>
      <h3>{t(S.asks)}</h3><List of={[S.s1, S.s2, S.s3]} />
      <p><a className="btn min-h-11" href="https://github.com/larisniaga/laris-plugin" target="_blank" rel="noreferrer">{t(S.src)}</a></p>
    </Part>
    <Part id="mine" h={S.mine}><p>{t(S.mine1)}</p><DocTable head={[t(S.setting), t(S.what)]} rows={[[S.my1, S.my1p], [S.my2, S.my2p], [S.my3, S.my3p], [S.my4, S.my4p]].map(r => r.map(x => t(x)))} />
      <p><a className="btn min-h-11" href="#/api-access">{t(S.open)}</a></p></Part>
    <Part id="own" h={S.own}><p>{t(S.pl3)}</p><p><Go to="ai">{t(S.ai)}</Go></p></Part>
  </>) },
]
const LOOKS: Page[] = [
  { id: 'templates', name: S.tpl, lead: S.tplP, body: () => (<>
    <Part id="make" h={S.tplHow} side={<Code name={t(S.tplAsk)}>{TEMPLATE_ASK}</Code>}>
      <ol className="dev-steps">{[S.tpl1, S.tpl2, S.tpl3].map(x => <li key={x.en}>{t(x)}</li>)}</ol>
      <p className="dev-safe"><Icon name="lock" className="mt-0.5 size-5 shrink-0" /><span>{t(S.tplMcp)}</span></p>
      <p><a className="btn min-h-11" href="#/support/document-templates">{t(S.tplGuide)}</a></p>
    </Part>
    <Part id="rules" h={S.tplRules}><List of={[S.tplR1, S.tplR2, S.tplR3, S.tplR4]} /></Part>
    <Part id="words" h={S.tplWord}><DocTable head={[t(S.tplWord), t(S.tplPrint)]} rows={WORDS.map(([k, what]) => [<C>{`{{${k}}}`}</C>, t(what)])} /></Part>
  </>) },
  { id: 'form-files', name: S.ff, lead: S.ffP, body: ({ host }) => (<>
    <Part id="make" h={S.ffHow} side={<><Code name="form.json">{FORM_JSON}</Code><Code name="form.yaml">{FORM_YAML}</Code></>}>
      <ol className="dev-steps">{[S.ff1, S.ff2, S.ff3].map(x => <li key={x.en}>{t(x)}</li>)}</ol>
      <p className="flex flex-wrap items-center gap-2"><span>{t(S.ffGet)}:</span>{([['xlsx', 'Excel'], ['json', 'JSON'], ['yaml', 'YAML']] as const).map(([kind, name]) => <a key={kind} className="btn min-h-11" href={`${host}/api/public/form-sample?format=${kind}`}>{name}</a>)}</p>
      <p>{t(S.ffMany)}</p>
    </Part>
    <Part id="form" h={S.ffF}><DocTable head={[t(S.setting), t(S.what), '']} rows={FORM_FIELDS.map(([k, what, values]) => [<C>{k}</C>, t(what), values])} /></Part>
    <Part id="questions" h={S.ffQ}><p>{t(S.ffXl)}</p><DocTable head={[t(S.setting), t(S.what), '']} rows={QUESTION_FIELDS.map(([k, what, values]) => [<C>{k}</C>, t(what), values])} /></Part>
    <Part id="refused" h={S.ffG}><List of={[S.ffG1, S.ffG2, S.ffG3]} /></Part>
  </>) },
  { id: 'shop-website', name: S.site, lead: S.siteP, body: () => (<>
    <Part id="make" h={S.siteH}>
      <ol className="dev-steps">{[S.site1, S.site2, S.site3, S.site4].map(x => <li key={x.en}>{t(x)}</li>)}</ol>
      <p>{t(S.siteAi)}</p>
      <p><a className="btn min-h-11" href="#/support/own-shop-website">{t(S.tplGuide)}</a></p>
    </Part>
    <Part id="list" h={S.siteList} side={<Code name="index.html">{SITE_HTML}</Code>}><p>{t(S.siteL1)}</p></Part>
    <Part id="words" h={S.tplWord}><DocTable head={[t(S.tplWord), t(S.tplPrint)]} rows={SHOP_WORDS.map(([k, what]) => [<C>{`{{${k}}}`}</C>, t(what)])} /></Part>
    <Part id="json" h={S.siteJson} side={<Code name="site.js">{SITE_JS}</Code>}><p>{t(S.siteJ1)}</p></Part>
    <Part id="rules" h={S.siteRules}><List of={[S.siteR1, S.siteR2, S.siteR3, S.siteR4, S.siteR5, S.siteR6]} /></Part>
  </>) },
]
const HELP: Page[] = [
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
  { id: 'rely', name: S.rest, lead: S.restP, body: () => (<>
    <Part id="same" h={S.meant}><p>{t(S.rest1)}</p><List of={[S.v1, S.v2, S.v3]} /><p><a className="btn min-h-11" href="#/report">{t(S.ask)}</a></p></Part>
    {!OWN && <Part id="own" h={S.own}><p>{t(S.own1)}</p><p><a className="link" href="#/enterprise">LARIS Enterprise</a></p></Part>}
    <Part id="weak" h={S.weak}><p>{t(S.weak1)}</p></Part>
  </>) },
]

const GROUPS: { h?: Text; pages: Page[] }[] = [{ pages: START }, { h: S.gApi, pages: API }, { h: S.gMore, pages: MORE }, { h: S.gLook, pages: LOOKS }, { h: S.gHelp, pages: HELP }]
const PAGES = GROUPS.flatMap(g => g.pages)

export function Developers({ arg, dark, setDark }: { arg?: string; dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang()
  const [code, setCode] = useState<Language>('curl')
  const top = useRef<HTMLHeadingElement>(null), came = useRef(false)
  const n = PAGES.findIndex(p => p.id === arg), page = PAGES[n], after = PAGES[n + 1], before = PAGES[n - 1]
  const group = GROUPS.find(g => page && g.pages.includes(page)), above = PAGES.find(p => p.id === page?.under)
  const title = page ? page.name : S.title
  useEffect(() => { document.title = 'LARIS · ' + t(title, lang) }, [title, lang])
  useEffect(() => {  // from one of these pages to another: start at its title
    if (came.current) { scrollTo(0, 0); top.current?.focus({ preventScroll: true }) }
    came.current = true
  }, [arg])
  const languages = <Segments label={t(S.lang)} name="dev-lang" of={LANGUAGES.map(l => [l, l] as const)} value={code} set={setCode} />
  const link = (p: Pick<Page, 'id' | 'name' | 'how' | 'under'>) => (
    <a key={p.id} className={`sup-link min-h-11 ${p.under ? 'dev-sub' : ''}`} href={'#/developers' + (p.id && '/' + p.id)} aria-current={(page?.id ?? '') === p.id ? 'page' : undefined}>{p.how && <How how={p.how} />}<span>{t(p.name)}</span></a>)
  const links = GROUPS.map((g, i) => <div key={i} className="dev-group">{g.h && <p>{t(g.h)}</p>}{!i && link({ id: '', name: S.over })}{g.pages.map(link)}</div>)
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="developers" />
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
        <div className="gap-8 xl:grid xl:grid-cols-[15rem_minmax(0,1fr)]">
          <details key={arg} className="dev-menu xl:hidden"><summary>{t(S.contents)}<Icon name="down" className="size-5 shrink-0" /></summary><nav aria-label={t(S.contents)} className="grid gap-x-4 sm:grid-cols-2">{links}</nav></details>
          <nav aria-label={t(S.contents)} className="dev-nav hidden xl:block">{links}</nav>
          <div className="ent dev-sheet">
            {page && <header className="dev-head"><p className="flex flex-wrap items-center gap-x-2 text-sm"><a className="link inline-flex min-h-11 items-center" href="#/support?at=developers">{t(S.support)}</a><span aria-hidden>/</span><a className="link inline-flex min-h-11 items-center" href="#/developers">{t(S.title)}</a>{group?.h && <><span aria-hidden>/</span>{t(group.h)}</>}{above && <><span aria-hidden>/</span><a className="link inline-flex min-h-11 items-center" href={`#/developers/${above.id}`}>{t(above.name)}</a></>}</p>
              <h1 ref={top} tabIndex={-1} className="mt-2 text-balance text-3xl font-bold leading-tight tracking-tight outline-none md:text-4xl [&:lang(ta)]:text-2xl">{t(page.name)}</h1>
              <p className="mt-3 max-w-2xl text-md text-muted">{t(page.lead)}</p></header>}
            {page ? page.body({ host: location.origin, languages, code, setCode }) : <Overview />}
            {page && <nav className="dev-next" aria-label={t(S.contents)}>
              {before && <a href={`#/developers/${before.id}`}><Icon name="left" className="size-5 shrink-0" /><span><span className="block text-sm text-muted">{t(S.prev)}</span><span className="text-md font-semibold">{t(before.name)}</span></span></a>}
              {after && <a className="dev-after" href={`#/developers/${after.id}`}><span><span className="block text-sm text-muted">{t(S.next)}</span><span className="text-md font-semibold">{t(after.name)}</span></span><Icon name="right" className="size-5 shrink-0" /></a>}</nav>}
          </div>
        </div>
      </main>
      <SiteFooter />
    </div>
  )
}
