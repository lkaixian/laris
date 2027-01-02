import { useRef, useState } from 'react'
import { api } from './api'
import { ActionError, Async, useAction, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { dayThere } from './zone'
import { MAX, render, wrong, type Bad, type Restart } from './numbers'

// Settings, Quotes: every paper has the shop's own number (src/numbering.py). One line per paper; the one being changed opens below its line.
interface Row { kind: string; format: string; restart: Restart; next_number: number; example: string; own: boolean }
const NAME: Record<string, Text> = {
  quote: { en: 'Quotation', ms: 'Sebut harga', zh: '报价单', ta: 'விலைப்பட்டியல்' }, proforma: { en: 'Proforma', ms: 'Proforma', zh: '形式发票', ta: 'ப்ரோஃபார்மா' },
  delivery_order: { en: 'Delivery order', ms: 'Pesanan penghantaran', zh: '送货单', ta: 'டெலிவரி ஆர்டர்' }, invoice: { en: 'Invoice', ms: 'Invois', zh: '发票', ta: 'இன்வாய்ஸ்' },
  receipt: { en: 'Receipt', ms: 'Resit', zh: '收据', ta: 'ரசீது' }, credit_note: { en: 'Credit note', ms: 'Nota kredit', zh: '贷项通知单', ta: 'கிரெடிட் நோட்' },
  cpo: { en: "Customer's order", ms: 'Pesanan pelanggan', zh: '客户订单', ta: 'வாடிக்கையாளர் ஆர்டர்' }, so: { en: 'Sales order', ms: 'Pesanan jualan', zh: '销售订单', ta: 'விற்பனை ஆர்டர்' },
  spo: { en: 'Purchase order to a supplier', ms: 'Pesanan belian kepada pembekal', zh: '给供应商的采购单', ta: 'சப்ளையருக்கான கொள்முதல் ஆர்டர்' }, grn: { en: 'Goods received', ms: 'Barang diterima', zh: '收货单', ta: 'பெறப்பட்ட பொருட்கள்' },
}
const S = {
  h: { en: 'Numbers on your papers', ms: 'Nombor pada dokumen anda', zh: '单据编号', ta: 'உங்கள் ஆவணங்களின் எண்கள்' },
  p: { en: 'Number each paper the way your shop always has, and carry on from your last number. Papers you already made keep theirs.', ms: 'Nomborkan setiap dokumen mengikut cara kedai anda, dan sambung dari nombor terakhir. Dokumen yang sudah dibuat mengekalkan nombornya.', zh: '按您店里一贯的方式给单据编号，并从上一个号码接着编。已开出的单据编号不变。', ta: 'உங்கள் கடையின் வழக்கப்படி ஆவணங்களுக்கு எண் இடவும்; கடைசி எண்ணிலிருந்து தொடரவும். ஏற்கனவே உள்ளவை மாறாது.' },
  next: { en: 'Next', ms: 'Seterusnya', zh: '下一个', ta: 'அடுத்தது' }, change: { en: 'Change', ms: 'Ubah', zh: '更改', ta: 'மாற்று' },
  format: { en: 'Format', ms: 'Format', zh: '格式', ta: 'வடிவம்' },
  formatP: { en: 'Type letters, digits and - / . _ # ( ), and add the parts that change with these buttons.', ms: 'Taip huruf, digit dan - / . _ # ( ), dan tambah bahagian yang berubah dengan butang ini.', zh: '输入字母、数字和 - / . _ # ( )，会变化的部分用下面的按钮添加。', ta: 'எழுத்துகள், இலக்கங்கள், - / . _ # ( ) தட்டச்சு செய்யவும்; மாறும் பகுதிகளை இந்தப் பொத்தான்களால் சேர்க்கவும்.' },
  year: { en: 'Year', ms: 'Tahun', zh: '年', ta: 'ஆண்டு' }, month: { en: 'Month', ms: 'Bulan', zh: '月', ta: 'மாதம்' }, day: { en: 'Day', ms: 'Hari', zh: '日', ta: 'நாள்' },
  counter: { en: 'Running number', ms: 'Nombor berturutan', zh: '流水号', ta: 'தொடர் எண்' },
  nextNo: { en: 'Next running number', ms: 'Nombor berturutan seterusnya', zh: '下一个流水号', ta: 'அடுத்த தொடர் எண்' },
  nextP: { en: 'Your last one was 1058? Enter 1059.', ms: 'Yang terakhir 1058? Masukkan 1059.', zh: '上一个是 1058？请填 1059。', ta: 'கடைசி எண் 1058 எனில் 1059 உள்ளிடவும்.' },
  again: { en: 'Start again at 1', ms: 'Mula semula pada 1', zh: '重新从 1 开始', ta: 'மீண்டும் 1 இல் தொடங்கு' },
  r_year: { en: 'Every year', ms: 'Setiap tahun', zh: '每年', ta: 'ஒவ்வொரு ஆண்டும்' }, r_month: { en: 'Every month', ms: 'Setiap bulan', zh: '每月', ta: 'ஒவ்வொரு மாதமும்' }, r_never: { en: 'Never', ms: 'Tidak pernah', zh: '从不', ta: 'ஒருபோதும் இல்லை' },
  see: { en: 'Your next papers', ms: 'Dokumen anda seterusnya', zh: '接下来的单据', ta: 'உங்கள் அடுத்த ஆவணங்கள்' },
  save: { en: 'Save', ms: 'Simpan', zh: '保存', ta: 'சேமி' }, cancel: { en: 'Cancel', ms: 'Batal', zh: '取消', ta: 'ரத்துசெய்' }, retry: { en: 'Try again', ms: 'Cuba lagi', zh: '重试', ta: 'மீண்டும் முயல்' },
  std: { en: 'Back to the LARIS format', ms: 'Kembali kepada format LARIS', zh: '恢复 LARIS 格式', ta: 'LARIS வடிவத்திற்குத் திரும்பு' },
  saved: { en: 'Saved. New papers use it from now on.', ms: 'Disimpan. Dokumen baharu menggunakannya mulai sekarang.', zh: '已保存，新单据从现在起使用。', ta: 'சேமிக்கப்பட்டது. புதிய ஆவணங்கள் இனி இதைப் பயன்படுத்தும்.' },
  bad_format: { en: 'Use letters, digits, spaces and - / . _ # ( ) only, and start with a letter, a digit, # or a bracket.', ms: 'Gunakan huruf, digit, ruang dan - / . _ # ( ) sahaja, dan mulakan dengan huruf, digit, # atau kurungan.', zh: '只能使用字母、数字、空格和 - / . _ # ( )，并以字母、数字、# 或括号开头。', ta: 'எழுத்துகள், இலக்கங்கள், இடைவெளி, - / . _ # ( ) மட்டும்; எழுத்து, இலக்கம், # அல்லது அடைப்புக்குறியில் தொடங்கவும்.' },
  no_counter: { en: 'Add the running number, once.', ms: 'Tambah nombor berturutan, sekali sahaja.', zh: '请添加流水号，且只加一次。', ta: 'தொடர் எண்ணை ஒருமுறை மட்டும் சேர்க்கவும்.' },
  needs_year: { en: 'To start again at 1, add the year. Or choose Never.', ms: 'Untuk bermula semula pada 1, tambah tahun. Atau pilih Tidak pernah.', zh: '要重新从 1 开始，请加上年份，或选择“从不”。', ta: 'மீண்டும் 1 இல் தொடங்க ஆண்டைச் சேர்க்கவும், அல்லது "ஒருபோதும் இல்லை" தேர்வுசெய்யவும்.' },
  needs_month: { en: 'To start again every month, add the month.', ms: 'Untuk bermula semula setiap bulan, tambah bulan.', zh: '要每月重新开始，请加上月份。', ta: 'ஒவ்வொரு மாதமும் மீண்டும் தொடங்க மாதத்தைச் சேர்க்கவும்.' },
  too_long: { en: `At most ${MAX} characters, so it fits in a payment reference.`, ms: `Paling banyak ${MAX} aksara, supaya muat dalam rujukan bayaran.`, zh: `最多 ${MAX} 个字符，以便放入付款参考。`, ta: `அதிகபட்சம் ${MAX} எழுத்துகள்; கட்டணக் குறிப்பில் பொருந்த வேண்டும்.` },
} satisfies Record<string, Text> & Record<Bad, Text>

export function NumbersCard() {
  useLang()
  const s = useFetch<Row[]>('/settings/numbers')
  const [open, setOpen] = useState('')
  return (
    <section className="card" aria-labelledby="num-h" id="numbers">
      <h2 id="num-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="mb-3 text-sm text-muted">{t(S.p)}</p>
      <Async s={s} rows={5}>{s.data && <ul>{s.data.map(r => (
        <li key={r.kind} className="border-t border-hairline py-1.5">
          <div className="flex min-h-11 items-center gap-x-4">
            <div className="flex min-w-0 flex-1 flex-wrap justify-between gap-x-4 text-sm"><span className="font-semibold">{t(NAME[r.kind])}</span>
            <span><span className="text-muted">{t(S.next)}: </span><span className="font-mono">{r.example}</span></span></div>
            <button type="button" className="btn min-h-11" aria-expanded={open === r.kind} onClick={() => setOpen(open === r.kind ? '' : r.kind)}>{t(S.change)}<span className="sr-only">: {t(NAME[r.kind])}</span></button>
          </div>
          {open === r.kind && <Edit r={r} close={() => setOpen('')} done={() => { setOpen(''); s.reload() }} />}
        </li>))}</ul>}</Async>
    </section>
  )
}

function Edit({ r, close, done }: { r: Row; close: () => void; done: () => void }) {
  const [f, setF] = useState(r.format), [restart, setRestart] = useState(r.restart), [next, setNext] = useState(String(r.next_number))
  const box = useRef<HTMLInputElement>(null)
  const a = useAction(), toast = useToast()
  const day = dayThere(), bad = wrong(f, restart, day), n = /^[1-9]\d{0,7}$/.test(next.trim()) ? +next : 0
  const put = (part: string) => {
    const i = box.current?.selectionStart ?? f.length, j = box.current?.selectionEnd ?? i
    setF(f.slice(0, i) + part + f.slice(j))
    requestAnimationFrame(() => { box.current?.focus(); box.current?.setSelectionRange(i + part.length, i + part.length) })
  }
  const send = (body: object) => void a.run(async () => { await api('PUT', `/settings/numbers/${r.kind}`, body); toast(t(S.saved)); done() })
  const id = `num-${r.kind}`
  return (
    <form className="mb-3 grid gap-4 rounded-lg border border-hairline p-4" noValidate onSubmit={e => { e.preventDefault(); if (!bad && n) send({ format: f, restart, ...(n === r.next_number ? {} : { next_number: n }) }) }}>
      <div className="grid gap-2">
        <label htmlFor={id} className="text-sm font-semibold">{t(S.format)}</label>
        <input id={id} ref={box} autoFocus className="input min-h-11 font-mono" maxLength={60} spellCheck={false} autoComplete="off" autoCapitalize="off" value={f} aria-invalid={!!bad || undefined} aria-describedby={`${id}-p${bad ? ` ${id}-e` : ''}`} onChange={e => setF(e.target.value)} />
        <p id={`${id}-p`} className="text-sm text-muted">{t(S.formatP)}</p>
        <div className="flex flex-wrap gap-2">
          {([[S.counter, '{0000}', '0001'], [S.year, '{YYYY}', day.slice(0, 4)], [S.year, '{YY}', day.slice(2, 4)], [S.month, '{MM}', day.slice(5, 7)], [S.day, '{DD}', day.slice(8)]] as const).map(([l, part, eg]) => (
            <button key={part} type="button" className="btn min-h-11 gap-1.5" onClick={() => put(part)}>{t(l)} <span className="font-mono text-muted">{eg}</span></button>))}
        </div>
        {bad && <p id={`${id}-e`} role="alert" className="text-sm text-warn">{t(S[bad])}</p>}
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="grid content-start gap-1 text-sm font-semibold">{t(S.nextNo)}<input className="input min-h-11 font-normal" inputMode="numeric" maxLength={8} value={next} aria-invalid={!n || undefined} onChange={e => setNext(e.target.value.replace(/\D/g, ''))} /><span className="font-normal text-muted">{t(S.nextP)}</span></label>
        <label className="grid content-start gap-1 text-sm font-semibold">{t(S.again)}<select className="input min-h-11 font-normal" value={restart} onChange={e => setRestart(e.target.value as Restart)}>{(['year', 'month', 'never'] as const).map(x => <option key={x} value={x}>{t(S[`r_${x}`])}</option>)}</select></label>
      </div>
      {!bad && n > 0 && <p aria-live="polite" className="text-sm"><span className="text-muted">{t(S.see)}: </span><strong className="font-mono">{render(f, n, day)}</strong>, <span className="font-mono">{render(f, n + 1, day)}</span></p>}
      <ActionError err={a.err} onRetry={() => send({ format: f, restart, next_number: n })} label={t(S.retry)} />
      <div className="flex flex-wrap items-center gap-3">
        <button type="submit" className="btn btn-primary min-h-11" disabled={a.busy || !!bad || !n}>{t(S.save)}</button>
        <button type="button" className="btn min-h-11" onClick={close}>{t(S.cancel)}</button>
        {r.own && <button type="button" className="link min-h-11 text-sm" disabled={a.busy} onClick={() => send({ format: '', restart: 'year' })}>{t(S.std)}</button>}
      </div>
    </form>
  )
}
