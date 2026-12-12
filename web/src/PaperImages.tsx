import { useState } from 'react'
import { api } from './api'
import type { Settings } from './api'
import { shrinkLogo } from './App'
import { msg, useFetch } from './ui'
import { useToast } from './Toast'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// The company chop and the business's own letterhead, printed on the PDFs (src/quote_pdf.py). Each upload saves at once.
const S = {
  h: { en: 'Letterhead and company chop', ms: 'Kepala surat dan cop syarikat', zh: '信头和公司印章', ta: 'கடிதத் தலைப்பும் நிறுவன முத்திரையும்' },
  lead: { en: 'Printed on your PDF documents.', ms: 'Dicetak pada dokumen PDF anda.', zh: '打印在您的 PDF 单据上。', ta: 'உங்கள் PDF ஆவணங்களில் அச்சிடப்படும்.' },
  head: { en: 'Letterhead: one full A4 page as a picture. It replaces the standard header, so keep the top 42 mm and bottom 30 mm for your own design.', ms: 'Kepala surat: satu halaman A4 penuh sebagai gambar. Ia menggantikan pengepala biasa, jadi simpan 42 mm atas dan 30 mm bawah untuk reka bentuk anda.', zh: '信头：整张 A4 页面的图片。它会取代标准页眉，请将设计放在顶部 42 毫米和底部 30 毫米内。', ta: 'கடிதத் தலைப்பு: முழு A4 பக்கப் படம். இது வழக்கமான தலைப்பை மாற்றும்; உங்கள் வடிவமைப்பை மேல் 42 மிமீ, கீழ் 30 மிமீ பகுதியில் வைக்கவும்.' },
  chop: { en: 'Company chop: shown in the chop box. A PNG with a transparent background looks best.', ms: 'Cop syarikat: dipaparkan dalam kotak cop. PNG berlatar lut sinar paling sesuai.', zh: '公司印章：显示在印章框内。透明背景的 PNG 效果最好。', ta: 'நிறுவன முத்திரை: முத்திரைப் பெட்டியில் காட்டப்படும். ஒளிபுகும் பின்னணி PNG சிறந்தது.' },
  remove: { en: 'Remove', ms: 'Buang', zh: '移除', ta: 'நீக்கு' }, saved: { en: 'Saved.', ms: 'Disimpan.', zh: '已保存。', ta: 'சேமிக்கப்பட்டது.' },
} satisfies Record<string, Text>
const SLOTS = [['letterhead_data_url', S.head, 1754, 580 * 1024], ['chop_data_url', S.chop, 512, 190 * 1024]] as const

export function PaperImages() {
  useLang()
  const s = useFetch<Settings>('/settings')
  const toast = useToast()
  const [busy, setBusy] = useState(false)
  if (!s.data) return null
  const save = async (key: string, value: () => Promise<string | null>) => {
    setBusy(true)
    try { await api('POST', '/settings', { [key]: await value() }); toast(t(S.saved)); s.reload() }
    catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  return (
    <section className="card grid gap-3" aria-labelledby="paper-h">
      <h2 id="paper-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.lead)}</p>
      {SLOTS.map(([key, label, side, max]) => <div key={key} className="grid gap-2">
        <label className="grid gap-1 text-sm font-semibold">{t(label)}
          <input type="file" accept="image/png,image/jpeg,image/webp" className="input py-2 font-normal" disabled={busy}
            onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) void save(key, () => shrinkLogo(f, side, max)) }} /></label>
        {s.data?.[key] && <div className="flex flex-wrap items-center gap-3"><img src={s.data[key]!} alt="" className="max-h-32 rounded-ui border border-soft bg-white object-contain p-1" />
          <button type="button" className="btn" disabled={busy} onClick={() => void save(key, async () => null)}>{t(S.remove)}</button></div>}
      </div>)}
    </section>
  )
}
