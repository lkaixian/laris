import { useEffect, useState } from 'react'
import { getToken } from './api'
import { keepAfter } from './after'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { SiteFooter, SiteHeader, SITE_NAV } from './SiteChrome'
import { APPROVE, approveMore, B, BUYS, DAY, DESK, FILES, FLOW, GOODS, GUARDS, INSIDE, INSTALL, KEYS, KNOWS, LOOKS, MAKE2, MAKES, OFFLINE, OWNSITE, PAGES, PICKS, PUTS, S, SAFE, SAY, SCREENS, SEES, sendQ, STATES, TICKS, WAYS, WHICH, WHO } from './productText'
import type { Pick, ProductId } from './productText'

// Public product pages (#/product/web, builder, shop, forms, desktop, android, ai), beside #/enterprise and in its style. They work signed out.
// Each page has one part to play with that shows what is special about that product; the rest is pictures of the real screens with sample data (public/shots/product-*).
type Lang = ReturnType<typeof useLang>[0]
const SIZE: Record<string, [number, number]> = { desk: [1182, 742], phone: [560, 1265] }
const size = (name: string) => SIZE[name.split('-')[0]] ?? [1440, 900]
const src = (name: string) => `./shots/product-${name}.webp`
const Pic = ({ name, alt }: { name: string; alt: string }) => {
  const [w, h] = size(name)
  return <a href={src(name)} target="_blank" rel="noreferrer" aria-label={`${alt} ${t(S.larger)}`} className="ent-pic pr-pic"><img src={src(name)} alt="" width={w} height={h} decoding="async" /></a>
}
const Phone = ({ name, alt = '' }: { name: string; alt?: string }) => <img className="pr-phone" src={src(name)} alt={alt} width={560} height={1265} decoding="async" />

/** A list to choose from beside the picture of what is chosen. */
function Tour({ id, h, items, lang }: { id: string; h: Text; items: Pick[]; lang: Lang }) {
  const [at, setAt] = useState(0)
  return (
    <section aria-labelledby={id} className="ent-care pr-tour">
      <div>
        <h2 id={id}>{t(h, lang)}</h2>
        <div className="mt-6 grid gap-1">
          {items.map((k, i) => (
            <button key={k.h.en} type="button" aria-pressed={at === i} aria-controls={`${id}-pic`} onClick={() => setAt(i)} className="pub-pick">
              <span className="block text-lg font-semibold">{t(k.h, lang)}</span><span className="mt-1 block text-md">{t(k.p, lang)}</span>
            </button>
          ))}
        </div>
      </div>
      <figure id={`${id}-pic`}><Pic name={items[at].pic} alt={t(items[at].h, lang)} /><figcaption>{t(S.real, lang)}</figcaption></figure>
    </section>
  )
}

/** A table on a wide screen, one block per row on a phone: the roles keep it a table for a screen reader either way. `mine` is the column this page is about. */
function Table({ heads, rows, lang, mine }: { heads: Text[]; rows: Text[][]; lang: Lang; mine?: number }) {
  return (
    <table role="table" className="pub-table pr-table">
      <thead role="rowgroup"><tr role="row">{heads.map((h, i) => <th role="columnheader" scope="col" key={h.en} data-mine={i === mine || undefined}>{i ? t(h, lang) : <span className="sr-only">{t(h, lang)}</span>}</th>)}</tr></thead>
      <tbody role="rowgroup">{rows.map(([h, ...cells]) => (
        <tr role="row" key={h.en}><th role="rowheader" scope="row">{t(h, lang)}</th>
          {cells.map((v, i) => <td role="cell" key={i} data-mine={i + 1 === mine || undefined}><span aria-hidden="true" className="pub-label">{t(heads[i + 1], lang)}</span>{t(v, lang)}</td>)}</tr>
      ))}</tbody>
    </table>
  )
}
const Which = ({ lang, mine }: { lang: Lang; mine: number }) => (
  <section aria-labelledby="which"><h2 id="which">{t(S.whichH, lang)}</h2><p className="ent-sub">{t(S.whichP, lang)}</p><Table heads={[S.about, S.browser, S.desk, S.phone]} rows={WHICH} lang={lang} mine={mine} /></section>
)
const Points = ({ items, lang }: { items: { h: Text; p: Text }[]; lang: Lang }) => <dl className="pr-points">{items.map(k => <div key={k.h.en}><dt>{t(k.h, lang)}</dt><dd>{t(k.p, lang)}</dd></div>)}</dl>

function Web({ lang }: { lang: Lang }) {
  const [who, setWho] = useState<'owner' | 'staff'>('owner')
  return <>
    <section aria-labelledby="who" className="ent-care pr-tour">
      <div>
        <h2 id="who">{t(S.roleH, lang)}</h2><p className="ent-sub">{t(S.roleP, lang)}</p>
        <div className="ent-seg mt-6" role="radiogroup" aria-label={t(S.who, lang)}>
          {(['owner', 'staff'] as const).map(k => <label key={k}><input type="radio" name="pr-who" checked={who === k} onChange={() => setWho(k)} /><span>{t(S[k], lang)}</span></label>)}
        </div>
        <dl className="pr-sees" aria-live="polite">{SEES.map(k => { const ok = who === 'owner' || k.staff; return <div key={k.h.en} data-ok={ok}><dt>{t(k.h, lang)}</dt><dd>{t(k.way === 'see' ? (ok ? S.shown : S.hidden) : ok ? S.yes : S.no, lang)}</dd></div> })}</dl>
        <p className="ent-small mt-4">{t(S.roleMore, lang)}</p>
      </div>
      <figure><Pic name={who} alt={t(S[who], lang)} /><figcaption>{t(S.real, lang)}</figcaption></figure>
    </section>
    <Tour id="flow" h={S.flowH} items={FLOW} lang={lang} />
    <Which lang={lang} mine={1} />
  </>
}

const ART: Record<string, React.ReactNode> = {
  sign: <><rect x="14" y="28" width="92" height="34" rx="4" fill="currentColor" /><path d="M28 28V16M92 28V16" stroke="currentColor" strokeWidth="3" /><path d="M32 45h56" stroke="#fff" strokeWidth="6" strokeLinecap="round" /></>,
  box: <><rect x="34" y="12" width="52" height="66" rx="5" fill="currentColor" /><rect x="41" y="19" width="38" height="52" rx="2" fill="#fff" opacity=".92" /><circle cx="60" cy="40" r="10" fill="currentColor" /><path d="M48 60h24" stroke="currentColor" strokeWidth="4" strokeLinecap="round" /></>,
  banner: <><path d="M12 22c16 8 32-6 48 2s32-6 48 0v40c-16-6-32 8-48 0s-32 6-48-2z" fill="currentColor" /><path d="M30 44h60" stroke="#fff" strokeWidth="6" strokeLinecap="round" /></>,
  cards: <><rect x="40" y="20" width="62" height="38" rx="4" fill="currentColor" opacity=".45" /><rect x="20" y="32" width="62" height="38" rx="4" fill="currentColor" /><path d="M30 46h24M30 56h38" stroke="#fff" strokeWidth="4" strokeLinecap="round" /></>,
}
function Shop({ lang }: { lang: Lang }) {
  const [id, setId] = useState('fresh')
  const l = LOOKS.find(k => k.id === id)!
  return <>
    <section aria-labelledby="look">
      <h2 id="look">{t(S.lookH, lang)}</h2><p className="ent-sub">{t(S.lookP, lang)}</p>
      <div className="pr-looks">
        <fieldset><legend className="sr-only">{t(S.look, lang)}</legend>
          {LOOKS.map(k => <label key={k.id}><input type="radio" name="pr-look" checked={id === k.id} onChange={() => setId(k.id)} />
            <span><i aria-hidden="true" style={{ background: k.bg }}><b style={{ background: k.go }} /><b style={{ background: k.ink }} /></i>{t(k.name, lang)}</span></label>)}
        </fieldset>
        <figure>
          <div className="pr-shop" data-font={l.font} data-corners={l.corners} data-products={l.products} data-centre={l.centre} style={{ '--bg': l.bg, '--ink2': l.ink, '--go2': l.go } as React.CSSProperties}>
            <div className="pr-shop-top"><div><p className="pr-shop-name">{t(S.shopName, lang)}</p><p>{t(S.shopTag, lang)}</p></div><span className="pr-shop-btn">{t(S.askPrice, lang)}</span></div>
            <p className="pr-shop-h">{t(S.ourP, lang)}</p>
            <ul>{GOODS.map(g => <li key={g.art}><svg viewBox="0 0 120 90" aria-hidden="true">{ART[g.art]}</svg><div><strong>{t(g.h, lang)}</strong><span>{t(g.p, lang)}</span></div></li>)}</ul>
          </div>
          <figcaption>{t(S.sample, lang)}: {t(l.name, lang)}</figcaption>
        </figure>
      </div>
    </section>
    <section aria-labelledby="buy" className="ent-care pr-tour">
      <div><h2 id="buy">{t(S.buyH, lang)}</h2><ol className="pr-steps">{BUYS.map(k => <li key={k.h.en}><strong>{t(k.h, lang)}</strong><span>{t(k.p, lang)}</span></li>)}</ol></div>
      <figure><Pic name="enquiry" alt={t(BUYS[2].h, lang)} /><figcaption>{t(S.real, lang)}</figcaption></figure>
    </section>
    <section aria-labelledby="ways"><h2 id="ways">{t(S.wayH, lang)}</h2><p className="ent-sub">{t(S.wayP, lang)}</p><Table heads={[S.about, S.builder, S.own]} rows={OWNSITE} lang={lang} /></section>
  </>
}

const Ways = ({ items, lang }: { items: typeof WAYS; lang: Lang }) => <ul className="pr-ways">{items.map(k => <li key={k.h.en}><a className="link" href={k.to}>{t(k.h, lang)}</a><p>{t(k.does, lang)}</p><p className="ent-small"><b>{t(S.needs, lang)}: </b>{t(k.needs, lang)}</p></li>)}</ul>

function Builder({ lang }: { lang: Lang }) {
  const [at, setAt] = useState(0), s = STATES[at]
  return <>
    <section aria-labelledby="two"><h2 id="two">{t(B.twoH, lang)}</h2><Ways items={MAKE2} lang={lang} /></section>
    <section aria-labelledby="sees">
      <h2 id="sees">{t(B.seeH, lang)}</h2><p className="ent-sub">{t(B.seeP, lang)}</p>
      <div className="ent-seg mt-6" role="radiogroup" aria-label={t(B.state, lang)}>{STATES.map((k, i) => <label key={k.h.en}><input type="radio" name="pr-state" checked={at === i} onChange={() => setAt(i)} /><span>{t(k.h, lang)}</span></label>)}</div>
      <div aria-live="polite"><p className="ent-sub">{t(s.p, lang)}</p>
        <dl className="pr-sees">{WHO.map((w, i) => <div key={w.en} data-ok={s.sees[i].en !== 'Nothing'}><dt>{t(w, lang)}</dt><dd>{t(s.sees[i], lang)}</dd></div>)}</dl></div>
    </section>
    <Tour id="inside" h={B.showH} items={INSIDE} lang={lang} />
    <section aria-labelledby="say" className="pr-say">
      <div><h2 id="say">{t(B.aiH, lang)}</h2><p className="ent-lead">{t(B.aiP, lang)}</p><a className="link" href="#/support/website-with-ai">{t(B.aiGo, lang)}</a></div>
      <div className="pr-chat"><dl>{SAY.map(k => <div key={k.q.en} data-ok={!k.no}><dt>{t(k.q, lang)}</dt><dd>{t(k.a, lang)}</dd></div>)}</dl></div>
    </section>
  </>
}

const rm = (n: number) => `RM ${n.toLocaleString('en-MY', { minimumFractionDigits: 2 })}`
function Forms({ lang }: { lang: Lang }) {
  const [n, setN] = useState([2, 1, 0])
  const lines = PICKS.map((k, i) => ({ ...k, n: n[i] })).filter(k => k.n)
  return <>
    <section aria-labelledby="try">
      <h2 id="try">{t(S.tryH, lang)}</h2><p className="ent-sub">{t(S.tryP, lang)}</p>
      <div className="pr-form">
        <fieldset><legend>{t(S.cust, lang)}</legend><p>{t(S.many, lang)}</p>
          {PICKS.map((k, i) => <label key={k.h.en}><span>{t(k.h, lang)}</span>
            <input type="number" inputMode="numeric" min={0} max={999} value={n[i] || ''} placeholder="0" onChange={e => setN(o => o.map((v, j) => j === i ? Math.min(999, Math.max(0, Math.floor(Number(e.target.value)) || 0)) : v))} /></label>)}
        </fieldset>
        <div className="pr-quote" aria-live="polite"><h3>{t(S.you, lang)}</h3>
          {lines.length ? <dl>
            {lines.map(k => <div key={k.h.en}><dt>{k.n} × {t(k.h, lang)}</dt><dd>{k.rm ? rm(k.n * k.rm) : t(S.noPrice, lang)}</dd></div>)}
            <div><dt>{t(S.total, lang)}</dt><dd>{rm(lines.reduce((a, k) => a + k.n * (k.rm ?? 0), 0))}</dd></div>
          </dl> : <p>{t(S.nothing, lang)}</p>}
          <p>{t(S.draftOnly, lang)}</p>
        </div>
      </div>
    </section>
    <Tour id="make" h={S.formH} items={MAKES} lang={lang} />
    <section aria-labelledby="knows"><h2 id="knows">{t(S.knowsH, lang)}</h2><Points items={KNOWS} lang={lang} /></section>
    <section aria-labelledby="put"><h2 id="put">{t(S.putH, lang)}</h2><Ways items={PUTS} lang={lang} /></section>
  </>
}

function Desktop({ lang }: { lang: Lang }) {
  const [q, setQ] = useState('cu')
  const w = q.trim().toLowerCase(), hits = SCREENS.filter(([s]) => t(s, lang).toLowerCase().includes(w) || s.en.toLowerCase().includes(w))
  return <>
    <section aria-labelledby="find" className="pr-find">
      <div>
        <h2 id="find">{t(S.findH, lang)}</h2><p className="ent-lead">{t(S.findP, lang)}</p>
        <h3>{t(S.keysH, lang)}</h3>
        <dl>{KEYS.map(([k, p]) => <div key={k}><dt>{k.split('+').map(c => <kbd key={c}>{c}</kbd>)}</dt><dd>{t(p, lang)}</dd></div>)}</dl>
      </div>
      <div className="pr-finder">
        <label htmlFor="pr-q">{t(S.find, lang)}</label>
        <input id="pr-q" type="search" value={q} autoComplete="off" spellCheck={false} onChange={e => setQ(e.target.value)} aria-controls="pr-hits" />
        <ul id="pr-hits" aria-live="polite">
          {hits.slice(0, 8).map(([s, k], i) => <li key={s.en} data-first={!i || undefined}><span>{t(s, lang)}</span>{k && <kbd>{k}</kbd>}</li>)}
          {!hits.length && <li>{t(S.none, lang)}</li>}
        </ul>
      </div>
    </section>
    <Tour id="day" h={S.dayH} items={DESK} lang={lang} />
    <section aria-labelledby="off">
      <h2 id="off">{t(S.offH, lang)}</h2><p className="ent-sub">{t(S.offP, lang)}</p>
      <ol className="pr-line">{OFFLINE.map(k => <li key={k.h.en} data-tone={k.tone}><strong>{t(k.h, lang)}</strong><span>{t(k.p, lang)}</span></li>)}</ol>
    </section>
    <section aria-labelledby="get">
      <h2 id="get">{t(S.getH, lang)}</h2>
      <div className="ent-eds">{FILES.map(f => (
        <div key={f.h.en} className="ent-ed"><h3 className="ent-ed-name px-4 pt-4">{t(f.h, lang)}</h3>
          <dl>{([[S.goodFor, f.when], [S.how, f.how]] as const).map(([h, p]) => <div key={h.en}><dt>{t(h, lang)}</dt><dd>{t(p, lang)}</dd></div>)}</dl>
          <a className="link" href="/download" aria-label={`${t(S.toGet, lang)}: ${t(f.h, lang)}`}>{t(S.toGet, lang)}</a></div>
      ))}</div>
    </section>
    <Which lang={lang} mine={2} />
  </>
}

function Android({ lang }: { lang: Lang }) {
  const [at, setAt] = useState(0)
  return <>
    <section aria-labelledby="work" className="pr-day">
      <div>
        <h2 id="work">{t(S.workH, lang)}</h2><p className="ent-lead">{t(S.workP, lang)}</p>
        <div className="pr-hours">{DAY.map((k, i) => (
          <button key={k.at} type="button" aria-pressed={at === i} aria-controls="pr-now" onClick={() => setAt(i)}><time>{k.at}</time><span><strong>{t(k.h, lang)}</strong><span>{t(k.p, lang)}</span></span></button>
        ))}</div>
      </div>
      <figure id="pr-now"><Phone name={DAY[at].pic} alt={t(DAY[at].h, lang)} /><figcaption>{t(S.real, lang)}</figcaption></figure>
    </section>
    <section aria-labelledby="sign" className="ent-care pr-tour">
      <div><h2 id="sign">{t(S.signH, lang)}</h2><ol className="pr-steps">{APPROVE.map(k => <li key={k.en}><span>{t(k, lang)}</span></li>)}</ol><p className="ent-small mt-5">{t(approveMore, lang)} <a className="link" href={PAGES.android.acts[1][1]}>{t(PAGES.android.acts[1][0], lang)}</a></p></div>
      <figure><Pic name="desk-approval" alt={t(S.signH, lang)} /><figcaption>{t(S.real, lang)}</figcaption></figure>
    </section>
    <section aria-labelledby="safe"><h2 id="safe">{t(S.safeH, lang)}</h2><Points items={SAFE} lang={lang} /></section>
    <Which lang={lang} mine={3} />
    <section aria-labelledby="inst"><h2 id="inst">{t(S.instH, lang)}</h2><ol className="pr-steps pr-across">{INSTALL.map(k => <li key={k.en}><span>{t(k, lang)}</span></li>)}</ol></section>
  </>
}

function Ai({ lang }: { lang: Lang }) {
  const [on, setOn] = useState(() => new Set(TICKS.filter(k => k.on).map(k => k.id)))
  const flip = (id: string) => setOn(o => { const n = new Set(o); if (!n.delete(id)) n.add(id); return n })
  return <>
    <section aria-labelledby="tick">
      <h2 id="tick">{t(S.tickH, lang)}</h2><p className="ent-sub">{t(S.tickP, lang)}</p>
      <div className="pr-ticks">
        <fieldset><legend>{t(S.may, lang)}</legend>{TICKS.map(k => <label key={k.id}><input type="checkbox" checked={on.has(k.id)} onChange={() => flip(k.id)} /><span>{t(k.h, lang)}</span></label>)}</fieldset>
        <div className="pr-chat"><h3>{t(S.asks, lang)}</h3>
          <dl aria-live="polite">
            {TICKS.map(k => <div key={k.id} data-ok={on.has(k.id)}><dt>{t(k.q, lang)}</dt><dd>{t(on.has(k.id) ? k.a : S.cannot, lang)}</dd></div>)}
            <div data-ok="false"><dt>{t(sendQ, lang)}</dt><dd>{t(S.never, lang)}</dd></div>
          </dl>
        </div>
      </div>
    </section>
    <section aria-labelledby="ways">
      <h2 id="ways">{t(S.wayAiH, lang)}</h2><p className="ent-sub">{t(S.wayAiP, lang)}</p>
      <Ways items={WAYS} lang={lang} />
    </section>
    <section aria-labelledby="guard"><h2 id="guard">{t(S.guardH, lang)}</h2><Points items={GUARDS} lang={lang} /></section>
  </>
}

const BODY = { web: Web, builder: Builder, shop: Shop, forms: Forms, desktop: Desktop, android: Android, ai: Ai }
const Acts = ({ acts, lang }: { acts: [Text, string][]; lang: Lang }) => <div className="mt-8 flex flex-wrap gap-3">{acts.map(([l, to], i) => {
  const first = to === '/builder' && !getToken()  // the editor needs an account: sign in, then on into it (after.ts)
  return <a key={to} className={`lp-btn ${i ? 'lp-btn-ghost' : 'lp-btn-white'}`} href={first ? '#/login' : to} onClick={() => { if (first) keepAfter(to) }}>{t(first ? S.inFirst : l, lang)}</a>
})}</div>

export function Product({ id: asked, dark, setDark }: { id?: string; dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang()
  const id: ProductId = asked && asked in PAGES ? asked as ProductId : 'web', p = PAGES[id], Body = BODY[id]
  useEffect(() => { document.title = p.name.en.includes('LARIS') ? t(p.name, lang) : `${t(p.name, lang)} · LARIS` }, [p, lang])
  useEffect(() => { scrollTo(0, 0) }, [id])  // the app sees one route for all of them, so it does not move to the top by itself
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="home" />
      <main key={id} id="main" tabIndex={-1} className="ent mx-auto outline-none">
        <section className="ent-hero" data-product={id}>
          <div className="ent-hero-text">
            <p className="pr-name">{t(p.name, lang)}</p>
            <h1>{t(p.h1, lang)}</h1><p className="ent-lead">{t(p.lead, lang)}</p>
            <Acts acts={p.acts} lang={lang} />
            <ul className="ent-facts">{p.facts.map(k => <li key={k.en}>{t(k, lang)}</li>)}</ul>
          </div>
          <figure className="ent-hero-pic">
            {id === 'android' ? <div className="pr-pair"><Phone name="phone-home" /><Phone name="phone-jobs" /></div> : <Pic name={p.pic} alt={t(p.cap, lang)} />}
            <figcaption>{t(p.cap, lang)} {t(S.real, lang)}</figcaption>
          </figure>
        </section>
        <div className="ent-sheet"><Body lang={lang} /></div>
        <section aria-labelledby="start" className="ent-ask">
          <div><h2 id="start">{t(p.endH, lang)}</h2><p className="ent-lead">{t(p.endP, lang)}</p><Acts acts={p.endActs} lang={lang} /></div>
          <div className="ent-next"><h3>{t(S.know, lang)}</h3><ul>{p.know.map(k => <li key={k.en}>{t(k, lang)}</li>)}</ul></div>
        </section>
      </main>
      <SiteFooter dark={dark} />
    </div>
  )
}
