// Sample data for `npm run dev:mock` (and practice mode). The preview here is a small stand-in for the server's page.
import { ApiError } from '../api'
import { hasOptions, question, unfinished } from './logic'
import type { Answer, Draft, Form } from './logic'

const esc = (s: string) => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!)
const qr = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><path d="M0 0h3v3H0zM5 0h3v3H5zM0 5h3v3H0zM4 4h1v1H4zM6 5h2v1H6zM5 7h2v1H5z"/></svg>'
const stamp = (hoursAgo = 0) => new Date(Date.now() - hoursAgo * 3_600_000).toISOString()
type Held = { draft: Draft; published?: string; open: boolean; updated_at: string; slug: string; keep_days: number | null; day_max: number | null }

const held: Record<string, Held> = {}
function add(id: string, draft: Draft, live: boolean) { held[id] = { draft, published: live ? JSON.stringify(draft) : undefined, open: live, updated_at: stamp(5), slug: `sample-${id}`, keep_days: null, day_max: null } }
const base = { intro: '', thanks: '', button: '', lang: 'en' as const, accent: '#0b6b4a', design: '', show_logo: true, to_enquiry: true, need: 'either' as const, code: '60' }
const size = { ...question('size', [], 'What size?'), required: true }
add('f1', { ...base, title: 'SAMPLE Banner order', intro: 'Tell us what you need.', questions: [size, question('choice', [size], 'Material?', ['Canvas', 'Vinyl']), question('photo', [], 'A picture of what you want')] }, true)
add('f2', { ...base, title: 'SAMPLE Feedback', to_enquiry: false, questions: [question('long', [], 'What can we do better?')] }, false)

const PICTURE = '../../../brand/laris-mark.png'  // /api/forms/files/<this> is a picture that the mock dev server does have
let answers: (Answer & { form: string })[] = [
  { form: 'f1', id: 'a1', at: stamp(2), enquiry_id: 'form-1', version: 1, name: 'SAMPLE Aina', party_id: 'w1', customer: 'SAMPLE Aina', ask_same: true, items: [{ id: '', label: 'What size?', type: 'size', value: '3 x 1 m' }, { id: '', label: 'Material?', type: 'choice', value: 'Vinyl' }, { id: '', label: 'A picture of what you want', type: 'photo', value: '', files: [PICTURE] }] },
  { form: 'f1', id: 'a2', at: stamp(30), enquiry_id: 'form-2', version: 1, name: 'SAMPLE Kumar', items: [{ id: '', label: 'What size?', type: 'size', value: '6 x 4 ft' }, { id: '', label: 'Material?', type: 'choice', value: '' }] },
  { form: 'f1', id: 'a3', at: stamp(31), enquiry_id: 'form-3', version: 1, name: 'SAMPLE AINA', party_id: 'w2', customer: 'SAMPLE AINA', ask_same: true, items: [{ id: '', label: 'What size?', type: 'size', value: '2 x 1 m' }] },
]
/** /contacts/<id>/same for the two SAMPLE Ainas: joined, they are one customer. */
function same(method: string, p: string): unknown {
  const ours = p.includes('/w1/') || p.includes('/w2/') || p.endsWith('/same/s1'), b = answers.find(a => a.id === 'a3')
  if (b && ours && method !== 'GET') Object.assign(b, method === 'POST' ? { party_id: 'w1', customer: 'SAMPLE Aina' } : { party_id: 'w2', customer: 'SAMPLE AINA' })
  const joined = b?.party_id === 'w1', me = p.includes('/w2/') && !joined ? 'w2' : 'w1', other = me === 'w1' ? { id: 'w2', name: 'SAMPLE AINA' } : { id: 'w1', name: 'SAMPLE Aina' }
  return { id: ours ? me : p.split('/')[2], name: '', maybe: !ours || joined || !b ? [] : [{ ...other, phone: '012-345 6789', email: null, same_phone: true }], done: ours && joined ? [{ id: 's1', joined: true, name: 'SAMPLE AINA' }] : [] }
}

const changed = (h: Held) => h.published !== JSON.stringify(h.draft)
const summary = (id: string) => {
  const h = held[id], url = `${location.origin}/f/${h.slug}`
  return { id, slug: h.slug, url, open: h.open, published: !!h.published, changed: !!h.published && changed(h), answers: answers.filter(a => a.form === id).length, updated_at: h.updated_at }
}
const full = (id: string): Form => ({ ...summary(id), embed: `<iframe src="${summary(id).url}" style="width:100%;height:700px;border:0"></iframe>`, qr_svg: qr, draft: structuredClone(held[id].draft), keep_days: held[id].keep_days, day_max: held[id].day_max, version: null, plan_max: 100, designs: [{ id: 'fresh', name: { en: 'Fresh', ms: 'Segar', zh: '清新', ta: 'புதுமை' }, colors: { background: '#ffffff', text: '#14211b', accent: '#0b6b4a' } }, { id: 'night', name: { en: 'Night', ms: 'Malam', zh: '夜色', ta: 'இரவு' }, colors: { background: '#14181b', text: '#f2f5f4', accent: '#5fd0a0' } }] })

function page(d: Draft) {
  const part = (id: string, inner: string) => `<section data-part="${id}">${inner}</section>`
  const field = (label: string) => `<label>${label}<input></label>`
  return `<!doctype html><html lang="${d.lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><style>body{font:16px/1.5 system-ui,sans-serif;margin:0 auto;max-width:36rem;padding:1.5rem}section{margin:0 0 1.5rem}label,input,textarea,select{display:block;font:inherit}input:not([type]),textarea,select{width:100%;box-sizing:border-box;padding:.5rem}label>input[type=radio],label>input[type=checkbox]{display:inline}button{font:inherit;padding:.6rem 1.2rem;border:0;color:#fff;background:${d.accent}}</style></head><body><form>`
    + part('top', `<h1>${esc(d.title)}</h1><p>${esc(d.intro)}</p>`)
    + (d.to_enquiry ? part('contact', field('Name') + field('Phone') + field('Email')) : '')
    + d.questions.map(q => part(q.id, `<p><b>${esc(q.label)}</b>${q.required ? ' *' : ''}<br>${esc(q.help)}</p>`
      + (hasOptions(q.type) ? (q.options ?? []).map(o => `<label><input type="${q.type === 'choice' ? 'radio' : 'checkbox'}" name="${q.id}"> ${esc(o)}</label>`).join('')
        : q.type === 'long' ? '<textarea></textarea>' : `<input ${q.type === 'date' ? 'type="date"' : q.type === 'photo' ? 'type="file"' : ''}>`))).join('')
    + `<button>${esc(d.button || 'Send')}</button></form></body></html>`
}

let seq = 2
export function mockForms(method: string, path: string, body: unknown): unknown {
  if (path.startsWith('/contacts/')) return same(method, path)
  const [p, q = ''] = path.split('?')
  const b = body as { draft: Draft; open: boolean }
  if (p.startsWith('/inbox/')) return { doc_id: 'd1' }
  if (p === '/forms/import') { const id = `f${++seq}`; add(id, { ...base, title: 'SAMPLE From a file', questions: [] }, false); return { forms: [{ id }] } }
  if (p === '/forms/preview') return { html: page(b.draft) }
  if (p === '/forms' && method === 'GET') return { forms: Object.keys(held).map(id => ({ ...summary(id), title: held[id].draft.title })) }
  if (p === '/forms') { const id = `f${++seq}`; add(id, b.draft, false); return full(id) }
  const gone = /^\/forms\/answers\/(.+)$/.exec(p)
  if (gone) { answers = answers.filter(a => a.id !== gone[1]); return { ok: true } }
  const [, id, what] = /^\/forms\/([^/]+)(?:\/(.+))?$/.exec(p) ?? []
  const h = held[id]
  if (!h) throw new ApiError(404, 'not_found', 'Form not found.')
  if (what === 'answers') { const before = new URLSearchParams(q).get('before'); return { answers: answers.filter(a => a.form === id && (!before || a.at < before)), more: false, questions: h.draft.questions.map(x => ({ id: x.id, label: x.label })) } }
  if (what?.startsWith('versions')) return what === 'versions' ? { versions: [], current: null } : { draft: structuredClone(h.draft) }
  if (what === 'file') return new Blob([JSON.stringify(h.draft, null, 2)], { type: 'application/json' })
  if (what === 'export') return new Blob(['name\n' + answers.filter(a => a.form === id).map(a => a.name).join('\n')], { type: 'text/csv' })
  if (what === 'publish') {
    const bad = unfinished(h.draft)
    if (bad) throw new ApiError(422, 'unfinished', `Question ${bad.id} is not finished.`)
    h.published = JSON.stringify(h.draft); h.open = true
  } else if (what === 'open') {
    if (!h.published) throw new ApiError(409, 'not_published', 'Publish the form first.')
    h.open = b.open
  } else if (what === 'rules') Object.assign(h, body)
  else if (method === 'DELETE') { delete held[id]; return { ok: true } }
  else if (method === 'PUT') { h.draft = structuredClone(b.draft); h.updated_at = stamp() }
  return full(id)
}
