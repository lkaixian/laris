import { useEffect, useState } from 'react'
import { publicApi } from './api'
import { ActionError, Skeleton, msg, useAction } from './ui'
import { relTime } from './Team'
import { nameOf } from './Devices'
import { LANGS, setLang, t, useLang } from './i18n'
import type { Text } from './i18n'

// #/device/<token>: the link in the owner's email when a new device wants in (src/devices.py). Opening it only shows what asks; the answer is a button.
const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  h: x('A new device wants to sign in', 'Peranti baharu mahu log masuk', '有新设备要登录', 'ஒரு புதிய சாதனம் உள்நுழைய விரும்புகிறது'),
  who: x('Person', 'Orang', '人员', 'நபர்'), what: x('Device', 'Peranti', '设备', 'சாதனம்'), biz: x('Business', 'Perniagaan', '商家', 'வணிகம்'),
  when: x('Asked', 'Diminta', '请求时间', 'கேட்ட நேரம்'), ip: x('Network address', 'Alamat rangkaian', '网络地址', 'பிணைய முகவரி'),
  check: x('Ask the person first. Somebody who does not know about this has a stolen password: refuse, and change it.', 'Tanya orang itu dahulu. Jika dia tidak tahu tentang hal ini, kata laluannya telah dicuri: tolak, dan tukar kata laluan.', '请先问问本人。如果对方不知情，说明密码被盗：请拒绝并更改密码。', 'முதலில் அந்த நபரிடம் கேளுங்கள். அவருக்குத் தெரியாது என்றால் கடவுச்சொல் திருடப்பட்டுள்ளது: மறுத்து, அதை மாற்றவும்.'),
  yes: x('Approve this device', 'Luluskan peranti ini', '批准此设备', 'இந்தச் சாதனத்தை அனுமதி'), no: x('Refuse', 'Tolak', '拒绝', 'மறு'),
  approved: x('Approved. They can sign in on that device now.', 'Diluluskan. Mereka boleh log masuk pada peranti itu sekarang.', '已批准。对方现在可以在该设备上登录。', 'அனுமதிக்கப்பட்டது. அவர்கள் இப்போது அந்தச் சாதனத்தில் உள்நுழையலாம்.'),
  refused: x('Refused. That device cannot sign in. Have the password changed if nobody knows about this.', 'Ditolak. Peranti itu tidak boleh log masuk. Minta kata laluan ditukar jika tiada sesiapa tahu tentang hal ini.', '已拒绝，该设备无法登录。如果没有人知情，请更改密码。', 'மறுக்கப்பட்டது. அந்தச் சாதனம் உள்நுழைய முடியாது. இதைப் பற்றி யாருக்கும் தெரியாவிட்டால் கடவுச்சொல்லை மாற்றச் செய்யவும்.'),
  again: x('Try again', 'Cuba lagi', '重试', 'மீண்டும் முயற்சி செய்'),
} satisfies Record<string, Text>
interface Ask { device: string; phone: boolean; ip: string | null; person: string | null; business: string; created_at: string; status: 'waiting' | 'approved' | 'refused' }

export default function DevicePage({ token }: { token: string }) {
  const [lang] = useLang()
  const [d, setD] = useState<Ask>()
  const [err, setErr] = useState('')
  const a = useAction()
  const [last, setLast] = useState(true)
  useEffect(() => { publicApi<Ask>('POST', '/login/device', { token }).then(setD, e => setErr(msg(e))) }, [token])
  const answer = (approve: boolean) => { setLast(approve); void a.run(async () => setD(await publicApi<Ask>('POST', '/login/device', { token, approve }))) }
  return (
    <main data-plain className="mx-auto grid max-w-md gap-4 p-4">
      <nav className="flex flex-wrap justify-end gap-1">{LANGS.map(([code, name]) => <button key={code} type="button" className="btn" aria-pressed={lang === code} onClick={() => setLang(code)}>{name}</button>)}</nav>
      <h1 className="text-2xl font-semibold">{t(S.h)}</h1>
      {err ? <p role="alert" className="card border-warn bg-warn-bg text-warn">{err}</p> : !d ? <Skeleton rows={4} /> : <>
        <dl className="card grid grid-cols-[auto_1fr] gap-x-4 gap-y-2">
          {([[S.who, d.person || '-'], [S.what, nameOf(d)], [S.biz, d.business], [S.when, relTime(d.created_at)], [S.ip, d.ip || '-']] as const).map(([k, v]) =>
            <div key={k.en} className="contents"><dt className="text-muted">{t(k)}</dt><dd className="min-w-0 break-words font-semibold">{v}</dd></div>)}
        </dl>
        {d.status === 'waiting' ? <>
          <p>{t(S.check)}</p>
          <div className="flex flex-wrap gap-2">
            <button type="button" className="btn btn-primary" disabled={a.busy} onClick={() => answer(true)}>{t(S.yes)}</button>
            <button type="button" className="btn" disabled={a.busy} onClick={() => answer(false)}>{t(S.no)}</button>
          </div>
        </> : <p role="status" className="font-semibold">{t(S[d.status])}</p>}
        <ActionError err={a.err} onRetry={() => answer(last)} label={t(S.again)} />
      </>}
      <p className="text-sm break-all text-muted">{location.host}</p>
    </main>
  )
}
