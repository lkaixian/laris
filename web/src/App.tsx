import { codeIn, keepCode, keptCode } from './installerCode'
import { takeAfter } from './after'
import { HelloBanner } from './HelloBanner'
import { Suspense, lazy, startTransition, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import type { ReactNode } from 'react'
import { api, resolveMe, getRole, setRole, MOCK, authConfig, getToken, getAccount, can, canOpen, ApiError } from './api'
import type { License } from './api'
import Login from './Login'
import { lazyNamed } from './lazyPage'
import { LicenseProvider, LicenceGate, LicenceBanner, LicenceView, PurchaseView, Frame, blocked, setLicenceOn } from './Licence'
import { Shell } from './Shell'
import { PublicPage, isPublicPage } from './PublicPages'
import { ErrorBoundary } from './ErrorBoundary'
import { ServerDown } from './ServerDown'
import { ConfirmYou } from './ConfirmYou'
import { ToastProvider, useToast } from './Toast'
import IdleGuard from './Idle'
import { AssistantView, AssistantWidget } from './Assistant'
import { SandboxBanner } from './SandboxBanner'
import { StatusView, HealthBanner } from './Status'
import { FeaturesCard } from './Features'
import { FindPlan } from './FindPlan'
import { HOUSE, SALES } from './own'
import { AddressFields, BankFields } from './AddressBank'
import { LANGS, langChosen, setLang, showLang, useLang, t } from './i18n'
import type { Text } from './i18n'
import { tx, txOr } from './strings'
import { setShowTutorialButton, useShowTutorialButton } from './helpPrefs'
import type { Backdrop, Glass } from './skin'
import { applyBrand, liteVisuals, reduceTransparency, setLiteVisuals, setReduceTransparency } from './skin'
import { BusinessLook, LookChoice } from './LookPicker'
const txOrReason = (r: string) => txOr(`why.${r}`, r)
import { TourHost } from './Tour'
import { FilterBar, Tabs, ToggleChip } from './kit'
import { rm, msg, focusTop, useFetch, Async, Skeleton, EmptyState, PageHeader, Hint, OrgCtx, Status, OfflineBanner, HEAT_BANDS, HeatChip, HeatLegend, heatName } from './ui'
import type { Heat } from './ui'
import { useFlags } from './flags'
import type { Role, Me, Alert, Followup, MarginReport, Settings, Proposal } from './api'
import { HOME_ZONE, zoneName, zones } from './zone'

// Route views are separate chunks, fetched when first opened (lazyPage.ts). The shell, sign-in and what shows on every page stay in the main one.
const BuyingView = lazyNamed(() => import('./Deals'), 'BuyingView')
const DealsView = lazyNamed(() => import('./Deals'), 'DealsView')
const ReportsView = lazyNamed(() => import('./Reports'), 'ReportsView')
const Landing = lazyNamed(() => import('./Landing').then(m => ({ Landing: m.default })), 'Landing')
const Pricing = lazyNamed(() => import('./Pricing'), 'Pricing')
const Enterprise = lazyNamed(() => import('./Enterprise'), 'Enterprise')
const Product = lazyNamed(() => import('./Product'), 'Product')
const Community = lazyNamed(() => import('./Community'), 'Community')
const Security = lazyNamed(() => import('./Community'), 'Security')
const Problems = lazyNamed(() => import('./Problems'), 'Problems')
const Forum = lazyNamed(() => import('./Forum'), 'Forum')
const Developers = lazyNamed(() => import('./Developers'), 'Developers')
const ReportPage = lazyNamed(() => import('./Report'), 'ReportPage')
const TicketPage = lazyNamed(() => import('./Report'), 'TicketPage')
const Connect = lazyNamed(() => import('./Connect'), 'Connect')
const AiConnect = lazyNamed(() => import('./AiConnect'), 'AiConnect')
const Installer = lazyNamed(() => import('./Installer'), 'Installer')
const DeskView = lazyNamed(() => import('./Desk'), 'DeskView')
const Support = lazyNamed(() => import('./Support'), 'Support')
const Register = lazyNamed(() => import('./Signup'), 'Register')
const Forgot = lazyNamed(() => import('./Signup'), 'Forgot')
const OpenPlace = lazyNamed(() => import('./Door'), 'OpenPlace')
const Recover = lazyNamed(() => import('./Door'), 'Recover')
const AcceptInvite = lazyNamed(() => import('./Invite').then(m => ({ AcceptInvite: m.default })), 'AcceptInvite')
const AccountView = lazyNamed(() => import('./Team'), 'AccountView')
const TeamView = lazyNamed(() => import('./Team'), 'TeamView')
const DeleteBusiness = lazyNamed(() => import('./DeleteBusiness'), 'DeleteBusiness')
const RolesView = lazyNamed(() => import('./Roles'), 'RolesView')
const IssuerView = lazyNamed(() => import('./Issuer'), 'IssuerView')
const GettingPaid = lazyNamed(() => import('./DuitNow'), 'GettingPaid')
const ChannelsCard = lazyNamed(() => import('./Channels'), 'ChannelsCard')
const OwnWordsCard = lazyNamed(() => import('./OwnWords'), 'OwnWordsCard')
const NumbersCard = lazyNamed(() => import('./NumbersCard'), 'NumbersCard')
const QuoteSettingsCard = lazyNamed(() => import('./QuoteSettings'), 'QuoteSettingsCard')
const ContactDetail = lazyNamed(() => import('./Contacts'), 'ContactDetail')
const ContactsView = lazyNamed(() => import('./Contacts'), 'ContactsView')
const ContractDetail = lazyNamed(() => import('./Suppliers'), 'ContractDetail')
const ContractsView = lazyNamed(() => import('./Suppliers'), 'ContractsView')
const ProductView = lazyNamed(() => import('./Suppliers'), 'ProductView')
const ProductsView = lazyNamed(() => import('./Suppliers'), 'ProductsView')
const SupplierDetail = lazyNamed(() => import('./Suppliers'), 'SupplierDetail')
const SupplierPayCard = lazyNamed(() => import('./DuitNow'), 'SupplierPayCard')
const SuppliersView = lazyNamed(() => import('./Suppliers'), 'SuppliersView')
const SearchView = lazyNamed(() => import('./Search'), 'SearchView')
// The guide is extra: if its file cannot be loaded the app carries on without it.
const GuidePanel = lazy(() => import('./Guide').then(m => ({ default: m.GuidePanel }), () => ({ default: () => null })))
const SetupWizard = lazyNamed(() => import('./Setup'), 'SetupWizard')
const SandboxEntry = lazyNamed(() => import('./Setup'), 'SandboxEntry')
const HomeView = lazyNamed(() => import('./Home'), 'HomeView')
const RevenueView = lazyNamed(() => import('./Revenue'), 'RevenueView')
const BillsView = lazyNamed(() => import('./Bills'), 'BillsView')
const ReceivablesView = lazyNamed(() => import('./Receivables'), 'ReceivablesView')
const Approvals = lazyNamed(() => import('./Extras'), 'Approvals')
const BranchesView = lazyNamed(() => import('./Extras'), 'BranchesView')
const ContactImport = lazyNamed(() => import('./ContactImport'), 'ContactImport')
const PriceImport = lazyNamed(() => import('./Extras'), 'PriceImport')
const ReportSchedule = lazyNamed(() => import('./Extras'), 'ReportSchedule')
const Workflow = lazyNamed(() => import('./Extras'), 'Workflow')
const BankMatch = lazyNamed(() => import('./Finance'), 'BankMatch')
const CashFlow = lazyNamed(() => import('./Finance'), 'CashFlow')
const Profitability = lazyNamed(() => import('./Finance'), 'Profitability')
const ReceiptCapture = lazyNamed(() => import('./Finance'), 'ReceiptCapture')
const Recurring = lazyNamed(() => import('./Finance'), 'Recurring')
const InsightsView = lazyNamed(() => import('./Insights'), 'InsightsView')
const InboxView = lazyNamed(() => import('./Inbox'), 'InboxView')
const WebFormCard = lazyNamed(() => import('./Inbox'), 'WebFormCard')
const PushCard = lazyNamed(() => import('./Push'), 'PushCard')
const PriceRulesCard = lazyNamed(() => import('./PriceRules'), 'PriceRulesCard')
const DiscountLimits = lazyNamed(() => import('./Discount'), 'DiscountLimits')
const CurrencySettings = lazyNamed(() => import('./Currency'), 'CurrencySettings')
const StlView = lazyNamed(() => import('./Stl'), 'StlView')
const SectorsCard = lazyNamed(() => import('./Sectors'), 'SectorsCard')
const PermitsCard = lazyNamed(() => import('./Permits'), 'PermitsCard')
const CohortCard = lazyNamed(() => import('./CohortCard'), 'CohortCard')
const StockView = lazyNamed(() => import('./Stock'), 'StockView')
const CapacityView = lazyNamed(() => import('./Capacity'), 'CapacityView')
const StorageView = lazyNamed(() => import('./Storage'), 'StorageView')
const Appointments = lazyNamed(() => import('./CustomerPages'), 'Appointments')
const LoyaltyRulesCard = lazyNamed(() => import('./CustomerPages'), 'LoyaltyRulesCard')
const ReorderRequests = lazyNamed(() => import('./CustomerPages'), 'ReorderRequests')
const ReviewRequestCard = lazyNamed(() => import('./ReviewCard'), 'ReviewRequestCard')
const ShopCard = lazyNamed(() => import('./CustomerPages'), 'ShopCard')
const OnlineShop = lazyNamed(() => import('./OnlineShop'), 'OnlineShop')
const PortalLink = lazyNamed(() => import('./PortalCards'), 'PortalLink')
const Reprice = lazyNamed(() => import('./Reprice'), 'Reprice')
const IpAllowlist = lazyNamed(() => import('./IpAllowlist'), 'IpAllowlist')
const TwoStepForAll = lazyNamed(() => import('./TwoFactor'), 'TwoStepForAll')
const TwoStepNeeded = lazyNamed(() => import('./TwoFactor'), 'TwoStepNeeded')
const Devices = lazyNamed(() => import('./Devices'), 'Devices')
const BriefingCard = lazyNamed(() => import('./Briefing'), 'BriefingCard')
const PaperImages = lazyNamed(() => import('./PaperImages'), 'PaperImages')
const CalendarFeed = lazyNamed(() => import('./CalendarFeed'), 'CalendarFeed')
const WebhooksCard = lazyNamed(() => import('./Webhooks'), 'WebhooksCard')
const AutoFollowups = lazyNamed(() => import('./AutoFollowups'), 'AutoFollowups')
const EinvoiceSettings = lazyNamed(() => import('./Einvoice'), 'EinvoiceSettings')
const CustomersView = lazyNamed(() => import('./Customers'), 'CustomersView')
const TemplatesView = lazyNamed(() => import('./Templates'), 'TemplatesView')
const TrackView = lazyNamed(() => import('./Track'), 'TrackView')
const JobsView = lazyNamed(() => import('./JobsBoard'), 'JobsView')
const AskView = lazyNamed(() => import('./Ask'), 'AskView')
const CatalogView = lazyNamed(() => import('./Listings'), 'CatalogView')
const ActivityView = lazyNamed(() => import('./Activity'), 'ActivityView')
const PrivacyView = lazyNamed(() => import('./Privacy'), 'PrivacyView')
const ReadinessView = lazyNamed(() => import('./Readiness'), 'ReadinessView')
const GovernmentView = lazyNamed(() => import('./Government'), 'GovernmentView')
const OpportunitiesView = lazyNamed(() => import('./Opportunities'), 'OpportunitiesView')
const OpportunityPublic = lazyNamed(() => import('./Opportunities'), 'OpportunityPublic')
const ShippingView = lazyNamed(() => import('./Shipping'), 'ShippingView')
const ShippingApply = lazyNamed(() => import('./Shipping'), 'ShippingApply')
const ShippingQuotePage = lazyNamed(() => import('./ShippingQuotes'), 'ShippingQuotePage')
const ShippingReplyPage = lazyNamed(() => import('./ShippingQuotes'), 'ShippingReplyPage')
const ApiAccessView = lazyNamed(() => import('./ApiAccess'), 'ApiAccessView')
const AiSettingsView = lazyNamed(() => import('./AiSettings'), 'AiSettingsView')
const TrackerView = lazyNamed(() => import('./TrackerPage'), 'TrackerView')
const DetailView = lazyNamed(() => import('./DocDetail'), 'DetailView')

const S = {
  last7: { en: 'Last 7 days', ms: '7 hari lepas', zh: '最近 7 天', ta: 'கடந்த 7 நாட்கள்' },
  noQuotes7: { en: 'No quotes were created in the last 7 days.', ms: 'Tiada sebut harga dibuat dalam 7 hari lepas.', zh: '最近 7 天没有创建报价。', ta: 'கடந்த 7 நாட்களில் எந்த மேற்கோளும் உருவாக்கப்படவில்லை.' },
  quotes: { en: 'Quotes', ms: 'Sebut harga', zh: '报价', ta: 'மேற்கோள்கள்' },
  quoted: { en: 'Quoted', ms: 'Disebut harga', zh: '报价金额', ta: 'மேற்கோள் தொகை' },
  margin: { en: 'Margin', ms: 'Margin', zh: '利润率', ta: 'மார்ஜின்' },
  wonLost: { en: 'Won / lost', ms: 'Menang / kalah', zh: '成交 / 失败', ta: 'வென்றது / இழந்தது' },
  thinnest: { en: 'Thinnest margin:', ms: 'Margin paling nipis:', zh: '利润率最低：', ta: 'மிகக் குறைந்த மார்ஜின்:' },
  na: { en: 'n/a', ms: 'tiada', zh: '无', ta: 'இல்லை' },
  language: { en: 'Language', ms: 'Bahasa', zh: '语言', ta: 'மொழி' },
  langNote: { en: 'Yours only. It follows you to the desktop app and to LARIS on your phone.', ms: 'Untuk anda sahaja. Ia mengikut anda ke aplikasi desktop dan LARIS pada telefon anda.', zh: '仅对您生效，并会同步到桌面应用和手机上的 LARIS。', ta: 'உங்களுக்கு மட்டும். டெஸ்க்டாப் செயலியிலும் உங்கள் தொலைபேசியின் LARIS இலும் இதுவே தொடரும்.' },
  appearance: { en: 'Appearance', ms: 'Penampilan', zh: '外观', ta: 'தோற்றம்' },
  theme: { en: 'Theme', ms: 'Tema', zh: '主题', ta: 'தீம்' },
  light: { en: 'Light', ms: 'Cerah', zh: '浅色', ta: 'ஒளி' },
  system: { en: 'Match my device', ms: 'Ikut peranti saya', zh: '跟随设备', ta: 'என் சாதனத்தைப் பின்பற்று' },
  dark: { en: 'Dark', ms: 'Gelap', zh: '深色', ta: 'இருண்டது' },
  reduceTransparency: { en: 'Reduce transparency', ms: 'Kurangkan kelutsinaran', zh: '减少透明效果', ta: 'ஒளிஊடுருவலைக் குறைக்கவும்' },
  reduceTransparencyHint: { en: 'Solid panels instead of frosted glass. Also on when your device asks for less transparency.', ms: 'Panel pepejal, bukan kaca berfros. Turut aktif jika peranti anda meminta kurang kelutsinaran.', zh: '用实色面板代替磨砂玻璃。当设备要求减少透明效果时也会自动启用。', ta: 'பனிக்கண்ணாடிக்குப் பதிலாக திடமான பலகைகள். உங்கள் சாதனம் குறைந்த ஒளிஊடுருவலைக் கேட்டாலும் இது இயங்கும்.' },
  help: { en: 'Help', ms: 'Bantuan', zh: '帮助', ta: 'உதவி' },
  showTutorial: { en: 'Show the Tutorial button', ms: 'Tunjukkan butang Tutorial', zh: '显示“教程”按钮', ta: '“பயிற்சி” பொத்தானைக் காட்டு' },
  showTutorialHint: { en: 'The Tutorial button beside page titles, and the ? beside each menu item. Turn it off if you do not need it; turn it on again here any time.', ms: 'Butang Tutorial di sebelah tajuk halaman, dan tanda ? di sebelah setiap item menu. Matikan jika anda tidak memerlukannya; hidupkan semula di sini pada bila-bila masa.', zh: '页面标题旁的“教程”按钮，以及每个菜单项旁的“?”。不需要时可以关闭，随时可在此重新开启。', ta: 'பக்கத் தலைப்புகளின் அருகிலுள்ள “பயிற்சி” பொத்தானும், ஒவ்வொரு மெனு உருப்படியின் அருகிலுள்ள “?” குறியும். தேவையில்லையெனில் அணைக்கவும்; எப்போது வேண்டுமானாலும் இங்கே மீண்டும் இயக்கலாம்.' },
  liteVisuals: { en: 'Lite visuals', ms: 'Visual ringan', zh: '精简视觉效果', ta: 'எளிய காட்சிகள்' },
  liteVisualsHint: { en: 'Stops the moving background and softens the blur. Helps on older phones.', ms: 'Hentikan latar bergerak dan kurangkan kabur. Membantu pada telefon lama.', zh: '停止动态背景并减弱模糊效果，适合较旧的手机。', ta: 'நகரும் பின்னணியை நிறுத்தி மங்கலைக் குறைக்கும். பழைய தொலைபேசிகளுக்கு உதவும்.' },
  remembered: { en: 'Remembered on this device.', ms: 'Diingati pada peranti ini.', zh: '会记住在此设备上。', ta: 'இந்தச் சாதனத்தில் நினைவில் வைக்கப்படும்.' },
  settings: { en: 'Settings', ms: 'Tetapan', zh: '设置', ta: 'அமைப்புகள்' },
  noAccess: { en: 'You do not have access. Only the owner changes settings.', ms: 'Anda tiada akses. Hanya pemilik boleh menukar tetapan.', zh: '您没有权限。只有老板可以更改设置。', ta: 'உங்களுக்கு அணுகல் இல்லை. உரிமையாளர் மட்டுமே அமைப்புகளை மாற்ற முடியும்.' },
  ssm: { en: 'SSM registration number', ms: 'Nombor pendaftaran SSM', zh: 'SSM 注册号', ta: 'SSM பதிவு எண்' },
  address: { en: 'Business address', ms: 'Alamat perniagaan', zh: '企业地址', ta: 'வணிக முகவரி' },
  bank: { en: 'Bank details for payment', ms: 'Butiran bank untuk pembayaran', zh: '付款银行资料', ta: 'பணம் செலுத்துவதற்கான வங்கி விவரங்கள்' },
  sstNo: { en: 'SST registration number', ms: 'Nombor pendaftaran SST', zh: 'SST 注册号', ta: 'SST பதிவு எண்' },
  logoType: { en: 'Use a PNG, JPEG or WebP image. SVG is not accepted.', ms: 'Gunakan imej PNG, JPEG atau WebP. SVG tidak diterima.', zh: '请使用 PNG、JPEG 或 WebP 图片。不接受 SVG。', ta: 'PNG, JPEG அல்லது WebP படத்தைப் பயன்படுத்தவும். SVG ஏற்கப்படாது.' },
  logoBig: { en: 'That image is over 10 MB. Use a smaller one.', ms: 'Imej itu melebihi 10 MB. Gunakan yang lebih kecil.', zh: '该图片超过 10 MB。请使用较小的图片。', ta: 'அந்தப் படம் 10 MB ஐ விட அதிகம். சிறியதைப் பயன்படுத்தவும்.' },
  logoRead: { en: 'Could not read that image, or it is still too large after shrinking. Try another image.', ms: 'Imej itu tidak dapat dibaca, atau masih terlalu besar selepas dikecilkan. Cuba imej lain.', zh: '无法读取该图片，或缩小后仍然太大。请换一张图片。', ta: 'அந்தப் படத்தைப் படிக்க முடியவில்லை, அல்லது சுருக்கிய பின்னும் மிகப் பெரியதாக உள்ளது. வேறு படத்தை முயற்சிக்கவும்.' },
  colourBad: { en: 'The brand colour must be a hex colour like #0f5c47.', ms: 'Warna jenama mesti warna hex seperti #0f5c47.', zh: '品牌颜色必须是十六进制颜色，例如 #0f5c47。', ta: 'பிராண்ட் நிறம் #0f5c47 போன்ற ஹெக்ஸ் நிறமாக இருக்க வேண்டும்.' },
  saved: { en: 'Settings saved.', ms: 'Tetapan disimpan.', zh: '设置已保存。', ta: 'அமைப்புகள் சேமிக்கப்பட்டன.' },
  logo413: { en: 'The logo is still too large after shrinking. Try a simpler image.', ms: 'Logo masih terlalu besar selepas dikecilkan. Cuba imej yang lebih ringkas.', zh: '标志缩小后仍然太大。请换一张更简单的图片。', ta: 'லோகோ சுருக்கிய பின்னும் மிகப் பெரியதாக உள்ளது. எளிய படத்தை முயற்சிக்கவும்.' },
  logo415: { en: 'The logo must be a PNG, JPEG or WebP image.', ms: 'Logo mesti imej PNG, JPEG atau WebP.', zh: '标志必须是 PNG、JPEG 或 WebP 图片。', ta: 'லோகோ PNG, JPEG அல்லது WebP படமாக இருக்க வேண்டும்.' },
  colour422: { en: 'The brand colour is not valid. Use a hex colour like #0f5c47.', ms: 'Warna jenama tidak sah. Gunakan warna hex seperti #0f5c47.', zh: '品牌颜色无效。请使用十六进制颜色，例如 #0f5c47。', ta: 'பிராண்ட் நிறம் செல்லாது. #0f5c47 போன்ற ஹெக்ஸ் நிறத்தைப் பயன்படுத்தவும்.' },
  settingsLead: { en: 'The margin floor flags thin quotes for review. The business details are printed on the quote PDF. Branding shows in the header for everyone after you save.', ms: 'Lantai margin menandakan sebut harga nipis untuk disemak. Butiran perniagaan dicetak pada PDF sebut harga. Penjenamaan dipaparkan di pengepala untuk semua orang selepas anda simpan.', zh: '最低利润率会标出利润偏低的报价供审核。企业资料会印在报价 PDF 上。保存后，品牌设置会显示在所有人的页眉中。', ta: 'குறைந்தபட்ச மார்ஜின் குறைவான மேற்கோள்களை மதிப்பாய்வுக்காகக் குறிக்கிறது. வணிக விவரங்கள் மேற்கோள் PDF இல் அச்சிடப்படும். சேமித்த பிறகு பிராண்டிங் அனைவருக்கும் தலைப்பில் தெரியும்.' },
  tabsLabel: { en: 'Settings sections', ms: 'Bahagian tetapan', zh: '设置分区', ta: 'அமைப்புப் பிரிவுகள்' },
  tGeneral: { en: 'General', ms: 'Umum', zh: '常规', ta: 'பொது' },
  tBusiness: { en: 'Business', ms: 'Perniagaan', zh: '企业', ta: 'வணிகம்' },
  tQuotes: { en: 'Quotes', ms: 'Sebut harga', zh: '报价', ta: 'மேற்கோள்கள்' },
  tPayments: { en: 'Getting paid', ms: 'Terima bayaran', zh: '收款', ta: 'பணம் பெறுதல்' },
  tChannels: { en: 'Channels', ms: 'Saluran', zh: '渠道', ta: 'சேனல்கள்' },
  tPricing: { en: 'Pricing', ms: 'Harga', zh: '定价', ta: 'விலை நிர்ணயம்' },
  tCustomers: { en: 'Customers', ms: 'Pelanggan', zh: '客户', ta: 'வாடிக்கையாளர்கள்' },
  tAdvanced: { en: 'Advanced', ms: 'Lanjutan', zh: '高级', ta: 'மேம்பட்டவை' },
  branding: { en: 'Branding (everyone sees this)', ms: 'Penjenamaan (dilihat semua orang)', zh: '品牌（所有人可见）', ta: 'பிராண்டிங் (அனைவருக்கும் தெரியும்)' },
  orgName: { en: 'Organisation display name', ms: 'Nama paparan organisasi', zh: '组织显示名称', ta: 'நிறுவனக் காட்சிப் பெயர்' },
  brandHex: { en: 'Brand colour (hex)', ms: 'Warna jenama (hex)', zh: '品牌颜色（十六进制）', ta: 'பிராண்ட் நிறம் (ஹெக்ஸ்)' },
  pickColour: { en: 'Pick a colour', ms: 'Pilih warna', zh: '选择颜色', ta: 'நிறத்தைத் தேர்ந்தெடு' },
  resetColour: { en: 'Reset colour', ms: 'Tetap semula warna', zh: '重置颜色', ta: 'நிறத்தை மீட்டமை' },
  colourNotValid: { en: 'Not a valid colour yet. Use # and six hex digits.', ms: 'Belum warna yang sah. Gunakan # dan enam digit hex.', zh: '还不是有效的颜色。请使用 # 加六位十六进制数字。', ta: 'இன்னும் செல்லுபடியாகும் நிறம் அல்ல. # மற்றும் ஆறு ஹெக்ஸ் இலக்கங்களைப் பயன்படுத்தவும்.' },
  colourNone: { en: 'No colour set: the standard LARIS green is used.', ms: 'Tiada warna ditetapkan: hijau LARIS standard digunakan.', zh: '未设置颜色：使用标准的 LARIS 绿色。', ta: 'நிறம் அமைக்கப்படவில்லை: நிலையான LARIS பச்சை பயன்படுத்தப்படும்.' },
  logoLabel: { en: 'Logo (PNG, JPEG or WebP, up to 10 MB; shrunk for you)', ms: 'Logo (PNG, JPEG atau WebP, sehingga 10 MB; dikecilkan untuk anda)', zh: '标志（PNG、JPEG 或 WebP，最大 10 MB；会自动缩小）', ta: 'லோகோ (PNG, JPEG அல்லது WebP, 10 MB வரை; உங்களுக்காகச் சுருக்கப்படும்)' },
  logoPreview: { en: 'Logo preview', ms: 'Pratonton logo', zh: '标志预览', ta: 'லோகோ முன்னோட்டம்' },
  removeLogo: { en: 'Remove logo', ms: 'Buang logo', zh: '移除标志', ta: 'லோகோவை நீக்கு' },
  noLogo: { en: 'No logo: initials are shown instead.', ms: 'Tiada logo: huruf awal dipaparkan.', zh: '没有标志：改为显示首字母。', ta: 'லோகோ இல்லை: அதற்குப் பதிலாக முதலெழுத்துகள் காட்டப்படும்.' },
  floor: { en: 'Margin floor (%)', ms: 'Lantai margin (%)', zh: '最低利润率 (%)', ta: 'குறைந்தபட்ச மார்ஜின் (%)' },
  floorHint: { en: 'Margin is profit as a share of the selling price. A quote below this is flagged for review.', ms: 'Margin ialah keuntungan sebagai bahagian daripada harga jualan. Sebut harga di bawah ini ditandakan untuk semakan.', zh: '利润率是利润占售价的比例。低于此值的报价会被标记待审核。', ta: 'மார்ஜின் என்பது விற்பனை விலையில் லாபத்தின் பங்கு. இதற்குக் கீழ் உள்ள மேற்கோள் மதிப்பாய்வுக்காகக் குறிக்கப்படும்.' },
  sstReg: { en: 'Registered for SST', ms: 'Berdaftar untuk SST', zh: '已注册 SST', ta: 'SST க்கு பதிவு செய்யப்பட்டது' },
  saving: { en: 'Saving...', ms: 'Menyimpan...', zh: '正在保存...', ta: 'சேமிக்கிறது...' },
  save: { en: 'Save settings', ms: 'Simpan tetapan', zh: '保存设置', ta: 'அமைப்புகளைச் சேமி' },
  fldAdding: { en: 'Adding...', ms: 'Menambah...', zh: '正在添加...', ta: 'சேர்க்கிறது...' },
  fldIgnoring: { en: 'Ignoring...', ms: 'Mengabaikan...', zh: '正在忽略...', ta: 'புறக்கணிக்கிறது...' },
  newFields: { en: 'New fields seen on documents', ms: 'Medan baharu dilihat pada dokumen', zh: '文档中发现的新字段', ta: 'ஆவணங்களில் காணப்பட்ட புதிய புலங்கள்' },
  newFieldsLead: { en: 'A field the extractor found that is not a column yet. Nothing becomes a column until you approve it.', ms: 'Medan yang ditemui oleh pengekstrak tetapi belum menjadi lajur. Tiada apa menjadi lajur sehingga anda meluluskannya.', zh: '提取器发现了一个还不是列的字段。在您批准之前，不会变成列。', ta: 'பிரித்தெடுப்பி கண்ட, இன்னும் நெடுவரிசையாக இல்லாத புலம். நீங்கள் அங்கீகரிக்கும் வரை எதுவும் நெடுவரிசையாக மாறாது.' },
  noFields: { en: 'No unknown fields waiting for a decision.', ms: 'Tiada medan tidak dikenali yang menunggu keputusan.', zh: '没有等待决定的未知字段。', ta: 'முடிவுக்காகக் காத்திருக்கும் தெரியாத புலங்கள் எதுவும் இல்லை.' },
  sample: { en: 'Sample values:', ms: 'Nilai contoh:', zh: '示例值：', ta: 'மாதிரி மதிப்புகள்:' },
  colType: { en: 'Column type', ms: 'Jenis lajur', zh: '列类型', ta: 'நெடுவரிசை வகை' },
  alertsTitle: { en: 'Cost changes', ms: 'Perubahan kos', zh: '成本变动', ta: 'செலவு மாற்றங்கள்' },
  alertsLead: { en: 'Quotes still open whose supplier cost has risen since pricing. Nothing is re-priced automatically.', ms: 'Sebut harga yang masih terbuka dan kos pembekalnya telah naik sejak penetapan harga. Tiada apa dihargakan semula secara automatik.', zh: '仍未结的报价，其供应商成本在定价后已上涨。不会自动重新定价。', ta: 'விலை நிர்ணயித்த பிறகு சப்ளையர் செலவு உயர்ந்த, இன்னும் திறந்துள்ள மேற்கோள்கள். எதுவும் தானாக மறுவிலை நிர்ணயிக்கப்படாது.' },
  alertsNone: { en: 'No open quote is affected by a newer supplier cost.', ms: 'Tiada sebut harga terbuka yang terjejas oleh kos pembekal yang lebih baharu.', zh: '没有未结报价受到更新的供应商成本影响。', ta: 'புதிய சப்ளையர் செலவால் பாதிக்கப்பட்ட திறந்த மேற்கோள் எதுவும் இல்லை.' },
  alertsHint: { en: 'You will see a quote here if a supplier raises a price after you quoted.', ms: 'Anda akan nampak sebut harga di sini jika pembekal menaikkan harga selepas anda memberi sebut harga.', zh: '如果供应商在您报价后涨价，该报价会显示在这里。', ta: 'நீங்கள் மேற்கோள் தந்த பிறகு சப்ளையர் விலையை உயர்த்தினால், அந்த மேற்கோள் இங்கே தெரியும்.' },
  notFound: { en: 'Page not found', ms: 'Halaman tidak ditemui', zh: '找不到页面', ta: 'பக்கம் கிடைக்கவில்லை' },
  notExist: { en: 'That page does not exist.', ms: 'Halaman itu tidak wujud.', zh: '该页面不存在。', ta: 'அந்தப் பக்கம் இல்லை.' },
  notExistHint: { en: 'The address may be old or mistyped. Use the menu, or the search at the top, to find the page you want.', ms: 'Alamat itu mungkin lama atau tersalah taip. Gunakan menu, atau carian di atas, untuk mencari halaman yang anda mahu.', zh: '网址可能已过时或输入有误。请用菜单或顶部的搜索查找您要的页面。', ta: 'முகவரி பழையதாகவோ தவறாகத் தட்டச்சு செய்யப்பட்டதாகவோ இருக்கலாம். மெனு அல்லது மேலே உள்ள தேடலைப் பயன்படுத்தி பக்கத்தைக் கண்டறியவும்.' },
  goHome: { en: 'Go to Home', ms: 'Pergi ke Laman utama', zh: '返回首页', ta: 'முகப்புக்குச் செல்' },
  openTracker: { en: 'Open quotes and documents', ms: 'Buka sebut harga dan dokumen', zh: '打开报价与单据', ta: 'மேற்கோள்களும் ஆவணங்களும் திற' },
  page: { en: 'Page', ms: 'Halaman', zh: '页面', ta: 'பக்கம்' },
  denied: { en: 'You do not have access to this page. Ask the owner to change your role if you need it.', ms: 'Anda tiada akses ke halaman ini. Minta pemilik menukar peranan anda jika anda memerlukannya.', zh: '您没有权限访问此页面。如有需要，请让老板更改您的角色。', ta: 'இந்தப் பக்கத்திற்கு உங்களுக்கு அணுகல் இல்லை. தேவைப்பட்டால் உங்கள் பங்கை மாற்றுமாறு உரிமையாளரிடம் கேளுங்கள்.' },
  lic402: { en: 'Your licence is missing or expired, so that change was not saved.', ms: 'Lesen anda tiada atau telah tamat tempoh, jadi perubahan itu tidak disimpan.', zh: '您的许可证缺失或已过期，因此该更改未保存。', ta: 'உங்கள் உரிமம் இல்லை அல்லது காலாவதியாகிவிட்டது, எனவே அந்த மாற்றம் சேமிக்கப்படவில்லை.' },
  openLic: { en: 'Open licence', ms: 'Buka lesen', zh: '打开许可证', ta: 'உரிமத்தைத் திற' },
  noMe: { en: 'Could not identify the signed-in user:', ms: 'Tidak dapat mengenal pasti pengguna yang log masuk:', zh: '无法识别已登录的用户：', ta: 'உள்நுழைந்த பயனரை அடையாளம் காண முடியவில்லை:' },
  retryMe: { en: 'Retry identifying user', ms: 'Cuba kenal pasti pengguna semula', zh: '重试识别用户', ta: 'பயனரை அடையாளம் காண மீண்டும் முயற்சி' },
  owner: { en: 'Owner', ms: 'Pemilik', zh: '老板', ta: 'உரிமையாளர்' },
  staff: { en: 'Staff', ms: 'Staf', zh: '员工', ta: 'ஊழியர்' },
} satisfies Record<string, Text>
const COL_TYPES = { text: { en: 'text', ms: 'teks', zh: '文本', ta: 'உரை' }, number: { en: 'number', ms: 'nombor', zh: '数字', ta: 'எண்' }, integer: { en: 'integer', ms: 'integer', zh: '整数', ta: 'முழு எண்' },
  date: { en: 'date', ms: 'tarikh', zh: '日期', ta: 'தேதி' }, select: { en: 'select', ms: 'pilihan', zh: '选项', ta: 'தேர்வு' }, boolean: { en: 'boolean', ms: 'boolean', zh: '是/否', ta: 'ஆம்/இல்லை' } } satisfies Record<string, Text>

// ---------- Stale-cost alerts + field proposals ----------
function Report() {
  useLang()
  const s = useFetch<MarginReport>('/reports/margin?days=7')
  const r = s.data
  return (
    <section className="mb-8" aria-labelledby="wk">
      <h2 id="wk" className="mb-2 text-base font-semibold">{t(S.last7)}</h2>
      <Async s={s} empty={!r || !r.quotes} emptyText={t(S.noQuotes7)}>
        {r && <>
          <dl className="grid grid-cols-2 gap-2 md:grid-cols-4">
            {([[S.quotes, String(r.quotes ?? 0)], [S.quoted, rm(r.revenue)], [S.margin, `${rm(r.margin)}${r.margin_pct != null ? ` (${r.margin_pct}%)` : ''}`],
               [S.wonLost, `${r.won ?? 0} / ${r.lost ?? 0}`]] as const).map(([k, v]) => (
              <div key={k.en} className="card"><dt className="text-sm text-muted">{t(k)}</dt><dd className="text-lg font-semibold">{v}</dd></div>
            ))}
          </dl>
          {(r.lowest_margin?.length ?? 0) > 0 && <p className="mt-2 text-sm">{t(S.thinnest)} {r.lowest_margin!.map((q, i) => (
            <span key={q.quote_id}>{i > 0 && ', '}<a className="link" href={`#/doc/${q.quote_id}`}>{q.quote_no}</a> ({q.margin_pct ?? t(S.na)}%)</span>))}</p>}
        </>}
      </Async>
    </section>
  )
}



const SETTINGS_TABS = ['general', 'business', 'quotes', 'pricing', 'payments', 'channels', 'customers', 'advanced'] as const
type SettingsTab = typeof SETTINGS_TABS[number]
// #/settings/<tab> opens that tab (the search palette links there); read from the live hash so a language change, which remounts the page, keeps the tab.
const tabFromHash = (): SettingsTab => SETTINGS_TABS.find(t => location.hash.split('?')[0].split('/')[2] === t) ?? 'general'

function GeneralTab() {
  const [lang] = useLang()
  const [calm, setCalm] = useState(reduceTransparency)
  const [lite, setLite] = useState(liteVisuals)
  const showTut = useShowTutorialButton()
  return (
    <div className="grid max-w-3xl gap-4">
      <fieldset className="grid gap-2 rounded-ui border border-soft p-3" data-guide="st-general">
        <legend className="px-1 text-sm font-semibold">{t(S.language)}</legend>
        <div role="group" aria-label={t(S.language)} className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {LANGS.map(([l, n]) => <button key={l} type="button" lang={l} className={`btn ${lang === l ? 'btn-primary' : ''}`} aria-pressed={lang === l} onClick={() => setLang(l)}>{n}</button>)}
        </div>
        <p className="text-sm text-muted">{t(S.langNote)}</p>
      </fieldset>
      <fieldset className="grid gap-2 rounded-ui border border-soft p-3">
        <legend className="px-1 text-sm font-semibold">{t(S.appearance)}</legend>
        <LookChoice />
        <label className="mt-1 flex items-start gap-3 py-1 text-sm">
          <input type="checkbox" className="mt-0.5 size-5 shrink-0 accent-(--accent)" checked={calm} onChange={e => { setCalm(e.target.checked); setReduceTransparency(e.target.checked) }} />
          <span><span className="block font-semibold">{t(S.reduceTransparency)}</span><span className="block text-muted">{t(S.reduceTransparencyHint)}</span></span>
        </label>
        <label className="flex items-start gap-3 py-1 text-sm">
          <input type="checkbox" className="mt-0.5 size-5 shrink-0 accent-(--accent)" checked={lite} onChange={e => { setLite(e.target.checked); setLiteVisuals(e.target.checked) }} />
          <span><span className="block font-semibold">{t(S.liteVisuals)}</span><span className="block text-muted">{t(S.liteVisualsHint)}</span></span>
        </label>
        <p className="text-sm text-muted">{t(S.remembered)}</p>
      </fieldset>
      <fieldset className="grid gap-2 rounded-ui border border-soft p-3">
        <legend className="px-1 text-sm font-semibold">{t(S.help)}</legend>
        <label className="flex items-start gap-3 py-1 text-sm">
          <input type="checkbox" className="mt-0.5 size-5 shrink-0 accent-(--accent)" checked={showTut} onChange={e => setShowTutorialButton(e.target.checked)} />
          <span><span className="block font-semibold">{t(S.showTutorial)}</span><span className="block text-muted">{t(S.showTutorialHint)}</span></span>
        </label>
        <p className="text-sm text-muted">{t(S.remembered)}</p>
      </fieldset>
    </div>
  )
}

function SettingsView({ owner }: { owner: boolean }) {
  const flags = useFlags()
  useLang()
  const s = useFetch<Settings>('/settings')
  const [f, setF] = useState<Settings>()
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [logoErr, setLogoErr] = useState('')
  const [tab, setTab] = useState<SettingsTab>(tabFromHash)
  const toast = useToast()
  useEffect(() => { if (s.data) setF(s.data) }, [s.data])
  if (!owner) return <><PageHeader title={t(S.settings)} /><p className="card text-muted">{t(S.noAccess)}</p></>
  const text = (k: 'ssm_no' | 'sst_no', name: string) => (
    <label className="flex flex-col gap-1 text-sm font-semibold">{name}
      <input className="input font-normal" value={f?.[k] ?? ''} onChange={e => f && setF({ ...f, [k]: e.target.value })} /></label>
  )
  const colour = (f?.brand_color ?? '').trim()
  const colourOk = colour === '' || /^#[0-9a-f]{6}$/i.test(colour)
  // Logo: png, jpeg or webp up to 10 MB. The browser shrinks it (longest side 512 px, then lower quality if needed) so what is
  // stored stays under the server's 200 KB limit. The server checks the real bytes again.
  const pickLogo = async (file?: File) => {
    setLogoErr('')
    if (!file || !f) return
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) return setLogoErr(t(S.logoType))
    if (file.size > 10 * 1024 * 1024) return setLogoErr(t(S.logoBig))
    try { const url = await shrinkLogo(file); setF(p => p && { ...p, logo_data_url: url }) }
    catch { setLogoErr(t(S.logoRead)) }
  }
  const save = async () => {
    if (!f || busy) return
    setErr('')
    if (!colourOk) return setErr(t(S.colourBad))
    setBusy(true)
    try {
      const out = await api<Settings>('POST', '/settings', {
        display_name: f.display_name?.trim() || null, brand_color: colour ? colour.toLowerCase() : null, app_glass: f.app_glass ?? null,
        app_backdrop: f.app_backdrop === 'brand' && !colour ? null : f.app_backdrop ?? null, logo_data_url: f.logo_data_url || null, white_label: !!f.white_label,
        min_margin_pct: f.min_margin_pct, ssm_no: f.ssm_no ?? '', address: f.address ?? '', bank_details: f.bank_details ?? '',
        sst_registered: f.sst_registered, sst_no: f.sst_no ?? '', ...(f.time_zone ? { time_zone: f.time_zone } : {}) })
      setF(out); toast(t(S.saved))
      window.dispatchEvent(new Event('laris:branding'))
    } catch (e) {
      setErr(e instanceof ApiError && e.status === 413 ? t(S.logo413)
        : e instanceof ApiError && e.status === 415 ? t(S.logo415)
        : e instanceof ApiError && e.status === 422 && /colou?r/i.test(e.code + e.message) ? t(S.colour422) : msg(e))
    } finally { setBusy(false) }
  }
  return (
    <>
      <PageHeader title={t(S.settings)} description={t(S.settingsLead)} />
      <div data-guide="st-tabs"><Tabs label={t(S.tabsLabel)} value={tab} onChange={v => { setTab(v as SettingsTab); history.replaceState(null, '', `#/settings/${v}`) }}
        options={[{ value: 'general', label: t(S.tGeneral) }, { value: 'business', label: t(S.tBusiness) }, { value: 'quotes', label: t(S.tQuotes) }, { value: 'pricing', label: t(S.tPricing) }, { value: 'payments', label: t(S.tPayments) }, { value: 'channels', label: t(S.tChannels) }, { value: 'customers', label: t(S.tCustomers) }, { value: 'advanced', label: t(S.tAdvanced) }]} /></div>
      {tab === 'general' && <GeneralTab />}
      {(tab === 'business' || tab === 'quotes') && <Async s={s} empty={false} rows={4}>
        {f && (
          <form className="grid max-w-3xl gap-3" onSubmit={e => { e.preventDefault(); save() }}>
            {tab === 'business' && <fieldset className="grid gap-3 rounded-ui border border-soft p-3" data-guide="st-business">
              <legend className="px-1 text-sm font-semibold">{t(S.branding)}</legend>
              <label className="flex flex-col gap-1 text-sm font-semibold">{t(S.orgName)}
                <input className="input font-normal" maxLength={120} value={f.display_name ?? ''} onChange={e => setF({ ...f, display_name: e.target.value })} /></label>
              <div className="flex flex-wrap items-end gap-2">
                <label className="flex flex-col gap-1 text-sm font-semibold">{t(S.brandHex)}
                  <input className="input w-32 font-normal" placeholder="#0f5c47" maxLength={7} autoCapitalize="none" spellCheck={false} aria-invalid={!colourOk || undefined} aria-describedby="bc-help"
                    value={f.brand_color ?? ''} onChange={e => setF({ ...f, brand_color: e.target.value })} /></label>
                <label className="flex flex-col gap-1 text-sm font-semibold">{t(S.pickColour)}
                  <input type="color" className="input w-16 p-1" value={colourOk && colour ? colour.toLowerCase() : '#0f5c47'} onChange={e => setF({ ...f, brand_color: e.target.value })} /></label>
                <span aria-hidden="true" className="size-11 rounded-ui border border-line" style={{ backgroundColor: colourOk && colour ? colour : 'var(--accent)' }} />
                <button type="button" className="btn" onClick={() => setF({ ...f, brand_color: null })}>{t(S.resetColour)}</button>
              </div>
              <p id="bc-help" className="text-sm text-muted">{colour ? (colourOk ? t({ en: `Colour ${colour.toLowerCase()} colours the menu, main buttons, charts and your quotes.`, ms: `Warna ${colour.toLowerCase()} mewarnai menu, butang utama, carta dan sebut harga anda.`, zh: `颜色 ${colour.toLowerCase()} 用于菜单、主要按钮、图表和您的报价单。`, ta: `நிறம் ${colour.toLowerCase()} பட்டி, முக்கியப் பொத்தான்கள், விளக்கப்படங்கள், உங்கள் மேற்கோள்களுக்குப் பயன்படுத்தப்படுகிறது.` }) : t(S.colourNotValid)) : t(S.colourNone)}</p>
              <BusinessLook color={colourOk && colour ? colour.toLowerCase() : null} bg={f.app_backdrop as Backdrop ?? null} gl={f.app_glass as Glass ?? null} set={v => setF({ ...f, ...v })} />
              <label className="flex items-center gap-2 text-sm font-semibold"><input type="checkbox" checked={!!f.white_label} onChange={e => setF({ ...f, white_label: e.target.checked })} />
                {t({ en: 'White label: show our name and logo in place of LARIS', ms: 'Label putih: papar nama dan logo kami menggantikan LARIS', zh: '白标：以我们的名称和标志代替 LARIS', ta: 'வெள்ளை லேபிள்: LARIS-க்குப் பதிலாக எங்கள் பெயரும் லோகோவும்' })}</label>
              <div className="grid gap-2">
                <label className="flex flex-col gap-1 text-sm font-semibold">{t(S.logoLabel)}
                  <input type="file" accept="image/png,image/jpeg,image/webp" className="input py-2 font-normal" aria-describedby={logoErr ? 'logo-err' : undefined}
                    onChange={e => { pickLogo(e.target.files?.[0]); e.target.value = '' }} /></label>
                {logoErr && <p id="logo-err" role="alert" className="text-sm text-warn">{logoErr}</p>}
                {f.logo_data_url
                  ? <div className="flex flex-wrap items-center gap-3"><img src={f.logo_data_url} alt={t(S.logoPreview)} className="h-12 max-w-40 rounded-ui border border-soft bg-surface object-contain p-1" />
                      <button type="button" className="btn" onClick={() => setF({ ...f, logo_data_url: null })}>{t(S.removeLogo)}</button></div>
                  : <p className="text-sm text-muted">{t(S.noLogo)}</p>}
              </div>
            </fieldset>}
            {tab === 'quotes' && <label className="flex flex-col gap-1 text-sm font-semibold" data-guide="st-margin">{t(S.floor)}
              <input className="input font-normal" inputMode="decimal" aria-describedby="mf-help" value={f.min_margin_pct} onChange={e => setF({ ...f, min_margin_pct: e.target.value })} />
              <Hint id="mf-help">{t(S.floorHint)}</Hint></label>}
            {tab === 'business' && <>
              {text('ssm_no', t(S.ssm))}
              <AddressFields value={f.address ?? ''} onChange={v => setF(x => x && { ...x, address: v })} />
              <label className="flex flex-col gap-1 text-sm font-semibold">{t({ en: 'Time zone', ms: 'Zon waktu', zh: '时区', ta: 'நேர மண்டலம்' })}
                <select className="input font-normal" aria-describedby="tz-help" value={f.time_zone ?? HOME_ZONE} onChange={e => setF({ ...f, time_zone: e.target.value })}>
                  {zones(f.time_zone ?? HOME_ZONE).map(z => <option key={z} value={z}>{zoneName(z)}</option>)}</select>
                <Hint id="tz-help">{t({ en: 'Dates, opening hours, reminders and reports follow this clock.', ms: 'Tarikh, waktu operasi, peringatan dan laporan mengikut jam ini.', zh: '日期、营业时间、提醒和报告都以此时区为准。', ta: 'தேதிகள், திறக்கும் நேரம், நினைவூட்டல்கள், அறிக்கைகள் இந்த நேரத்தைப் பின்பற்றும்.' })}</Hint></label>
              <BankFields value={f.bank_details ?? ''} onChange={v => setF(x => x && { ...x, bank_details: v })} />
              <label className="flex min-h-11 items-center gap-2 text-sm font-semibold" data-guide="st-sst">
                <input type="checkbox" checked={f.sst_registered} onChange={e => setF({ ...f, sst_registered: e.target.checked })} /> {t(S.sstReg)}</label>
              {f.sst_registered && text('sst_no', t(S.sstNo))}
            </>}
            {err && <p role="alert" className="text-sm text-warn">{err}</p>}
            <div><button type="submit" className="btn btn-primary" data-guide="st-save" aria-disabled={busy || undefined}>{busy ? t(S.saving) : t(S.save)}</button></div>
          </form>
        )}
      </Async>}
      <Suspense key={tab} fallback={<Skeleton rows={2} />}>
        <div className="mt-4 grid max-w-3xl grid-cols-[minmax(0,1fr)] gap-4 empty:hidden">
          {tab === 'business' && <><PaperImages /><EinvoiceSettings /><SectorsCard /><PermitsCard />{flags.cohort && <CohortCard />}</>}
          {tab === 'quotes' && <><QuoteSettingsCard /><NumbersCard /><OwnWordsCard /><CurrencySettings /></>}
          {tab === 'pricing' && <><PriceRulesCard /><DiscountLimits /></>}
          {tab === 'payments' && <GettingPaid />}
          {tab === 'channels' && <><ChannelsCard /><WebFormCard /><PushCard /><BriefingCard /></>}
          {tab === 'customers' && <><ShopCard /><LoyaltyRulesCard /><ReviewRequestCard /></>}
          {tab === 'advanced' && <><FeaturesCard /><CalendarFeed /><WebhooksCard /><Devices /><TwoStepForAll /><IpAllowlist /></>}
        </div>
      </Suspense>
    </>
  )
}

function Followups() {
  const s = useFetch<Followup[]>(can('manage_followups') ? '/followups' : null)  // no permission: no request (the page is not reachable then anyway)
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState('')  // "<id>:<action>" while that call runs
  const [band, setBand] = useState<Heat | ''>('')
  const toast = useToast()
  const act = async (f: Followup, action: 'send' | 'skip') => {
    if (busy) return
    setErr(''); setBusy(`${f.id}:${action}`)
    try { await api('POST', `/followups/${f.id}`, { action }); toast(action === 'send' ? tx('fu.sentToast', f.doc_no) : tx('fu.skippedToast', f.doc_no)); s.reload() }
    catch (e) { setErr(msg(e)) } finally { setBusy('') }
  }
  const counts = Object.fromEntries(HEAT_BANDS.map(h => [h, (s.data ?? []).filter(f => f.heat === h).length])) as Record<Heat, number>
  const shown = (s.data ?? []).filter(f => !band || f.heat === band)
  return (
    <section id="followups" aria-label={tx('fu.aria')}>
      <PageHeader title={tx('fu.title')} description={tx('fu.lead')} />
      {err && <p role="alert" className="mb-2 text-sm text-warn">{err}</p>}
      {!!s.data?.length && <>
        <div data-guide="fu-bands"><FilterBar label={tx('fu.filters')} chips={band ? [{ label: tx('fu.ageChip', heatName(band)), onRemove: () => setBand('') }] : []} onClear={band ? () => setBand('') : undefined}>
          {HEAT_BANDS.map(h => <ToggleChip key={h} pressed={band === h} onClick={() => setBand(band === h ? '' : h)}><span aria-hidden="true" className={`heat-${h} size-2.5 rounded-full`} style={{ background: 'var(--heat-fg)' }} />{heatName(h)} <span className="tabular-nums">{counts[h]}</span></ToggleChip>)}
        </FilterBar></div>
        <div className="mb-3" data-guide="fu-legend"><HeatLegend /></div>
      </>}
      <Async s={s} rows={2} empty={!s.data?.length} emptyText={tx('fu.none')} emptyHint={tx('fu.noneHint')}>
        {shown.length === 0 ? <p className="card text-sm text-muted">{tx('fu.noneInBand')} <button type="button" className="link" onClick={() => setBand('')}>{tx('fu.showAll')}</button></p> : (
        <ul className="grid gap-2 md:grid-cols-2">
          {shown.map((f, k) => (
            <li key={f.id} data-guide={k === 0 ? 'fu-card' : undefined} className={`card ${f.heat ? `heat-edge heat-${f.heat}` : ''}`}>
              <p className="flex flex-wrap items-center gap-2 font-semibold"><a className="link" href={`#/doc/${f.document_id}`}>{f.doc_no}</a> <span className="font-normal">{tx('fu.for', f.customer)}</span>
                {f.days_waiting != null && <HeatChip heat={f.heat} days={f.days_waiting} />}</p>
              <p className="mt-1 text-sm text-muted">{txOrReason(f.reason)}{f.days_waiting != null ? `, ${tx('fu.sentAgo', f.days_waiting)}` : ''}</p>
              <p className="mt-2 text-sm">{f.suggested_text ?? tx('fu.noContact')}</p>
              {can('manage_followups') && <div className="mt-3 flex flex-wrap gap-2">
                {f.suggested_text && <button type="button" className="btn btn-primary" aria-disabled={!!busy || undefined} onClick={() => act(f, 'send')}>{busy === `${f.id}:send` ? tx('fu.sending') : tx('fu.send', f.doc_no)}</button>}
                <button type="button" className="btn" aria-disabled={!!busy || undefined} onClick={() => act(f, 'skip')}>{busy === `${f.id}:skip` ? tx('fu.skipping') : tx('fu.skip', f.doc_no)}</button>
              </div>}
            </li>
          ))}
        </ul>)}
      </Async>
    </section>
  )
}

function Proposals() {
  useLang()
  const s = useFetch<Proposal[]>('/field-proposals')
  const [err, setErr] = useState('')
  const [type, setType] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState('')
  const toast = useToast()
  const decide = async (p: Proposal, decision: 'approve' | 'ignore') => {
    if (busy) return
    setErr(''); setBusy(`${p.id}:${decision}`)
    try { await api('POST', `/field-proposals/${p.id}/decide`, { decision, type: type[p.id] ?? 'text', label: p.key.replace(/_/g, ' ') }); toast(decision === 'approve' ? t({ en: `${p.key} added as a column.`, ms: `${p.key} ditambah sebagai lajur.`, zh: `${p.key} 已添加为列。`, ta: `${p.key} நெடுவரிசையாகச் சேர்க்கப்பட்டது.` }) : t({ en: `${p.key} ignored.`, ms: `${p.key} diabaikan.`, zh: `已忽略 ${p.key}。`, ta: `${p.key} புறக்கணிக்கப்பட்டது.` })); s.reload(); focusTop() }
    catch (e) { setErr(msg(e)) } finally { setBusy('') }
  }
  return (
    <section className="mt-10 border-t border-soft pt-6" aria-labelledby="newf">
      <h2 id="newf" className="text-base font-semibold">{t(S.newFields)}</h2>
      <p className="mb-2 text-sm text-muted">{t(S.newFieldsLead)}</p>
      {err && <p role="alert" className="mb-2 text-sm text-warn">{err}</p>}
      <Async s={s} rows={2} empty={!s.data?.length} emptyText={t(S.noFields)}>
        <ul className="grid gap-2 md:grid-cols-2">
          {s.data?.map(p => (
            <li key={p.id} className="card">
              <p className="font-semibold">{p.key}</p>
              <p className="text-sm text-muted">{t(S.sample)} {p.sample_values.map(String).join(', ')}</p>
              <label className="mt-2 flex flex-wrap items-center gap-2 text-sm font-semibold">{t(S.colType)}
                <select className="input" value={type[p.id] ?? 'text'} onChange={e => setType({ ...type, [p.id]: e.target.value })}>
                  {(Object.keys(COL_TYPES) as (keyof typeof COL_TYPES)[]).map(k => <option key={k} value={k}>{t(COL_TYPES[k])}</option>)}
                </select>
              </label>
              <div className="mt-3 flex flex-wrap gap-2">
                <button className="btn btn-primary" aria-disabled={!!busy || undefined} onClick={() => decide(p, 'approve')}>{busy === `${p.id}:approve` ? t(S.fldAdding) : t({ en: `Add ${p.key} as column`, ms: `Tambah ${p.key} sebagai lajur`, zh: `将 ${p.key} 添加为列`, ta: `${p.key} ஐ நெடுவரிசையாகச் சேர்` })}</button>
                <button className="btn" aria-disabled={!!busy || undefined} onClick={() => decide(p, 'ignore')}>{busy === `${p.id}:ignore` ? t(S.fldIgnoring) : t({ en: `Ignore ${p.key}`, ms: `Abaikan ${p.key}`, zh: `忽略 ${p.key}`, ta: `${p.key} ஐப் புறக்கணி` })}</button>
              </div>
            </li>
          ))}
        </ul>
      </Async>
    </section>
  )
}

function AlertsView() {
  useLang()
  const s = useFetch<Alert[]>('/alerts/stale-costs')
  const n = s.data?.length ?? 0
  const lost = (s.data ?? []).reduce((a, x) => a + (Number(x.margin_delta) || 0), 0)
  return (
    <>
      <PageHeader title={t(S.alertsTitle)} description={t(S.alertsLead)} />
      {can('view_reports') && can('view_costs') && <Report />}
      <p role="status" className={s.data && n ? 'mb-4 border-l-4 border-amber pl-3 text-xl font-semibold' : 'sr-only'}>{s.data && n ? t({ en: `${n} open ${n === 1 ? 'quote' : 'quotes'} affected, margin down ${rm(String(Math.abs(lost)))} in total`, ms: `${n} sebut harga terbuka terjejas, margin turun ${rm(String(Math.abs(lost)))} secara keseluruhan`, zh: `${n} 张未结报价受影响，利润合计减少 ${rm(String(Math.abs(lost)))}`, ta: `${n} திறந்த மேற்கோள்கள் பாதிப்பு, மார்ஜின் மொத்தம் ${rm(String(Math.abs(lost)))} குறைந்தது` }) : ''}</p>
      <Async s={s} empty={!n} emptyText={t(S.alertsNone)} emptyHint={t(S.alertsHint)}>
        <ul data-guide="al-list" className="grid gap-2">
          {s.data?.map(a => (
            <li key={a.quote_id + a.item_key} className="card flex flex-wrap items-center gap-x-6 gap-y-2 border-l-4 border-l-amber">
              <div className="min-w-0 flex-1 basis-64">
              <p className="font-semibold"><a className="link" href={`#/doc/${a.quote_id}`}>{a.quote_no}</a> <span className="font-normal">{t({ en: `for ${a.customer}`, ms: `untuk ${a.customer}`, zh: `客户：${a.customer}`, ta: `${a.customer} க்கு` })}</span></p>
              <p className="mt-1 text-sm">{t({ en: `${a.item_key}: cost ${rm(a.old_cost)} to ${rm(a.current_cost)}`, ms: `${a.item_key}: kos ${rm(a.old_cost)} kepada ${rm(a.current_cost)}`, zh: `${a.item_key}：成本由 ${rm(a.old_cost)} 变为 ${rm(a.current_cost)}`, ta: `${a.item_key}: செலவு ${rm(a.old_cost)} இலிருந்து ${rm(a.current_cost)} ஆனது` })}</p>
              <p className="mt-2 flex flex-wrap items-center gap-2"><span className="badge badge-warn">{t({ en: `Margin down ${rm(String(Math.abs(Number(a.margin_delta) || 0)))}`, ms: `Margin turun ${rm(String(Math.abs(Number(a.margin_delta) || 0)))}`, zh: `利润减少 ${rm(String(Math.abs(Number(a.margin_delta) || 0)))}`, ta: `மார்ஜின் ${rm(String(Math.abs(Number(a.margin_delta) || 0)))} குறைந்தது` })}</span><Status v={a.status} /></p>
              </div>
              <a className="btn" data-guide="al-review" href={`#/doc/${a.quote_id}`}>{t({ en: `Review ${a.quote_no}`, ms: `Semak ${a.quote_no}`, zh: `审核 ${a.quote_no}`, ta: `${a.quote_no} ஐ மதிப்பாய்வு செய்` })}</a>
            </li>
          ))}
        </ul>
      </Async>
      {can('decide_field_proposals') && <Proposals />}
    </>
  )
}

// ---------- Activity ----------
// ---------- Pages and shell ----------
/*
  ADD A PAGE: write the view component, add one entry to PAGES (hash route -> title + render), add a nav item in Shell.tsx NAV,
  and, if it needs a permission, one line in NEED in api.ts. Start the view with <PageHeader title=... /> (it sets <title> and is the focus target).
  Detail pages use PageHeader's `back` prop and a route like #/thing/<id> (arg).
*/
interface PageCtx { me: Me; owner: boolean; arg?: string; dark: boolean; setDark: (d: boolean) => void }
// Mock-only test switch: /?crash=1#/contacts throws while rendering, to see the page fallback. MOCK is a build constant, so real builds drop it.
function MockCrash(): never { throw new Error('Mock crash (?crash=1)') }
const NotFound = () => { useLang(); return <><PageHeader title={t(S.notFound)} /><EmptyState title={t(S.notExist)} hint={t(S.notExistHint)} action={{ label: t(S.goHome), href: '#/home' }} more={{ label: t(S.openTracker), href: '#/tracker' }} /></> }
// Names people type or guess, and the page they mean.
const ALIAS: Record<string, string> = { enquiries: 'inbox', quotes: 'tracker', documents: 'tracker', license: 'licence', shop: 'online-shop', insights: 'performance', health: 'status', ai: 'ai-settings', api: 'api-access', orders: 'jobs', bookings: 'capacity', dashboard: 'home', helpdesk: 'tickets' }
const PAGES: Record<string, { render: (c: PageCtx) => ReactNode }> = {
  home: { render: c => <HomeView me={c.me} owner={can('view_costs')} /> },
  reports: { render: () => <ReportsView /> },
  revenue: { render: () => <div className="grid grid-cols-[minmax(0,1fr)] gap-4"><RevenueView /><CashFlow /><Profitability /><ReceiptCapture /><ReportSchedule /></div> },
  performance: { render: c => <><InsightsView owner={c.owner} /><BranchesView /></> },
  receivables: { render: c => <><ReceivablesView owner={c.owner} /><Recurring /><BankMatch /></> },
  stock: { render: c => <StockView owner={c.owner} /> },
  bills: { render: c => <BillsView arg={c.arg} /> },
  capacity: { render: c => <><CapacityView owner={c.owner} />{can('manage_contacts') && <Appointments owner={c.owner} />}</> },
  alerts: { render: c => <><AlertsView /><Reprice owner={c.owner} /></> },
  followups: { render: c => <><Followups />{c.owner && <AutoFollowups />}</> },
  inbox: { render: () => <InboxView /> },
  stl: { render: c => <StlView owner={c.owner} /> },
  tracker: { render: c => <TrackerView owner={can('view_costs')} arg={c.arg} /> },
  approvals: { render: () => <><TrackerView owner={can('view_costs')} arg="review" approvals={<><Approvals part="waiting" /><Workflow part="waiting" /><ReorderRequests /></>} /><Approvals part="setup" /><Workflow part="setup" /></> },  // what needs a person to check or approve
  setup: { render: () => <><SetupWizard /><SandboxEntry /></> },
  suppliers: { render: c => <><SuppliersView owner={c.owner} sample={/^SAMPLE .*\(synthetic\)$/.test(c.me?.org.name ?? '')} /><PriceImport /></> },
  supplier: { render: c => c.arg ? <><SupplierDetail id={c.arg} />{can('record_payments') && <SupplierPayCard id={c.arg} owner={c.owner} />}{c.owner && <PortalLink sid={c.arg} />}</> : <NotFound /> },
  products: { render: c => <ProductsView owner={c.owner} /> },
  product: { render: c => c.arg ? <ProductView id={c.arg} owner={c.owner} /> : <NotFound /> },
  contracts: { render: c => <ContractsView owner={c.owner} /> },
  contract: { render: c => c.arg ? <ContractDetail id={c.arg} owner={c.owner} /> : <NotFound /> },
  contacts: { render: c => <><ContactsView owner={can('view_costs')} arg={c.arg} />{!c.arg && <ContactImport />}</> },
  contact: { render: c => c.arg ? <ContactDetail id={c.arg} owner={can('view_costs')} /> : <NotFound /> },
  ask: { render: () => <AskView owner={can('view_replies_prices')} /> },
  catalog: { render: c => <CatalogView me={c.me} owner={c.owner} id={c.arg} /> },
  assistant: { render: () => <AssistantView /> },
  search: { render: c => <SearchView q={safeDecode(c.arg)} /> },
  track: { render: () => <TrackView /> },
  jobs: { render: c => <JobsView me={c.me} /> },
  customers: { render: c => <CustomersView owner={c.owner} arg={c.arg} /> },
  buying: { render: c => <BuyingView owner={c.owner} arg={c.arg} /> },
  deals: { render: c => <DealsView owner={c.owner} arg={c.arg} /> },
  templates: { render: c => <TemplatesView owner={c.owner} /> },
  settings: { render: c => <SettingsView owner={c.owner} /> },
  team: { render: c => <TeamView owner={c.owner} meId={c.me.id} /> },
  privacy: { render: () => <PrivacyView /> },
  readiness: { render: () => <ReadinessView /> },
  government: { render: () => <GovernmentView /> },
  opportunities: { render: () => <OpportunitiesView /> },
  shipping: { render: () => <ShippingView /> },
  'online-shop': { render: () => <OnlineShop /> },
  'api-access': { render: () => <ApiAccessView /> },
  'ai-settings': { render: () => <AiSettingsView /> },
  roles: { render: c => <RolesView owner={c.owner} /> },
  account: { render: c => <><AccountView name={c.me.name} photo={c.me.photo} role={c.me.role_name ?? c.me.role} onChange={() => window.dispatchEvent(new Event('laris:branding'))} /><SandboxEntry />{c.owner && <DeleteBusiness />}</> },
  activity: { render: () => <ActivityView /> },
  status: { render: () => <StatusView /> },
  storage: { render: () => <StorageView /> },
  licence: { render: c => <LicenceView owner={c.owner} /> },
  start: { render: () => <FindPlan /> },
  issuer: { render: () => <IssuerView /> },
  tickets: { render: c => <DeskView arg={c.arg} /> },
  purchase: { render: c => <PurchaseView owner={c.owner} backHref="#/licence" /> },
  support: { render: c => <Support inApp arg={c.arg?.split('?')[0]} dark={c.dark} setDark={c.setDark} /> },
  doc: { render: c => c.arg ? <DetailView id={c.arg} owner={c.owner} /> : <NotFound /> },
}

// While a page's file is on the way. The route change could not focus a heading that was not there yet, so do it when the page arrives.
function PageWait() {
  useEffect(() => () => { requestAnimationFrame(() => { if (document.activeElement === document.getElementById('main')) focusTop(true) }) }, [])
  return <Skeleton rows={4} />
}

// Firefox shows an empty window in the middle of this animation (seen in Firefox 162), so there the pages just change.
const GECKO = CSS.supports('-moz-appearance', 'none')

// A malformed escape in the hash (#/search/%E0%A4%A) must not throw: treat it as empty.
const safeDecode = (s = '') => { try { return decodeURIComponent(s) } catch { return '' } }
const NOT_ENFORCED: License = { status: 'active', plan: null, seats: null, seats_used: 0, expires_at: null, days_left: null, enforced: false, read_only: false, clock: null }

const AUTH_ORDER: Record<string, number> = { welcome: -1, login: 0, register: 1, forgot: 1 }  // moving to a higher number slides forward
const routeOf = (h: string) => (h.split('/')[1] || 'home').split('?')[0]

// Put a list page back where the reader left it (after Back from a document). Waits for the content to be tall enough; stops if the reader scrolls.
function restoreScroll(y: number) {
  let n = 0, stop = false
  const off = () => { stop = true }
  const evs = ['wheel', 'touchstart', 'keydown'] as const
  evs.forEach(e => addEventListener(e, off, { once: true, passive: true }))
  const tick = () => { if (stop) return; scrollTo(0, y); if (Math.abs(scrollY - y) < 2 || ++n > 180) return; requestAnimationFrame(tick) }
  requestAnimationFrame(tick)
  return () => { stop = true; evs.forEach(e => removeEventListener(e, off)) }
}

// A page animation the browser skips (window resized, tab hidden) is not an error: the page still changes, so nobody is told "Something went wrong".
const calm = (v: ViewTransition) => { v.ready.catch(() => {}); return v.finished.catch(() => {}) }

export default function App() {
  return <ToastProvider><Suspense fallback={<div className="p-6"><Skeleton rows={3} /></div>}><AppShell /></Suspense><ConfirmYou /></ToastProvider>
}

/*
  Sign-in states live here: `gate` is 'checking' | 'login' | 'ready'. A new pre-login screen (register, verify, licence) is another gate
  value rendered before the <Shell>; pages only ever render inside the shell once the gate is 'ready' and /api/me has answered.
*/
function AppShell() {
  const toast = useToast()
  const [hash, setHash] = useState(location.hash)
  const [lang] = useLang()  // a language change redraws the page in the new language
  const [role, setRoleState] = useState<Role>(getRole())
  const prev = useRef({ from: location.hash, now: location.hash })
  const seen = useRef(new Map<string, number>())  // route -> scrollY when it was left
  const settle = useRef<(() => void) | null>(null)  // ends a page-to-page view transition once the next page has rendered
  useLayoutEffect(() => { settle.current?.(); settle.current = null }, [hash])
  useEffect(() => {
    history.scrollRestoration = 'manual'
    const h = () => {
      seen.current.set(routeOf(prev.current.now), scrollY)  // read before React swaps the page
      const was = routeOf(prev.current.now), to = routeOf(location.hash)
      prev.current = { from: prev.current.now, now: location.hash }
      // Sign-in <-> register <-> forgot: the card slides the way you are going (view transition; see .auth-card in theme.css).
      // Any other change of page: the old page lifts away and the next one settles in (html[data-page-move] in theme.css). The old page stays up while
      // the next one's file loads (startTransition); the transition ends when it has rendered, or after 1.5 s at the latest.
      const a = AUTH_ORDER[was], b = AUTH_ORDER[to], move = was !== to && !!document.startViewTransition && !GECKO && !matchMedia('(prefers-reduced-motion: reduce)').matches
      if (move && (a === undefined || b === undefined)) {
        const root = document.documentElement, next = location.hash
        root.dataset.pageMove = ''
        calm(document.startViewTransition(() => new Promise<void>(res => { settle.current = res; setTimeout(res, 1500); startTransition(() => setHash(next)) })))
          .finally(() => delete root.dataset.pageMove)
      } else if (a !== undefined && b !== undefined && move) {
        const root = document.documentElement
        root.dataset.authDir = b >= a ? 'fwd' : 'back'
        const next = location.hash
        calm(document.startViewTransition(() => flushSync(() => setHash(next)))).finally(() => delete root.dataset.authDir)
      } else startTransition(() => setHash(location.hash))  // the old page stays up while the next one's file loads
    }
    addEventListener('hashchange', h); return () => removeEventListener('hashchange', h)
  }, [])
  const [dark, setDark] = useState(document.documentElement.dataset.theme === 'dark')
  useEffect(() => { const h = () => setDark(document.documentElement.dataset.theme === 'dark'); addEventListener('laris:theme', h); return () => removeEventListener('laris:theme', h) }, [])  // the device switched between light and dark
  // The user id comes from GET /api/me (X-Role only). Re-resolved whenever the simulated role changes; nothing renders before it.
  const [me, setMe] = useState<Me>()
  const [setUp, setSetUp] = useState(false)  // two-step sign-in is asked for and missing: that page stays until the person leaves it, so the recovery codes stay readable
  useEffect(() => { if (me?.two_step_needed) setSetUp(true) }, [me])
  const [meErr, setMeErr] = useState('')
  const [down, setDown] = useState(false)  // api.ts: LARIS is not answering at all
  useEffect(() => { const h = (e: Event) => setDown(!(e as CustomEvent<boolean>).detail); addEventListener('laris:reach', h); return () => removeEventListener('laris:reach', h) }, [])
  const [tries, setTries] = useState(0)
  // 'login' shows the sign-in screen: when the server needs accounts and this tab has no session, or the session ended.
  const [gate, setGate] = useState<'checking' | 'login' | 'ready'>(MOCK ? 'ready' : 'checking')
  const [demo, setDemo] = useState(false)  // the server still accepts the shared access token (login not required)
  // Licence: undefined until read. Not enforced (the usual case) means nothing in the UI changes. `roOk`: the person chose to continue read-only.
  const [lic, setLic] = useState<License>()
  const [licTries, setLicTries] = useState(0)
  const [roOk, setRoOk] = useState(false)
  const licRetried = useRef(false)
  useEffect(() => {
    if (!MOCK) authConfig().then(c => { setDemo(!c.login_required); setGate(c.login_required && !getToken() ? 'login' : 'ready') }, () => setGate('ready'))
    const out = () => { setMe(undefined); setSetUp(false); setLic(undefined); setRoOk(false); setGate('login') }
    addEventListener('laris:signedout', out)
    const into = () => { if (routeOf(location.hash) === 'login') location.hash = '#/home'; setGate('ready') }  // signed in on another tab
    addEventListener('laris:signedin', into)
    const l402 = () => { toast.error(t(S.lic402), { href: '#/licence', label: t(S.openLic) }); setLicTries(t => t + 1) }
    addEventListener('laris:license402', l402)
    return () => { removeEventListener('laris:signedout', out); removeEventListener('laris:signedin', into); removeEventListener('laris:license402', l402) }
  }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (gate !== 'ready' || !me) return
    let live = true
    if (licTries) void resolveMe(role).then(m => { if (live) setMe(m) }, () => undefined)  // the badge and the hidden parts come from the licence
    // Failed read (the wrapper already retried once): keep what was known, log, try once more later. Never turns enforcement off by itself.
    api<License>('GET', '/license').then(l => { if (live) { licRetried.current = false; setLicenceOn(l.enforced); setLic(l) } }, e => {
      if (!live) return
      console.warn('Licence check failed', e)
      setLic(p => p ?? NOT_ENFORCED)  // first read: let the app open, the later retry corrects it
      if (!licRetried.current) { licRetried.current = true; setTimeout(() => setLicTries(t => t + 1), 5000) }
    })
    return () => { live = false }
  }, [gate, me?.id, licTries])  // eslint-disable-line react-hooks/exhaustive-deps
  const oppPub = routeOf(hash) === 'opportunities' && ['new', 'verify', 'manage'].includes(hash.split('?')[0].split('/')[2] ?? '')  // the buyer's pages: no sign-in
  const shipPub = routeOf(hash) === 'shipping' && hash.split('?')[0].split('/')[2] === 'apply'  // a freight company applying: no sign-in
  const shipQuote = routeOf(hash) === 'shipping' && hash.split('?')[0].split('/')[2] === 'quote' ? hash.split('?')[0].split('/')[3] ?? '' : null  // a freight company replying through its private link
  const shipReply = routeOf(hash) === 'shipping' && hash.split('?')[0].split('/')[2] === 'reply' ? hash.split('?')[0].split('/')[3] ?? '' : null
  const pub = oppPub || shipPub || shipQuote !== null || shipReply !== null || isPublicPage(hash)  // the public pages (quote, delivery, supplier): no staff request of any kind is made for them
  useEffect(() => {
    if (gate !== 'ready' || pub) return
    let live = true
    setMe(undefined); setMeErr('')
    // With a per-user token the server decides the role; follow it instead of the picker.
    resolveMe(role).then(m => { if (!live) return; if (m.role !== role) { setRole(m.role); setRoleState(m.role) } else setMe(m) }, e => live && setMeErr(msg(e)))
    return () => { live = false }
  }, [role, tries, gate, pub])
  const owner = role === 'owner'
  const [, page, arg] = hash.split('/')
  const route0 = (page || 'home').split('?')[0]  // '#/invite?token=...' is route 'invite'
  const route = route0 === 'alerts' && arg === 'followups' ? 'followups' : route0 === 'help' ? 'support' : route0  // old links: #/alerts/followups, #/help/<guide>
  useEffect(() => { if (me || !getToken()) applyBrand(me?.org) }, [me])
  // The language belongs to the person, not to this browser: theirs opens here, and one they press here goes to their account (the desktop app and phone read it).
  const kept = useRef<string>(undefined)
  useEffect(() => {
    if (!me) { kept.current = undefined; return }
    if (kept.current === undefined) {
      kept.current = me.language ?? ''
      if (me.language && !langChosen()) { showLang(me.language); return }
    }
    if (langChosen() && lang !== kept.current) { kept.current = lang; void api('PUT', '/me/language', { language: lang }).catch(() => undefined) }  // not saved: it still holds on this device
  }, [me, lang])
  // Re-read /me without blanking the page: branding saved, a new licence (its badge and parts), a 403 that may mean the role changed,
  // and coming back to this tab after a minute (something may have changed on another device or by the operator).
  useEffect(() => {
    let at = Date.now()
    const h = () => { at = Date.now(); void resolveMe(role).then(setMe, () => undefined) }
    const both = () => setLicTries(n => n + 1)
    const back = () => { if (document.visibilityState === 'visible' && Date.now() - at > 60_000) { at = Date.now(); both() } }
    addEventListener('laris:branding', h); addEventListener('laris:perms', both); document.addEventListener('visibilitychange', back)
    return () => { removeEventListener('laris:branding', h); removeEventListener('laris:perms', both); document.removeEventListener('visibilitychange', back) }
  }, [role])
  // On navigation: back to a list from a document restores its scroll position, any other route change starts at the top; focus goes to the page heading.
  const firstNav = useRef(true)
  useEffect(() => {
    if (firstNav.current) { firstNav.current = false; return }
    if (hash.includes('?at=')) return  // the Support page goes to that part itself
    const to = routeOf(hash), from = routeOf(prev.current.from)
    const y = (from === 'doc' || from === 'contact') && to !== from ? seen.current.get(to) : undefined
    if (!y && to !== from) scrollTo(0, 0)
    focusTop(!!y || to !== from)
    return y ? restoreScroll(y) : undefined
  }, [hash])
  const onRole = (r: Role) => { setRole(r); setRoleState(r); toast.info(t({ en: `Viewing as ${r === 'owner' ? 'Owner' : 'Staff'}`, ms: `Melihat sebagai ${t(r === 'owner' ? S.owner : S.staff)}`, zh: `当前身份：${t(r === 'owner' ? S.owner : S.staff)}`, ta: `${t(r === 'owner' ? S.owner : S.staff)} ஆகப் பார்க்கிறீர்கள்` })) }
  if (oppPub) return <OpportunityPublic hash={hash} />
  if (shipPub) return <ShippingApply />
  if (shipReply !== null) return <ShippingReplyPage token={shipReply} />
  if (shipQuote !== null) return <ShippingQuotePage token={shipQuote} />
  if (pub) return <PublicPage hash={hash} />
  // Public pages need no sign-in check, so they open at once.
  const ours = /^[a-z]{2,9}$/.test(arg?.split('?')[0] ?? 'web')  // #/product/builder is a page about LARIS; #/product/<uuid> is a supplier's product, inside the app
  if (HOUSE && SALES.includes(route) && (route !== 'product' || ours)) { location.replace('#/home'); return null }
  if (route === 'pricing') return <Pricing dark={dark} setDark={setDark} />  // public, also for signed-in users (shows their current plan)
  if (route === 'developers') return <Developers arg={arg?.split('?')[0]} dark={dark} setDark={setDark} />  // public
  if (route === 'enterprise') return <Enterprise dark={dark} setDark={setDark} />  // public, like pricing
  if (route === 'product' && ours) return <Product id={arg?.split('?')[0]} dark={dark} setDark={setDark} />  // public
  if (route === 'community') return <Community dark={dark} setDark={setDark} />  // public
  if (route === 'problems') return <Problems arg={arg} dark={dark} setDark={setDark} />  // public
  if (route === 'forum') return <Forum arg={arg} dark={dark} setDark={setDark} />  // public to read
  if (route === 'security') return <Security dark={dark} setDark={setDark} />  // public
  if (route === 'report') return <ReportPage dark={dark} setDark={setDark} />  // public: a person who cannot sign in must be able to say so
  if (route === 'ticket') return <TicketPage key={arg} id={arg?.split('?')[0]} dark={dark} setDark={setDark} />  // the id in the link is the key
  // Support is one page: inside the app for a signed-in person, on the website for everyone else, and there too when the app itself cannot open.
  if (route === 'support' && (gate === 'login' || (gate === 'checking' && !getToken()) || (down && !me) || (me && lic && blocked(lic) && !roOk))) return <Support arg={arg?.split('?')[0]} dark={dark} setDark={setDark} />
  if (route === 'welcome' || (!HOUSE && gate === 'login' && ['', '#', '#/'].includes(hash))) return <Landing dark={dark} setDark={setDark} />
  if (gate === 'checking') return <div className="p-6"><Skeleton rows={3} /></div>
  // Signed-out screens (full width, no sidebar): sign in is the default, register and forgot are public routes.
  // Public homepage: #/welcome, and the bare address for a visitor who is not signed in.
  if (route === 'service-status') { location.replace('/status'); return null }  // old bookmarks
  if (route === 'invite') return <AcceptInvite dark={dark} setDark={setDark} onDone={() => { location.hash = '#/home'; setGate('ready'); setTries(t => t + 1) }} />
  if (gate === 'login' || (['login', 'register', 'forgot', 'open', 'recover'].includes(route) && (MOCK || !getToken()))) {
    const onDone = () => { const held = keptCode(), to = held ? `#/installer?code=${held}` : takeAfter() ?? '#/home'; if (to.startsWith('/')) { location.replace(to); return } if (route === 'login' || route === 'register') location.hash = to; setGate('ready'); setTries(t => t + 1) }
    if (route === 'register') return <Register dark={dark} setDark={setDark} onDone={onDone} />
    if (route === 'forgot') return <Forgot dark={dark} setDark={setDark} />
    if (route === 'open') return <OpenPlace dark={dark} setDark={setDark} missing={hash.includes('missing=1')} />
    if (route === 'recover') return <Recover dark={dark} setDark={setDark} />
    if (route === 'installer') keepCode(codeIn(hash))  // registering, or a link in an email, leads away from here and back
    return <Login dark={dark} setDark={setDark} demo={demo} onDone={onDone} />
  }
  const orgName = me?.org.name ?? 'LARIS'
  if (me && (setUp || me.two_step_needed)) return <OrgCtx value={orgName}><Frame org={orgName} dark={dark} setDark={setDark}><Suspense fallback={<PageWait />}><TwoStepNeeded org={orgName} onDone={() => { setSetUp(false); setTries(t => t + 1) }} /></Suspense></Frame></OrgCtx>
  if (route === 'connect' && me) return <OrgCtx value={orgName}><Frame org={orgName} dark={dark} setDark={setDark}><Suspense fallback={<PageWait />}><Connect name={me.name} org={orgName} /></Suspense></Frame></OrgCtx>  // opened by the Android app
  if (route === 'ai-connect' && me) return <OrgCtx value={orgName}><Frame org={orgName} dark={dark} setDark={setDark}><Suspense fallback={<PageWait />}><AiConnect key={orgName} org={orgName} owner={owner} /></Suspense></Frame></OrgCtx>  // opened by an AI tool
  if (route === 'installer' && me) return <OrgCtx value={orgName}><Frame org={orgName} dark={dark} setDark={setDark}><Suspense fallback={<PageWait />}><Installer org={orgName} owner={owner} hash={hash} /></Suspense></Frame></OrgCtx>  // opened by the LARIS Enterprise setup
  if (me && lic && blocked(lic) && !roOk) {
    // Enforced and unusable: activation instead of the app (the purchase and issuer pages are the other screens).
    if (route === 'issuer') return <OrgCtx value={orgName}><Frame org={orgName} dark={dark} setDark={setDark} wide><Suspense fallback={<PageWait />}><IssuerView /></Suspense></Frame></OrgCtx>
    if (route === 'tickets') return <OrgCtx value={orgName}><Frame org={orgName} dark={dark} setDark={setDark} wide><Suspense fallback={<PageWait />}><DeskView arg={page === 'tickets' ? arg : undefined} /></Suspense></Frame></OrgCtx>
    if (route === 'purchase') return <LicenseProvider value={{ lic, readOnly: true, reload: () => setLicTries(t => t + 1) }}><OrgCtx value={orgName}><Frame org={orgName} dark={dark} setDark={setDark} wide><PurchaseView owner={owner} backHref="#/licence" /></Frame></OrgCtx></LicenseProvider>
    if (route === 'start' && owner) return <OrgCtx value={orgName}><Frame org={orgName} dark={dark} setDark={setDark} wide><FindPlan onReadOnly={() => setRoOk(true)} /></Frame></OrgCtx>
    return <LicenceGate lic={lic} owner={owner} org={orgName} dark={dark} setDark={setDark} reload={() => setLicTries(t => t + 1)} onReadOnly={() => setRoOk(true)} />
  }
  if (me && ['login', 'register', 'forgot'].includes(route)) { location.replace('#/home'); return null }  // a saved sign-in link, opened while signed in
  if (me && ALIAS[route]) { location.replace(`#/${ALIAS[route]}`); return null }
  const entry = PAGES[route]
  if (down && !me) return <ServerDown onRetry={() => setTries(t => t + 1)} />  // nothing to show yet and no answer: the whole page says so
  return (
    <LicenseProvider value={{ lic, readOnly: !!lic?.enforced && lic.read_only, reload: () => setLicTries(t => t + 1) }}>
    <OrgCtx value={orgName}>
      <Shell me={me} hash={hash} route={route} dark={dark} setDark={setDark} owner={owner} role={role} onRole={onRole} banner={<><SandboxBanner /><HelloBanner /><OfflineBanner /><LicenceBanner lic={lic} owner={owner} /><HealthBanner owner={owner && !!me} hash={hash} /></>}>
        {meErr ? (
          <div role="alert" className="card border-warn bg-warn-bg text-warn">
            <p>{t(S.noMe)} {meErr}</p>
            <button className="btn mt-3" onClick={() => setTries(t => t + 1)}>{t(S.retryMe)}</button>
          </div>
        ) : !me || !lic ? <Skeleton rows={4} /> : (
          <div key={route + (route === 'doc' || route === 'contact' ? arg : '') + lang} className="page-in">
            {!canOpen(route, owner) ? <>
              <PageHeader title={txOr(`nav.${route}`, t(S.page))} />
              <p role="alert" className="card text-muted">{t(S.denied)}</p>
            </> : (
              <ErrorBoundary level="page"><Suspense fallback={<PageWait />}>
                {MOCK && route === 'contacts' && new URLSearchParams(location.search).get('crash') === '1' && <MockCrash />}
                {entry ? entry.render({ me, owner, arg, dark, setDark }) : <NotFound />}
              </Suspense></ErrorBoundary>
            )}
          </div>
        )}
        {me && lic && <AssistantWidget name={me.name} uid={me.id} hidden={route === 'assistant' || !canOpen('assistant', owner)} />}
        {me && lic && <Suspense fallback={null}><GuidePanel /></Suspense>}
      </Shell>
      {me && <TourHost me={me} owner={owner} />}
      {!MOCK && getAccount() && <IdleGuard />}
    </OrgCtx>
    </LicenseProvider>
  )
}

// Shrink a logo in the browser: draw it at most 512 px on its longest side, then step WebP quality down until it fits 190 KB
// (the stored limit is 200 KB). PNG keeps transparency when it already fits.
const LOGO_MAX = 190 * 1024
const dataUrlBytes = (u: string) => Math.ceil((u.length - u.indexOf(',') - 1) * 3 / 4)
export async function shrinkLogo(file: File, side = 512, max = LOGO_MAX): Promise<string> {
  const read = () => new Promise<string>((ok, bad) => { const r = new FileReader(); r.onload = () => ok(String(r.result)); r.onerror = bad; r.readAsDataURL(file) })
  const src = await read()
  const img = await new Promise<HTMLImageElement>((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad; i.src = src })
  const scale = Math.min(1, side / Math.max(img.naturalWidth, img.naturalHeight))
  if (scale === 1 && file.size <= max) return src
  const c = document.createElement('canvas')
  c.width = Math.max(1, Math.round(img.naturalWidth * scale)); c.height = Math.max(1, Math.round(img.naturalHeight * scale))
  c.getContext('2d')!.drawImage(img, 0, 0, c.width, c.height)
  const png = c.toDataURL('image/png')
  if (dataUrlBytes(png) <= max) return png
  for (const q of [0.92, 0.85, 0.75, 0.6, 0.45]) { const u = c.toDataURL('image/webp', q); if (u.startsWith('data:image/webp') && dataUrlBytes(u) <= max) return u }
  for (const q of [0.85, 0.7, 0.5]) { const u = c.toDataURL('image/jpeg', q); if (dataUrlBytes(u) <= max) return u }
  throw new Error('too large')
}
