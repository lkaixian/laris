import { useState } from 'react'
import { MOCK, api } from './api'
import { Async, msg, useFetch } from './ui'
import { useToast } from './Toast'
import { ConfirmDialog } from './kit'
import { CHECK_NAME, t, useLang } from './i18n'
import type { Text } from './i18n'

// Join a programme cohort (src/api/cohorts.py, owner only). Joining is a code plus a consent screen that lists exactly what the partner sees; leaving stops sharing from that day.
// Tamil wording is a first draft for a native reader to check.
const S = {
  h: { en: 'Programme cohort', ms: 'Kohort program', zh: '计划队列', ta: 'திட்டக் குழு' },
  hint: { en: 'A programme partner (for example an agency or a chamber) can invite you into a group. You choose whether to join, and you can leave at any time.', ms: 'Rakan program (contohnya agensi atau dewan perniagaan) boleh menjemput anda ke dalam kumpulan. Anda yang memilih untuk menyertai, dan boleh keluar bila-bila masa.', zh: '计划合作伙伴（例如机构或商会）可以邀请您加入一个群组。是否加入由您决定，随时可以退出。', ta: 'திட்டக் கூட்டாளர் (எ.கா. நிறுவனம் அல்லது வர்த்தக சபை) உங்களை ஒரு குழுவில் சேர அழைக்கலாம். சேர்வதை நீங்களே தீர்மானிக்கிறீர்கள்; எப்போது வேண்டுமானாலும் விலகலாம்.' },
  code: { en: 'Join code from your partner', ms: 'Kod sertai daripada rakan anda', zh: '合作伙伴给您的加入码', ta: 'கூட்டாளர் தந்த சேர்க்கை குறியீடு' },
  check: { en: 'Check the code', ms: 'Semak kod', zh: '检查加入码', ta: 'குறியீட்டைச் சரிபார்' },
  bad: { en: 'This code is not valid.', ms: 'Kod ini tidak sah.', zh: '此加入码无效。', ta: 'இந்தக் குறியீடு செல்லுபடியாகாது.' },
  asks: { en: '{0} (run by {1}) asks you to share these group figures:', ms: '{0} (dikendalikan oleh {1}) meminta anda berkongsi angka kumpulan ini:', zh: '{0}（由 {1} 负责）希望您分享以下群体数据：', ta: '{0} ({1} நடத்துகிறது) இந்த குழு எண்களைப் பகிரக் கேட்கிறது:' },
  synthetic: { en: 'This is a synthetic demo cohort.', ms: 'Ini ialah kohort demo sintetik.', zh: '这是合成演示队列。', ta: 'இது செயற்கை டெமோ குழு.' },
  count: { en: 'That your business is one of the group (the partner sees only how many businesses there are).', ms: 'Bahawa perniagaan anda salah satu daripada kumpulan (rakan hanya melihat jumlah perniagaan).', zh: '您的企业是该群组的一员（合作伙伴只看到企业总数）。', ta: 'உங்கள் வணிகம் குழுவில் ஒன்று (கூட்டாளருக்கு வணிகங்களின் எண்ணிக்கை மட்டுமே தெரியும்).' },
  weekly: { en: 'Your weekly readiness score, joined with the others as an average and a median.', ms: 'Skor kesediaan mingguan anda, digabungkan dengan yang lain sebagai purata dan median.', zh: '您每周的就绪度分数，与其他企业合并为平均分和中位分。', ta: 'உங்கள் வாராந்திர தயார்நிலை மதிப்பெண், மற்றவற்றுடன் சராசரி, இடைநிலையாக இணைக்கப்படும்.' },
  checks: { en: 'Which of the readiness checks you pass (counted per check across the group).', ms: 'Semakan kesediaan yang anda lulus (dikira bagi setiap semakan merentas kumpulan).', zh: '您通过了哪些就绪度检查（按检查项在群组内统计）。', ta: 'நீங்கள் தேர்ச்சி பெறும் சரிபார்ப்புகள் (குழு முழுவதும் ஒவ்வொன்றாக எண்ணப்படும்).' },
  name: { en: 'Your business name and district, only if you tick the box below.', ms: 'Nama dan daerah perniagaan anda, hanya jika anda tandakan kotak di bawah.', zh: '企业名称和地区，仅当您勾选下方选项时才显示。', ta: 'உங்கள் வணிகப் பெயரும் மாவட்டமும் — கீழே தேர்வுசெய்தால் மட்டுமே.' },
  leave: { en: 'That you can leave at any time. Sharing stops from that day.', ms: 'Bahawa anda boleh keluar bila-bila masa. Perkongsian berhenti pada hari itu.', zh: '您可以随时退出，退出当天起即停止分享。', ta: 'நீங்கள் எப்போது வேண்டுமானாலும் விலகலாம்; அன்றிலிருந்து பகிர்வு நிற்கும்.' },
  never: { en: 'The partner never sees prices, costs, customers, quotes or personal data.', ms: 'Rakan tidak pernah melihat harga, kos, pelanggan, sebut harga atau data peribadi.', zh: '合作伙伴绝不会看到价格、成本、客户、报价或个人数据。', ta: 'கூட்டாளருக்கு விலை, செலவு, வாடிக்கையாளர், விலைப்புள்ளி, தனிப்பட்ட தரவு எதுவும் தெரியாது.' },
  show: { en: 'Show my business name to the partner (otherwise I appear as "SME 1", "SME 2")', ms: 'Tunjukkan nama perniagaan saya kepada rakan (jika tidak, saya dipaparkan sebagai "PKS 1", "PKS 2")', zh: '向合作伙伴显示我的企业名称（否则显示为“企业 1”“企业 2”）', ta: 'என் வணிகப் பெயரை கூட்டாளருக்குக் காட்டு (இல்லையெனில் "நிறுவனம் 1", "நிறுவனம் 2" என தோன்றும்)' },
  district: { en: 'District (shown only with your name)', ms: 'Daerah (hanya dipaparkan bersama nama)', zh: '地区（仅与名称一起显示）', ta: 'மாவட்டம் (பெயருடன் மட்டுமே)' },
  none: { en: 'Not shown', ms: 'Tidak dipaparkan', zh: '不显示', ta: 'காட்டாதே' },
  agree: { en: 'I agree, join the cohort', ms: 'Saya bersetuju, sertai kohort', zh: '我同意，加入队列', ta: 'ஒப்புக்கொள்கிறேன், குழுவில் சேர்' },
  cancel: { en: 'Cancel', ms: 'Batal', zh: '取消', ta: 'ரத்து' },
  joined: { en: 'You are in {0}, run by {1}, since {2}.', ms: 'Anda dalam {0}, dikendalikan oleh {1}, sejak {2}.', zh: '您自 {2} 起加入由 {1} 负责的 {0}。', ta: '{2} முதல் நீங்கள் {1} நடத்தும் {0} குழுவில் உள்ளீர்கள்.' },
  nameOn: { en: 'Show my business name to the partner', ms: 'Tunjukkan nama perniagaan saya kepada rakan', zh: '向合作伙伴显示我的企业名称', ta: 'என் வணிகப் பெயரை கூட்டாளருக்குக் காட்டு' },
  leaveBtn: { en: 'Leave the cohort', ms: 'Keluar dari kohort', zh: '退出队列', ta: 'குழுவிலிருந்து விலகு' },
  sure: { en: 'Leave {0}?', ms: 'Keluar dari {0}?', zh: '退出 {0}？', ta: '{0} இலிருந்து விலகவா?' },
  sureBody: { en: 'Sharing stops from today. Your own records stay as they are.', ms: 'Perkongsian berhenti mulai hari ini. Rekod anda sendiri kekal.', zh: '从今天起停止分享，您自己的记录保持不变。', ta: 'இன்று முதல் பகிர்வு நிற்கும். உங்கள் சொந்தப் பதிவுகள் அப்படியே இருக்கும்.' },
} satisfies Record<string, Text>

interface Mine { name: string; partner: string; synthetic: boolean; joined_on: string; show_name: boolean; district: string | null }
interface State { version: string; sees: string[]; districts: string[]; mine: Mine[] }
interface Pv { name: string; partner: string; synthetic: boolean }
const place = (d: string) => d.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase())

export function CohortCard() {
  useLang()
  const s = useFetch<State>('/settings/cohort')
  const toast = useToast()
  const [code, setCode] = useState('')
  const [pv, setPv] = useState<Pv>()
  const [show, setShow] = useState(false)
  const [district, setDistrict] = useState('')
  const [leave, setLeave] = useState(false)
  if (MOCK) return null
  const fail = (e: unknown) => toast.error(msg(e))
  const done = () => { setPv(undefined); setCode(''); setShow(false); setDistrict(''); s.reload() }
  const mine = s.data?.mine[0]
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="cohort-h">
      <h2 id="cohort-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <Async s={s} empty={false}>{s.data && (mine ? <>
        <p>{t(S.joined).replace('{0}', mine.name).replace('{1}', mine.partner).replace('{2}', mine.joined_on)}</p>
        {mine.synthetic && <p className="text-sm font-semibold">{t(S.synthetic)}</p>}
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={mine.show_name} onChange={e => void api('POST', '/settings/cohort/name', { show_name: e.target.checked }).then(() => s.reload(), fail)} />{t(S.nameOn)}</label>
        <p><button type="button" className="btn" onClick={() => setLeave(true)}>{t(S.leaveBtn)}</button></p>
        <ConfirmDialog open={leave} danger title={t(S.sure).replace('{0}', mine.name)} body={t(S.sureBody)} confirmLabel={t(S.leaveBtn)} onCancel={() => setLeave(false)}
          onConfirm={() => { setLeave(false); void api('DELETE', '/settings/cohort').then(() => s.reload(), fail) }} />
      </> : !pv ? <>
        <p className="text-sm text-muted">{t(S.hint)}</p>
        <form className="flex flex-wrap items-end gap-2" onSubmit={e => { e.preventDefault(); void api<Pv>('POST', '/settings/cohort/preview', { code }).then(setPv, () => toast.error(t(S.bad))) }}>
          <label className="grid gap-1 text-sm"><span>{t(S.code)}</span><input required className="input" autoComplete="off" maxLength={24} value={code} onChange={e => setCode(e.target.value)} /></label>
          <button type="submit" className="btn">{t(S.check)}</button></form>
      </> : <form className="grid gap-3" onSubmit={e => { e.preventDefault(); void api('POST', '/settings/cohort/join', { code, show_name: show, district: show && district ? district : null, consent_version: s.data!.version }).then(done, fail) }}>
        <p className="font-semibold">{t(S.asks).replace('{0}', pv.name).replace('{1}', pv.partner)}</p>
        {pv.synthetic && <p className="text-sm font-semibold">{t(S.synthetic)}</p>}
        <ul className="list-disc pl-5 text-sm">{s.data.sees.map(k => <li key={k}>{t(S[k as 'count' | 'weekly' | 'checks' | 'name' | 'leave'])}{k === 'checks' ? ` (${Object.values(CHECK_NAME).map(x => t(x)).join(', ')})` : ''}</li>)}</ul>
        <p className="text-sm font-semibold">{t(S.never)}</p>
        <label className="flex items-start gap-2 text-sm"><input type="checkbox" className="mt-1" checked={show} onChange={e => setShow(e.target.checked)} />{t(S.show)}</label>
        {show && <label className="grid max-w-xs gap-1 text-sm"><span>{t(S.district)}</span><select className="input" value={district} onChange={e => setDistrict(e.target.value)}>
          <option value="">{t(S.none)}</option>{s.data.districts.map(d => <option key={d} value={d}>{place(d)}</option>)}</select></label>}
        <p className="flex gap-2"><button type="submit" className="btn btn-primary">{t(S.agree)}</button><button type="button" className="btn" onClick={() => setPv(undefined)}>{t(S.cancel)}</button></p>
      </form>)}</Async>
    </section>
  )
}
