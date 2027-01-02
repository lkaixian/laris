import type { Text } from './i18n'

// The words LARIS fills in on a business's own shop website. The same list as WORDS and PRODUCT in src/api/shop_site.py (tests/test_shop_site.py compares them).
const x = (en: string, ms: string, zh: string, ta: string): Text => ({ en, ms, zh, ta })
export const SHOP_WORDS: [string, Text][] = [
  ['shop.name', x('Your business name', 'Nama perniagaan anda', '您的店名', 'உங்கள் வணிகப் பெயர்')],
  ['shop.tagline', x('The line under the name, from Online shop', 'Baris di bawah nama, daripada Kedai dalam talian', '店名下方的一句话（来自网上店面）', 'பெயருக்குக் கீழுள்ள வரி, ஆன்லைன் கடையிலிருந்து')],
  ['shop.notice', x('The notice, from Online shop', 'Notis, daripada Kedai dalam talian', '公告（来自网上店面）', 'அறிவிப்பு, ஆன்லைன் கடையிலிருந்து')],
  ['shop.phone', x('Phone', 'Telefon', '电话', 'தொலைபேசி')],
  ['shop.whatsapp', x('A link that opens WhatsApp to you', 'Pautan yang membuka WhatsApp kepada anda', '打开 WhatsApp 联系您的链接', 'உங்களுக்கான WhatsApp ஐத் திறக்கும் இணைப்பு')],
  ['shop.email', x('Email', 'E-mel', '电子邮件', 'மின்னஞ்சல்')],
  ['shop.address', x('Address', 'Alamat', '地址', 'முகவரி')],
  ['shop.hours', x('Opening hours, from the contact section of Online shop', 'Waktu operasi, daripada bahagian hubungan Kedai dalam talian', '营业时间（来自网上店面的联系版块）', 'திறக்கும் நேரம், ஆன்லைன் கடையின் தொடர்புப் பகுதியிலிருந்து')],
  ['shop.logo', x('Your logo, for the src of a picture', 'Logo anda, untuk src gambar', '您的标志，用于图片的 src', 'உங்கள் சின்னம், படத்தின் src க்கு')],
  ['shop.enquiry', x('A link to your enquiry form', 'Pautan ke borang pertanyaan anda', '询价表单的链接', 'உங்கள் விசாரணைப் படிவத்துக்கான இணைப்பு')],
  ['product.name', x('Product name', 'Nama produk', '产品名称', 'பொருளின் பெயர்')],
  ['product.category', x('Product category', 'Kategori produk', '产品类别', 'பொருள் வகை')],
  ['product.sizes', x('Sizes, with commas', 'Saiz, dengan koma', '尺寸，用逗号分隔', 'அளவுகள், காற்புள்ளியுடன்')],
  ['product.image', x('The picture, for the src of a picture', 'Gambar produk, untuk src gambar', '产品图片，用于图片的 src', 'பொருளின் படம், src க்கு')],
  ['product.enquiry', x('A link to your enquiry form about this product', 'Pautan ke borang pertanyaan tentang produk ini', '就此产品询价的链接', 'இப்பொருள் பற்றிய விசாரணைப் படிவ இணைப்பு')],
]
