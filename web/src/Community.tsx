import { useEffect, useState } from 'react'
import { ContactUs, SALES } from './ContactUs'
import { t, useLang } from './i18n'
import type { Text } from './i18n'
import { planPts, PLANS, S as P } from './Pricing'
import { SiteFooter, SiteHeader, SITE_NAV } from './SiteChrome'

// LARIS Community, #/community: planned, it cannot be downloaded yet, and the page says so. #/security: how to tell us about a weakness.
// The same LARIS as Enterprise with the plan of the account, so the plan is what the reader plays with. Blue, in the shapes of #/enterprise.
const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
const S = {
  soon: x('Planned, not available yet', 'Dirancang, belum tersedia', '计划中，尚未推出', 'திட்டமிடப்பட்டது, இன்னும் கிடைக்கவில்லை'),
  h1: x('Your LARIS, on your own computer', 'LARIS anda, pada komputer anda sendiri', '您的 LARIS，装在您自己的电脑上', 'உங்கள் LARIS, உங்கள் சொந்தக் கணினியில்'),
  lead: x('Take the plan you already have and run it at your own place. Your records stay on your computer. The plan, the features and the updates are the same.',
    'Guna pelan yang anda sudah ada dan jalankannya di tempat anda. Rekod anda kekal pada komputer anda. Pelan, ciri dan kemas kini adalah sama.',
    '用您现有的套餐，在自己的地方运行。记录留在您的电脑上，套餐、功能和更新都相同。', 'உங்களிடம் ஏற்கனவே உள்ள திட்டத்தை உங்கள் இடத்திலேயே இயக்குங்கள். பதிவுகள் உங்கள் கணினியிலேயே இருக்கும். திட்டம், அம்சங்கள், புதுப்பிப்புகள் அனைத்தும் அதேதான்.'),
  f1: x('Windows or Linux', 'Windows atau Linux', 'Windows 或 Linux', 'Windows அல்லது Linux'), f2: x('No extra charge', 'Tiada caj tambahan', '不另收费', 'கூடுதல் கட்டணம் இல்லை'), f3: x('Free to use, not open source', 'Percuma digunakan, bukan sumber terbuka', '可免费使用，但并非开源', 'இலவசப் பயன்பாடு; திறந்த மூலம் அல்ல'),
  ask: x('Tell us you want it', 'Beritahu kami anda mahukannya', '告诉我们您想要', 'இது வேண்டும் என்று சொல்லுங்கள்'), ent: x('See LARIS Enterprise', 'Lihat LARIS Enterprise', '了解 LARIS Enterprise', 'LARIS Enterprise ஐப் பாருங்கள்'),
  home: x('On your computer', 'Pada komputer anda', '在您的电脑上', 'உங்கள் கணினியில்'), homeP: x('Quotes, customers, prices, papers and photos', 'Sebut harga, pelanggan, harga, dokumen dan foto', '报价、客户、价格、单据和照片', 'மேற்கோள்கள், வாடிக்கையாளர்கள், விலைகள், ஆவணங்கள், படங்கள்'),
  us: x('With us', 'Dengan kami', '在我们这里', 'எங்களிடம்'), usP: x('The licence check, AI messages when you use our AI, and one encrypted copy only you can open', 'Semakan lesen, mesej AI jika anda guna AI kami, dan salinan disulitkan yang hanya anda boleh buka', '许可证检查、使用我们 AI 时的消息，以及只有您能打开的加密副本', 'உரிமச் சரிபார்ப்பு, எங்கள் AI ஐப் பயன்படுத்தினால் AI செய்திகள், நீங்கள் மட்டுமே திறக்கக்கூடிய மறைகுறியாக்கப்பட்ட நகல்'),
  planH: x('Your plan comes with you', 'Pelan anda ikut bersama', '套餐随您而来', 'உங்கள் திட்டம் உங்களுடன் வரும்'),
  planP: x('Pick a plan to see what it gives on your own computer. The monthly numbers are counted once for your account, wherever you use LARIS.', 'Pilih pelan untuk melihat apa yang diberikan pada komputer anda. Jumlah bulanan dikira sekali bagi akaun anda, di mana-mana anda guna LARIS.', '选择套餐，查看在您自己电脑上包含的内容。无论在哪里使用 LARIS，每月用量都按账户统一计算。', 'உங்கள் கணினியில் என்ன கிடைக்கும் என்பதைப் பார்க்க ஒரு திட்டத்தைத் தேர்ந்தெடுங்கள். LARIS ஐ எங்கு பயன்படுத்தினாலும் மாத எண்ணிக்கை உங்கள் கணக்கிற்கு ஒருமுறைதான்.'),
  plan: x('Plan', 'Pelan', '套餐', 'திட்டம்'), one: x('1 seat', '1 tempat', '1 个席位', '1 இடம்'),
  copy1: x('The newest encrypted backup copy online', 'Salinan sandaran disulitkan terbaharu dalam talian', '在线保存最新一份加密备份', 'சமீபத்திய ஒரு மறைகுறியாக்கப்பட்ட காப்புப்பிரதி ஆன்லைனில்'), copies: x('Encrypted backup copies online, up to 1 GB', 'Salinan sandaran disulitkan dalam talian, sehingga 1 GB', '在线加密备份，最多 1 GB', 'ஆன்லைனில் மறைகுறியாக்கப்பட்ட காப்புப்பிரதிகள், 1 GB வரை'),
  helpH: x('Who helps with what', 'Siapa membantu apa', '谁来帮忙', 'யார் எதற்கு உதவுவார்'),
  helpP: x('A simple test: would the same problem happen on larisniaga.com? Then we help. Is it about your computer? Then the community does.', 'Ujian mudah: adakah masalah sama berlaku di larisniaga.com? Kami bantu. Adakah ia tentang komputer anda? Komuniti bantu.', '简单判断：同样的问题在 larisniaga.com 上也会出现吗？由我们帮忙。与您的电脑有关吗？由社区帮忙。', 'எளிய சோதனை: அதே பிரச்சினை larisniaga.com இலும் வருமா? நாங்கள் உதவுவோம். உங்கள் கணினியைப் பற்றியதா? சமூகம் உதவும்.'),
  cmpH: x('Community or Enterprise?', 'Community atau Enterprise?', 'Community 还是 Enterprise？', 'Community அல்லது Enterprise?'),
  cmpP: x('The same software. Enterprise adds our team, and what bigger companies ask for.', 'Perisian yang sama. Enterprise menambah pasukan kami, dan apa yang diminta syarikat besar.', '软件相同。Enterprise 多了我们团队的协助，以及大型企业所需的功能。', 'அதே மென்பொருள். Enterprise இல் எங்கள் குழுவும், பெரிய நிறுவனங்கள் கேட்பவையும் சேரும்.'),
  about: x('About', 'Perkara', '项目', 'பற்றி'),
  endH: x('Not ready yet, and your word counts', 'Belum siap, dan pendapat anda penting', '尚未完成，您的意见很重要', 'இன்னும் தயாராகவில்லை; உங்கள் கருத்து முக்கியம்'),
  endP: x('We build it after our first shops have settled in. Tell us what computer you have and how many people work with you.', 'Kami membinanya selepas kedai pertama kami selesa. Beritahu kami komputer anda dan bilangan orang yang bekerja dengan anda.', '等首批店铺稳定使用后，我们就会开发。请告诉我们您用什么电脑、有多少人一起工作。', 'எங்கள் முதல் கடைகள் நிலைபெற்ற பிறகு இதை உருவாக்குவோம். உங்கள் கணினி எது, எத்தனை பேர் பணிபுரிகிறார்கள் என்று சொல்லுங்கள்.'),
  nowH: x('What you can do today', 'Apa yang boleh dibuat hari ini', '现在可以做什么', 'இன்று செய்யக்கூடியவை'),
}
const NOW: Text[] = [
  x('Start free on larisniaga.com. Nothing to install.', 'Mula percuma di larisniaga.com. Tiada apa perlu dipasang.', '在 larisniaga.com 免费开始，无需安装。', 'larisniaga.com இல் இலவசமாகத் தொடங்குங்கள். எதையும் நிறுவ வேண்டாம்.'),
  x('Download your data at any time. It is yours.', 'Muat turun data anda bila-bila masa. Ia milik anda.', '随时下载您的数据，它属于您。', 'உங்கள் தரவை எப்போது வேண்டுமானாலும் பதிவிறக்குங்கள். அது உங்களுடையது.'),
  x('Need your own server now? That is LARIS Enterprise.', 'Perlukan pelayan sendiri sekarang? Itu LARIS Enterprise.', '现在就需要自己的服务器？请选 LARIS Enterprise。', 'இப்போதே சொந்தச் சர்வர் வேண்டுமா? அது LARIS Enterprise.'),
]
const team = x('Our team', 'Pasukan kami', '我们的团队', 'எங்கள் குழு'), crowd = x('The community', 'Komuniti', '社区', 'சமூகம்')
const HELP: [Text, Text, Text][] = [
  [x('Quotes, customers, bills: LARIS itself', 'Sebut harga, pelanggan, bil: LARIS sendiri', '报价、客户、账单：LARIS 本身', 'மேற்கோள், வாடிக்கையாளர், பில்: LARIS பற்றியவை'), x('Our team, Pro first', 'Pasukan kami, Pro dahulu', '我们的团队，Pro 优先', 'எங்கள் குழு, Pro க்கு முதலில்'), team],
  [x('Installing, Windows, Docker, network', 'Pemasangan, Windows, Docker, rangkaian', '安装、Windows、Docker、网络', 'நிறுவல், Windows, Docker, நெட்வொர்க்'), crowd, team],
]
const same = x('Same', 'Sama', '相同', 'அதேதான்'), no = x('No', 'Tidak', '否', 'இல்லை'), yes = x('Yes', 'Ya', '是', 'ஆம்')
const COMPARE: [Text, Text, Text][] = [
  [x('Software and updates', 'Perisian dan kemas kini', '软件与更新', 'மென்பொருளும் புதுப்பிப்புகளும்'), same, same],
  [x('Price', 'Harga', '价格', 'விலை'), x('The plan you have, Free too', 'Pelan yang anda ada, termasuk Free', '您现有的套餐，包括 Free', 'உங்களிடம் உள்ள திட்டம், Free உட்பட'), x('By agreement', 'Mengikut persetujuan', '面议', 'உடன்பாட்டின்படி')],
  [x('People and monthly numbers', 'Orang dan jumlah bulanan', '人数与每月用量', 'ஆட்களும் மாத எண்ணிக்கைகளும்'), x('As in your plan', 'Seperti dalam pelan anda', '按您的套餐', 'உங்கள் திட்டத்தின்படி'), x('No limit on people or lookups, larger AI numbers', 'Tiada had orang atau carian, jumlah AI lebih besar', '人数与查询不限，AI 用量更高', 'ஆட்களுக்கும் தேடல்களுக்கும் வரம்பு இல்லை, அதிக AI எண்ணிக்கை')],
  [x('Web address from us', 'Alamat web daripada kami', '我们提供的网址', 'எங்கள் இணைய முகவரி'), yes, yes],
  [x('Your AI tool looks after the server', 'Alat AI anda menjaga pelayan', '由您的 AI 工具照看服务器', 'உங்கள் AI கருவி சர்வரைக் கவனிக்கும்'), yes, yes],
  [x('Works fully offline', 'Berfungsi luar talian sepenuhnya', '完全离线运行', 'முழுவதும் ஆஃப்லைனில் இயங்கும்'), no, x('Yes, with an offline key', 'Ya, dengan kunci luar talian', '是，使用离线密钥', 'ஆம், ஆஃப்லைன் விசையுடன்')],
  [x('Company sign-in (OIDC)', 'Log masuk syarikat (OIDC)', '企业单点登录（OIDC）', 'நிறுவன உள்நுழைவு (OIDC)'), no, x('Planned', 'Dirancang', '计划中', 'திட்டமிடப்பட்டது')],
]
type Lang = ReturnType<typeof useLang>[0]
const Table = ({ rows, lang, heads }: { rows: [Text, Text, Text][]; lang: Lang; heads: [string, string] }) => (
  <table role="table" className="pub-table pr-table">
    <thead role="rowgroup"><tr role="row"><th role="columnheader" scope="col"><span className="sr-only">{t(S.about, lang)}</span></th>{heads.map((h, i) => <th role="columnheader" scope="col" key={h} data-mine={!i || undefined}>{h}</th>)}</tr></thead>
    <tbody role="rowgroup">{rows.map(([h, ...cells]) => <tr role="row" key={h.en}><th role="rowheader" scope="row">{t(h, lang)}</th>
      {cells.map((v, i) => <td role="cell" key={i} data-mine={!i || undefined}><span aria-hidden="true" className="pub-label">{heads[i]}</span>{t(v, lang)}</td>)}</tr>)}</tbody>
  </table>
)

export function Community({ dark, setDark }: { dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang()
  const [k, setK] = useState('starter')
  useEffect(() => { document.title = 'LARIS Community' }, [])
  const p = PLANS.find(p => p.key === k), heads: [string, string] = ['LARIS Community', 'LARIS Enterprise']
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="support" />
      <main id="main" tabIndex={-1} className="ent mx-auto outline-none" data-tone="blue">
        <section className="ent-hero">
          <div className="ent-hero-text">
            <p className="com-soon">{t(S.soon, lang)}</p>
            <h1>{t(S.h1, lang)}</h1><p className="ent-lead">{t(S.lead, lang)}</p>
            <div className="mt-8 flex flex-wrap gap-3"><a className="lp-btn lp-btn-white" href="#ask" onClick={e => { e.preventDefault(); document.getElementById('ask')?.scrollIntoView(); document.getElementById('ask')?.focus() }}>{t(S.ask, lang)}</a><a className="lp-btn lp-btn-ghost" href="#/enterprise">{t(S.ent, lang)}</a></div>
            <ul className="ent-facts">{[S.f1, S.f2, S.f3].map(f => <li key={f.en}>{t(f, lang)}</li>)}</ul>
          </div>
          <div className="com-split">
            <div><h2>{t(S.home, lang)}</h2><p>{t(S.homeP, lang)}</p></div>
            <div><h2>{t(S.us, lang)}</h2><p>{t(S.usP, lang)}</p></div>
          </div>
        </section>
        <div className="ent-sheet">
          <section aria-labelledby="plan">
            <h2 id="plan">{t(S.planH, lang)}</h2><p className="ent-sub">{t(S.planP, lang)}</p>
            <div className="ent-seg mt-6" role="radiogroup" aria-label={t(S.plan, lang)}>
              {['free', ...PLANS.map(p => p.key)].map(v => <label key={v}><input type="radio" name="com-plan" checked={k === v} onChange={() => setK(v)} /><span>{v === 'free' ? 'Free' : PLANS.find(p => p.key === v)!.name.replace('LARIS ', '')}</span></label>)}
            </div>
            <ul className="com-pts" aria-live="polite">{[p ? P.seats(p.seats) : S.one, ...planPts(k).filter(f => !/storage|card|support/i.test(f.en)), k === 'free' ? S.copy1 : S.copies].map(f => <li key={f.en}>{t(f, lang)}</li>)}</ul>
          </section>
          <section aria-labelledby="help"><h2 id="help">{t(S.helpH, lang)}</h2><p className="ent-sub">{t(S.helpP, lang)}</p><Table rows={HELP} lang={lang} heads={heads} /></section>
          <section aria-labelledby="cmp"><h2 id="cmp">{t(S.cmpH, lang)}</h2><p className="ent-sub">{t(S.cmpP, lang)}</p><Table rows={COMPARE} lang={lang} heads={heads} /></section>
        </div>
        <section aria-labelledby="ask" className="ent-ask">
          <div><h2 id="ask" tabIndex={-1}>{t(S.endH, lang)}</h2><p className="ent-lead">{t(S.endP, lang)}</p><div className="mt-7"><ContactUs subject="LARIS Community" body="" label={S.ask} className="lp-btn lp-btn-white" /></div></div>
          <div className="ent-next"><h3>{t(S.nowH, lang)}</h3><ul>{NOW.map(n => <li key={n.en}>{t(n, lang)}</li>)}</ul></div>
        </section>
      </main>
      <SiteFooter dark={dark} />
    </div>
  )
}

// Every line here is true of LARIS today: no reward, no legal promise and no answer time that nobody has decided on.
const W = {
  h1: x('Found a weakness in LARIS?', 'Jumpa kelemahan dalam LARIS?', '发现 LARIS 的安全漏洞？', 'LARIS இல் பலவீனத்தைக் கண்டீர்களா?'),
  lead: x('If you can see or change something you should not, please tell us before you tell anybody else. Only our team reads the report, and our answer comes to a private page.', 'Jika anda boleh melihat atau mengubah sesuatu yang tidak sepatutnya, beritahu kami dahulu sebelum orang lain. Hanya pasukan kami membaca laporan itu, dan jawapan kami tiba di halaman peribadi.', '如果您能看到或更改不该接触的内容，请先告诉我们，再告诉别人。只有我们的团队会阅读报告，答复会显示在专属页面。', 'நீங்கள் பார்க்கவோ மாற்றவோ கூடாத ஒன்றை உங்களால் அணுக முடிந்தால், வேறு யாருக்கும் முன் எங்களிடம் சொல்லுங்கள். எங்கள் குழு மட்டுமே அறிக்கையைப் படிக்கும்; பதில் தனிப்பட்ட பக்கத்தில் வரும்.'),
  go: x('Write a private report', 'Tulis laporan peribadi', '撰写私密报告', 'தனிப்பட்ட அறிக்கை எழுதுங்கள்'), mail: x('Write an email', 'Tulis e-mel', '发送邮件', 'மின்னஞ்சல் எழுதுங்கள்'),
  sendH: x('What helps us', 'Apa yang membantu kami', '什么信息有帮助', 'எங்களுக்கு உதவுபவை'),
  notH: x('Please do not', 'Tolong jangan', '请不要', 'தயவுசெய்து செய்ய வேண்டாம்'),
  otherH: x('Is it about your own account?', 'Adakah ia tentang akaun anda sendiri?', '是您自己账户的问题吗？', 'இது உங்கள் சொந்தக் கணக்கைப் பற்றியதா?'),
  otherP: x('These are quicker than a report.', 'Ini lebih cepat daripada laporan.', '以下方法比写报告更快。', 'அறிக்கையை விட இவை விரைவானவை.'),
}
const HELPS: Text[] = [
  x('Where it happens: the address of the page, or the app and its version', 'Di mana ia berlaku: alamat halaman, atau aplikasi dan versinya', '发生的位置：页面网址，或应用及其版本', 'எங்கே நிகழ்கிறது: பக்கத்தின் முகவரி, அல்லது செயலியும் பதிப்பும்'),
  x('What you did, step by step, so that we can do the same', 'Apa yang anda buat, langkah demi langkah, supaya kami boleh mencubanya', '您逐步做了什么，让我们可以重现', 'நீங்கள் செய்தவை, படிப்படியாக, நாங்களும் செய்து பார்க்க'),
  x('What you could see or change', 'Apa yang dapat dilihat atau diubah', '您能看到或更改什么', 'எதைப் பார்க்க அல்லது மாற்ற முடிந்தது'),
  x('A picture, with names and numbers covered', 'Gambar, dengan nama dan nombor ditutup', '截图，并遮住姓名和号码', 'பெயர்களும் எண்களும் மறைக்கப்பட்ட படம்'),
]
const NOTS: Text[] = [
  x('Open, copy, change or delete what belongs to another business. Use an account of your own.', 'Membuka, menyalin, mengubah atau memadam milik perniagaan lain. Guna akaun anda sendiri.', '打开、复制、更改或删除其他商家的内容。请使用您自己的账户。', 'வேறு வணிகத்திற்கு உரியதைத் திறக்கவோ, நகலெடுக்கவோ, மாற்றவோ, நீக்கவோ வேண்டாம். உங்கள் சொந்தக் கணக்கைப் பயன்படுத்துங்கள்.'),
  x('Slow LARIS down or flood it with requests.', 'Memperlahankan LARIS atau membanjirinya dengan permintaan.', '拖慢 LARIS 或用大量请求冲击它。', 'LARIS ஐ மெதுவாக்கவோ கோரிக்கைகளால் நிரப்பவோ வேண்டாம்.'),
  x('Trick our customers or our team, by email, phone or chat.', 'Menipu pelanggan atau pasukan kami melalui e-mel, telefon atau sembang.', '通过邮件、电话或聊天欺骗我们的顾客或团队。', 'மின்னஞ்சல், தொலைபேசி அல்லது அரட்டை மூலம் எங்கள் வாடிக்கையாளர்களையோ குழுவையோ ஏமாற்ற வேண்டாம்.'),
  x('Publish it before we have repaired it.', 'Menyiarkannya sebelum kami membaikinya.', '在我们修复之前公开它。', 'நாங்கள் சரிசெய்யும் முன் வெளியிட வேண்டாம்.'),
]
const MINE: [Text, string][] = [
  [x('I cannot sign in, or forgot my password', 'Saya tidak dapat log masuk, atau lupa kata laluan', '无法登录或忘记密码', 'உள்நுழைய முடியவில்லை, அல்லது கடவுச்சொல்லை மறந்துவிட்டேன்'), '#/support/sign-in-problems'],
  [x('Somebody else may be signed in as me', 'Mungkin orang lain log masuk sebagai saya', '可能有人用我的账户登录', 'வேறு யாரோ என் கணக்கில் உள்நுழைந்திருக்கலாம்'), '#/support/approved-devices'],
  [x('I want two-step sign-in', 'Saya mahu log masuk dua langkah', '我要开启两步登录', 'இரு படி உள்நுழைவு வேண்டும்'), '#/support/two-step-sign-in'],
]
export function Security({ dark, setDark }: { dark: boolean; setDark: (d: boolean) => void }) {
  const [lang] = useLang()
  useEffect(() => { document.title = `${t(W.h1, lang)} · LARIS` }, [lang])
  const list = (items: Text[]) => <ul className="sec-list">{items.map(k => <li key={k.en}>{t(k, lang)}</li>)}</ul>
  return (
    <div className="min-h-screen">
      <SiteHeader dark={dark} setDark={setDark} items={SITE_NAV} active="support" />
      <main id="main" tabIndex={-1} className="ent mx-auto outline-none">
        <div className="ent-sheet sec-sheet">
          <section><h1>{t(W.h1, lang)}</h1><p className="ent-lead">{t(W.lead, lang)}</p>
            <div className="mt-7 flex flex-wrap items-center gap-4"><a className="lp-btn sec-go" href="#/report?kind=problem&title=Security%20problem">{t(W.go, lang)}</a><a className="link" href={`mailto:${SALES}?subject=Security%20problem`}>{t(W.mail, lang)}</a></div></section>
          <div className="sec-two"><section aria-labelledby="sh"><h2 id="sh">{t(W.sendH, lang)}</h2>{list(HELPS)}</section><section aria-labelledby="nh"><h2 id="nh">{t(W.notH, lang)}</h2>{list(NOTS)}</section></div>
          <section aria-labelledby="oh"><h2 id="oh">{t(W.otherH, lang)}</h2><p className="ent-sub">{t(W.otherP, lang)}</p><ul className="sec-list">{MINE.map(([k, to]) => <li key={to}><a className="link" href={to}>{t(k, lang)}</a></li>)}</ul></section>
        </div>
      </main>
      <SiteFooter dark={dark} />
    </div>
  )
}
