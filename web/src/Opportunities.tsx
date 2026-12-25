import { useEffect, useState } from 'react'
import { api, publicApi } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The opportunity board (src/api/opportunities.py). Buyer pages (#/opportunities/new|verify|manage) are public: no sign-in, a private link by email.
// The business page is owner-only. English and Malay only, like Readiness. Malay wording is a first draft for a native reader to check.
type L = { en: string; ms: string }
const tt = (o: L) => t(o as Text)
const S = {
  title: { en: 'Opportunities', ms: 'Peluang' },
  lead: { en: 'Buyers in Johor post a need. Businesses that opted in, in a matching category, are told. The buyer sees only the business name and that it replied.', ms: 'Pembeli di Johor menyiarkan keperluan. Perniagaan yang menyertai, dalam kategori yang sepadan, dimaklumkan. Pembeli hanya nampak nama perniagaan dan bahawa ia membalas.' },
  join: { en: 'Receive buyer needs', ms: 'Terima keperluan pembeli' }, cats: { en: 'Categories', ms: 'Kategori' }, save: { en: 'Save', ms: 'Simpan' },
  none: { en: 'No matching needs yet.', ms: 'Belum ada keperluan yang sepadan.' }, quote: { en: 'Quote this', ms: 'Sebut harga' }, open: { en: 'Open the enquiry', ms: 'Buka pertanyaan' },
  newBadge: { en: 'new', ms: 'baru' }, by: { en: 'Needed by', ms: 'Diperlukan sebelum' },
  post: { en: 'Post a need', ms: 'Siarkan keperluan' }, company: { en: 'Company', ms: 'Syarikat' }, email: { en: 'Your email (never shown to businesses until they send a quote)', ms: 'E-mel anda (tidak dipaparkan sehingga perniagaan menghantar sebut harga)' },
  need: { en: 'What you need (plain text, no links)', ms: 'Apa yang anda perlukan (teks biasa, tiada pautan)' }, qty: { en: 'Quantity', ms: 'Kuantiti' }, category: { en: 'Category', ms: 'Kategori' },
  location: { en: 'Location', ms: 'Lokasi' }, send: { en: 'Send', ms: 'Hantar' }, sent: { en: 'Check your email and confirm to publish the posting.', ms: 'Semak e-mel anda dan sahkan untuk menyiarkan.' },
  confirm: { en: 'Confirm and publish', ms: 'Sahkan dan siarkan' }, live: { en: 'Your posting is live. Keep this private link, it is also emailed:', ms: 'Siaran anda aktif. Simpan pautan peribadi ini, ia juga dihantar melalui e-mel:' },
  replies: { en: 'Replies', ms: 'Balasan' }, noReplies: { en: 'No replies yet.', ms: 'Belum ada balasan.' }, filled: { en: 'Mark as filled', ms: 'Tandakan telah dipenuhi' }, close: { en: 'Close the posting', ms: 'Tutup siaran' },
  matched: { en: 'Businesses told', ms: 'Perniagaan dimaklumkan' }, lhdn: { en: 'tax number confirmed by LHDN', ms: 'nombor cukai disahkan LHDN' }, ended: { en: 'This posting has ended.', ms: 'Siaran ini telah tamat.' },
  syn: { en: 'Self-declared by the buyer. Not checked by LARIS.', ms: 'Diisytiharkan sendiri oleh pembeli. Tidak disemak oleh LARIS.' },
}
const inp = 'input'

interface Cats { categories: Record<string, string>; locations?: Record<string, string> }
const LOC: Record<string, string> = { johor_bahru: 'Johor Bahru', kulai: 'Kulai', pontian: 'Pontian', kota_tinggi: 'Kota Tinggi', batu_pahat: 'Batu Pahat', muar: 'Muar', kluang: 'Kluang', segamat: 'Segamat', mersing: 'Mersing', tangkak: 'Tangkak', other_johor: 'Elsewhere in Johor' }

function NewPost() {
  const [cats, setCats] = useState<Record<string, string>>({})
  const [f, setF] = useState({ company: '', email: '', need: '', quantity: '', category: 'other', location: 'johor_bahru', needed_by: '' })
  const [state, setState] = useState<'idle' | 'sent' | string>('idle')
  useEffect(() => { void publicApi<Cats>('GET', '/public/opportunities/categories').then(x => setCats(x.categories)).catch(() => undefined) }, [])
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF(x => ({ ...x, [k]: e.target.value }))
  const submit = async () => { try { await publicApi('POST', '/public/opportunities', { ...f, quantity: f.quantity || null, currencies: ['MYR'] }); setState('sent') } catch (e) { setState(msg(e)) } }
  if (state === 'sent') return <p role="status">{tt(S.sent)}</p>
  const lab = (k: keyof typeof f, l: L, p: object = {}) => <label className="grid gap-1 text-sm"><span>{tt(l)}</span><input className={inp} value={f[k]} onChange={set(k)} {...p} /></label>
  return <form className="grid gap-3" onSubmit={e => { e.preventDefault(); void submit() }}>
    {lab('company', S.company, { maxLength: 120, required: true })}{lab('email', S.email, { type: 'email', required: true })}
    <label className="grid gap-1 text-sm"><span>{tt(S.need)}</span><textarea className={inp} value={f.need} onChange={set('need')} maxLength={600} required /></label>
    {lab('quantity', S.qty, { maxLength: 40 })}
    <label className="grid gap-1 text-sm"><span>{tt(S.category)}</span><select className={inp} value={f.category} onChange={set('category')}>{Object.entries(cats).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
    <label className="grid gap-1 text-sm"><span>{tt(S.location)}</span><select className={inp} value={f.location} onChange={set('location')}>{Object.entries(LOC).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
    {lab('needed_by', S.by, { type: 'date', required: true })}
    <p className="text-sm text-muted">{tt(S.syn)}</p>
    {state !== 'idle' && <p role="alert" className="text-sm text-red-700">{state}</p>}
    <button className="btn" type="submit">{tt(S.send)}</button></form>
}

function Verify({ token }: { token: string }) {
  const [out, setOut] = useState<{ manage_path: string } | string | null>(null)
  const go = async () => { try { setOut(await publicApi('POST', '/public/opportunities/verify', { token })) } catch (e) { setOut(msg(e)) } }
  if (out && typeof out === 'object') return <p role="status">{tt(S.live)} <a className="underline" href={`#${out.manage_path.replace('/#', '')}`}>{out.manage_path}</a></p>
  return <div className="grid gap-3">{typeof out === 'string' && <p role="alert">{out}</p>}<button className="btn" onClick={() => void go()}>{tt(S.confirm)}</button></div>
}

interface Manage { post: { company: string; need: string; needed_by: string; status: string }; matched: number; replies: { business: string; quoted_on: string; lhdn_verified: boolean }[] }
function ManagePost({ token }: { token: string }) {
  const [n, setN] = useState(0)
  const [err, setErr] = useState('')
  const [d, setD] = useState<Manage | null>(null)
  useEffect(() => { publicApi<Manage>('GET', `/public/opportunities/manage/${token}`).then(setD).catch(e => setErr(msg(e))) }, [token, n])
  const end = async (status: 'closed' | 'filled') => { try { await publicApi('POST', `/public/opportunities/manage/${token}/end`, { status }); setN(x => x + 1) } catch (e) { setErr(msg(e)) } }
  if (err) return <p role="alert">{err}</p>
  if (!d) return <p>…</p>
  return <div className="grid gap-3"><p className="text-sm">{d.post.need} · {tt(S.by)} {d.post.needed_by}</p><p className="text-sm text-muted">{tt(S.matched)}: {d.matched}</p>
    {d.post.status !== 'live' ? <p>{tt(S.ended)}</p> : <p className="flex gap-2"><button className="btn" onClick={() => void end('filled')}>{tt(S.filled)}</button><button className="btn" onClick={() => void end('closed')}>{tt(S.close)}</button></p>}
    <h2 className="font-semibold">{tt(S.replies)}</h2>{d.replies.length === 0 ? <p className="text-sm">{tt(S.noReplies)}</p> : <ul className="list-disc pl-5 text-sm">{d.replies.map(r => <li key={r.business + r.quoted_on}>{r.business}, {r.quoted_on}{r.lhdn_verified ? ` (${tt(S.lhdn)})` : ''}</li>)}</ul>}</div>
}

export function OpportunityPublic({ hash }: { hash: string }) {
  useLang()
  const [, kind = 'new', token = ''] = hash.split('?')[0].split('/').slice(1)
  return <main data-plain id="main" className="mx-auto grid max-w-xl gap-4 p-4"><h1 className="text-xl font-semibold">{tt(S.post)}</h1>
    {kind === 'verify' ? <Verify token={token} /> : kind === 'manage' ? <ManagePost token={token} /> : <NewPost />}</main>
}

// ---- the business side
interface Settings { opted_in_at: string | null; tags: string[]; categories: Record<string, string>; consent: string }
interface Match { id: string; unseen: boolean; quoted_at: string | null; enquiry_id: string | null; post: { company: string; need: string; category: string; quantity: string | null; needed_by: string; location: string } }

export function OpportunitiesView() {
  useLang()
  const toast = useToast()
  const set = useFetch<Settings>('/settings/opportunities')
  const list = useFetch<{ matches: Match[]; unseen: number }>('/opportunities')
  const [tags, setTags] = useState<string[] | null>(null)
  const cur = tags ?? set.data?.tags ?? []
  const on = !!set.data?.opted_in_at
  const put = async (opt: boolean) => { try { await api('PUT', '/settings/opportunities', { opt_in: opt, tags: opt ? cur : [] }); set.reload?.(); list.reload?.() } catch (e) { toast.error(msg(e)) } }
  const q = async (m: Match) => { try { const r = await api<{ enquiry_id: string }>('POST', `/opportunities/${m.id}/quote`); location.hash = `#/enquiries/${r.enquiry_id}` } catch (e) { toast.error(msg(e)) } }
  return <main id="main" className="grid gap-4"><h1 className="text-xl font-semibold" tabIndex={-1}>{tt(S.title)}</h1><p className="text-sm text-muted">{tt(S.lead)}</p>
    <Async s={set}>{set.data && <section className="card grid gap-2"><h2 className="font-medium">{tt(S.join)}</h2><p className="text-sm">{set.data.consent}</p>
      <fieldset className="flex flex-wrap gap-3"><legend className="text-sm">{tt(S.cats)}</legend>{Object.entries(set.data.categories).map(([k, v]) => <label key={k} className="flex items-center gap-1 text-sm"><input type="checkbox" checked={cur.includes(k)} onChange={e => setTags(e.target.checked ? [...cur, k] : cur.filter(x => x !== k))} />{v}</label>)}</fieldset>
      <p className="flex gap-2"><button className="btn" onClick={() => void put(true)}>{tt(S.save)}</button>{on && <button className="btn" onClick={() => void put(false)}>×</button>}</p></section>}</Async>
    <Async s={list}>{list.data && (list.data.matches.length === 0 ? <p>{tt(S.none)}</p> : <ul className="grid gap-2">{list.data.matches.map(m => <li key={m.id} className="card grid gap-1">
      <b>{m.post.company} {m.unseen && <span className="chip">{tt(S.newBadge)}</span>}</b><span className="text-sm">{m.post.need}{m.post.quantity ? ` · ${m.post.quantity}` : ''} · {LOC[m.post.location] ?? m.post.location} · {tt(S.by)} {m.post.needed_by}</span>
      <span><button className="btn" onClick={() => void q(m)}>{m.enquiry_id ? tt(S.open) : tt(S.quote)}</button></span></li>)}</ul>)}</Async></main>
}
