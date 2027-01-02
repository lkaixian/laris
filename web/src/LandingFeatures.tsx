import { Icon } from './icons'
import type { IconName } from './icons'
import { t } from './i18n'
import { Shot } from './LandingShot'
import type { Text } from './i18n'

// "Everything in one view": every feature as a tile, all shown at once right under the hero (no tabs, no scrolling reveal). Each tile is a screen that exists today.
const K = { en: 'Everything in one view', ms: 'Semuanya dalam satu pandangan', zh: '一屏看全部功能', ta: 'எல்லாம் ஒரே பார்வையில்' }
const H = { en: 'Sixteen working tools, one login.', ms: 'Enam belas alat yang berfungsi, satu log masuk.', zh: '十六个现成工具，一个登录。', ta: 'வேலை செய்யும் பதினாறு கருவிகள், ஒரே உள்நுழைவு.' }
const FEATURES: { shot: string; icon: IconName; h: Text; p: Text }[] = [
  { shot: 'chat', icon: 'ask', h: { en: 'Quote from chat', ms: 'Sebut harga dari sembang', zh: '聊天里报价', ta: 'உரையாடலிலிருந்து மேற்கோள்' }, p: { en: 'Text or voice note on Telegram or WhatsApp.', ms: 'Teks atau nota suara di Telegram atau WhatsApp.', zh: 'Telegram 或 WhatsApp 的文字与语音。', ta: 'Telegram அல்லது WhatsApp இல் உரை அல்லது குரல் செய்தி.' } },
  { shot: 'pricing', icon: 'settings', h: { en: 'Rules pricing', ms: 'Harga ikut peraturan', zh: '规则定价', ta: 'விதிகளின்படி விலை' }, p: { en: 'Your cost book and margin floor. Never AI.', ms: 'Buku kos dan lantai margin anda. Bukan AI.', zh: '依据成本簿与最低利润率，绝不用 AI。', ta: 'உங்கள் செலவுப் பதிவும் குறைந்தபட்ச லாபமும். AI ஒருபோதும் அல்ல.' } },
  { shot: 'approvals', icon: 'check', h: { en: 'Approvals', ms: 'Kelulusan', zh: '审批', ta: 'ஒப்புதல்கள்' }, p: { en: 'Nothing goes out until you say so.', ms: 'Tiada apa dihantar tanpa kelulusan anda.', zh: '您确认前什么都不会发出。', ta: 'நீங்கள் சொல்லும் வரை எதுவும் வெளியே போகாது.' } },
  { shot: 'followups', icon: 'clock', h: { en: 'Follow-ups', ms: 'Susulan', zh: '跟进', ta: 'பின்தொடர்தல்' }, p: { en: 'Chases the quotes nobody answered.', ms: 'Mengejar sebut harga yang tidak dijawab.', zh: '自动跟进没回复的报价。', ta: 'பதில் வராத மேற்கோள்களைப் பின்தொடர்கிறது.' } },
  { shot: 'jobs', icon: 'jobs', h: { en: 'Jobs board', ms: 'Papan kerja', zh: '工单看板', ta: 'வேலைப் பலகை' }, p: { en: 'Accepted quotes become jobs with due dates.', ms: 'Sebut harga diterima menjadi kerja bertarikh.', zh: '报价被接受后变成有交期的工单。', ta: 'ஏற்கப்பட்ட மேற்கோள்கள் முடிவுத் தேதியுடன் வேலைகளாகின்றன.' } },
  { shot: 'delivery', icon: 'tracker', h: { en: 'Delivery and invoices', ms: 'Penghantaran dan invois', zh: '送货与发票', ta: 'டெலிவரியும் இன்வாய்ஸும்' }, p: { en: 'Delivery order, invoice and receipt on one trail.', ms: 'Nota hantar, invois dan resit dalam satu jejak.', zh: '送货单、发票、收据一条线。', ta: 'டெலிவரி ஆர்டர், இன்வாய்ஸ், ரசீது ஒரே தொடரில்.' } },
  { shot: 'money', icon: 'revenue', h: { en: 'Money owed', ms: 'Wang tertunggak', zh: '应收款', ta: 'வர வேண்டிய பணம்' }, p: { en: 'Who owes what, with payment reminders.', ms: 'Siapa berhutang berapa, dengan peringatan bayaran.', zh: '谁欠多少，附付款提醒。', ta: 'யார் எவ்வளவு தர வேண்டும், கட்டண நினைவூட்டல்களுடன்.' } },
  { shot: 'sgd', icon: 'revenue', h: { en: 'SGD and MYR', ms: 'SGD dan MYR', zh: '新币与马币', ta: 'SGD மற்றும் MYR' }, p: { en: 'Quote Singapore buyers in their currency.', ms: 'Sebut harga kepada pembeli Singapura dalam mata wang mereka.', zh: '用新币向新加坡买家报价。', ta: 'சிங்கப்பூர் வாங்குபவர்களுக்கு அவர்களின் நாணயத்தில் மேற்கோள்.' } },
  { shot: 'readiness', icon: 'check', h: { en: 'JS-SEZ readiness', ms: 'Kesediaan JS-SEZ', zh: 'JS-SEZ 就绪度', ta: 'JS-SEZ தயார்நிலை' }, p: { en: 'Ten checks on your own records, fixed rules.', ms: 'Sepuluh semakan pada rekod anda, peraturan tetap.', zh: '基于自有记录的十项检查，固定规则。', ta: 'உங்கள் சொந்தப் பதிவுகளில் பத்துச் சோதனைகள், நிலையான விதிகள்.' } },
  { shot: 'esg', icon: 'activity', h: { en: 'ESG and waste log', ms: 'ESG dan log sisa', zh: 'ESG 与废料记录', ta: 'ESG மற்றும் கழிவுப் பதிவு' }, p: { en: 'Electricity and waste, month by month.', ms: 'Elektrik dan sisa, bulan demi bulan.', zh: '逐月记录电力与废料。', ta: 'மின்சாரமும் கழிவும், மாதந்தோறும்.' } },
  { shot: 'suppliers', icon: 'contacts', h: { en: 'Suppliers and prices', ms: 'Pembekal dan harga', zh: '供应商与比价', ta: 'சப்ளையர்களும் விலைகளும்' }, p: { en: 'Directory, price comparison, supplier orders.', ms: 'Direktori, perbandingan harga, pesanan pembekal.', zh: '名录、比价、采购订单。', ta: 'அடைவு, விலை ஒப்பீடு, சப்ளையர் ஆர்டர்கள்.' } },
  { shot: 'stock', icon: 'tracker', h: { en: 'Stock and contracts', ms: 'Stok dan kontrak', zh: '库存与合同', ta: 'இருப்பும் ஒப்பந்தங்களும்' }, p: { en: 'Reorder points and supplier contracts.', ms: 'Titik pesanan semula dan kontrak pembekal.', zh: '补货点与供应商合同。', ta: 'மறு ஆர்டர் அளவுகளும் சப்ளையர் ஒப்பந்தங்களும்.' } },
  { shot: 'customers', icon: 'contacts', h: { en: 'Customers', ms: 'Pelanggan', zh: '客户', ta: 'வாடிக்கையாளர்கள்' }, p: { en: 'Address book and every customer\'s history.', ms: 'Buku alamat dan sejarah setiap pelanggan.', zh: '通讯录与每位客户的历史。', ta: 'முகவரிப் புத்தகமும் ஒவ்வொரு வாடிக்கையாளரின் வரலாறும்.' } },
  { shot: 'catalog', icon: 'camera', h: { en: 'Catalog photos', ms: 'Foto katalog', zh: '目录照片', ta: 'பட்டியல் படங்கள்' }, p: { en: 'Photograph products, import price lists.', ms: 'Ambil gambar produk, import senarai harga.', zh: '拍产品照、导入价目表。', ta: 'பொருட்களைப் படம் எடுங்கள், விலைப்பட்டியல்களை இறக்குமதி செய்யுங்கள்.' } },
  { shot: 'team', icon: 'roles', h: { en: 'Team and roles', ms: 'Pasukan dan peranan', zh: '团队与权限', ta: 'குழுவும் பங்குகளும்' }, p: { en: 'Who can see costs, who can approve. Activity log.', ms: 'Siapa lihat kos, siapa lulus. Log aktiviti.', zh: '谁能看成本、谁能审批，附操作日志。', ta: 'யார் செலவுகளைப் பார்க்கலாம், யார் ஒப்புதல் அளிக்கலாம். செயல்பாட்டுப் பதிவு.' } },
  { shot: 'privacy', icon: 'lock', h: { en: 'Privacy and data', ms: 'Privasi dan data', zh: '隐私与数据', ta: 'தனியுரிமையும் தரவும்' }, p: { en: 'One business never sees another. PDPA export and erase.', ms: 'Satu perniagaan tidak nampak yang lain. Eksport dan padam PDPA.', zh: '企业间数据隔离，支持 PDPA 导出与删除。', ta: 'ஒரு வணிகம் மற்றொன்றை ஒருபோதும் பார்க்காது. PDPA ஏற்றுமதியும் அழிப்பும்.' } },
]

export function FeatureTiles({ id }: { id: string }) {
  return (
    <section id="features" aria-labelledby={id} className="mx-auto w-full max-w-6xl scroll-mt-24 px-4 pb-4 pt-4 md:pt-8">
      <p className="lp-kicker">{t(K)}</p>
      <h2 id={id} className="lp-sec-title mt-3 text-white">{t(H)}</h2>
      <ul className="mt-6 grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
        {FEATURES.map(f => (
          <li key={f.h.en} className="lp-glass-soft flex flex-col gap-2 p-4">
            <span className="grid size-9 place-items-center rounded-xl bg-[#121417] text-white"><Icon name={f.icon} className="size-5" /></span>
            <h3 className="text-[15px] font-semibold leading-tight">{t(f.h)}</h3>
            <p className="text-[13px] leading-snug text-muted">{t(f.p)}</p>
            <Shot name={f.shot} title={t(f.h)} className="mt-auto pt-1" />
          </li>
        ))}
      </ul>
    </section>
  )
}
