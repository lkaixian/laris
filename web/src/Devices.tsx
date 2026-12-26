import { useState } from 'react'
import { MOCK, api } from './api'
import { ActionError, Async, useAction, useFetch } from './ui'
import { ConfirmDialog } from './kit'
import { useToast } from './Toast'
import { deviceLabel, relTime } from './Team'
import { t, useLang } from './i18n'
import type { Text } from './i18n'

// Only devices the owner approved may sign in (src/api/devices.py, owner).
const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  h: x('Approved devices', 'Peranti diluluskan', '已批准的设备', 'அனுமதிக்கப்பட்ட சாதனங்கள்'),
  hint: x('When this is on, the right password is not enough: a new computer or phone waits until an owner approves it. Each browser counts as one device. API keys and AI tools are not affected.',
    'Apabila ini hidup, kata laluan yang betul tidak mencukupi: komputer atau telefon baharu menunggu sehingga pemilik meluluskannya. Setiap pelayar dikira satu peranti. Kunci API dan alat AI tidak terjejas.',
    '开启后，只有正确的密码还不够：新的电脑或手机要等老板批准才能使用。每个浏览器算一台设备。API 密钥和 AI 工具不受影响。',
    'இது இயக்கத்தில் இருக்கும்போது சரியான கடவுச்சொல் மட்டும் போதாது: புதிய கணினி அல்லது தொலைபேசி, உரிமையாளர் அனுமதிக்கும் வரை காத்திருக்கும். ஒவ்வொரு உலாவியும் ஒரு சாதனமாகக் கணக்கிடப்படும். API விசைகளும் AI கருவிகளும் பாதிக்கப்படாது.'),
  on: x('Only approved devices may sign in', 'Hanya peranti yang diluluskan boleh log masuk', '只允许已批准的设备登录', 'அனுமதிக்கப்பட்ட சாதனங்கள் மட்டும் உள்நுழையலாம்'),
  main: x('You are on the server itself. This computer can always sign in here.', 'Anda berada di pelayan itu sendiri. Komputer ini sentiasa boleh log masuk di sini.', '您正在服务器本机上。这台电脑在这里随时都能登录。', 'நீங்கள் சேவையகத்திலேயே இருக்கிறீர்கள். இந்தக் கணினி இங்கே எப்போதும் உள்நுழையலாம்.'),
  ask: x('Let only approved devices sign in?', 'Benarkan hanya peranti yang diluluskan?', '只允许已批准的设备登录？', 'அனுமதிக்கப்பட்ட சாதனங்களை மட்டும் அனுமதிக்கவா?'),
  askB: x('This device and your own paired phones are approved now. Everyone else is signed out, and you approve each device when it signs in again.',
    'Peranti ini dan telefon anda yang dipasangkan diluluskan sekarang. Semua orang lain dilog keluar, dan anda meluluskan setiap peranti apabila ia log masuk semula.',
    '此设备和您自己配对的手机会立即获得批准。其他人都会被退出登录，他们重新登录时由您逐台批准。',
    'இந்தச் சாதனமும் நீங்கள் இணைத்த உங்கள் தொலைபேசிகளும் இப்போதே அனுமதிக்கப்படும். மற்ற அனைவரும் வெளியேற்றப்படுவர்; அவர்கள் மீண்டும் உள்நுழையும்போது ஒவ்வொரு சாதனத்தையும் நீங்கள் அனுமதிப்பீர்கள்.'),
  yes: x('Switch on', 'Hidupkan', '开启', 'இயக்கு'),
  isOn: x('On. New devices wait for you.', 'Hidup. Peranti baharu menunggu anda.', '已开启，新设备会等您批准。', 'இயக்கப்பட்டது. புதிய சாதனங்கள் உங்களுக்காகக் காத்திருக்கும்.'),
  isOff: x('Off. Any device may sign in.', 'Mati. Mana-mana peranti boleh log masuk.', '已关闭，任何设备都可以登录。', 'அணைக்கப்பட்டது. எந்தச் சாதனமும் உள்நுழையலாம்.'),
  none: x('No device has asked yet.', 'Belum ada peranti yang meminta.', '还没有设备提出请求。', 'இன்னும் எந்தச் சாதனமும் கேட்கவில்லை.'),
  waiting: x('Waiting for you', 'Menunggu anda', '等待您批准', 'உங்களுக்காகக் காத்திருக்கிறது'),
  approved: x('Approved', 'Diluluskan', '已批准', 'அனுமதிக்கப்பட்டது'),
  refused: x('Refused', 'Ditolak', '已拒绝', 'மறுக்கப்பட்டது'),
  mine: x('This device', 'Peranti ini', '此设备', 'இந்த சாதனம்'),
  first: x('First used by {0}, {1}. Network address {2}.', 'Mula digunakan oleh {0}, {1}. Alamat rangkaian {2}.', '首次使用：{0}，{1}。网络地址：{2}。', 'முதலில் பயன்படுத்தியவர்: {0}, {1}. பிணைய முகவரி {2}.'),
  yesDevice: x('Approve', 'Luluskan', '批准', 'அனுமதி'),
  noDevice: x('Refuse', 'Tolak', '拒绝', 'மறு'),
  remove: x('Remove', 'Buang', '移除', 'அகற்று'),
  done: x('Saved.', 'Disimpan.', '已保存。', 'சேமிக்கப்பட்டது.'),
  again: x('Try again', 'Cuba lagi', '重试', 'மீண்டும் முயற்சி செய்'),
} satisfies Record<string, Text>
interface Device { id: string; status: 'waiting' | 'approved' | 'refused'; person: string; device: string; phone: boolean; ip: string | null; created_at: string; current: boolean }
interface State { on: boolean; main_computer: boolean; devices: Device[] }
export const nameOf = (d: { device: string; phone: boolean }) => (d.phone && !d.device.startsWith('LARIS-') ? `LARIS (${d.device})` : deviceLabel(d.device))

export function Devices() {
  useLang()
  const s = useFetch<State>('/settings/devices')
  const toast = useToast()
  const a = useAction()
  const [ask, setAsk] = useState(false)
  const [last, setLast] = useState<() => Promise<void>>()
  if (MOCK) return null
  const go = (method: 'PUT' | 'POST' | 'DELETE', path: string, body?: unknown) => {
    const fn = async () => { await api(method, '/settings/devices' + path, body); toast(t(S.done)); s.reload() }
    setLast(() => fn); void a.run(fn)
  }
  const d = s.data
  return (
    <section className="card mt-4 grid gap-3" aria-labelledby="known-h">
      <h2 id="known-h" className="text-lg font-semibold">{t(S.h)}</h2>
      <p className="text-sm text-muted">{t(S.hint)}</p>
      <Async s={s} rows={2}>
        {d && <>
          <label className="flex min-h-11 items-center gap-3 font-semibold">
            <input type="checkbox" className="size-5 shrink-0 accent-(--accent)" checked={d.on} disabled={a.busy} onChange={() => (d.on ? go('PUT', '', { on: false }) : setAsk(true))} />{t(S.on)}</label>
          <p className="text-sm text-muted" role="status">{t(d.on ? S.isOn : S.isOff)}{d.main_computer ? ' ' + t(S.main) : ''}</p>
          {d.on && !d.devices.length && <p className="text-sm">{t(S.none)}</p>}
          {!!d.devices.length && <ul className="grid gap-2">
            {d.devices.map(k => (
              <li key={k.id} className="card">
                <p className="flex flex-wrap items-center gap-2">
                  <span className="min-w-0 break-words font-semibold">{nameOf(k)}</span>
                  <span className={'badge' + (k.status === 'waiting' ? ' border-warn bg-warn-bg text-warn' : '')}>{t(S[k.status])}</span>
                  {k.current && <span className="badge">{t(S.mine)}</span>}
                </p>
                <p className="mt-1 text-sm break-words text-muted">{t(S.first).replace('{0}', k.person || '-').replace('{1}', relTime(k.created_at)).replace('{2}', k.ip || '-')}</p>
                {!k.current && <div className="mt-3 flex flex-wrap gap-2">
                  {k.status !== 'approved' && <button type="button" className={k.status === 'waiting' ? 'btn btn-primary' : 'btn'} disabled={a.busy} onClick={() => go('POST', '/' + k.id, { approve: true })}>{t(S.yesDevice)}<span className="sr-only"> {nameOf(k)}</span></button>}
                  {k.status !== 'refused' && <button type="button" className="btn" disabled={a.busy} onClick={() => go('POST', '/' + k.id, { approve: false })}>{t(S.noDevice)}<span className="sr-only"> {nameOf(k)}</span></button>}
                  {k.status !== 'waiting' && <button type="button" className="btn" disabled={a.busy} onClick={() => go('DELETE', '/' + k.id)}>{t(S.remove)}<span className="sr-only"> {nameOf(k)}</span></button>}
                </div>}
              </li>
            ))}
          </ul>}
        </>}
      </Async>
      <ActionError err={a.err} onRetry={() => last && void a.run(last)} label={t(S.again)} />
      <ConfirmDialog open={ask} title={t(S.ask)} body={t(S.askB)} confirmLabel={t(S.yes)} onCancel={() => setAsk(false)} onConfirm={() => { setAsk(false); go('PUT', '', { on: true }) }} />
    </section>
  )
}
