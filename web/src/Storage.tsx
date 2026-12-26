import { useFetch, Async, PageHeader } from './ui'
import { Icon } from './icons'
import { locale, t, useLang } from './i18n'
import { OWN } from './own'
import { OwnDatabase } from './Door'
import type { Text } from './i18n'

// #/storage (owner only): is the database well, how much this business uses and what the plan includes (src/api/storage.py). Nothing stops working when it is full.
type Part = 'files' | 'chats' | 'records' | 'history'
interface Data { rows: number; parts: Record<Part, number>; used: number; limit: number | null; plan: string | null; measured_at: number; answer_ms: number; backup: { level: 'ok' | 'warn' | 'bad'; message: string; places?: Place[] } | null }
/** Only on an own server: how each backup place is doing (enterprise/backups.py). */
interface Place { name: string; on: boolean; ok: boolean | null; error: string | null; last_ok: string | null; next: string | null; bytes: number | null; copies: number | null; limit: number | null }
const S = {
  title: { en: 'Database and storage', ms: 'Pangkalan data dan storan', zh: '数据库与存储', ta: 'தரவுத்தளமும் சேமிப்பகமும்' },
  desc: { en: 'Whether your database is working, and how much of your plan\'s storage you use.', ms: 'Sama ada pangkalan data anda berfungsi, dan berapa banyak storan pelan yang anda guna.', zh: '数据库是否正常，以及您已使用多少套餐存储空间。', ta: 'உங்கள் தரவுத்தளம் இயங்குகிறதா, திட்டத்தின் சேமிப்பகத்தில் எவ்வளவு பயன்படுத்துகிறீர்கள்.' },
  used: { en: 'Storage used', ms: 'Storan digunakan', zh: '已用存储', ta: 'பயன்படுத்திய சேமிப்பகம்' },
  of: { en: '{0} of {1}', ms: '{0} daripada {1}', zh: '{0} / {1}', ta: '{1} இல் {0}' },
  left: { en: '{0} left', ms: 'Baki {0}', zh: '剩余 {0}', ta: '{0} மீதம்' },
  over: { en: 'You are over what your plan includes. Everything still works. Move to a bigger plan, or delete what you do not need.', ms: 'Anda melebihi had pelan. Semuanya masih berfungsi. Tukar ke pelan lebih besar, atau padam yang tidak diperlukan.', zh: '您已超出套餐包含的空间。一切功能仍可使用。请升级套餐，或删除不需要的内容。', ta: 'திட்ட அளவை மீறிவிட்டீர்கள். அனைத்தும் தொடர்ந்து இயங்கும். பெரிய திட்டத்திற்கு மாறவும், அல்லது தேவையற்றதை நீக்கவும்.' },
  none: { en: 'No storage limit applies to this business.', ms: 'Tiada had storan untuk perniagaan ini.', zh: '此企业没有存储限制。', ta: 'இந்த வணிகத்திற்குச் சேமிப்பக வரம்பு இல்லை.' },
  plans: { en: 'See plans', ms: 'Lihat pelan', zh: '查看套餐', ta: 'திட்டங்களைப் பார்' },
  what: { en: 'What takes the space', ms: 'Apa yang mengambil ruang', zh: '空间用在哪里', ta: 'இடத்தை எடுப்பது எது' },
  files: { en: 'Photos and files', ms: 'Foto dan fail', zh: '照片和文件', ta: 'படங்களும் கோப்புகளும்' },
  records: { en: 'Quotes, orders, customers and other records', ms: 'Sebut harga, pesanan, pelanggan dan rekod lain', zh: '报价、订单、客户和其他记录', ta: 'மேற்கோள்கள், ஆர்டர்கள், வாடிக்கையாளர்கள், பிற பதிவுகள்' },
  chats: { en: 'Customer messages', ms: 'Mesej pelanggan', zh: '客户消息', ta: 'வாடிக்கையாளர் செய்திகள்' },
  history: { en: 'Activity log', ms: 'Log aktiviti', zh: '活动日志', ta: 'செயல்பாட்டுப் பதிவு' },
  health: { en: 'Database', ms: 'Pangkalan data', zh: '数据库', ta: 'தரவுத்தளம்' },
  ok: { en: 'Working. It answered in {0} ms.', ms: 'Berfungsi. Ia menjawab dalam {0} ms.', zh: '正常，响应时间 {0} 毫秒。', ta: 'இயங்குகிறது. {0} ms இல் பதிலளித்தது.' },
  rows: { en: '{0} records belong to your business.', ms: '{0} rekod milik perniagaan anda.', zh: '您的企业共有 {0} 条记录。', ta: '{0} பதிவுகள் உங்கள் வணிகத்தைச் சேர்ந்தவை.' },
  backup: { en: 'Backups', ms: 'Sandaran', zh: '备份', ta: 'காப்புப்பிரதிகள்' },
  noBackup: { en: 'This server does not report its backups here.', ms: 'Pelayan ini tidak melaporkan sandarannya di sini.', zh: '此服务器未在这里报告备份情况。', ta: 'இந்தச் சர்வர் காப்புப்பிரதிகளை இங்கே தெரிவிக்கவில்லை.' },
  copies: { en: '{0}, {1} copies', ms: '{0}, {1} salinan', zh: '{0}，{1} 份副本', ta: '{0}, {1} பிரதிகள்' },
  last: { en: 'Last copy {0}.', ms: 'Salinan terakhir {0}.', zh: '最近一份：{0}。', ta: 'கடைசி பிரதி {0}.' },
  noCopy: { en: 'No copy yet.', ms: 'Belum ada salinan.', zh: '还没有副本。', ta: 'இன்னும் பிரதி இல்லை.' },
  next: { en: 'Next one {0}.', ms: 'Seterusnya {0}.', zh: '下一份：{0}。', ta: 'அடுத்தது {0}.' },
  paused: { en: 'Paused.', ms: 'Dijeda.', zh: '已暂停。', ta: 'இடைநிறுத்தப்பட்டது.' },
  failed: { en: 'The last try failed: {0}', ms: 'Percubaan terakhir gagal: {0}', zh: '最近一次失败：{0}', ta: 'கடைசி முயற்சி தோல்வி: {0}' },
  change: { en: 'Change them in LARIS Enterprise on that computer, under Backups.', ms: 'Ubah dalam LARIS Enterprise pada komputer itu, di bawah Backups.', zh: '请在那台电脑的 LARIS Enterprise 中的 Backups 页面更改。', ta: 'அந்தக் கணினியில் LARIS Enterprise இல், Backups பகுதியில் மாற்றவும்.' },
  who: { en: 'Who can open your data', ms: 'Siapa boleh membuka data anda', zh: '谁可以打开您的数据', ta: 'உங்கள் தரவை யார் திறக்க முடியும்' },
  whoOwn: { en: 'This is your own server: your records are on it and the LARIS team cannot reach them. Whoever can sign in to that computer could open the database, so keep its accounts to people you trust.', ms: 'Ini pelayan anda sendiri: rekod anda ada di situ dan pasukan LARIS tidak dapat mencapainya. Sesiapa yang boleh log masuk ke komputer itu boleh membuka pangkalan data, jadi hadkan akaunnya kepada orang yang anda percayai.', zh: '这是您自己的服务器：记录保存在这里，LARIS 团队无法接触。能登录这台电脑的人都可能打开数据库，所以请只把账户给您信任的人。', ta: 'இது உங்கள் சொந்த சேவையகம்: உங்கள் பதிவுகள் இதில் உள்ளன, LARIS குழுவால் அவற்றை அணுக முடியாது. அந்தக் கணினியில் உள்நுழையக்கூடிய எவரும் தரவுத்தளத்தைத் திறக்க முடியும், எனவே நம்பகமானவர்களுக்கு மட்டும் கணக்கு கொடுங்கள்.' },
  who1: { en: 'Other businesses cannot. The database itself refuses to show one business the rows of another.', ms: 'Perniagaan lain tidak boleh. Pangkalan data sendiri menolak untuk menunjukkan rekod satu perniagaan kepada yang lain.', zh: '其他企业不能。数据库本身会拒绝向一家企业显示另一家的记录。', ta: 'பிற வணிகங்களால் முடியாது. ஒரு வணிகத்தின் பதிவுகளை மற்றொன்றுக்குக் காட்டத் தரவுத்தளமே மறுக்கும்.' },
  who2: { en: 'The LARIS team has no permission to read your content. The software reads it to make quotes, replies and documents. A person may open it only if you ask in writing or the law requires it.', ms: 'Pasukan LARIS tiada kebenaran untuk membaca kandungan anda. Perisian membacanya untuk membuat sebut harga, balasan dan dokumen. Seseorang hanya boleh membukanya jika anda meminta secara bertulis atau undang-undang menghendakinya.', zh: 'LARIS 团队无权阅读您的内容。软件会读取它来制作报价、回复和文件。只有在您书面要求或法律规定时，工作人员才可以打开。', ta: 'உங்கள் உள்ளடக்கத்தைப் படிக்க LARIS குழுவுக்கு அனுமதி இல்லை. விலைப்பட்டியல், பதில்கள், ஆவணங்கள் உருவாக்க மென்பொருள் அதைப் படிக்கிறது. நீங்கள் எழுத்து மூலம் கேட்டால் அல்லது சட்டம் கோரினால் மட்டுமே ஒருவர் அதைத் திறக்கலாம்.' },
  who3: { en: 'This is a rule, not a lock: whoever holds the server could still open the database. To rule that out, run LARIS Enterprise on your own computer.', ms: 'Ini peraturan, bukan kunci: sesiapa yang memegang pelayan masih boleh membuka pangkalan data. Untuk mengelakkannya, jalankan LARIS Enterprise pada komputer anda sendiri.', zh: '这是规定，不是技术上的锁：掌握服务器的人仍然可以打开数据库。要彻底避免，请在自己的电脑上运行 LARIS Enterprise。', ta: 'இது ஒரு விதி, பூட்டு அல்ல: சர்வரை வைத்திருப்பவர் தரவுத்தளத்தைத் திறக்க இன்னும் முடியும். அதைத் தவிர்க்க, உங்கள் சொந்தக் கணினியில் LARIS Enterprise ஐ இயக்கவும்.' },
  ent: { en: 'How that works', ms: 'Cara ia berfungsi', zh: '了解方式', ta: 'அது எப்படி இயங்குகிறது' },
  at: { en: 'Measured at {0}. Measured again after 5 minutes at the earliest.', ms: 'Diukur pada {0}. Diukur semula selepas 5 minit paling awal.', zh: '测量时间 {0}，最早 5 分钟后重新测量。', ta: '{0} அன்று அளவிடப்பட்டது. குறைந்தது 5 நிமிடங்களுக்குப் பிறகு மீண்டும் அளவிடப்படும்.' },
} satisfies Record<string, Text>
const PARTS: Part[] = ['files', 'records', 'chats', 'history']

/** 1024 based, as the plans are. */
export const size = (n: number) => { const f = (x: number, d: number) => x.toLocaleString(locale(), { maximumFractionDigits: d }); return n < 1024 ** 2 ? `${f(n / 1024, 0)} KB` : n < 1024 ** 3 ? `${f(n / 1024 ** 2, 1)} MB` : `${f(n / 1024 ** 3, 2)} GB` }

const when = (iso: string) => new Date(iso).toLocaleString(locale(), { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })

// One bar, a piece for each kind of data and the free space after them, as a phone or computer shows its disk. Over the limit the pieces fill it all.
function Bar({ d }: { d: Data }) {
  const parts = PARTS.filter(k => d.parts[k] > 0), whole = Math.max(d.limit ?? 0, d.used, 1)
  const share = (n: number) => (n / whole).toLocaleString(locale(), { style: 'percent', maximumFractionDigits: 1 })
  return (
    <div className="sto-bar" role="img" aria-label={parts.map(k => `${t(S[k])} ${size(d.parts[k])}`).concat(d.limit !== null && d.limit > d.used ? t(S.left).replace('{0}', size(d.limit - d.used)) : []).join(', ')}>
      {parts.map(k => <span key={k} className={`sto-${k}`} style={{ flexGrow: d.parts[k] / whole }} title={`${t(S[k])}: ${size(d.parts[k])} (${share(d.parts[k])})`} />)}
      {d.limit !== null && d.limit > d.used && <span className="sto-free" style={{ flexGrow: 1 - d.used / whole }} title={`${t(S.left).replace('{0}', size(d.limit - d.used))} (${share(d.limit - d.used)})`} />}
    </div>
  )
}

export function StorageView() {
  useLang()
  const s = useFetch<Data>('/storage'), d = s.data
  return (
    <>
      <PageHeader title={t(S.title)} description={t(S.desc)} />
      <Async s={s} empty={false} rows={4}>
        {d && <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <section className="card grid gap-4" aria-labelledby="sto-used">
            <h2 id="sto-used" className="text-md font-semibold">{t(S.used)}</h2>
            <p className="text-3xl font-bold tabular-nums">{d.limit === null ? size(d.used) : t(S.of).replace('{0}', size(d.used)).replace('{1}', size(d.limit))}</p>
            <Bar d={d} />
            {d.limit === null ? <p className="text-muted">{t(S.none)}</p> : <>
              {d.used > d.limit ? <p role="alert" className="text-warn">{t(S.over)}</p> : <p>{t(S.left).replace('{0}', size(d.limit - d.used))}</p>}
              {!OWN && <p><a className="link inline-flex min-h-11 items-center" href="#/pricing">{t(S.plans)}</a></p>}</>}
            <h3 className="font-semibold">{t(S.what)}</h3>
            <dl>{PARTS.map(k => <div key={k} className="flex justify-between gap-6 border-t border-hairline py-2.5"><dt className="flex gap-2.5"><i aria-hidden className={`sto-dot sto-${k}`} />{t(S[k])}</dt><dd className="shrink-0 font-semibold tabular-nums">{size(d.parts[k])}</dd></div>)}</dl>
            <p className="text-sm text-muted">{t(S.at).replace('{0}', new Date(d.measured_at * 1000).toLocaleTimeString(locale(), { hour: '2-digit', minute: '2-digit' }))}</p>
          </section>
          <div className="grid gap-5">
            <OwnDatabase />
            <section className="card grid gap-3" aria-labelledby="sto-db">
              <h2 id="sto-db" className="text-md font-semibold">{t(S.health)}</h2>
              <p className="flex gap-2.5"><Icon name="check" className="mt-0.5 size-5 shrink-0" /><span>{t(S.ok).replace('{0}', String(d.answer_ms))} {t(S.rows).replace('{0}', d.rows.toLocaleString(locale()))}</span></p>
              <h3 className="font-semibold">{t(S.backup)}</h3>
              <p className="flex gap-2.5">{d.backup && <Icon name={d.backup.level === 'ok' ? 'check' : 'warn'} className="mt-0.5 size-5 shrink-0" />}<span>{d.backup?.message ?? t(S.noBackup)}</span></p>
              {!!d.backup?.places?.length && <><ul className="grid">{d.backup.places.map(p => <li key={p.name} className="border-t border-hairline py-2.5">
                <p className="flex justify-between gap-6"><span className="font-semibold">{p.name}</span>{p.copies ? <span className="shrink-0 tabular-nums">{t(S.copies).replace('{0}', p.limit ? t(S.of).replace('{0}', size(p.bytes ?? 0)).replace('{1}', size(p.limit)) : size(p.bytes ?? 0)).replace('{1}', String(p.copies))}</span> : null}</p>
                <p className="text-sm text-muted">{p.last_ok ? t(S.last).replace('{0}', when(p.last_ok)) : t(S.noCopy)} {!p.on ? t(S.paused) : p.next ? t(S.next).replace('{0}', when(p.next)) : ''}</p>
                {p.ok === false && <p className="text-sm text-warn">{t(S.failed).replace('{0}', p.error ?? '')}</p>}
              </li>)}</ul><p className="text-sm text-muted">{t(S.change)}</p></>}
            </section>
            <section className="card grid gap-3" aria-labelledby="sto-who">
              <h2 id="sto-who" className="text-md font-semibold">{t(S.who)}</h2>
              {OWN ? <p>{t(S.whoOwn)}</p> : <><p>{t(S.who1)}</p><p>{t(S.who2)}</p><p>{t(S.who3)} <a className="link" href="#/enterprise">{t(S.ent)}</a></p></>}
            </section>
          </div>
        </div>}
      </Async>
    </>
  )
}
