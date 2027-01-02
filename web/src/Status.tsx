import { useEffect, useRef, useState } from 'react'
import { api } from './api'
import { Async, PageHeader, useFetch } from './ui'
import { Icon } from './icons'
import { getLang, t, useLang } from './i18n'
import type { Text } from './i18n'

export type Level = 'ok' | 'info' | 'warn' | 'critical'
export interface HealthItem { level: Exclude<Level, 'ok'>; code: string; message: string; fix: string }
export type SvcState = 'ok' | 'set' | 'warn' | 'down' | 'off'
export interface Service { key: string; state: SvcState; by?: string; why?: string; ms?: number }
export interface Health { level: Level; items: HealthItem[]; services?: Service[]; checked_at?: string }

// Server health text, translated here by code ([message, fix]; {n} = the first number in the server message, {v} = the setting names in a "Set ... in Secrets" fix).
// English and any unknown code show the server's own text. demo_mode and licence_expiring read differently per level, so those are keyed code:level.
const H: Record<string, [Omit<Text, 'en'>, Omit<Text, 'en'>]> = {
  backup_stale: [
    { ms: 'Tiada sandaran pangkalan data dalam 36 jam lepas.', zh: '最近 36 小时内没有数据库备份。', ta: 'கடந்த 36 மணி நேரத்தில் தரவுத்தள காப்புப்பிரதி இல்லை.' },
    { ms: 'Semak bahawa perkhidmatan sandaran berjalan (docker compose logs backup).', zh: '请检查备份服务是否在运行（docker compose logs backup）。', ta: 'காப்புப்பிரதி சேவை இயங்குகிறதா எனச் சரிபார்க்கவும் (docker compose logs backup).' }],
  backup_failed: [
    { ms: 'Larian sandaran terakhir gagal.', zh: '最近一次备份运行失败。', ta: 'கடைசி காப்புப்பிரதி இயக்கம் தோல்வியடைந்தது.' },
    { ms: 'Baca docker compose logs backup, kemudian lihat docs/backups.md.', zh: '查看 docker compose logs backup，然后参阅 docs/backups.md。', ta: 'docker compose logs backup ஐப் படித்து, பின்னர் docs/backups.md ஐப் பார்க்கவும்.' }],
  backup_offsite_off: [
    { ms: 'Sandaran kekal pada mesin ini sahaja.', zh: '备份只保存在这台机器上。', ta: 'காப்புப்பிரதிகள் இந்த இயந்திரத்தில் மட்டுமே இருக்கும்.' },
    { ms: 'Tetapkan BACKUP_REMOTE dan kunci penyulitan untuk perkhidmatan sandaran (docs/backups.md).', zh: '为备份服务设置 BACKUP_REMOTE 和加密密钥（docs/backups.md）。', ta: 'காப்புப்பிரதி சேவைக்கு BACKUP_REMOTE மற்றும் குறியாக்கச் சாவியை அமைக்கவும் (docs/backups.md).' }],
  backup_offsite_old: [
    { ms: 'Sandaran luar tapak yang terbaharu lebih 30 jam lamanya.', zh: '最新的异地备份已超过 30 小时。', ta: 'தளத்திற்கு வெளியே உள்ள சமீபத்திய காப்புப்பிரதி 30 மணி நேரத்திற்கு மேல் பழையது.' },
    { ms: 'Semak log perkhidmatan sandaran dan kelayakan baldi.', zh: '请检查备份服务日志和存储桶凭据。', ta: 'காப்புப்பிரதி சேவை பதிவுகளையும் பக்கெட் சான்றுகளையும் சரிபார்க்கவும்.' }],
  restore_drill_failed: [
    { ms: 'Latihan pemulihan terakhir gagal membina semula pangkalan data daripada salinan luar tapak.', zh: '最近一次恢复演练无法用异地备份重建数据库。', ta: 'கடைசி மீட்பு பயிற்சி தளத்திற்கு வெளியே உள்ள பிரதியிலிருந்து தரவுத்தளத்தை மீண்டும் உருவாக்க முடியவில்லை.' },
    { ms: 'Jalankan scripts/restore_drill.sh secara manual dan baca outputnya (docs/backups.md).', zh: '手动运行 scripts/restore_drill.sh 并查看输出（docs/backups.md）。', ta: 'scripts/restore_drill.sh ஐ கைமுறையாக இயக்கி வெளியீட்டைப் படிக்கவும் (docs/backups.md).' }],
  restore_drill_due: [
    { ms: 'Latihan pemulihan bulanan tidak berjalan lebih 40 hari.', zh: '每月恢复演练已超过 40 天未运行。', ta: 'மாதாந்திர மீட்பு பயிற்சி 40 நாட்களுக்கு மேலாக இயங்கவில்லை.' },
    { ms: 'Jalankan scripts/restore_drill.sh dan pastikan ia lulus.', zh: '运行 scripts/restore_drill.sh 并确认通过。', ta: 'scripts/restore_drill.sh ஐ இயக்கி அது வெற்றி பெறுகிறதா என்று பார்க்கவும்.' }],
  email_off: [
    { ms: 'E-mel dimatikan, jadi kod daftar, set semula kata laluan dan sebut harga tidak dapat dihantar melalui e-mel.', zh: '电子邮件已关闭，因此无法通过邮件发送注册验证码、密码重置和报价单。', ta: 'மின்னஞ்சல் அணைக்கப்பட்டுள்ளது, எனவே பதிவுக் குறியீடுகள், கடவுச்சொல் மீட்டமைப்புகள், விலைப்புள்ளிகளை மின்னஞ்சலில் அனுப்ப முடியாது.' },
    { ms: 'Tetapkan MAILTRAP_API_TOKEN dalam Secrets dan mulakan semula.', zh: '在 Secrets 中设置 MAILTRAP_API_TOKEN，然后重启。', ta: 'Secrets இல் MAILTRAP_API_TOKEN ஐ அமைத்து மீண்டும் தொடங்கவும்.' }],
  email_sandbox: [
    { ms: 'E-mel dihantar ke peti masuk ujian, jadi tiada sesiapa yang menerimanya.', zh: '邮件会发送到测试收件箱，因此没有人会收到。', ta: 'மின்னஞ்சல் சோதனை இன்பாக்ஸுக்குச் செல்கிறது, எனவே யாரும் அதைப் பெற மாட்டார்கள்.' },
    { ms: 'Buang MAILTRAP_INBOX_ID daripada Secrets apabila anda sedia menghantar e-mel sebenar.', zh: '准备好发送真实邮件时，请从 Secrets 中删除 MAILTRAP_INBOX_ID。', ta: 'உண்மையான மின்னஞ்சல் அனுப்பத் தயாரானதும் Secrets இலிருந்து MAILTRAP_INBOX_ID ஐ நீக்கவும்.' }],
  rls_bypass: [
    { ms: 'Log masuk pangkalan data boleh melihat data setiap perniagaan; perniagaan tidak diasingkan.', zh: '数据库登录账号可以看到每家商户的数据，商户之间没有隔离。', ta: 'தரவுத்தள உள்நுழைவு ஒவ்வொரு வணிகத்தின் தரவையும் பார்க்க முடியும்; வணிகங்கள் தனித்தனியாக வைக்கப்படவில்லை.' },
    { ms: 'Sambung sebagai peranan laris_app (db/roles.sql) dalam DATABASE_URL.', zh: '在 DATABASE_URL 中以 laris_app 角色（db/roles.sql）连接。', ta: 'DATABASE_URL இல் laris_app பங்காக (db/roles.sql) இணைக்கவும்.' }],
  'demo_mode:critical': [
    { ms: 'Mod demo dihidupkan: sesiapa yang boleh mencapai tapak ini boleh bertindak sebagai pemilik tanpa log masuk.', zh: '演示模式已开启：任何能访问本站的人都可以不登录就以店主身份操作。', ta: 'டெமோ பயன்முறை இயக்கத்தில் உள்ளது: இந்தத் தளத்தை அணுகக்கூடிய எவரும் உள்நுழையாமல் உரிமையாளராகச் செயல்பட முடியும்.' },
    { ms: 'Tetapkan kata laluan untuk pemilik (BOOTSTRAP_OWNER_USERNAME / BOOTSTRAP_OWNER_PASSWORD), tetapkan REQUIRE_USER_TOKEN=1 dan buang DEMO_MODE.', zh: '为店主设置密码（BOOTSTRAP_OWNER_USERNAME / BOOTSTRAP_OWNER_PASSWORD），设置 REQUIRE_USER_TOKEN=1，并删除 DEMO_MODE。', ta: 'உரிமையாளருக்குக் கடவுச்சொல்லை அமைக்கவும் (BOOTSTRAP_OWNER_USERNAME / BOOTSTRAP_OWNER_PASSWORD), REQUIRE_USER_TOKEN=1 என அமைத்து DEMO_MODE ஐ நீக்கவும்.' }],
  'demo_mode:info': [
    { ms: 'Mod demo dihidupkan: tidak perlu log masuk pada mesin ini.', zh: '演示模式已开启：在这台机器上无需登录。', ta: 'டெமோ பயன்முறை இயக்கத்தில் உள்ளது: இந்தக் கணினியில் உள்நுழைவு தேவையில்லை.' },
    { ms: 'Sebelum beroperasi, buang DEMO_MODE dan berikan kata laluan kepada pemilik.', zh: '正式上线前，请删除 DEMO_MODE 并为店主设置密码。', ta: 'நேரலைக்குச் செல்லும் முன் DEMO_MODE ஐ நீக்கி உரிமையாளருக்குக் கடவுச்சொல் வழங்கவும்.' }],
  scheduler_off: [
    { ms: 'Penjalan latar belakang dimatikan: susulan, tamat tempoh, pembersihan dan peringatan kerja tidak akan berjalan.', zh: '后台任务已关闭：跟进、到期处理、清理和工单提醒都不会运行。', ta: 'பின்னணி இயக்கி அணைக்கப்பட்டுள்ளது: பின்தொடர்வுகள், காலாவதி, சுத்தம் செய்தல், வேலை நினைவூட்டல்கள் இயங்காது.' },
    { ms: 'Tetapkan SCHEDULER=1 dalam Secrets dan mulakan semula.', zh: '在 Secrets 中设置 SCHEDULER=1，然后重启。', ta: 'Secrets இல் SCHEDULER=1 என அமைத்து மீண்டும் தொடங்கவும்.' }],
  scheduler_failing: [
    { ms: 'Larian latar belakang terakhir mempunyai ralat, jadi sesetengah susulan atau peringatan mungkin terlepas.', zh: '上一次后台运行出现错误，部分跟进或提醒可能被跳过。', ta: 'கடைசி பின்னணி இயக்கத்தில் பிழைகள் இருந்தன, எனவே சில பின்தொடர்வுகள் அல்லது நினைவூட்டல்கள் தவிர்க்கப்பட்டிருக்கலாம்.' },
    { ms: "Semak log pelayan untuk baris 'scheduler'.", zh: "查看服务器日志中带 'scheduler' 的行。", ta: "சேவையகப் பதிவில் 'scheduler' வரிகளைச் சரிபார்க்கவும்." }],
  ntp_offline: [
    { ms: 'Pelayan tidak dapat mencapai perkhidmatan masa internet, jadi lesen menggunakan jam mesin sendiri.', zh: '服务器无法连接互联网时间服务，因此许可证使用本机时钟。', ta: 'சேவையகத்தால் இணைய நேர சேவையை அடைய முடியவில்லை, எனவே உரிமம் கணினியின் சொந்த கடிகாரத்தைப் பயன்படுத்துகிறது.' },
    { ms: 'Benarkan UDP port 123 keluar (pool.ntp.org, time.google.com).', zh: '允许出站 UDP 端口 123（pool.ntp.org、time.google.com）。', ta: 'வெளிச்செல்லும் UDP போர்ட் 123 ஐ அனுமதிக்கவும் (pool.ntp.org, time.google.com).' }],
  account_standing: [
    { ms: 'Pasukan LARIS telah meletakkan notis pada akaun ini.', zh: 'LARIS 团队已对此账户发出通知。', ta: 'LARIS குழு இந்தக் கணக்கில் ஒரு அறிவிப்பை வைத்துள்ளது.' },
    { ms: 'Pemilik: buka Lesen untuk membaca sebabnya, betulkannya atau rayu.', zh: '负责人：打开“许可证”查看原因，纠正或申诉。', ta: 'உரிமையாளர்: காரணத்தைப் படிக்க உரிமம் பக்கத்தைத் திறந்து, சரிசெய்யுங்கள் அல்லது மேல்முறையீடு செய்யுங்கள்.' }],
  'licence_expiring:critical': [
    { ms: 'Lesen anda telah tamat tempoh dan perubahan dijeda.', zh: '您的许可证已过期，更改已暂停。', ta: 'உங்கள் உரிமம் காலாவதியாகிவிட்டது, மாற்றங்கள் இடைநிறுத்தப்பட்டுள்ளன.' },
    { ms: 'Pemilik: buka Lesen, mohon atau aktifkan lesen baharu.', zh: '店主：打开“许可证”，申请或激活新的许可证。', ta: 'உரிமையாளர்: உரிமம் பக்கத்தைத் திறந்து புதிய உரிமத்தைக் கோரவும் அல்லது செயல்படுத்தவும்.' }],
  'licence_expiring:warn': [
    { ms: 'Lesen anda tamat dalam {n} hari.', zh: '您的许可证将在 {n} 天后到期。', ta: 'உங்கள் உரிமம் {n} நாளில் முடிகிறது.' },
    { ms: 'Pemilik: buka Lesen dan mohon pembaharuan.', zh: '店主：打开“许可证”并申请续期。', ta: 'உரிமையாளர்: உரிமம் பக்கத்தைத் திறந்து புதுப்பிப்பைக் கோரவும்.' }],
  ilmu_not_set: [
    { ms: 'AI yang membaca mesej pelanggan belum disediakan.', zh: '读取客户消息的 AI 尚未设置。', ta: 'வாடிக்கையாளர் செய்திகளைப் படிக்கும் AI அமைக்கப்படவில்லை.' },
    { ms: 'Tetapkan ILMU_API_KEY dalam Secrets dan mulakan semula.', zh: '在 Secrets 中设置 ILMU_API_KEY，然后重启。', ta: 'Secrets இல் ILMU_API_KEY ஐ அமைத்து மீண்டும் தொடங்கவும்.' }],
  vision_not_set: [
    { ms: 'Pembacaan foto produk belum disediakan.', zh: '产品照片识别尚未设置。', ta: 'தயாரிப்புப் படங்களைப் படிப்பது அமைக்கப்படவில்லை.' },
    { ms: 'Tetapkan {v} dalam Secrets dan mulakan semula.', zh: '在 Secrets 中设置 {v}，然后重启。', ta: 'Secrets இல் {v} ஐ அமைத்து மீண்டும் தொடங்கவும்.' }],
  ai_service: [
    { ms: 'Satu perkhidmatan AI pelayan ini perlu dilihat: ia gagal, atau hampir atau sudah mencapai hadnya.', zh: '此服务器的一个 AI 服务需要查看：它出错了，或者快要达到或已达到上限。', ta: 'இந்தச் சேவையகத்தின் ஒரு AI சேவையைப் பார்க்க வேண்டும்: அது தோல்வியடைந்தது, அல்லது அதன் வரம்பை நெருங்கியது அல்லது அடைந்தது.' },
    { ms: 'LARIS Enterprise, AI services: uji perkhidmatan itu, ubah hadnya, atau naikkan yang lain.', zh: '在 LARIS Enterprise 的 AI services 中：测试该服务、更改上限，或把另一个往上移。', ta: 'LARIS Enterprise, AI services: அந்தச் சேவையைச் சோதிக்கவும், வரம்பை மாற்றவும், அல்லது வேறொன்றை மேலே நகர்த்தவும்.' }],
  limit_near: [
    { ms: 'LARIS menghampiri atau melebihi had yang ditetapkan pemilik pelayan ini bagi pemproses, memori atau storan.', zh: 'LARIS 即将达到或已超过此服务器所有者设定的处理器、内存或存储上限。', ta: 'இந்தச் சர்வரின் உரிமையாளர் செயலி, நினைவகம் அல்லது சேமிப்பகத்துக்கு வைத்த வரம்பை LARIS நெருங்குகிறது அல்லது தாண்டிவிட்டது.' },
    { ms: 'LARIS Enterprise, Usage and limits: naikkan had itu atau kosongkan ruang.', zh: '在 LARIS Enterprise 的 Usage and limits 中：提高上限或腾出空间。', ta: 'LARIS Enterprise, Usage and limits: வரம்பை உயர்த்தவும் அல்லது இடம் ஒதுக்கவும்.' }],
  whatsapp_not_set: [
    { ms: 'WhatsApp belum disambungkan.', zh: 'WhatsApp 尚未连接。', ta: 'WhatsApp இணைக்கப்படவில்லை.' },
    { ms: 'Sambungkan akaun WhatsApp Business anda di bawah Saluran.', zh: '在“渠道”下连接您的 WhatsApp Business 账户。', ta: 'சேனல்கள் பக்கத்தில் உங்கள் WhatsApp Business கணக்கை இணைக்கவும்.' }],
  telegram_not_set: [
    { ms: 'Telegram belum disambungkan.', zh: 'Telegram 尚未连接。', ta: 'Telegram இணைக்கப்படவில்லை.' },
    { ms: 'Sambungkan bot Telegram anda di bawah Saluran.', zh: '在“渠道”下连接您的 Telegram 机器人。', ta: 'சேனல்கள் பக்கத்தில் உங்கள் Telegram பாட்டை இணைக்கவும்.' }],
  telegram_helper_not_set: [
    { ms: 'Bot pembantu LARIS belum disediakan, jadi pemilik dan kakitangan tidak dapat memautkan akaun Telegram mereka.', zh: 'LARIS 助手机器人尚未设置，店主和员工无法绑定各自的 Telegram 账号。', ta: 'LARIS உதவி பாட் அமைக்கப்படவில்லை, எனவே உரிமையாளர்களும் ஊழியர்களும் தங்கள் Telegram கணக்குகளை இணைக்க முடியாது.' },
    { ms: 'Tetapkan LARIS_HELPER_BOT_TOKEN dan LARIS_HELPER_WEBHOOK_SECRET dalam Secrets, kemudian daftarkan webhook-nya.', zh: '在 Secrets 中设置 LARIS_HELPER_BOT_TOKEN 和 LARIS_HELPER_WEBHOOK_SECRET，然后注册其 webhook。', ta: 'Secrets இல் LARIS_HELPER_BOT_TOKEN மற்றும் LARIS_HELPER_WEBHOOK_SECRET ஐ அமைத்து, அதன் webhook ஐப் பதிவு செய்யவும்.' }],
  ocr_missing: [
    { ms: 'Pembacaan teks untuk dokumen imbasan (Tesseract) tidak dipasang.', zh: '扫描文档的文字识别（Tesseract）未安装。', ta: 'ஸ்கேன் செய்த ஆவணங்களுக்கான எழுத்து வாசிப்பு (Tesseract) நிறுவப்படவில்லை.' },
    { ms: 'Pasang Tesseract pada pelayan, atau pasang paddleocr.', zh: '在服务器上安装 Tesseract，或安装 paddleocr。', ta: 'சேவையகத்தில் Tesseract ஐ நிறுவவும், அல்லது paddleocr ஐ நிறுவவும்.' }],
  public_url_unset: [
    { ms: 'Alamat awam tapak belum ditetapkan, jadi pautan dalam e-mel mungkin salah.', zh: '站点的公开网址尚未设置，邮件中的链接可能不正确。', ta: 'தளத்தின் பொது முகவரி அமைக்கப்படவில்லை, எனவே மின்னஞ்சலில் உள்ள இணைப்புகள் தவறாக இருக்கலாம்.' },
    { ms: 'Tetapkan APP_PUBLIC_URL (contohnya https://yourshop.example) dalam Secrets.', zh: '在 Secrets 中设置 APP_PUBLIC_URL（例如 https://yourshop.example）。', ta: 'Secrets இல் APP_PUBLIC_URL ஐ அமைக்கவும் (எ.கா. https://yourshop.example).' }],
  secret_key_unset: [
    { ms: 'Tiada kunci rahsia ditetapkan, jadi kod keselamatan diterbitkan daripada alamat pangkalan data.', zh: '未设置密钥，因此安全码由数据库地址生成。', ta: 'ரகசியச் சாவி அமைக்கப்படவில்லை, எனவே பாதுகாப்புக் குறியீடுகள் தரவுத்தள முகவரியிலிருந்து உருவாக்கப்படுகின்றன.' },
    { ms: 'Tetapkan SECRET_KEY kepada nilai rawak yang panjang dalam Secrets.', zh: '在 Secrets 中把 SECRET_KEY 设置为一个很长的随机值。', ta: 'Secrets இல் SECRET_KEY ஐ நீண்ட சீரற்ற மதிப்பாக அமைக்கவும்.' }],
  proxy_not_trusted: [
    { ms: 'Setiap pelawat kelihatan seperti alamat yang sama, jadi satu siri log masuk yang gagal boleh mengunci semua orang.', zh: '所有访客看起来都是同一个地址，所以一次连续的登录失败可能会把所有人锁在外面。', ta: 'ஒவ்வொரு பார்வையாளரும் ஒரே முகவரியாகத் தெரிகிறார்கள், எனவே தொடர்ச்சியான தவறான உள்நுழைவுகள் அனைவரையும் பூட்டிவிடக்கூடும்.' },
    { ms: 'Tetapkan TRUST_PROXY=1 dalam Secrets.', zh: '在 Secrets 中设置 TRUST_PROXY=1。', ta: 'Secrets இல் TRUST_PROXY=1 என அமைக்கவும்.' }],
  no_owner_email: [
    { ms: 'Tiada pemilik aktif mempunyai alamat e-mel, jadi tiada sesiapa dapat memulihkan kata laluan yang hilang.', zh: '没有任何在职店主设置了电子邮箱，因此无法找回丢失的密码。', ta: 'செயலில் உள்ள எந்த உரிமையாளருக்கும் மின்னஞ்சல் முகவரி இல்லை, எனவே தொலைந்த கடவுச்சொல்லை யாரும் மீட்க முடியாது.' },
    { ms: 'Tambah e-mel pada akaun pemilik di bawah Pasukan.', zh: '在“团队”下为店主账号添加电子邮箱。', ta: 'குழு பக்கத்தில் உரிமையாளரின் கணக்கில் மின்னஞ்சலைச் சேர்க்கவும்.' }],
  privacy_dpo_missing: [
    { ms: 'Tiada hubungan pegawai perlindungan data direkodkan (PDPA yang dipinda memintanya).', zh: '尚未记录数据保护官的联系方式（修订后的 PDPA 要求提供）。', ta: 'தரவுப் பாதுகாப்பு அதிகாரியின் தொடர்பு பதிவு செய்யப்படவில்லை (திருத்தப்பட்ட PDPA இதைக் கோருகிறது).' },
    { ms: 'Pemilik: tambah nama dan e-mel atau telefon pegawai di bawah Tetapan, Privasi.', zh: '店主：在“设置”的“隐私”中添加该负责人的姓名以及电子邮箱或电话。', ta: 'உரிமையாளர்: அமைப்புகள், தனியுரிமை பகுதியில் அதிகாரியின் பெயர் மற்றும் மின்னஞ்சல் அல்லது தொலைபேசியைச் சேர்க்கவும்.' }],
  breach_overdue: [
    { ms: '{n} pelanggaran data terbuka telah melepasi 72 jam tanpa notis kepada Pesuruhjaya direkodkan.', zh: '有 {n} 起未结数据泄露已超过 72 小时，仍未记录向专员的通报。', ta: '{n} திறந்த தரவு மீறல்கள் 72 மணி நேரத்தைக் கடந்தும் ஆணையருக்கு அறிவிப்பு பதிவு செய்யப்படவில்லை.' },
    { ms: 'Pemilik: maklumkan Pesuruhjaya sekarang (sahkan peraturan di pdp.gov.my) dan rekodkan masanya dalam daftar pelanggaran.', zh: '店主：立即通知专员（请在 pdp.gov.my 确认规定），并在泄露登记册中记录时间。', ta: 'உரிமையாளர்: உடனே ஆணையருக்கு அறிவிக்கவும் (விதியை pdp.gov.my இல் உறுதிசெய்யவும்) மற்றும் மீறல் பதிவேட்டில் நேரத்தைப் பதிவு செய்யவும்.' }],
  ai_not_reviewed: [
    { ms: 'Pembantu masih berfungsi dalam mod lamanya kerana tetapan AI belum disemak.', zh: '由于 AI 设置尚未审核，助手仍以旧模式运行。', ta: 'AI அமைப்புகள் மதிப்பாய்வு செய்யப்படாததால் உதவியாளர் இன்னும் பழைய பயன்முறையில் செயல்படுகிறது.' },
    { ms: 'Pemilik: semak tetapan AI dan pilih Mati, Panduan sahaja, atau Panduan serta data saya.', zh: '店主：审核 AI 设置，并选择“关闭”“仅提供指引”或“指引加我的数据”。', ta: 'உரிமையாளர்: AI அமைப்புகளை மதிப்பாய்வு செய்து அணை, வழிகாட்டி மட்டும், அல்லது வழிகாட்டி மற்றும் என் தரவு என்பதைத் தேர்வு செய்யவும்.' }],
  privacy_requests_waiting: [
    { ms: '{n} permintaan privasi pelanggan telah menunggu lebih daripada 3 hari.', zh: '有 {n} 个客户隐私请求已等待超过 3 天。', ta: '{n} வாடிக்கையாளர் தனியுரிமை கோரிக்கைகள் 3 நாட்களுக்கு மேல் காத்திருக்கின்றன.' },
    { ms: 'Pemilik: buka Tetapan, Privasi, dan padam atau ketepikan setiap permintaan.', zh: '店主：打开“设置”的“隐私”，逐一删除或驳回每个请求。', ta: 'உரிமையாளர்: அமைப்புகள், தனியுரிமை பகுதியைத் திறந்து ஒவ்வொரு கோரிக்கையையும் அழிக்கவும் அல்லது நிராகரிக்கவும்.' }],
}
// The message and fix of a health item in the current language.
export function healthText(i: HealthItem): { message: string; fix: string } {
  const e = H[`${i.code}:${i.level}`] ?? H[i.code]
  if (!e || getLang() === 'en') return { message: i.message, fix: i.fix }
  const n = i.message.match(/\d+/)?.[0] ?? '', v = i.fix.match(/^Set (.+) in Secrets/)?.[1] ?? ''
  const f = (x: Omit<Text, 'en'>) => t({ en: '', ...x }).replace('{n}', n).replace('{v}', v)
  return { message: f(e[0]), fix: f(e[1]) }
}

// One tile per service. ok = worked when last checked; set = configured but never tested (LARIS calls Telegram, ILMU and the rest only on Check now).
const SVC: Record<string, Text> = {
  database: { en: 'Database', ms: 'Pangkalan data', zh: '数据库', ta: 'தரவுத்தளம்' },
  licence: { en: 'Licence', ms: 'Lesen', zh: '许可证', ta: 'உரிமம்' },
  clock: { en: 'Trusted clock (NTP)', ms: 'Jam dipercayai (NTP)', zh: '可信时钟 (NTP)', ta: 'நம்பகமான கடிகாரம் (NTP)' },
  scheduler: { en: 'Background runner', ms: 'Penjalan latar belakang', zh: '后台任务', ta: 'பின்னணி இயக்கி' },
  rag: { en: 'Record search (RAG)', ms: 'Carian rekod (RAG)', zh: '记录检索 (RAG)', ta: 'பதிவுத் தேடல் (RAG)' },
  mcp: { en: 'MCP server', ms: 'Pelayan MCP', zh: 'MCP 服务器', ta: 'MCP சேவையகம்' },
  ilmu: { en: 'Reading messages and voice', ms: 'Bacaan mesej dan suara', zh: '消息和语音识别', ta: 'செய்தி, குரல் வாசிப்பு' },
  vision: { en: 'Photo reading', ms: 'Bacaan foto', zh: '照片识别', ta: 'படம் வாசிப்பு' },
  ocr: { en: 'Document OCR (Tesseract)', ms: 'OCR dokumen (Tesseract)', zh: '文档 OCR (Tesseract)', ta: 'ஆவண OCR (Tesseract)' },
  email: { en: 'Email (Mailtrap)', ms: 'E-mel (Mailtrap)', zh: '电子邮件 (Mailtrap)', ta: 'மின்னஞ்சல் (Mailtrap)' },
  telegram: { en: 'Telegram bot', ms: 'Bot Telegram', zh: 'Telegram 机器人', ta: 'Telegram பாட்' },
  telegram_helper: { en: 'Telegram helper bot', ms: 'Bot pembantu Telegram', zh: 'Telegram 助手机器人', ta: 'Telegram உதவி பாட்' },
  whatsapp: { en: 'WhatsApp', ms: 'WhatsApp', zh: 'WhatsApp', ta: 'WhatsApp' },
  backups: { en: 'Backups', ms: 'Sandaran', zh: '备份', ta: 'காப்புப்பிரதிகள்' },
}
const SVC_STATE: Record<SvcState, Text> = {
  ok: { en: 'Working', ms: 'Berfungsi', zh: '正常', ta: 'செயல்படுகிறது' },
  set: { en: 'Set up', ms: 'Disediakan', zh: '已设置', ta: 'அமைக்கப்பட்டது' },
  warn: { en: 'Problem', ms: 'Masalah', zh: '有问题', ta: 'சிக்கல்' },
  down: { en: 'Down', ms: 'Terhenti', zh: '故障', ta: 'செயலிழந்தது' },
  off: { en: 'Not set up', ms: 'Belum disediakan', zh: '未设置', ta: 'அமைக்கப்படவில்லை' },
}
// One small indicator per service; the words (state, reason, response time) show as a tooltip on hover or focus, and are the accessible name.
// The shape differs as well as the colour: check = working, ring = set up (not tested), dashed ring = not set up, ! = problem, x = down.
const DOT: Record<SvcState, string> = {
  ok: 'bg-accent text-on-accent', set: 'border-2 border-accent', off: 'border-2 border-dashed border-line', warn: 'bg-warn text-warn-bg', down: 'bg-warn text-warn-bg',
}
function SvcDot({ v }: { v: Service }) {
  useLang()
  const text = `${t(SVC_STATE[v.state])}${v.why && WHY[v.why] ? `: ${t(WHY[v.why])}` : v.ms !== undefined ? ` · ${v.ms} ms` : ''}`
  return (
    <span className="group relative inline-flex shrink-0" tabIndex={0} role="img" aria-label={text}>
      <span aria-hidden="true" className={`grid size-5 place-items-center rounded-full ${DOT[v.state]}`}>
        {v.state === 'ok' && <Icon name="check" className="size-3" />}{v.state === 'warn' && <Icon name="warn" className="size-3" />}{v.state === 'down' && <Icon name="close" className="size-3" />}
      </span>
      <span role="tooltip" aria-hidden="true" className="pointer-events-none absolute top-full right-0 z-30 mt-1 hidden w-max max-w-56 rounded-ui border border-hairline bg-surface px-2 py-1 text-xs shadow-2 group-hover:block group-focus-visible:block">{text}</span>
    </span>
  )
}
const SVC_ORDER: SvcState[] = ['down', 'warn', 'off', 'set', 'ok']
const svcTitle = { en: 'Services', ms: 'Perkhidmatan', zh: '服务', ta: 'சேவைகள்' } satisfies Text
const svcNote = { en: 'Point at a dot to read its state. A check mark means it worked when last checked; a ring means the key or token is in place but has not been tested. The last result stays here until the next check. Check now calls each outside service (nothing about your customers is sent).', ms: 'Halakan ke titik untuk membaca keadaannya. Tanda semak bermaksud ia berfungsi semasa semakan terakhir; gelang bermaksud kunci atau token sudah ada tetapi belum diuji. Keputusan terakhir kekal di sini sehingga semakan seterusnya. Semak sekarang menghubungi setiap perkhidmatan luar (tiada maklumat pelanggan dihantar).', zh: '将指针移到圆点上可查看状态。对勾表示上次检查时正常；圆环表示密钥或令牌已就绪但尚未测试。上次结果会一直显示到下次检查。“立即检查”会联系每个外部服务（不会发送任何客户信息）。', ta: 'நிலையைப் படிக்க புள்ளியைச் சுட்டவும். சரி குறி கடைசியாகச் சரிபார்த்தபோது செயல்பட்டது என்பதைக் குறிக்கும்; வளையம் சாவி அல்லது டோக்கன் உள்ளது ஆனால் சோதிக்கப்படவில்லை என்பதைக் குறிக்கும். அடுத்த சரிபார்ப்பு வரை கடைசி முடிவு இங்கே இருக்கும். இப்போதே சரிபார் ஒவ்வொரு வெளிச் சேவையையும் அழைக்கும் (வாடிக்கையாளர் தகவல் எதுவும் அனுப்பப்படாது).' } satisfies Text
const checkNow = { en: 'Check now', ms: 'Semak sekarang', zh: '立即检查', ta: 'இப்போதே சரிபார்' } satisfies Text
const checking = { en: 'Checking…', ms: 'Menyemak…', zh: '检查中…', ta: 'சரிபார்க்கிறது…' } satisfies Text
const lastChecked = { en: 'Last checked', ms: 'Disemak pada', zh: '上次检查', ta: 'கடைசியாகச் சரிபார்த்தது' } satisfies Text
// Why a live check failed (the fixed codes in src/probe.py WHY).
const WHY: Record<string, Text> = {
  timeout: { en: 'no answer in time', ms: 'tiada jawapan tepat pada masanya', zh: '超时未响应', ta: 'நேரத்துக்குள் பதில் இல்லை' },
  unreachable: { en: 'cannot be reached', ms: 'tidak dapat dihubungi', zh: '无法连接', ta: 'அடைய முடியவில்லை' },
  key_rejected: { en: 'key rejected', ms: 'kunci ditolak', zh: '密钥被拒绝', ta: 'சாவி நிராகரிக்கப்பட்டது' },
  http_error: { en: 'service error', ms: 'ralat perkhidmatan', zh: '服务出错', ta: 'சேவைப் பிழை' },
  not_found: { en: 'address not found', ms: 'alamat tidak ditemui', zh: '找不到地址', ta: 'முகவரி கிடைக்கவில்லை' },
  webhook_missing: { en: 'webhook not registered', ms: 'webhook belum didaftarkan', zh: 'webhook 未注册', ta: 'webhook பதிவு செய்யப்படவில்லை' },
  webhook_error: { en: 'webhook failing', ms: 'webhook gagal', zh: 'webhook 出错', ta: 'webhook தோல்வி' },
  rag_failed: { en: 'search failed', ms: 'carian gagal', zh: '检索失败', ta: 'தேடல் தோல்வி' },
  no_consent: { en: 'record reading not agreed', ms: 'bacaan rekod belum dipersetujui', zh: '尚未同意读取记录', ta: 'பதிவு வாசிப்புக்கு ஒப்புதல் இல்லை' },
}
const when = (iso: string) => {  // the day too, once the last check was not today
  const d = new Date(iso), time = { hour: '2-digit', minute: '2-digit' } as const, lang = getLang() === 'en' ? 'en-MY' : getLang()
  return d.toDateString() === new Date().toDateString() ? d.toLocaleTimeString(lang, { ...time, second: '2-digit' }) : d.toLocaleString(lang, { day: 'numeric', month: 'short', ...time })
}

function Services({ list, at, busy, onCheck }: { list: Service[]; at?: string; busy: boolean; onCheck: () => void }) {
  useLang()
  const sorted = [...list].sort((a, b) => SVC_ORDER.indexOf(a.state) - SVC_ORDER.indexOf(b.state))
  const bad = (x: SvcState) => x === 'down' || x === 'warn'
  return (
    <section aria-labelledby="st-services" className="mb-6" data-guide="sys-services">
      <div className="mb-1 flex flex-wrap items-center gap-x-3 gap-y-1">
        <h2 id="st-services" className="text-lg font-semibold">{t(svcTitle)} <span className="text-sm font-normal text-muted">({list.length})</span></h2>
        <button type="button" className="btn btn-sm" disabled={busy} aria-busy={busy} onClick={onCheck}>{t(busy ? checking : checkNow)}</button>
        {at && <span className="text-sm text-muted">{t(lastChecked)} {when(at)}</span>}
      </div>
      <p className="mb-2 text-sm text-muted">{t(svcNote)}</p>
      <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {sorted.map(v => (
          <li key={v.key} className={`card flex items-center justify-between gap-2 ${bad(v.state) ? 'border-l-4 border-l-amber' : ''}`}>
            <span className="font-semibold">{SVC[v.key] ? t(SVC[v.key]) : v.key}{v.by && ` (${v.by})`}</span>
            <SvcDot v={v} />
          </li>
        ))}
      </ul>
    </section>
  )
}

const ORDER: HealthItem['level'][] = ['critical', 'warn', 'info']
const NAME = {
  ok: { en: 'OK', ms: 'OK', zh: '正常', ta: 'சரி' },
  info: { en: 'Info', ms: 'Maklumat', zh: '信息', ta: 'தகவல்' },
  warn: { en: 'Warning', ms: 'Amaran', zh: '警告', ta: 'எச்சரிக்கை' },
  critical: { en: 'Critical', ms: 'Kritikal', zh: '严重', ta: 'முக்கியமானது' },
} satisfies Record<Level, Text>
const GROUP = {
  critical: { en: 'Critical', ms: 'Kritikal', zh: '严重', ta: 'முக்கியமானது' },
  warn: { en: 'Warnings', ms: 'Amaran', zh: '警告', ta: 'எச்சரிக்கைகள்' },
  info: { en: 'For your information', ms: 'Untuk makluman anda', zh: '供您参考', ta: 'உங்கள் தகவலுக்கு' },
} satisfies Record<HealthItem['level'], Text>
const itemsOf = (n: number) => t({ en: `${n} ${n === 1 ? 'item' : 'items'}`, ms: `${n} item`, zh: `${n} 项`, ta: `${n} உருப்படிகள்` })
const sorted = (items: HealthItem[]) => [...items].sort((a, b) => ORDER.indexOf(a.level) - ORDER.indexOf(b.level))

function LevelBadge({ level }: { level: Level }) {
  useLang()
  const bad = level === 'warn' || level === 'critical'
  return <span className={`badge ${bad ? 'badge-warn' : ''}`}>{bad && <Icon name="warn" className="size-4" />}{t(NAME[level])}</span>
}

// Where each finding is fixed inside the app: [page, the part of it to scroll to and light up]. Codes not listed are settings on the server itself.
import { jump } from './jump'
const FIX: Record<string, [string, string]> = {
  telegram_helper_not_set: ['#/settings/channels', '[data-guide=st-channels]'],
  privacy_dpo_missing: ['#/privacy', '[data-guide=pv-dpo]'], breach_overdue: ['#/privacy', '[data-guide=pv-breach]'],
  privacy_requests_waiting: ['#/privacy', '[data-guide=pv-requests]'], account_standing: ['#/licence', '[data-guide=lic-standing]'], licence_expiring: ['#/licence', '[data-guide=lic-activate], [data-guide=lic-status]'],
  whatsapp_not_set: ['#/settings/channels', '[data-guide=st-channels]'], telegram_not_set: ['#/settings/channels', '[data-guide=st-channels]'], ai_not_reviewed: ['#/ai-settings', '[data-guide=ai-mode]'],
  no_owner_email: ['#/team', '[data-guide=tm-list]'],
}
// #/status (owner only): what is not set up or not working, worst first, each with how to fix it.
export function StatusView() {
  useLang()
  const [checks, setChecks] = useState(0)  // each press of Check now is a new live request; force=1 asks for a fresh one (the server still waits 10 s between them)
  const s = useFetch<Health>(checks ? `/system/health?live=1&force=1&n=${checks}` : '/system/health')
  const h = s.data
  const items = h?.items ?? []
  return (
    <>
      <PageHeader title={t({ en: 'System status', ms: 'Status sistem', zh: '系统状态', ta: 'கணினி நிலை' })} description={t({ en: 'Checks that LARIS is set up and working, and what to do about anything that is not.', ms: 'Semakan bahawa LARIS telah disediakan dan berfungsi, serta apa yang perlu dilakukan jika tidak.', zh: '检查 LARIS 是否已设置好并正常运行，以及出现问题时该怎么做。', ta: 'LARIS அமைக்கப்பட்டு செயல்படுகிறதா என்பதையும், இல்லையெனில் என்ன செய்வது என்பதையும் சரிபார்க்கிறது.' })} />
      <p className="mb-3 text-sm"><a className="link" href="/status" target="_blank" rel="noreferrer">{t({ en: 'Public status page you can share', ms: 'Halaman status awam untuk dikongsi', zh: '可分享的公开状态页', ta: 'பகிரக்கூடிய பொது நிலைப் பக்கம்' })}</a></p>
      <Async s={s} empty={!!h && !items.length && !h.services?.length} emptyText={t({ en: 'Everything is set up', ms: 'Semuanya telah disediakan', zh: '一切都已设置好', ta: 'அனைத்தும் அமைக்கப்பட்டுள்ளன' })} emptyHint={t({ en: 'Nothing needs your attention right now.', ms: 'Tiada apa yang memerlukan perhatian anda sekarang.', zh: '目前没有需要您处理的事项。', ta: 'இப்போது உங்கள் கவனம் தேவைப்படுவது எதுவும் இல்லை.' })} rows={3}>
        {h && <>
          {h.services && h.services.length > 0 && <Services list={h.services} at={h.checked_at} busy={s.loading && checks > 0} onCheck={() => setChecks(n => n + 1)} />}
          <p role="status" data-guide="sys-overall" className="mb-4 flex flex-wrap items-center gap-2 text-lg font-semibold">{t({ en: 'Overall:', ms: 'Keseluruhan:', zh: '总体：', ta: 'ஒட்டுமொத்தம்:' })} <LevelBadge level={h.level} /> <span className="text-sm font-normal text-muted">{itemsOf(items.length)}</span></p>
          {ORDER.map(l => {
            const g = items.filter(i => i.level === l)
            return g.length > 0 && (
              <section key={l} aria-labelledby={`st-${l}`} className="mb-6" data-guide="sys-group">
                <h2 id={`st-${l}`} className="mb-2 text-lg font-semibold">{t(GROUP[l])} <span className="text-sm font-normal text-muted">({g.length})</span></h2>
                <ul className="grid gap-2">
                  {g.map(i => (
                    <li key={i.code} data-guide="sys-fix" className={`card ${l === 'info' ? '' : 'border-l-4 border-l-amber'} ${FIX[i.code] ? 'cursor-pointer hover:bg-tint' : ''}`} onClick={FIX[i.code] && (() => jump(...FIX[i.code]))}>
                      <p className="flex flex-wrap items-center gap-2"><LevelBadge level={l} /><span className="font-semibold">{healthText(i).message}</span></p>
                      <p className="mt-2 text-sm"><strong>{t({ en: 'How to fix: ', ms: 'Cara membetulkan: ', zh: '解决方法：', ta: 'சரிசெய்வது எப்படி: ' })}</strong>{healthText(i).fix}</p>
                      {FIX[i.code]
                        ? <button type="button" className="link mt-2 inline-flex min-h-11 items-center gap-1 text-sm font-semibold">{t({ en: 'Take me there', ms: 'Bawa saya ke sana', zh: '前往处理', ta: 'அங்கு செல்' })}<Icon name="right" className="size-4" /><span className="sr-only">: {healthText(i).message}</span></button>
                        : <p className="mt-2 text-sm text-muted">{t({ en: 'This is a setting on the server itself (its .env file), so it cannot be changed from the website.', ms: 'Ini tetapan pada pelayan itu sendiri (fail .env), jadi tidak boleh diubah dari laman web.', zh: '这是服务器本身的设置（.env 文件），无法在网页上更改。', ta: 'இது சேவையகத்தின் அமைப்பு (.env கோப்பு); இணையதளத்தில் மாற்ற முடியாது.' })}</p>}
                    </li>
                  ))}
                </ul>
              </section>
            )
          })}
        </>}
      </Async>
    </>
  )
}

const KEY = 'laris.health.dismissed'
const read = () => { try { return sessionStorage.getItem(KEY) } catch { return null } }
const FIVE_MIN = 5 * 60_000

// Owner-only strip above the page when something is wrong. A non-owner never calls the endpoint. A failed read shows nothing.
export function HealthBanner({ owner, hash }: { owner: boolean; hash: string }) {
  useLang()
  const [h, setH] = useState<Health>()
  const [gone, setGone] = useState(read)
  const last = useRef(0)
  useEffect(() => {
    if (!owner) { setH(undefined); last.current = 0; return }
    if (Date.now() - last.current < FIVE_MIN) return
    last.current = Date.now()
    let live = true
    api<Health>('GET', '/system/health', undefined, { quiet: true }).then(r => live && setH(r), () => { if (live) setH(undefined) })
    return () => { live = false }
  }, [owner, hash])
  if (!owner || !h || (h.level !== 'warn' && h.level !== 'critical') || !h.items.length) return null
  const mild = h.level === 'warn'
  if (mild && !/^(#\/?(home)?)?$/.test(hash)) return null  // a reminder belongs on Home; only a real problem follows you to every page
  const items = sorted(h.items)
  const sig = h.level + ':' + items.map(i => i.code).sort().join(',')
  if (gone === sig) return null
  const rest = items.length - 1
  return (
    <div role="region" aria-label={t({ en: 'System status notice', ms: 'Notis status sistem', zh: '系统状态通知', ta: 'கணினி நிலை அறிவிப்பு' })} className={`flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2 text-sm ${mild ? 'card text-ink' : 'bg-warn-bg text-warn'}`}>
      <span className="inline-flex items-center gap-2"><Icon name="warn" className="size-4 shrink-0" /><span><strong>{mild ? t({ en: 'To do', ms: 'Perlu dibuat', zh: '待办', ta: 'செய்ய வேண்டியது' }) : t(NAME[h.level])}: </strong>{healthText(items[0]).message}{rest > 0 && t({ en: ` (and ${rest} more ${rest === 1 ? 'item' : 'items'})`, ms: ` (dan ${rest} item lagi)`, zh: `（还有 ${rest} 项）`, ta: ` (மேலும் ${rest} உருப்படிகள்)` })}</span></span>
      <span className="flex items-center gap-3 font-semibold">
        <a className="inline-flex min-h-11 items-center underline underline-offset-2" href="#/status" onClick={e => { e.preventDefault(); jump('#/status', '[data-guide=sys-group]') }}>{t({ en: 'See all', ms: 'Lihat semua', zh: '查看全部', ta: 'அனைத்தையும் பார்' })}</a>
        <button type="button" className="inline-flex min-h-11 items-center underline underline-offset-2" onClick={() => { try { sessionStorage.setItem(KEY, sig) } catch { /* storage blocked */ } setGone(sig) }}>{t({ en: 'Dismiss', ms: 'Tolak', zh: '关闭', ta: 'நிராகரி' })}<span className="sr-only">{t({ en: ' this notice', ms: ' notis ini', zh: ' 此通知', ta: ' இந்த அறிவிப்பை' })}</span></button>
      </span>
    </div>
  )
}
