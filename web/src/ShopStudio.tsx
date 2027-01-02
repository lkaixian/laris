import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { api, imageUrl } from './api'
import { Icon } from './icons'
import { pick, t, useLang } from './i18n'
import type { Text } from './i18n'
import { blockItems, canReach, cleanSlug, contrast, DEFAULT_COLORS, inLanguage, LEAST, missing, moved, readable, slugOk, spliced, stopsSave } from './shopLogic'
import type { Missing, ShopBlock, ShopColors, ShopItem, ShopLook } from './shopLogic'
import { ShopView } from './ShopView'
import type { ShopImg, ShopPageData } from './ShopView'
import { useToast } from './Toast'
import { ShopSite } from './ShopSite'
import { Async, msg, PageHeader, useFetch } from './ui'

// The owner's storefront editor: choose a look, put sections in order, see the real page beside it. Only data is sent; the server checks it again.
type Contact = { phone: string; email: string; address: string; hours: string }
type Words = { en: string; ms: string; zh?: string; ta?: string }
export interface ShopData {
  enabled: boolean; path: string | null; items: number; web_form: boolean; slug: string | null; banner: string | null; categories: string[]
  business: string; logo_url: string | null; qr: string | null; contact: Contact
  page: { show_logo: boolean; colors: ShopColors | null; blocks: ShopBlock[]; tagline: string; notice: string; search: boolean; look: ShopLook }
  designs: { id: string; name: Words; colors: ShopColors; look: ShopLook }[]; templates: { id: string; name: Words; blocks: unknown[] }[]
  products: (Omit<ShopItem, 'picture'> & { image: string | null })[]
}
interface Draft { slug: string; show_logo: boolean; colors: ShopColors; look: ShopLook; tagline: string; notice: string; search: boolean; blocks: ShopBlock[]; banner: string | null }

const S = {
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
} satisfies Record<string, Text>

const NAME: Record<ShopBlock['type'], Text> = {
  products: { en: 'Products', ms: 'Produk', zh: '产品', ta: 'பொருட்கள்' }, image: { en: 'Picture and text', ms: 'Gambar dan teks', zh: '图片与文字', ta: 'படமும் உரையும்' }, gallery: { en: 'Gallery', ms: 'Galeri', zh: '图库', ta: 'படத்தொகுப்பு' }, heading: { en: 'Heading', ms: 'Tajuk', zh: '标题', ta: 'தலைப்பு' }, text: { en: 'Text', ms: 'Teks', zh: '文字', ta: 'உரை' },
  faq: { en: 'Questions and answers', ms: 'Soal jawab', zh: '问答', ta: 'கேள்வி பதில்' }, button: { en: 'Button', ms: 'Butang', zh: '按钮', ta: 'பொத்தான்' }, contact: { en: 'Contact details', ms: 'Butiran hubungan', zh: '联系方式', ta: 'தொடர்பு விவரங்கள்' }, banner: { en: 'Cover picture, here', ms: 'Gambar utama, di sini', zh: '封面图片（放在此处）', ta: 'முகப்புப் படம், இங்கே' },
}
const GAP: Record<Exclude<Missing, null>, Text> = {
  text: { en: 'Write the text', ms: 'Tulis teksnya', zh: '请填写文字', ta: 'உரையை எழுதவும்' }, picture: { en: 'Choose a picture', ms: 'Pilih gambar', zh: '请选择图片', ta: 'படத்தைத் தேர்வு செய்யவும்' }, pictures: { en: 'Add at least one picture', ms: 'Tambah sekurang-kurangnya satu gambar', zh: '请至少添加一张图片', ta: 'குறைந்தது ஒரு படம் சேர்க்கவும்' },
  answers: { en: 'Write every question and answer', ms: 'Tulis setiap soalan dan jawapan', zh: '请填写所有问题和回答', ta: 'எல்லாக் கேள்வி பதில்களையும் எழுதவும்' }, phone: { en: 'Add contact details with a phone number', ms: 'Tambah butiran hubungan dengan nombor telefon', zh: '请添加含电话的联系方式', ta: 'தொலைபேசி எண்ணுடன் தொடர்பு விவரங்களைச் சேர்க்கவும்' },
  form: { en: 'Hidden until you turn on the web enquiry form (Settings, Channels)', ms: 'Tersembunyi sehingga borang pertanyaan web dihidupkan (Tetapan, Saluran)', zh: '开启网页询价表单（设置 > 渠道）后才显示', ta: 'இணைய விசாரணைப் படிவத்தை இயக்கும் வரை மறைந்திருக்கும்' },
}
const fresh = (type: ShopBlock['type'], c: Contact): ShopBlock => {
  switch (type) {
    case 'products': return { type, title: '', category: null, items: [] }
    case 'image': return { type, picture: '', title: '', text: '', side: 'left' }
    case 'gallery': return { type, title: '', pictures: [] }
    case 'faq': return { type, title: '', items: [{ q: '', a: '' }] }
    case 'button': return { type, text: '', action: 'whatsapp' }
    case 'contact': return { type, ...c }
    case 'banner': return { type }
    default: return { type, text: '' }
  }
}

const draftOf = (d: ShopData): Draft => ({ slug: d.slug ?? '', show_logo: d.page.show_logo, colors: d.page.colors ?? DEFAULT_COLORS, look: d.page.look, tagline: d.page.tagline, notice: d.page.notice, search: d.page.search, blocks: d.page.blocks, banner: d.banner })

// Pictures behind the sign-in are fetched once and kept while the site is open.
const pics = new Map<string, Promise<string>>()
const fetched = (path: string) => { let p = pics.get(path); if (!p) { p = imageUrl(path); p.catch(() => pics.delete(path)); pics.set(path, p) } return p }
const picPath = (id: string) => `/api/shop/pictures/${id}`
function Fetched({ path, alt }: { path: string; alt: string }) {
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
const asUrl = (b: Blob) => new Promise<string>((ok, no) => { const r = new FileReader(); r.onload = () => ok(String(r.result)); r.onerror = no; r.readAsDataURL(b) })
async function upload(file: File): Promise<string> {
  const small = file.type === 'image/png' && file.size < 1_500_000 ? file : await shrink(file, 1600, 5_000_000)  // a small PNG keeps its transparent parts
  const body = new FormData(); body.append('file', small, 'picture')
  const { id } = await api<{ id: string }>('POST', '/shop/pictures', body)
  pics.set(picPath(id), Promise.resolve(URL.createObjectURL(small)))
  return id
}

let kept: { business: string; draft: Draft } | null = null  // unsaved work survives a visit to another page of the app

export default function ShopStudio() {
  useLang()
  const s = useFetch<ShopData>('/shop')
  return <><PageHeader title={t(S.title)} description={t(S.lead)} /><Async s={s} rows={6}>{s.data && <Studio key={s.data.business} first={s.data} />}</Async><ShopSite /></>
}

type Pane = 'look' | 'content' | 'share' | 'preview'
function Studio({ first }: { first: ShopData }) {
  const toast = useToast()
  const [data, setData] = useState(first)
  const held = kept?.business === first.business ? kept.draft : null
  const [d, setD] = useState<Draft>(() => held ?? draftOf(first))
  const [past, setPast] = useState<Draft[]>([])
  const last = useRef({ key: '', at: 0 })
  const [pane, setPane] = useState<Pane>('look')
  const [sel, setSel] = useState<number | null>(null)
  const [wide, setWide] = useState(() => matchMedia('(min-width: 64rem)').matches)
  const [busy, setBusy] = useState(false)
  const saved = useMemo(() => JSON.stringify(draftOf(data)), [data])
  const dirty = JSON.stringify(d) !== saved
  const poor = Math.min(contrast(d.colors.text, d.colors.background), contrast(d.colors.accent, d.colors.background)) < LEAST

  useEffect(() => { if (held) toast.info(t(S.back)) }, [])  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    kept = dirty ? { business: first.business, draft: d } : null
    if (!dirty) return
    const ask = (e: BeforeUnloadEvent) => e.preventDefault()
    addEventListener('beforeunload', ask)
    return () => removeEventListener('beforeunload', ask)
  }, [d, dirty, first.business])

  /** Typing in one box is one undo step, not one for each letter. */
  const change = (part: Partial<Draft>, key = '') => {
    const now = Date.now()
    if (!key || last.current.key !== key || now - last.current.at > 1500) setPast(p => [...p.slice(-49), d])
    last.current = { key, at: now }
    setD(x => ({ ...x, ...part }))
  }
  const undo = () => { const p = past.at(-1); if (!p) return; last.current = { key: '', at: 0 }; setPast(past.slice(0, -1)); setD(p); setSel(null) }
  const has = { banner: !!d.banner, form: data.web_form }
  const save = async () => {
    const bad = d.blocks.findIndex(b => stopsSave(missing(b, d.blocks, has)))
    if (bad >= 0) { setPane('content'); setSel(bad); return toast.error(t(S.unfinished)) }
    if (!slugOk(d.slug)) { setPane('share'); return toast.error(t(S.slugBad)) }
    if (poor) { setPane('look'); return toast.error(t(S.faint)) }
    setBusy(true)
    const { banner, slug, ...page } = d
    try {
      const out = await api<ShopData>('PUT', '/settings/shop-page', { ...page, slug: slug || null, ...(banner === data.banner ? {} : { banner }) })
      setData(out); setD(draftOf(out)); toast(t(S.saved))
    } catch (e) { toast.error(msg(e)) } finally { setBusy(false) }
  }
  const turn = async () => {
    try { const out = await api<ShopData>('PUT', '/settings/shop', { enabled: !data.enabled }); setData(x => ({ ...x, enabled: out.enabled, path: out.path, qr: out.qr })) } catch (e) { toast.error(msg(e)) }
  }

  const formOn = async () => {
    try { await api('PUT', '/settings/web-form', { enabled: true }); setData(x => ({ ...x, web_form: true })) } catch (e) { toast.error(msg(e)) }
  }
  const addContact = () => {  // into the draft, and shown: the owner sees what becomes public before saving
    const at = d.blocks.findIndex(b => b.type === 'contact')
    if (at >= 0) return select(at)
    const blocks = [...(d.blocks.length ? d.blocks : [fresh('products', data.contact)]), fresh('contact', data.contact)]
    change({ blocks }); select(blocks.length - 1)
  }

  const page: ShopPageData = {
    business: data.business, logo_url: d.show_logo ? data.logo_url : null, banner: d.banner, enquiry_url: data.web_form ? '#' : null, colors: poor ? { ...d.colors, text: readable(d.colors.text, d.colors.background), accent: readable(d.colors.accent, d.colors.background) } : d.colors,
    look: d.look, tagline: d.tagline, notice: d.notice, search: d.search, items: data.products.map(x => ({ ...x, picture: !!x.image })),
    blocks: d.blocks.map(b => b.type === 'heading' || b.type === 'text' ? { ...b, text: b.text || `[${t(GAP.text)}]` } : b.type === 'faq' ? { ...b, items: b.items.map(x => ({ q: x.q || `[${t(S.q)}]`, a: x.a })) } : b.type === 'gallery' && !b.pictures.length ? { ...b, pictures: [''] } : b),
  }
  const Img: ShopImg = ({ kind, id, alt }) => {
    const path = kind === 'picture' ? id && picPath(id) : data.products.find(x => x.id === id)?.image
    return path ? <Fetched path={path} alt={alt} /> : <span className="shop-empty">{t(GAP.picture)}</span>
  }
  const select = (i: number | null) => { setSel(i); setPane(i === null ? 'look' : 'content') }  // the top of the page is part of its look
  return (
    <div className="studio">
      <div className="studio-bar">
        <p role="status">{dirty ? t(S.dirty) : t(S.clean)}</p>
        <div className="flex flex-wrap gap-2">
          <button type="button" className="btn" disabled={!past.length} onClick={undo}>{t(S.undo)}</button>
          {data.enabled && data.path && <a className="btn studio-wide" href={data.path} target="_blank" rel="noreferrer">{t(S.open)}</a>}
          <button type="button" className="btn btn-primary" aria-disabled={busy || !dirty || undefined} onClick={() => { if (!busy && dirty) void save() }}>{t(busy ? S.saving : S.save)}</button>
        </div>
      </div>
      <div className="studio-side" data-pane={pane}>
        <div className="studio-tabs" role="tablist" aria-label={t(S.title)}>{(['look', 'content', 'share', 'preview'] as const).map(p =>
          <button key={p} id={`st-${p}`} type="button" role="tab" aria-selected={pane === p} aria-controls="studio-panel" tabIndex={pane === p ? 0 : -1} className={p === 'preview' ? 'studio-narrow' : undefined} onClick={() => setPane(p)}
            onKeyDown={e => { const step = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0; if (!step) return; const all = [...e.currentTarget.parentElement!.children].filter(x => (x as HTMLElement).offsetParent) as HTMLElement[]; const n = all[(all.indexOf(e.currentTarget) + step + all.length) % all.length]; n.focus(); n.click() }}>{t(S[p])}</button>)}</div>
        {pane !== 'preview' && <div id="studio-panel" role="tabpanel" aria-labelledby={`st-${pane}`} className="studio-panel">
          {pane === 'look' && <LookPane data={data} d={d} change={change} poor={poor} />}
          {pane === 'content' && <ContentPane data={data} d={d} change={change} sel={sel} setSel={setSel} has={has} />}
          {pane === 'share' && <SharePane data={data} d={d} change={change} turn={turn} formOn={formOn} addContact={addContact} />}
        </div>}
      </div>
      <Preview wide={wide} setWide={setWide} shown={pane === 'preview'} at={pane === 'content' ? sel : null}><ShopView d={page} Img={Img} edit={{ selected: pane === 'content' ? sel : null, select }} /></Preview>
    </div>
  )
}

/** The page at a phone's or a computer's real width, made smaller to fit. */
function Preview({ wide, setWide, shown, at, children }: { at: number | null; wide: boolean; setWide: (v: boolean) => void; shown: boolean; children: React.ReactNode }) {
  const box = useRef<HTMLDivElement>(null)
  const [room, setRoom] = useState(800)
  useEffect(() => { const o = new ResizeObserver(([e]) => { if (e.contentRect.width) setRoom(e.contentRect.width) }); if (box.current) o.observe(box.current); return () => o.disconnect() }, [])
  // the part being edited comes into view inside the frame; the rest of the screen stays where it is
  useEffect(() => {
    const frame = box.current, part = at === null ? null : frame?.querySelector(`[data-block="${at}"]`)
    if (!frame || !part) return
    const [f, p] = [frame.getBoundingClientRect(), part.getBoundingClientRect()]
    if (p.top < f.top || p.top > f.bottom - 80) frame.scrollTop += p.top - f.top - 60
  }, [at, wide])
  const width = wide ? 1120 : 390
  return (
    <section className="studio-view" data-shown={shown || undefined} aria-label={t(S.preview)}>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2"><p className="text-sm">{t(S.tap)}</p>
        <div className="seg" role="group" aria-label={t(S.preview)}>{([[false, S.isPhone], [true, S.isWide]] as const).map(([v, name]) => <button key={String(v)} type="button" className={`seg-btn ${wide === v ? 'on' : ''}`} aria-pressed={wide === v} onClick={() => setWide(v)}>{t(name)}</button>)}</div></div>
      <div ref={box} className="studio-frame" style={{ maxWidth: width + 20 }}><div style={{ width, zoom: Math.min(1, room / width) }}>{children}</div></div>
    </section>
  )
}

type Change = (part: Partial<Draft>, key?: string) => void
const Field = ({ label, note, optional, children }: { label: string; note?: string; optional?: boolean; children: React.ReactNode }) =>
  <label className="grid gap-1 text-sm"><span className="font-semibold">{label}{optional && <span className="font-normal text-muted"> ({t(S.optional)})</span>}</span>{children}{note && <span className="text-muted">{note}</span>}</label>
function Choice<T extends string>({ label, value, options, onChange }: { label: string; value: T; options: readonly T[]; onChange: (v: T) => void }) {
  const id = useId()
  return <div className="studio-choice" role="radiogroup" aria-labelledby={id}><p id={id}>{label}</p><div>{options.map(o => <label key={o}><input type="radio" name={id} checked={value === o} onChange={() => onChange(o)} /><span>{t(S[o as 'grid'])}</span></label>)}</div></div>
}
const Tick = ({ on, set, children }: { on: boolean; set: (v: boolean) => void; children: React.ReactNode }) => <label className="flex min-h-11 items-center gap-2 text-sm"><input type="checkbox" className="size-5 shrink-0 accent-(--accent)" checked={on} onChange={e => set(e.target.checked)} />{children}</label>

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

function LookPane({ data, d, change, poor }: { data: ShopData; d: Draft; change: Change; poor: boolean }) {
  const look = (part: Partial<ShopLook>) => change({ look: { ...d.look, ...part } })
  const same = (x: ShopData['designs'][number]) => JSON.stringify([x.colors, x.look]) === JSON.stringify([d.colors, d.look])
  return <>
    <section className="grid gap-2"><h2 className="font-semibold">{t(S.designs)}</h2>
      <div className="studio-designs">{data.designs.map(x => <button key={x.id} type="button" aria-pressed={same(x)} onClick={() => change({ colors: x.colors, look: x.look })}
        style={{ background: x.colors.background, color: x.colors.text, fontFamily: x.look.font === 'classic' ? 'Georgia, serif' : undefined }}>
        <span>{pick(x.name)}</span><i aria-hidden="true" style={{ background: x.colors.accent, borderRadius: { square: 0, soft: 4, round: 9 }[x.look.corners] }} /></button>)}</div></section>
    <section className="grid gap-2"><h2 className="font-semibold">{t(S.own)}</h2>
      <div className="grid grid-cols-3 gap-2">{(['background', 'text', 'accent'] as const).map(k => <label key={k} className="grid gap-1 text-sm">{t(S[k])}<input type="color" className="input h-11 w-full p-1" value={d.colors[k]} onChange={e => change({ colors: { ...d.colors, [k]: e.target.value } }, k)} /></label>)}</div>
      {poor && <div role="alert" className="grid justify-items-start gap-2 text-sm"><p className="text-warn">{t(S.faint)}</p><button type="button" className="btn" onClick={() => change({ colors: { ...d.colors, text: readable(d.colors.text, d.colors.background), accent: readable(d.colors.accent, d.colors.background) } })}>{t(S.fix)}</button></div>}</section>
    <Choice label={t(S.header)} value={d.look.header} options={['left', 'centre', 'cover']} onChange={header => look({ header })} />
    {d.look.header === 'cover' && !d.banner && <p className="text-sm text-muted">{t(S.needCover)}</p>}
    <section className="grid justify-items-start gap-2"><h3 className="text-sm font-semibold">{t(S.coverPic)}</h3>
      {d.banner && <img src={d.banner} alt={t(S.coverPic)} className="max-h-28 w-full rounded-ui object-cover" />}
      <div className="flex flex-wrap gap-2"><PicButton onFiles={async ([f]) => { const banner = await asUrl(await shrink(f, 1800, 480_000)); change({ banner, ...(d.blocks.some(b => b.type === 'banner') ? {} : { look: { ...d.look, header: 'cover' } }) }) }}>{t(d.banner ? S.changePic : S.choosePic)}</PicButton>
        {d.banner && <button type="button" className="btn" onClick={() => change({ banner: null, blocks: d.blocks.filter(b => b.type !== 'banner'), look: { ...d.look, header: d.look.header === 'cover' ? 'left' : d.look.header } })}>{t(S.remove)}</button>}</div>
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

function ContentPane({ data, d, change, sel, setSel, has }: { data: ShopData; d: Draft; change: Change; sel: number | null; setSel: (i: number | null) => void; has: { banner: boolean; form: boolean } }) {
  const list = useRef<HTMLOListElement>(null)
  const [drag, setDrag] = useState<number | null>(null)
  useEffect(() => { if (sel !== null) list.current?.children[sel]?.scrollIntoView({ block: 'nearest' }) }, [sel])
  const { blocks } = d
  const set = (i: number, b: ShopBlock, key = '') => change({ blocks: blocks.map((x, j) => (j === i ? b : x)) }, key && `${i}${key}`)
  const move = (from: number, to: number) => { change({ blocks: moved(blocks, from, to) }); setSel(sel === from ? to : null) }
  const summary = (b: ShopBlock) => 'text' in b && b.text ? b.text : 'title' in b && b.title ? b.title : b.type === 'contact' ? b.phone || b.email : ''
  const starters = <div className="grid gap-2"><h2 className="font-semibold">{t(S.start)}</h2>
    {data.templates.map(x => <button key={x.id} type="button" className="btn justify-start text-left" onClick={() => { change({ blocks: inLanguage(x.blocks, w => t(w)) as ShopBlock[] }); setSel(null) }}>{pick(x.name)}</button>)}
    {blocks.length > 0 && <p className="text-sm text-muted">{t(S.startNote)}</p>}</div>
  return <>
    {!data.products.length && <div className="grid justify-items-start gap-2 text-sm"><p>{t(S.noProducts)}</p><a className="btn" href="#/catalog">{t(S.toProducts)}</a></div>}
    {!blocks.length && <>{starters}<p className="text-sm text-muted">{t(S.empty)}</p></>}
    {blocks.length > 0 && <ol ref={list} className="studio-list">{blocks.map((b, i) => {
      const gap = missing(b, blocks, has)
      return <li key={i} data-on={sel === i || undefined} data-drag={drag === i || undefined} onDragOver={e => { if (drag !== null) e.preventDefault() }} onDrop={() => { if (drag !== null && drag !== i) move(drag, i); setDrag(null) }}>
        <button type="button" className="studio-row" aria-expanded={sel === i} draggable onDragStart={() => setDrag(i)} onDragEnd={() => setDrag(null)} onClick={() => setSel(sel === i ? null : i)}>
          <b>{t(NAME[b.type])}</b>{gap ? <span className="text-warn">{t(GAP[gap])}</span> : <span className="text-muted">{summary(b)}</span>}</button>
        {sel === i && <div className="studio-edit">
          <BlockForm b={b} data={data} set={(x, key) => set(i, x, key)} />
          <div className="flex flex-wrap gap-2 border-t border-hairline pt-3">
            <button type="button" className="btn btn-sm" disabled={i === 0} onClick={() => move(i, i - 1)}>{t(S.up)}</button>
            <button type="button" className="btn btn-sm" disabled={i === blocks.length - 1} onClick={() => move(i, i + 1)}>{t(S.down)}</button>
            {b.type !== 'banner' && b.type !== 'contact' && <button type="button" className="btn btn-sm" disabled={blocks.length >= 20} onClick={() => { change({ blocks: spliced(blocks, i + 1, 0, b) }); setSel(i + 1) }}>{t(S.copy)}</button>}
            <button type="button" className="btn btn-sm btn-danger" onClick={() => { change({ blocks: spliced(blocks, i, 1) }); setSel(null) }}>{t(S.remove)}</button></div>
        </div>}
      </li>
    })}</ol>}
    <section className="grid gap-2"><h2 className="font-semibold">{t(S.add)}</h2>
      <div className="grid grid-cols-2 gap-2">{(Object.keys(NAME) as ShopBlock['type'][]).filter(x => x !== 'banner' || (d.banner && d.look.header !== 'cover')).map(type =>
        <button key={type} type="button" className="btn justify-start text-left" disabled={blocks.length >= 20 || ((type === 'banner' || type === 'contact') && blocks.some(b => b.type === type))}
          onClick={() => { change({ blocks: [...blocks, fresh(type, data.contact)] }); setSel(blocks.length) }}><Icon name="plus" className="size-4 shrink-0" />{t(NAME[type])}</button>)}</div></section>
    {blocks.length > 0 && <details><summary className="min-h-11 cursor-pointer py-2 text-sm font-semibold">{t(S.start)}</summary>{starters}</details>}
  </>
}

function BlockForm({ b, data, set }: { b: ShopBlock; data: ShopData; set: (b: ShopBlock, key?: string) => void }) {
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
      <Field label={t(S.goes)}><select className="input" value={b.action} onChange={e => set({ ...b, action: e.target.value as 'enquire' })}>{(['whatsapp', 'enquire', 'products'] as const).map(a => <option key={a} value={a}>{t(S[a])}</option>)}</select></Field></>
    case 'contact': return <>{(['phone', 'email', 'address', 'hours'] as const).map(k => <Field key={k} label={t(S[k])} optional>{k === 'address'
      ? <textarea className="input py-2" rows={3} maxLength={300} value={b[k]} onChange={e => set({ ...b, [k]: e.target.value }, k)} />
      : <input className="input" type={k === 'email' ? 'email' : k === 'phone' ? 'tel' : 'text'} maxLength={k === 'phone' ? 30 : 120} value={b[k]} onChange={e => set({ ...b, [k]: e.target.value }, k)} />}</Field>)}
      {Object.values(data.contact).some(Boolean) && <button type="button" className="btn justify-self-start" onClick={() => set({ ...b, ...data.contact, hours: b.hours })}>{t(S.mine)}</button>}</>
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

function SharePane({ data, d, change, turn, formOn, addContact }: { data: ShopData; d: Draft; change: Change; turn: () => Promise<void>; formOn: () => Promise<void>; addContact: () => void }) {
  const toast = useToast()
  const link = data.path ? location.origin + data.path : ''
  return <>
    <section className="grid justify-items-start gap-2"><p className="font-semibold">{t(data.enabled ? S.isOn : S.isOff)}</p><button type="button" className={data.enabled ? 'btn' : 'btn btn-primary'} onClick={() => void turn()}>{t(data.enabled ? S.turnOff : S.turnOn)}</button></section>
    {!canReach(data.web_form, d.blocks) && <section role="status" className="grid justify-items-start gap-2 text-sm"><p className="text-warn">{t(S.unreach)}</p>
      <div className="flex flex-wrap gap-2"><button type="button" className="btn" onClick={addContact}>{t(S.addContact)}</button><button type="button" className="btn" onClick={() => void formOn()}>{t(S.formOn)}</button></div></section>}
    <Field label={t(S.slug)} note={t(S.slugNote)}><input className="input" value={d.slug} aria-invalid={!slugOk(d.slug) || undefined} autoCapitalize="none" spellCheck={false} onChange={e => change({ slug: cleanSlug(e.target.value) }, 'slug')} /></Field>
    {data.slug && d.slug !== data.slug && <p role="status" className="text-sm text-warn">{t(S.slugChange)}</p>}
    {link && <section className="grid justify-items-start gap-2"><Field label={t(S.link)}><input className="input" readOnly value={link} onFocus={e => e.target.select()} /></Field>
      <button type="button" className="btn" onClick={() => void navigator.clipboard.writeText(link).then(() => toast(t(S.copied)), () => {})}>{t(S.copyLink)}</button><a className="btn" href={link} target="_blank" rel="noreferrer">{t(S.open)}</a></section>}
    {data.qr && <section className="grid justify-items-start gap-2"><h2 className="text-sm font-semibold">{t(S.qr)}</h2><img className="size-44 bg-white p-2" alt={t(S.qr)} src={`data:image/svg+xml,${encodeURIComponent(data.qr)}`} />
      <a className="btn" download="shop-qr.svg" href={`data:image/svg+xml,${encodeURIComponent(data.qr)}`}>{t(S.saveQr)}</a></section>}
  </>
}
