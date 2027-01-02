// What a customer filled in on a LARIS form, question by question with the pictures: on the enquiry and on the quote made from it.
import { t, useLang } from './i18n'
import { Pic } from './Listings'

export interface FormAnswered { form?: string; form_items?: { label: string; value: string }[]; form_photos?: { id: string; label: string }[] }
const S = {
  from: { en: 'From the form {0}', ms: 'Daripada borang {0}', zh: '来自表单 {0}', ta: '{0} படிவத்திலிருந்து' },
  nothing: { en: 'Not filled in', ms: 'Tidak diisi', zh: '未填写', ta: 'நிரப்பப்படவில்லை' },
  photo: { en: 'Picture: {0}', ms: 'Gambar: {0}', zh: '图片：{0}', ta: 'படம்: {0}' },
}

export function FormAnswer({ x }: { x: FormAnswered }) {
  useLang()
  if (x.form === undefined) return null
  return (
    <section className="grid gap-2 rounded-ui border border-hairline p-3">
      <h3 className="text-sm font-semibold">{t(S.from).replace('{0}', x.form)}</h3>
      {!!x.form_items?.length && <dl className="grid gap-2">{x.form_items.map((i, n) => <div key={n} className="min-w-0"><dt className="text-sm text-muted">{i.label}</dt><dd className="whitespace-pre-wrap break-words">{i.value || <span className="text-muted">{t(S.nothing)}</span>}</dd></div>)}</dl>}
      {!!x.form_photos?.length && <div className="flex flex-wrap gap-2">{x.form_photos.map(p => <Pic key={p.id} url={`/api/forms/files/${p.id}`} alt={t(S.photo).replace('{0}', p.label)} className="max-h-64 max-w-full rounded-ui border border-soft object-contain" />)}</div>}
    </section>
  )
}
