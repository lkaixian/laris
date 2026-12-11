import { setSandbox, sandboxOn } from './sandbox'
import { t, useLang } from './i18n'

const P = {
  banner: { en: 'Practice mode: sample data only. Nothing here is saved or sent.', ms: 'Mod latihan: data contoh sahaja. Tiada apa disimpan atau dihantar.', zh: '练习模式：仅示例数据，任何操作都不会保存或发送。', ta: 'பயிற்சி முறை: மாதிரித் தரவு மட்டும். எதுவும் சேமிக்கப்படாது, அனுப்பப்படாது.' },
  leave: { en: 'Leave practice mode', ms: 'Keluar mod latihan', zh: '退出练习模式', ta: 'பயிற்சி முறையிலிருந்து வெளியேறு' },
}

export function SandboxBanner() {
  useLang()
  if (!sandboxOn()) return null
  return <div role="status" className="card mb-3 flex flex-wrap items-center gap-3 border-l-4 border-l-amber"><span className="flex-1 font-semibold">{t(P.banner)}</span><button type="button" className="btn btn-sm" onClick={() => setSandbox(false)}>{t(P.leave)}</button></div>
}
