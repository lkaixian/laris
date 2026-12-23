import type { Text } from '../i18n'
import type { Article } from './articles'

// Finds guides for a question typed the way people ask it ("how do I invite staff"), in any of the four languages.
// Words that say nothing are dropped; the guides that hold the most of the others come first, then the better place: title, keywords, summary, text.
// ponytail: plain word matching over about 60 guides, no spelling correction; add one if the empty results show people need it.
const EMPTY = new Set(('a an and are at be can cannot cant could do does dont for from get got have help how i if in into is it its laris me my need not of on or our please so that the there this to us use was we what when where which why will with you your '
  + 'ada apa atau bagaimana boleh buat cara dan dari daripada di dengan ini itu kami ke macam mana nak perlu saya untuk yang').split(' '))
const all = (x: Text) => [x.en, x.ms, x.zh, x.ta].filter(Boolean).join(' ')
const CJK = /[\u3400-\u9fff]/
const words = (q: string) => {
  const w = q.toLowerCase().split(/[^\p{L}\p{M}\p{N}]+/u).filter(Boolean)
    .flatMap(x => CJK.test(x) && x.length > 2 ? Array.from({ length: x.length - 1 }, (_, i) => x.slice(i, i + 2)) : [x])  // Chinese has no spaces: look for each pair of characters
  const said = w.filter(x => !EMPTY.has(x))
  return [...new Set((said.length ? said : w).map(x => /^[a-z]{4,}s$/.test(x) && !x.endsWith('ss') ? x.slice(0, -1) : x))]  // quotes finds quote
}
const has = (text: string, w: string) => CJK.test(w) ? text.includes(w) : ` ${text}`.includes(` ${w}`)  // a word that starts with it, so "in" is not found inside "printing"
const plain = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{M}\p{N}]+/gu, ' ')

const index = new Map<Article, [number, string][]>()
const parts = (a: Article) => {
  let x = index.get(a)
  if (!x) index.set(a, x = [
    [6, plain(all(a.title))], [5, plain(Object.values(a.keywords).flat().join(' '))], [3, plain(all(a.summary))],
    [1, plain(a.body.map(b => 'steps' in b ? b.steps.map(all).join(' ') : all('note' in b ? b.note : b.p)).join(' '))]])
  return x
}

export function searchGuides(list: Article[], q: string): Article[] {
  const ws = words(q)
  if (!ws.length) return []
  const scored = list.map(a => {
    const each = ws.map(w => parts(a).find(([, text]) => has(text, w))?.[0] ?? 0)
    return { a, found: each.filter(Boolean).length, score: each.reduce((x, y) => x + y, 0) }
  })
  const most = Math.max(...scored.map(s => s.found))
  if (!most) return []
  return scored.filter(s => s.found === most).sort((x, y) => y.score - x.score).map(s => s.a)
}
