// What the website editor (Site.tsx) asks for: the look of the whole website, and the boxes of each kind of section. Only data is sent; the server checks it again (src/site_doc.py).
import { useEffect, useId, useRef, useState } from 'react'
import { api, imageUrl } from '../api'
import { Icon } from '../icons'
import { pick, t } from '../i18n'
import type { Text } from '../i18n'
import { blockItems, contrast, DEFAULT_COLORS, LEAST, LINK_NAMES, linkName, readable, spliced } from '../shopLogic'
import type { Missing, ShopBlock, ShopColors, ShopItem, ShopLook, SiteDraft } from '../shopLogic'
import { useToast } from '../Toast'
import { msg } from '../ui'

export type Contact = { phone: string; email: string; address: string; hours: string }
type Words = { en: string; ms: string; zh?: string; ta?: string }
/** What saving, publishing and sharing answer with. */
export interface SiteState { draft: SiteDraft; changed: boolean; published: boolean; updated_at: string | null; open: boolean; address: string | null; preview: string | null; qr: string | null; most_pages: number | null; own_site: boolean }
export interface SiteData extends SiteState {
  business: string; logo_url: string | null; banner: string | null; web_form: boolean; slug: string | null; categories: string[]; contact: Contact
  designs: { id: string; name: Words; colors: ShopColors; look: ShopLook }[]; templates: { id: string; name: Words; blocks: unknown[] }[]; websites: { id: string; name: Words; blocks: unknown[]; pages: unknown[] }[]
  products: (Omit<ShopItem, 'picture'> & { image: string | null })[]; forms: { id: string; title: string | null; ready: boolean }[]
}

export const S = {
  title: { en: 'Online shop', ms: 'Kedai dalam talian', zh: '网上店面', ta: 'இணைய அங்காடி' },
  lead: { en: 'Design the page your customers see. The preview is the real page.', ms: 'Reka halaman yang dilihat pelanggan. Pratonton ialah halaman sebenar.', zh: '设计客户看到的页面。预览就是真实页面。', ta: 'வாடிக்கையாளர்கள் காணும் பக்கத்தை வடிவமையுங்கள். முன்னோட்டம் உண்மையான பக்கமே.' },
  look: { en: 'Look', ms: 'Rupa', zh: '外观', ta: 'தோற்றம்' }, content: { en: 'Sections', ms: 'Bahagian', zh: '版块', ta: 'பகுதிகள்' }, share: { en: 'Address', ms: 'Alamat', zh: '网址', ta: 'முகவரி' }, preview: { en: 'Preview', ms: 'Pratonton', zh: '预览', ta: 'முன்னோட்டம்' },
  save: { en: 'Save page', ms: 'Simpan halaman', zh: '保存页面', ta: 'பக்கத்தைச் சேமி' }, saving: { en: 'Saving...', ms: 'Menyimpan...', zh: '正在保存…', ta: 'சேமிக்கிறது...' }, saved: { en: 'Page saved.', ms: 'Halaman disimpan.', zh: '页面已保存。', ta: 'பக்கம் சேமிக்கப்பட்டது.' },
  dirty: { en: 'Changes not saved yet', ms: 'Perubahan belum disimpan', zh: '更改尚未保存', ta: 'மாற்றங்கள் இன்னும் சேமிக்கப்படவில்லை' }, clean: { en: 'All changes saved', ms: 'Semua perubahan disimpan', zh: '所有更改已保存', ta: 'எல்லா மாற்றங்களும் சேமிக்கப்பட்டன' },
  back: { en: 'Your unsaved changes from before are still here.', ms: 'Perubahan anda yang belum disimpan masih ada di sini.', zh: '您之前未保存的更改仍在这里。', ta: 'நீங்கள் சேமிக்காத மாற்றங்கள் இன்னும் உள்ளன.' },
  undo: { en: 'Undo', ms: 'Buat asal', zh: '撤销', ta: 'செயல்தவிர்' }, open: { en: 'Open my shop', ms: 'Buka kedai saya', zh: '打开我的店面', ta: 'என் அங்காடியைத் திற' },
  isOn: { en: 'Your shop is open to the public.', ms: 'Kedai anda dibuka kepada umum.', zh: '您的店面已对外开放。', ta: 'உங்கள் அங்காடி பொதுமக்களுக்குத் திறந்துள்ளது.' }, isOff: { en: 'Your shop is closed. Only you can see this page.', ms: 'Kedai anda ditutup. Hanya anda boleh melihat halaman ini.', zh: '您的店面已关闭，只有您能看到此页面。', ta: 'உங்கள் அங்காடி மூடப்பட்டுள்ளது. இதை நீங்கள் மட்டுமே காணலாம்.' },
  turnOn: { en: 'Open the shop', ms: 'Buka kedai', zh: '开启店面', ta: 'அங்காடியைத் திற' }, turnOff: { en: 'Close the shop', ms: 'Tutup kedai', zh: '关闭店面', ta: 'அங்காடியை மூடு' },
  designs: { en: 'Ready-made looks', ms: 'Rupa sedia ada', zh: '现成外观', ta: 'தயார் தோற்றங்கள்' }, own: { en: 'Colours', ms: 'Warna', zh: '颜色', ta: 'நிறங்கள்' },
  background: { en: 'Background', ms: 'Latar', zh: '背景', ta: 'பின்னணி' }, text: { en: 'Words', ms: 'Tulisan', zh: '文字', ta: 'எழுத்து' }, accent: { en: 'Buttons', ms: 'Butang', zh: '按钮', ta: 'பொத்தான்கள்' },
  faint: { en: 'Some words would be hard to read in these colours.', ms: 'Sesetengah tulisan sukar dibaca dengan warna ini.', zh: '这些颜色会使部分文字难以阅读。', ta: 'இந்த நிறங்களில் சில சொற்களைப் படிப்பது கடினம்.' }, fix: { en: 'Fix the colours', ms: 'Betulkan warna', zh: '修正颜色', ta: 'நிறங்களைச் சரிசெய்' },
  font: { en: 'Lettering', ms: 'Gaya huruf', zh: '字体', ta: 'எழுத்துரு' }, modern: { en: 'Modern', ms: 'Moden', zh: '现代', ta: 'நவீனம்' }, classic: { en: 'Classic', ms: 'Klasik', zh: '经典', ta: 'பாரம்பரியம்' },
  corners: { en: 'Corners', ms: 'Bucu', zh: '边角', ta: 'மூலைகள்' }, square: { en: 'Square', ms: 'Tajam', zh: '直角', ta: 'சதுரம்' }, soft: { en: 'Soft', ms: 'Lembut', zh: '柔和', ta: 'மென்மை' }, round: { en: 'Round', ms: 'Bulat', zh: '圆角', ta: 'வட்டம்' },
  layout: { en: 'Products shown as', ms: 'Produk dipapar sebagai', zh: '产品显示方式', ta: 'பொருட்கள் காட்டும் முறை' }, grid: { en: 'Grid', ms: 'Grid', zh: '网格', ta: 'கட்டம்' }, list: { en: 'List', ms: 'Senarai', zh: '列表', ta: 'பட்டியல்' }, large: { en: 'Large', ms: 'Besar', zh: '大图', ta: 'பெரிது' },
  header: { en: 'Top of the page', ms: 'Bahagian atas', zh: '页面顶部', ta: 'பக்கத்தின் மேல்பகுதி' }, left: { en: 'Left', ms: 'Kiri', zh: '靠左', ta: 'இடது' }, centre: { en: 'Centre', ms: 'Tengah', zh: '居中', ta: 'நடு' }, cover: { en: 'Big picture', ms: 'Gambar besar', zh: '大图', ta: 'பெரிய படம்' },
  needCover: { en: 'Add a cover picture below to see this.', ms: 'Tambah gambar utama di bawah untuk melihatnya.', zh: '请在下方添加封面图片。', ta: 'இதைக் காண கீழே முகப்புப் படம் சேர்க்கவும்.' },
  coverPic: { en: 'Cover picture', ms: 'Gambar utama', zh: '封面图片', ta: 'முகப்புப் படம்' }, logo: { en: 'Show my logo', ms: 'Papar logo saya', zh: '显示我的标志', ta: 'என் சின்னத்தைக் காட்டு' }, noLogo: { en: 'You have no logo yet. Add it in Settings, Business.', ms: 'Anda belum ada logo. Tambah di Tetapan, Perniagaan.', zh: '您还没有标志，请在“设置 > 公司”中添加。', ta: 'உங்களிடம் இன்னும் சின்னம் இல்லை. அமைப்புகளில் சேர்க்கவும்.' },
  tagline: { en: 'One line about you', ms: 'Satu baris tentang anda', zh: '一句话介绍', ta: 'உங்களைப் பற்றி ஒரு வரி' }, notice: { en: 'Notice at the top', ms: 'Notis di atas', zh: '顶部公告', ta: 'மேல் அறிவிப்பு' }, noticeEg: { en: 'For example: Closed 28 to 30 March for Hari Raya', ms: 'Contoh: Tutup 28 hingga 30 Mac sempena Hari Raya', zh: '例如：开斋节 3 月 28 至 30 日休息', ta: 'எ.கா: மார்ச் 28 முதல் 30 வரை மூடப்படும்' },
  search: { en: 'Let customers search and filter products', ms: 'Benarkan pelanggan mencari dan menapis produk', zh: '允许客户搜索和筛选产品', ta: 'வாடிக்கையாளர்கள் பொருட்களைத் தேட அனுமதி' }, searchNote: { en: 'Appears with more than 6 products or 2 categories.', ms: 'Muncul apabila ada lebih 6 produk atau 2 kategori.', zh: '产品超过 6 个或有 2 个以上类别时显示。', ta: '6 க்கும் மேற்பட்ட பொருட்கள் அல்லது 2 வகைகள் இருந்தால் தோன்றும்.' },
  start: { en: 'Start from a ready page', ms: 'Mula daripada halaman sedia ada', zh: '从现成页面开始', ta: 'தயார் பக்கத்திலிருந்து தொடங்கு' }, startNote: { en: 'This replaces your sections. Undo brings them back.', ms: 'Ini menggantikan bahagian anda. Buat asal akan mengembalikannya.', zh: '这会替换现有版块，可用“撤销”恢复。', ta: 'இது உங்கள் பகுதிகளை மாற்றும். செயல்தவிர் மூலம் மீட்கலாம்.' },
  empty: { en: 'No sections yet: the page shows all your products.', ms: 'Belum ada bahagian: halaman memaparkan semua produk.', zh: '还没有版块：页面显示全部产品。', ta: 'பகுதிகள் இல்லை: பக்கம் எல்லாப் பொருட்களையும் காட்டும்.' },
  add: { en: 'Add a section', ms: 'Tambah bahagian', zh: '添加版块', ta: 'பகுதி சேர்' }, up: { en: 'Move up', ms: 'Naikkan', zh: '上移', ta: 'மேலே நகர்த்து' }, down: { en: 'Move down', ms: 'Turunkan', zh: '下移', ta: 'கீழே நகர்த்து' }, copy: { en: 'Copy', ms: 'Salin', zh: '复制', ta: 'நகல்' }, remove: { en: 'Remove', ms: 'Buang', zh: '删除', ta: 'நீக்கு' },
  headline: { en: 'Heading', ms: 'Tajuk', zh: '标题', ta: 'தலைப்பு' }, body: { en: 'Text', ms: 'Teks', zh: '文字', ta: 'உரை' }, optional: { en: 'optional', ms: 'pilihan', zh: '可不填', ta: 'விருப்பம்' },
  choosePic: { en: 'Choose picture', ms: 'Pilih gambar', zh: '选择图片', ta: 'படத்தைத் தேர்வு செய்' }, changePic: { en: 'Change picture', ms: 'Tukar gambar', zh: '更换图片', ta: 'படத்தை மாற்று' }, addPics: { en: 'Add pictures', ms: 'Tambah gambar', zh: '添加图片', ta: 'படங்களைச் சேர்' }, uploading: { en: 'Uploading...', ms: 'Memuat naik...', zh: '正在上传…', ta: 'பதிவேற்றுகிறது...' },
  picNote: { en: 'PNG, JPEG or WebP. Pictures are made smaller, and the place a phone stored in them is removed.', ms: 'PNG, JPEG atau WebP. Gambar dikecilkan, dan lokasi yang disimpan telefon dibuang.', zh: '支持 PNG、JPEG 或 WebP。图片会缩小，并移除手机写入的位置信息。', ta: 'PNG, JPEG அல்லது WebP. படங்கள் சிறிதாக்கப்படும்; இடத் தகவல் நீக்கப்படும்.' },
  badPic: { en: 'This file is not a picture we can use. Choose a PNG, JPEG or WebP.', ms: 'Fail ini bukan gambar yang boleh digunakan. Pilih PNG, JPEG atau WebP.', zh: '无法使用此文件，请选择 PNG、JPEG 或 WebP。', ta: 'இந்தக் கோப்பைப் பயன்படுத்த முடியாது. PNG, JPEG அல்லது WebP தேர்வு செய்யவும்.' },
  place: { en: 'Picture', ms: 'Gambar', zh: '图片位置', ta: 'படம்' }, right: { en: 'Right', ms: 'Kanan', zh: '靠右', ta: 'வலது' }, full: { en: 'Full width', ms: 'Lebar penuh', zh: '全宽', ta: 'முழு அகலம்' },
  which: { en: 'Products to show', ms: 'Produk untuk dipapar', zh: '显示哪些产品', ta: 'காட்ட வேண்டிய பொருட்கள்' }, all: { en: 'All products', ms: 'Semua produk', zh: '全部产品', ta: 'எல்லாப் பொருட்களும்' }, hand: { en: 'I choose them', ms: 'Saya pilih sendiri', zh: '自己挑选', ta: 'நானே தேர்வு செய்கிறேன்' }, chosen: { en: 'chosen', ms: 'dipilih', zh: '个已选', ta: 'தேர்ந்தவை' },
  unreach: { en: 'Customers cannot ask you anything from this page: it has no contact details and no enquiry form.', ms: 'Pelanggan tidak boleh bertanya apa-apa dari halaman ini: tiada butiran hubungan dan tiada borang pertanyaan.', zh: '顾客无法从此页面联系您：页面没有联系方式，也没有询价表单。', ta: 'இந்தப் பக்கத்திலிருந்து வாடிக்கையாளர்கள் உங்களிடம் எதுவும் கேட்க முடியாது: தொடர்பு விவரங்களும் விசாரணைப் படிவமும் இல்லை.' },
  addContact: { en: 'Add contact details', ms: 'Tambah butiran hubungan', zh: '添加联系方式', ta: 'தொடர்பு விவரங்களைச் சேர்' }, formOn: { en: 'Turn on the enquiry form', ms: 'Hidupkan borang pertanyaan', zh: '开启询价表单', ta: 'விசாரணைப் படிவத்தை இயக்கு' },
  noProducts: { en: 'No product is shown in the shop yet. Photograph your products under Catalog photos, confirm them, then tick "Show on public storefront" on each one.', ms: 'Belum ada produk dipaparkan. Ambil gambar produk di Foto katalog, sahkan produk itu, kemudian tandakan "Papar di kedai awam" pada setiap satu.', zh: '店面还没有产品。请在“目录照片”中拍摄产品并确认，然后在每个产品上勾选“在公开店面展示”。', ta: 'இன்னும் பொருட்கள் காட்டப்படவில்லை. “பட்டியல் படங்கள்” பக்கத்தில் பொருட்களைப் படம் எடுத்து, உறுதிசெய்து, ஒவ்வொன்றிலும் “பொது அங்காடியில் காட்டு” என்பதைக் குறியிடவும்.' }, toProducts: { en: 'Open Catalog photos', ms: 'Buka Foto katalog', zh: '打开目录照片', ta: 'பட்டியல் படங்களைத் திற' },
  q: { en: 'Question', ms: 'Soalan', zh: '问题', ta: 'கேள்வி' }, a: { en: 'Answer', ms: 'Jawapan', zh: '回答', ta: 'பதில்' }, addQ: { en: 'Add a question', ms: 'Tambah soalan', zh: '添加问题', ta: 'கேள்வி சேர்' },
  label: { en: 'Words on the button', ms: 'Tulisan pada butang', zh: '按钮文字', ta: 'பொத்தானில் உள்ள சொற்கள்' }, goes: { en: 'What it does', ms: 'Fungsinya', zh: '按钮作用', ta: 'அது செய்வது' }, enquire: { en: 'Open the enquiry form', ms: 'Buka borang pertanyaan', zh: '打开询价表单', ta: 'விசாரணைப் படிவத்தைத் திற' }, whatsapp: { en: 'Open a WhatsApp chat', ms: 'Buka sembang WhatsApp', zh: '打开 WhatsApp 对话', ta: 'WhatsApp உரையாடலைத் திற' }, products: { en: 'Go to the products', ms: 'Pergi ke produk', zh: '跳到产品', ta: 'பொருட்களுக்குச் செல்' },
  phone: { en: 'Phone (also used for WhatsApp)', ms: 'Telefon (juga untuk WhatsApp)', zh: '电话（也用于 WhatsApp）', ta: 'தொலைபேசி (WhatsApp க்கும்)' }, email: { en: 'Email', ms: 'E-mel', zh: '电子邮件', ta: 'மின்னஞ்சல்' }, address: { en: 'Address', ms: 'Alamat', zh: '地址', ta: 'முகவரி' }, hours: { en: 'Opening hours', ms: 'Waktu operasi', zh: '营业时间', ta: 'திறக்கும் நேரம்' }, mine: { en: 'Fill in from my business settings', ms: 'Isi daripada tetapan perniagaan saya', zh: '用公司设置中的资料填写', ta: 'என் வணிக அமைப்புகளிலிருந்து நிரப்பு' },
  slug: { en: 'Name in your address', ms: 'Nama dalam alamat anda', zh: '网址中的名称', ta: 'உங்கள் முகவரியில் பெயர்' }, slugNote: { en: 'Small letters, numbers and dashes, 3 to 40. For example: ali-printing', ms: 'Huruf kecil, nombor dan sengkang, 3 hingga 40. Contoh: ali-printing', zh: '小写字母、数字和连字符，3 至 40 个字符。例如：ali-printing', ta: 'சிறிய எழுத்துகள், எண்கள், கோடுகள், 3 முதல் 40. எ.கா: ali-printing' }, slugChange: { en: 'If you change it, old links and printed QR codes stop working.', ms: 'Jika ditukar, pautan lama dan kod QR yang dicetak tidak lagi berfungsi.', zh: '更改后，旧链接和已印刷的二维码将失效。', ta: 'மாற்றினால் பழைய இணைப்புகளும் அச்சிட்ட QR குறியீடுகளும் வேலை செய்யாது.' },
  link: { en: 'Your shop address', ms: 'Alamat kedai anda', zh: '您的店面网址', ta: 'உங்கள் அங்காடி முகவரி' }, copyLink: { en: 'Copy address', ms: 'Salin alamat', zh: '复制网址', ta: 'முகவரியை நகலெடு' }, copied: { en: 'Address copied.', ms: 'Alamat disalin.', zh: '网址已复制。', ta: 'முகவரி நகலெடுக்கப்பட்டது.' }, qr: { en: 'QR code for your counter, van or name card', ms: 'Kod QR untuk kaunter, van atau kad nama', zh: '可印在柜台、货车或名片上的二维码', ta: 'கவுண்டர், வேன் அல்லது பெயர் அட்டைக்கான QR குறியீடு' }, saveQr: { en: 'Save QR code', ms: 'Simpan kod QR', zh: '保存二维码', ta: 'QR குறியீட்டைச் சேமி' },
  isPhone: { en: 'Phone', ms: 'Telefon', zh: '手机', ta: 'தொலைபேசி' }, isWide: { en: 'Computer', ms: 'Komputer', zh: '电脑', ta: 'கணினி' }, tap: { en: 'Click any part of the page to change it.', ms: 'Klik mana-mana bahagian halaman untuk mengubahnya.', zh: '点击页面任何部分即可修改。', ta: 'மாற்ற பக்கத்தின் எந்தப் பகுதியையும் கிளிக் செய்யவும்.' },
  unfinished: { en: 'One section is not finished. It is open for you.', ms: 'Satu bahagian belum siap. Ia sudah dibuka untuk anda.', zh: '有一个版块未完成，已为您打开。', ta: 'ஒரு பகுதி முடியவில்லை. அது உங்களுக்காகத் திறக்கப்பட்டுள்ளது.' }, slugBad: { en: 'The name in your address needs 3 to 40 letters or numbers.', ms: 'Nama dalam alamat perlu 3 hingga 40 huruf atau nombor.', zh: '网址名称需要 3 至 40 个字母或数字。', ta: 'முகவரிப் பெயருக்கு 3 முதல் 40 எழுத்துகள் தேவை.' },
  days: { en: 'Days', ms: 'Hari', zh: '日期', ta: 'நாட்கள்' },
  time: { en: 'Time', ms: 'Masa', zh: '时间', ta: 'நேரம்' },
  note: { en: 'Note below', ms: 'Nota di bawah', zh: '下方说明', ta: 'கீழே குறிப்பு' },
  daysEg: { en: 'Monday to Friday', ms: 'Isnin hingga Jumaat', zh: '星期一至五', ta: 'திங்கள் முதல் வெள்ளி வரை' },
  timeEg: { en: '9 am to 6 pm', ms: '9 pagi hingga 6 petang', zh: '上午 9 时至下午 6 时', ta: 'காலை 9 முதல் மாலை 6 வரை' },
  addRow: { en: 'Add a row', ms: 'Tambah baris', zh: '添加一行', ta: 'வரி சேர்' },
  who: { en: 'Name of the customer', ms: 'Nama pelanggan', zh: '顾客姓名', ta: 'வாடிக்கையாளரின் பெயர்' },
  saidNote: { en: 'Only what customers really said, and with their permission.', ms: 'Hanya kata-kata sebenar pelanggan, dengan izin mereka.', zh: '只写顾客真实说过的话，并取得他们同意。', ta: 'வாடிக்கையாளர்கள் உண்மையில் சொன்னதை மட்டும், அவர்கள் அனுமதியுடன்.' },
  whichForm: { en: 'Form', ms: 'Borang', zh: '表单', ta: 'படிவம்' },
  noForm: { en: 'You have no form yet. Make one in LARIS Forms.', ms: 'Anda belum ada borang. Buat satu di LARIS Forms.', zh: '您还没有表单，请在 LARIS Forms 中制作。', ta: 'உங்களிடம் படிவம் இல்லை. LARIS Forms இல் உருவாக்கவும்.' },
  toForms: { en: 'Open LARIS Forms', ms: 'Buka LARIS Forms', zh: '打开 LARIS Forms', ta: 'LARIS Forms ஐத் திற' },
  notReady: { en: 'not open yet', ms: 'belum dibuka', zh: '尚未开放', ta: 'இன்னும் திறக்கப்படவில்லை' },
  linkEg: { en: 'https://www.instagram.com/yourshop', ms: 'https://www.instagram.com/kedaianda', zh: 'https://www.instagram.com/yourshop', ta: 'https://www.instagram.com/yourshop' },
  linkNote: { en: 'These sites only:', ms: 'Laman ini sahaja:', zh: '仅限这些网站：', ta: 'இந்தத் தளங்கள் மட்டும்:' },
  page: { en: 'Open a page', ms: 'Buka halaman', zh: '打开页面', ta: 'ஒரு பக்கத்தைத் திற' },
  whichPage: { en: 'Which page', ms: 'Halaman mana', zh: '哪个页面', ta: 'எந்தப் பக்கம்' },
  front: { en: 'Front page', ms: 'Halaman utama', zh: '首页', ta: 'முதல் பக்கம்' },
  column: { en: 'Text {0}', ms: 'Teks {0}', zh: '文字 {0}', ta: 'உரை {0}' },
} satisfies Record<string, Text>

export const NAME: Record<ShopBlock['type'], Text> = {
  products: { en: 'Products', ms: 'Produk', zh: '产品', ta: 'பொருட்கள்' }, image: { en: 'Picture and text', ms: 'Gambar dan teks', zh: '图片与文字', ta: 'படமும் உரையும்' }, gallery: { en: 'Gallery', ms: 'Galeri', zh: '图库', ta: 'படத்தொகுப்பு' }, heading: { en: 'Heading', ms: 'Tajuk', zh: '标题', ta: 'தலைப்பு' }, text: { en: 'Text', ms: 'Teks', zh: '文字', ta: 'உரை' },
  columns: { en: 'Texts side by side', ms: 'Teks sebelah-menyebelah', zh: '并排文字', ta: 'அருகருகே உரைகள்' }, hours: { en: 'Opening hours', ms: 'Waktu operasi', zh: '营业时间', ta: 'திறக்கும் நேரம்' }, reviews: { en: 'What customers say', ms: 'Kata pelanggan', zh: '顾客评价', ta: 'வாடிக்கையாளர் கருத்துகள்' }, form: { en: 'A form of yours', ms: 'Borang anda', zh: '您的表单', ta: 'உங்கள் படிவம்' }, links: { en: 'Your other pages', ms: 'Halaman anda yang lain', zh: '您的其他主页', ta: 'உங்கள் மற்ற பக்கங்கள்' },
  faq: { en: 'Questions and answers', ms: 'Soal jawab', zh: '问答', ta: 'கேள்வி பதில்' }, button: { en: 'Button', ms: 'Butang', zh: '按钮', ta: 'பொத்தான்' }, contact: { en: 'Contact details', ms: 'Butiran hubungan', zh: '联系方式', ta: 'தொடர்பு விவரங்கள்' }, banner: { en: 'Cover picture, here', ms: 'Gambar utama, di sini', zh: '封面图片（放在此处）', ta: 'முகப்புப் படம், இங்கே' },
}
export const GAP: Record<Exclude<Missing, null> | 'contrast' | 'name' | 'address' | 'twice', Text> = {
  text: { en: 'Write the text', ms: 'Tulis teksnya', zh: '请填写文字', ta: 'உரையை எழுதவும்' }, picture: { en: 'Choose a picture', ms: 'Pilih gambar', zh: '请选择图片', ta: 'படத்தைத் தேர்வு செய்யவும்' }, pictures: { en: 'Add at least one picture', ms: 'Tambah sekurang-kurangnya satu gambar', zh: '请至少添加一张图片', ta: 'குறைந்தது ஒரு படம் சேர்க்கவும்' },
  answers: { en: 'Write every question and answer', ms: 'Tulis setiap soalan dan jawapan', zh: '请填写所有问题和回答', ta: 'எல்லாக் கேள்வி பதில்களையும் எழுதவும்' }, phone: { en: 'Add contact details with a phone number', ms: 'Tambah butiran hubungan dengan nombor telefon', zh: '请添加含电话的联系方式', ta: 'தொலைபேசி எண்ணுடன் தொடர்பு விவரங்களைச் சேர்க்கவும்' },
  page: { en: 'Choose the page it opens', ms: 'Pilih halaman yang dibuka', zh: '请选择要打开的页面', ta: 'திறக்க வேண்டிய பக்கத்தைத் தேர்வு செய்யவும்' }, ownForm: { en: 'Choose a form that is published and open', ms: 'Pilih borang yang diterbitkan dan dibuka', zh: '请选择已发布并开放的表单', ta: 'வெளியிடப்பட்டு திறந்துள்ள படிவத்தைத் தேர்வு செய்யவும்' }, rows: { en: 'Fill in or remove the empty rows', ms: 'Isi atau buang baris yang kosong', zh: '请填写或删除空行', ta: 'வெற்று வரிகளை நிரப்பவும் அல்லது நீக்கவும்' },
  links: { en: 'Paste a full https address of one of the sites below', ms: 'Tampal alamat https penuh bagi salah satu laman di bawah', zh: '请粘贴以下网站之一的完整 https 地址', ta: 'கீழுள்ள தளங்களில் ஒன்றின் முழு https முகவரியை ஒட்டவும்' }, contrast: { en: 'Some words would be hard to read in these colours', ms: 'Sesetengah tulisan sukar dibaca dengan warna ini', zh: '这些颜色会使部分文字难以阅读', ta: 'இந்த நிறங்களில் சில சொற்களைப் படிப்பது கடினம்' },
  name: { en: 'Give this page a name', ms: 'Beri nama pada halaman ini', zh: '请为此页面命名', ta: 'இந்தப் பக்கத்திற்குப் பெயரிடவும்' }, address: { en: 'This page needs an address of small letters, numbers and dashes', ms: 'Halaman ini perlukan alamat dengan huruf kecil, nombor dan sengkang', zh: '此页面需要由小写字母、数字和连字符组成的网址', ta: 'இந்தப் பக்கத்திற்குச் சிறிய எழுத்துகள், எண்கள், கோடுகள் கொண்ட முகவரி தேவை' }, twice: { en: 'The cover picture can be on a page only once', ms: 'Gambar utama hanya boleh ada sekali pada satu halaman', zh: '每个页面只能放一次封面图片', ta: 'முகப்புப் படம் ஒரு பக்கத்தில் ஒரு முறை மட்டுமே இருக்கலாம்' },
  form: { en: 'Hidden until you turn on the web enquiry form (Settings, Channels)', ms: 'Tersembunyi sehingga borang pertanyaan web dihidupkan (Tetapan, Saluran)', zh: '开启网页询价表单（设置 > 渠道）后才显示', ta: 'இணைய விசாரணைப் படிவத்தை இயக்கும் வரை மறைந்திருக்கும்' },
}
export const fresh = (type: ShopBlock['type'], c: Contact): ShopBlock => {
  switch (type) {
    case 'products': return { type, title: '', category: null, items: [] }
    case 'image': return { type, picture: '', title: '', text: '', side: 'left' }
    case 'gallery': return { type, title: '', pictures: [] }
    case 'faq': return { type, title: '', items: [{ q: '', a: '' }] }
    case 'button': return { type, text: '', action: 'whatsapp' }
    case 'contact': return { type, ...c }
    case 'columns': return { type, title: '', items: [0, 1, 2].map(() => ({ picture: '', title: '', text: '' })) }
    case 'hours': return { type, title: '', items: [{ days: '', time: '' }], note: '' }
    case 'reviews': return { type, title: '', items: [{ text: '', name: '' }] }
    case 'form': return { type, title: '', form: '' }
    case 'links': return { type, title: '', links: [''] }
    case 'banner': return { type }
    default: return { type, text: '' }
  }
}


// Pictures behind the sign-in are fetched once and kept while the site is open.
const pics = new Map<string, Promise<string>>()
const fetched = (path: string) => { let p = pics.get(path); if (!p) { p = imageUrl(path); p.catch(() => pics.delete(path)); pics.set(path, p) } return p }
export const picPath = (id: string) => `/api/shop/pictures/${id}`
export function Fetched({ path, alt }: { path: string; alt: string }) {
  const [src, setSrc] = useState('')
  useEffect(() => { let live = true; setSrc(''); fetched(path).then(u => live && setSrc(u), () => {}); return () => { live = false } }, [path])
  return src ? <img src={src} alt={alt} /> : <span className="skeleton" role="img" aria-label={alt} />
}

/** Draws the file again at most `side` px wide, as JPEG, until it is under `max` bytes. */
async function shrink(file: File, side: number, max: number): Promise<Blob> {
  const im = await createImageBitmap(file)
  const k = Math.min(1, side / Math.max(im.width, im.height))
  const c = document.createElement('canvas')
  c.width = Math.max(1, Math.round(im.width * k)); c.height = Math.max(1, Math.round(im.height * k))
  const g = c.getContext('2d')!
  g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(im, 0, 0, c.width, c.height)
  for (const q of [0.85, 0.7, 0.55, 0.4]) {
    const b = await new Promise<Blob | null>(ok => c.toBlob(ok, 'image/jpeg', q))
    if (b && b.size <= max) return b
  }
  throw new Error('too big')
}
async function upload(file: File): Promise<string> {
  const small = file.type === 'image/png' && file.size < 1_500_000 ? file : await shrink(file, 1600, 5_000_000)  // a small PNG keeps its transparent parts
  const body = new FormData(); body.append('file', small, 'picture')
  const { id } = await api<{ id: string }>('POST', '/shop/pictures', body)
  pics.set(picPath(id), Promise.resolve(URL.createObjectURL(small)))
  return id
}

export type Change = (part: Partial<SiteDraft>, key?: string) => void
export const Field = ({ label, note, optional, children }: { label: string; note?: string; optional?: boolean; children: React.ReactNode }) =>
  <label className="grid gap-1 text-sm"><span className="font-semibold">{label}{optional && <span className="font-normal text-muted"> ({t(S.optional)})</span>}</span>{children}{note && <span className="text-muted">{note}</span>}</label>
export function Choice<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: readonly T[]; onChange: (v: T) => void }) {
  const id = useId()
  return <div className="studio-choice" role="radiogroup" aria-labelledby={id}><p id={id}>{label}</p><div>{options.map(o => <label key={o}><input type="radio" name={id} checked={value === o} onChange={() => onChange(o)} /><span>{t(S[o as 'grid'])}</span></label>)}</div></div>
}
export const Tick = ({ on, set, children }: { on: boolean; set: (v: boolean) => void; children: React.ReactNode }) => <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 shrink-0 accent-(--accent)" checked={on} onChange={e => set(e.target.checked)} />{children}</label>

function PicButton({ children, many, onFiles }: { children: string; many?: boolean; onFiles: (f: File[]) => Promise<void> }) {
  const toast = useToast()
  const ref = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const take = async (files: File[]) => {
    if (!files.length) return
    setBusy(true)
    try { await onFiles(files) } catch (e) { toast.error(e instanceof Error && 'status' in e ? msg(e) : t(S.badPic)) } finally { setBusy(false); if (ref.current) ref.current.value = '' }
  }
  return <><input ref={ref} type="file" hidden multiple={many} accept="image/png,image/jpeg,image/webp" onChange={e => void take([...(e.target.files ?? [])])} />
    <button type="button" className="btn" aria-disabled={busy || undefined} onClick={() => { if (!busy) ref.current?.click() }}>{busy ? t(S.uploading) : children}</button></>
}

const has = (d: SiteDraft, type: ShopBlock['type']) => [d, ...d.pages].some(p => p.blocks.some(b => b.type === type))

export function LookPane({ data, d, change }: { data: SiteData; d: SiteDraft; change: Change }) {
  const c = d.colors ?? DEFAULT_COLORS, poor = Math.min(contrast(c.text, c.background), contrast(c.accent, c.background)) < LEAST
  const look = (part: Partial<ShopLook>) => change({ look: { ...d.look, ...part } })
  const same = (x: SiteData['designs'][number]) => JSON.stringify([x.colors, x.look]) === JSON.stringify([c, d.look])
  return <>
    <section className="grid gap-2"><h2 className="font-semibold">{t(S.designs)}</h2>
      <div className="studio-designs">{data.designs.map(x => <button key={x.id} type="button" aria-pressed={same(x)} onClick={() => change({ colors: x.colors, look: x.look })}
        style={{ background: x.colors.background, color: x.colors.text, fontFamily: x.look.font === 'classic' ? 'Georgia, serif' : undefined }}>
        <span>{pick(x.name)}</span><i aria-hidden="true" style={{ background: x.colors.accent, borderRadius: { square: 0, soft: 4, round: 9 }[x.look.corners] }} /></button>)}</div></section>
    <section className="grid gap-2"><h2 className="font-semibold">{t(S.own)}</h2>
      <div className="grid grid-cols-3 gap-2">{(['background', 'text', 'accent'] as const).map(k => <label key={k} className="grid gap-1 text-sm">{t(S[k])}<input type="color" className="input h-11 w-full p-1" value={c[k]} onChange={e => change({ colors: { ...c, [k]: e.target.value } }, k)} /></label>)}</div>
      {poor && <div role="alert" className="grid justify-items-start gap-2 text-sm"><p className="text-warn">{t(S.faint)}</p><button type="button" className="btn" onClick={() => change({ colors: { ...c, text: readable(c.text, c.background), accent: readable(c.accent, c.background) } })}>{t(S.fix)}</button></div>}</section>
    <Choice label={t(S.header)} value={d.look.header} options={['left', 'centre', 'cover']} onChange={header => look({ header })} />
    {d.look.header === 'cover' && !d.cover && !data.banner && <p className="text-sm text-muted">{t(S.needCover)}</p>}
    <section className="grid justify-items-start gap-2"><h3 className="text-sm font-semibold">{t(S.coverPic)}</h3>
      {d.cover ? <div className="studio-thumb w-full"><Fetched path={picPath(d.cover)} alt={t(S.coverPic)} /></div> : data.banner && <img src={data.banner} alt={t(S.coverPic)} className="max-h-28 w-full rounded-ui object-cover" />}
      <div className="flex flex-wrap gap-2"><PicButton onFiles={async ([f]) => { const cover = await upload(f); change({ cover, ...(has(d, 'banner') ? {} : { look: { ...d.look, header: 'cover' } }) }) }}>{t(d.cover || data.banner ? S.changePic : S.choosePic)}</PicButton>
        {d.cover && <button type="button" className="btn" onClick={() => change({ cover: null, ...(data.banner ? {} : { look: { ...d.look, header: d.look.header === 'cover' ? 'left' : d.look.header } }) })}>{t(S.remove)}</button>}</div>
      <p className="text-sm text-muted">{t(S.picNote)}</p></section>
    <Field label={t(S.tagline)} optional><input className="input" maxLength={160} value={d.tagline} onChange={e => change({ tagline: e.target.value }, 'tagline')} /></Field>
    <Field label={t(S.notice)} optional note={t(S.noticeEg)}><input className="input" maxLength={200} value={d.notice} onChange={e => change({ notice: e.target.value }, 'notice')} /></Field>
    {data.logo_url ? <Tick on={d.show_logo} set={show_logo => change({ show_logo })}>{t(S.logo)}</Tick> : <p className="text-sm text-muted">{t(S.noLogo)}</p>}
    <Choice label={t(S.layout)} value={d.look.products} options={['grid', 'list', 'large']} onChange={products => look({ products })} />
    <Choice label={t(S.font)} value={d.look.font} options={['modern', 'classic']} onChange={font => look({ font })} />
    <Choice label={t(S.corners)} value={d.look.corners} options={['square', 'soft', 'round']} onChange={corners => look({ corners })} />
    <div><Tick on={d.search} set={search => change({ search })}>{t(S.search)}</Tick><p className="text-sm text-muted">{t(S.searchNote)}</p></div>
  </>
}

const Row = ({ name, remove, children }: { name: string; remove?: () => void; children: React.ReactNode }) => <fieldset className="grid gap-2 rounded-ui border border-hairline p-3"><legend className="px-1 text-sm">{name}</legend>{children}
  {remove && <button type="button" className="btn btn-sm justify-self-start" aria-label={`${t(S.remove)}: ${name}`} onClick={remove}>{t(S.remove)}</button>}</fieldset>
const More = ({ onClick }: { onClick: () => void }) => <button type="button" className="btn justify-self-start" onClick={onClick}>{t(S.addRow)}</button>

export function BlockForm({ b, data, pages, set }: { b: ShopBlock; data: SiteData; pages: { id: string; name: string }[]; set: (b: ShopBlock, key?: string) => void }) {
  const title = (x: ShopBlock & { title: string }) => <Field label={t(S.headline)} optional><input className="input" maxLength={120} value={x.title} onChange={e => set({ ...x, title: e.target.value } as ShopBlock, 'title')} /></Field>
  switch (b.type) {
    case 'heading': return <Field label={t(S.headline)}><input className="input" maxLength={120} value={b.text} onChange={e => set({ ...b, text: e.target.value }, 'text')} /></Field>
    case 'text': return <Field label={t(S.body)}><textarea className="input py-2" rows={6} maxLength={2000} value={b.text} onChange={e => set({ ...b, text: e.target.value }, 'text')} /></Field>
    case 'banner': return null
    case 'image': return <>
      {b.picture && <div className="studio-thumb"><Fetched path={picPath(b.picture)} alt={b.title || t(NAME.image)} /></div>}
      <PicButton onFiles={async ([f]) => set({ ...b, picture: await upload(f) })}>{t(b.picture ? S.changePic : S.choosePic)}</PicButton><p className="text-sm text-muted">{t(S.picNote)}</p>
      {title(b)}<Field label={t(S.body)} optional><textarea className="input py-2" rows={4} maxLength={1000} value={b.text} onChange={e => set({ ...b, text: e.target.value }, 'text')} /></Field>
      <Choice label={t(S.place)} value={b.side} options={['left', 'right', 'full']} onChange={side => set({ ...b, side })} /></>
    case 'gallery': return <>{title(b)}
      {b.pictures.length > 0 && <ul className="studio-thumbs">{b.pictures.map((id, n) => <li key={id + n}><Fetched path={picPath(id)} alt={`${t(NAME.gallery)} ${n + 1}`} /><button type="button" aria-label={`${t(S.remove)} ${n + 1}`} onClick={() => set({ ...b, pictures: spliced(b.pictures, n, 1) })}><Icon name="close" className="size-4" /></button></li>)}</ul>}
      {b.pictures.length < 12 && <PicButton many onFiles={async files => { const ids: string[] = []; try { for (const f of files.slice(0, 12 - b.pictures.length)) ids.push(await upload(f)) } finally { if (ids.length) set({ ...b, pictures: [...b.pictures, ...ids] }) } }}>{t(S.addPics)}</PicButton>}<p className="text-sm text-muted">{t(S.picNote)}</p></>
    case 'faq': return <>{title(b)}{b.items.map((x, n) => <fieldset key={n} className="grid gap-2 rounded-ui border border-hairline p-3"><legend className="px-1 text-sm">{t(S.q)} {n + 1}</legend>
      <input className="input" aria-label={`${t(S.q)} ${n + 1}`} placeholder={t(S.q)} maxLength={200} value={x.q} onChange={e => set({ ...b, items: spliced(b.items, n, 1, { ...x, q: e.target.value }) }, `q${n}`)} />
      <textarea className="input py-2" rows={3} aria-label={`${t(S.a)} ${n + 1}`} placeholder={t(S.a)} maxLength={1000} value={x.a} onChange={e => set({ ...b, items: spliced(b.items, n, 1, { ...x, a: e.target.value }) }, `a${n}`)} />
      {b.items.length > 1 && <button type="button" className="btn btn-sm justify-self-start" onClick={() => set({ ...b, items: spliced(b.items, n, 1) })}>{t(S.remove)}</button>}</fieldset>)}
      {b.items.length < 12 && <button type="button" className="btn justify-self-start" onClick={() => set({ ...b, items: [...b.items, { q: '', a: '' }] })}>{t(S.addQ)}</button>}</>
    case 'button': return <><Field label={t(S.label)}><input className="input" maxLength={60} value={b.text} onChange={e => set({ ...b, text: e.target.value }, 'text')} /></Field>
      <Field label={t(S.goes)}><select className="input" value={b.action} onChange={e => set({ ...b, action: e.target.value as 'enquire', page: null })}>{(['whatsapp', 'enquire', 'products', 'page'] as const).map(a => <option key={a} value={a}>{t(S[a])}</option>)}</select></Field>
      {b.action === 'page' && <Field label={t(S.whichPage)}><select className="input" value={b.page ?? ''} onChange={e => set({ ...b, page: e.target.value || null })}><option value="" /><option value="home">{t(S.front)}</option>{pages.map(p => <option key={p.id} value={p.id}>{p.name || p.id}</option>)}</select></Field>}</>
    case 'contact': return <>{(['phone', 'email', 'address', 'hours'] as const).map(k => <Field key={k} label={t(S[k])} optional>{k === 'address'
      ? <textarea className="input py-2" rows={3} maxLength={300} value={b[k]} onChange={e => set({ ...b, [k]: e.target.value }, k)} />
      : <input className="input" type={k === 'email' ? 'email' : k === 'phone' ? 'tel' : 'text'} maxLength={k === 'phone' ? 30 : 120} value={b[k]} onChange={e => set({ ...b, [k]: e.target.value }, k)} />}</Field>)}
      {Object.values(data.contact).some(Boolean) && <button type="button" className="btn justify-self-start" onClick={() => set({ ...b, ...data.contact, hours: b.hours })}>{t(S.mine)}</button>}</>
    case 'columns': return <>{title(b)}{b.items.map((x, n) => { const put = (part: Partial<typeof x>, key = '') => set({ ...b, items: spliced(b.items, n, 1, { ...x, ...part }) }, key && key + n); return <Row key={n} name={t(S.column).replace('{0}', String(n + 1))} remove={b.items.length > 1 ? () => set({ ...b, items: spliced(b.items, n, 1) }) : undefined}>
      {x.picture && <div className="studio-thumb"><Fetched path={picPath(x.picture)} alt={x.title} /></div>}
      <div className="flex flex-wrap gap-2"><PicButton onFiles={async ([f]) => put({ picture: await upload(f) })}>{t(x.picture ? S.changePic : S.choosePic)}</PicButton>{x.picture && <button type="button" className="btn" onClick={() => put({ picture: '' })}>{t(S.remove)}</button>}</div>
      <input className="input" aria-label={t(S.headline)} placeholder={t(S.headline)} maxLength={80} value={x.title} onChange={e => put({ title: e.target.value }, 't')} />
      <textarea className="input py-2" rows={3} aria-label={t(S.body)} placeholder={t(S.body)} maxLength={400} value={x.text} onChange={e => put({ text: e.target.value }, 'x')} /></Row> })}
      {b.items.length < 4 && <More onClick={() => set({ ...b, items: [...b.items, { picture: '', title: '', text: '' }] })} />}</>
    case 'hours': return <>{title(b)}{b.items.map((x, n) => <Row key={n} name={String(n + 1)} remove={b.items.length > 1 ? () => set({ ...b, items: spliced(b.items, n, 1) }) : undefined}>
      <input className="input" aria-label={t(S.days)} placeholder={t(S.daysEg)} maxLength={60} value={x.days} onChange={e => set({ ...b, items: spliced(b.items, n, 1, { ...x, days: e.target.value }) }, `d${n}`)} />
      <input className="input" aria-label={t(S.time)} placeholder={t(S.timeEg)} maxLength={60} value={x.time} onChange={e => set({ ...b, items: spliced(b.items, n, 1, { ...x, time: e.target.value }) }, `t${n}`)} /></Row>)}
      {b.items.length < 10 && <More onClick={() => set({ ...b, items: [...b.items, { days: '', time: '' }] })} />}
      <Field label={t(S.note)} optional><input className="input" maxLength={300} value={b.note} onChange={e => set({ ...b, note: e.target.value }, 'note')} /></Field></>
    case 'reviews': return <><p className="text-sm text-muted">{t(S.saidNote)}</p>{title(b)}{b.items.map((x, n) => <Row key={n} name={String(n + 1)} remove={b.items.length > 1 ? () => set({ ...b, items: spliced(b.items, n, 1) }) : undefined}>
      <textarea className="input py-2" rows={3} aria-label={t(S.body)} placeholder={t(S.body)} maxLength={500} value={x.text} onChange={e => set({ ...b, items: spliced(b.items, n, 1, { ...x, text: e.target.value }) }, `t${n}`)} />
      <input className="input" aria-label={t(S.who)} placeholder={t(S.who)} maxLength={80} value={x.name} onChange={e => set({ ...b, items: spliced(b.items, n, 1, { ...x, name: e.target.value }) }, `n${n}`)} /></Row>)}
      {b.items.length < 9 && <More onClick={() => set({ ...b, items: [...b.items, { text: '', name: '' }] })} />}</>
    case 'form': return <>{title(b)}{data.forms.length > 0 ? <Field label={t(S.whichForm)}><select className="input" value={b.form} onChange={e => set({ ...b, form: e.target.value })}><option value="" />{data.forms.map(f => <option key={f.id} value={f.id}>{f.title || f.id}{f.ready ? '' : ` (${t(S.notReady)})`}</option>)}</select></Field> : <p className="text-sm">{t(S.noForm)}</p>}
      <a className="btn justify-self-start" href="#/forms">{t(S.toForms)}</a></>
    case 'links': return <>{title(b)}{b.links.map((x, n) => <Row key={n} name={linkName(x) ?? String(n + 1)} remove={b.links.length > 1 ? () => set({ ...b, links: spliced(b.links, n, 1) }) : undefined}>
      <input className="input" type="url" inputMode="url" aria-label={`${t(S.address)} ${n + 1}`} placeholder={t(S.linkEg)} maxLength={300} value={x} onChange={e => set({ ...b, links: spliced(b.links, n, 1, e.target.value.trim()) }, `l${n}`)} /></Row>)}
      {b.links.length < 8 && <More onClick={() => set({ ...b, links: [...b.links, ''] })} />}<p className="text-sm text-muted">{t(S.linkNote)} {LINK_NAMES.join(', ')}.</p></>
    case 'products': {
      const mode = b.items?.length ? 'hand' : b.category ?? ''
      const picked = b.items ?? []
      return <>{title(b)}
        <Field label={t(S.which)}><select className="input" value={mode === 'hand' ? '\u0000hand' : mode} onChange={e => set(e.target.value === '\u0000hand' ? { ...b, category: null, items: blockItems(data.products, b).slice(0, 4).map(x => x.id) } : { ...b, category: e.target.value || null, items: [] })}>
          <option value="">{t(S.all)}</option>{[...new Set([...data.categories, ...(b.category ? [b.category] : [])])].map(c => <option key={c}>{c}</option>)}{data.products.length > 0 && <option value={'\u0000hand'}>{t(S.hand)}</option>}</select></Field>
        {mode === 'hand' && <fieldset className="studio-pick"><legend className="text-sm text-muted">{picked.length} {t(S.chosen)}</legend>{data.products.map(x => <Tick key={x.id} on={picked.includes(x.id)} set={on => { const items = on ? [...picked, x.id].slice(0, 24) : picked.filter(id => id !== x.id); if (items.length) set({ ...b, items }) }}>{x.description}</Tick>)}</fieldset>}</>
    }
  }
}
