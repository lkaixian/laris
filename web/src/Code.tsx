import { Fragment } from 'react'
import { t } from './i18n'
import type { Text } from './i18n'
import { useToast } from './Toast'

// The dark box with a copy button, on the developer pages and in the support guides.
const S = {
  copy: { en: 'Copy', ms: 'Salin', zh: '复制', ta: 'நகலெடு' }, copied: { en: 'Copied', ms: 'Disalin', zh: '已复制', ta: 'நகலெடுக்கப்பட்டது' },
  noCopy: { en: 'Your browser did not allow copying. Select the text instead.', ms: 'Pelayar anda tidak membenarkan salinan. Pilih teks itu.', zh: '浏览器不允许复制，请手动选取文字。', ta: 'உலாவி நகலெடுக்க அனுமதிக்கவில்லை. உரையைத் தேர்ந்தெடுக்கவும்.' },
} satisfies Record<string, Text>

// Comments, text and keywords get a colour of their own; copying still copies the plain text.
const TOKENS = /((?<=^|\s)(?:#|\/\/) .*)|("(?:[^"\\\n]|\\.)*"|'[^'\n]*')|\b(import|from|def|return|const|function|await|if|throw|curl|claude|true|false|(?<=^|sudo )laris|(?<=^)sudo)\b/gm
const painted = (code: string) => code.split(TOKENS).map((x, i) => x && (i % 4 ? <span key={i} className={['', 'tk-note', 'tk-text', 'tk-word'][i % 4]}>{x}</span> : <Fragment key={i}>{x}</Fragment>))

export function Code({ children, name }: { children: string; name: string }) {
  const toast = useToast()
  const copy = () => { try { void navigator.clipboard.writeText(children).then(() => toast(t(S.copied)), () => toast(t(S.noCopy))) } catch { toast(t(S.noCopy)) } }
  return (
    <div className="dev-code">
      <div className="dev-code-top"><span>{name}</span><button type="button" onClick={copy} aria-label={`${t(S.copy)}: ${name}`}>{t(S.copy)}</button></div>
      <pre tabIndex={0} aria-label={name}><code>{painted(children)}</code></pre>
    </div>
  )
}

export function Segments<V extends string>({ label, name, of, value, set }: { label: string; name: string; of: readonly (readonly [V, string])[]; value: V; set: (v: V) => void }) {
  return (
    <div className="ent-seg" role="radiogroup" aria-label={label}>
      {of.map(([v, n]) => <label key={v}><input type="radio" name={name} checked={value === v} onChange={() => set(v)} /><span>{n}</span></label>)}
    </div>
  )
}
