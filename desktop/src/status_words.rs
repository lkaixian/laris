//! Malay and service wording for the System status screen, copied from web/src/Status.tsx. English messages come from the server.

/// (code or code:level, message, how to fix). {n} and {v} are filled from the English text.
pub const CODES: &[(&str, &str, &str)] = &[
    ("backup_stale", "Tiada sandaran pangkalan data dalam 36 jam lepas.", "Semak bahawa perkhidmatan sandaran berjalan (docker compose logs backup)."),
    ("backup_failed", "Larian sandaran terakhir gagal.", "Baca docker compose logs backup, kemudian lihat docs/backups.md."),
    ("backup_offsite_off", "Sandaran kekal pada mesin ini sahaja.", "Tetapkan BACKUP_REMOTE dan kunci penyulitan untuk perkhidmatan sandaran (docs/backups.md)."),
    ("backup_offsite_old", "Sandaran luar tapak yang terbaharu lebih 30 jam lamanya.", "Semak log perkhidmatan sandaran dan kelayakan baldi."),
    ("restore_drill_due", "Latihan pemulihan bulanan tidak berjalan lebih 40 hari.", "Jalankan scripts/restore_drill.sh dan pastikan ia lulus."),
    ("email_off", "E-mel dimatikan, jadi kod daftar, set semula kata laluan dan sebut harga tidak dapat dihantar melalui e-mel.", "Tetapkan MAILTRAP_API_TOKEN dalam Secrets dan mulakan semula."),
    ("email_sandbox", "E-mel dihantar ke peti masuk ujian, jadi tiada sesiapa yang menerimanya.", "Buang MAILTRAP_INBOX_ID daripada Secrets apabila anda sedia menghantar e-mel sebenar."),
    ("rls_bypass", "Log masuk pangkalan data boleh melihat data setiap perniagaan; perniagaan tidak diasingkan.", "Sambung sebagai peranan laris_app (db/roles.sql) dalam DATABASE_URL."),
    ("demo_mode:critical", "Mod demo dihidupkan: sesiapa yang boleh mencapai tapak ini boleh bertindak sebagai pemilik tanpa log masuk.", "Tetapkan kata laluan untuk pemilik (BOOTSTRAP_OWNER_USERNAME / BOOTSTRAP_OWNER_PASSWORD), tetapkan REQUIRE_USER_TOKEN=1 dan buang DEMO_MODE."),
    ("demo_mode:info", "Mod demo dihidupkan: tidak perlu log masuk pada mesin ini.", "Sebelum beroperasi, buang DEMO_MODE dan berikan kata laluan kepada pemilik."),
    ("scheduler_off", "Penjalan latar belakang dimatikan: susulan, tamat tempoh, pembersihan dan peringatan kerja tidak akan berjalan.", "Tetapkan SCHEDULER=1 dalam Secrets dan mulakan semula."),
    ("scheduler_failing", "Larian latar belakang terakhir mempunyai ralat, jadi sesetengah susulan atau peringatan mungkin terlepas.", "Semak log pelayan untuk baris 'scheduler'."),
    ("ntp_offline", "Pelayan tidak dapat mencapai perkhidmatan masa internet, jadi lesen menggunakan jam mesin sendiri.", "Benarkan UDP port 123 keluar (pool.ntp.org, time.google.com)."),
    ("account_standing", "Pasukan LARIS telah meletakkan notis pada akaun ini.", "Pemilik: buka Lesen untuk membaca sebabnya, betulkannya atau rayu."),
    ("licence_expiring:critical", "Lesen anda telah tamat tempoh dan perubahan dijeda.", "Pemilik: buka Lesen, mohon atau aktifkan lesen baharu."),
    ("licence_expiring:warn", "Lesen anda tamat dalam {n} hari.", "Pemilik: buka Lesen dan mohon pembaharuan."),
    ("ilmu_not_set", "AI yang membaca mesej pelanggan belum disediakan.", "Tetapkan ILMU_API_KEY dalam Secrets dan mulakan semula."),
    ("vision_not_set", "Pembacaan foto produk belum disediakan.", "Tetapkan {v} dalam Secrets dan mulakan semula."),
    ("ai_service", "Satu perkhidmatan AI pelayan ini perlu dilihat: ia gagal, atau hampir atau sudah mencapai hadnya.", "LARIS Enterprise, AI services: uji perkhidmatan itu, ubah hadnya, atau naikkan yang lain."),
    ("limit_near", "LARIS menghampiri atau melebihi had yang ditetapkan pemilik pelayan ini bagi pemproses, memori atau storan.", "LARIS Enterprise, Usage and limits: naikkan had itu atau kosongkan ruang."),
    ("whatsapp_not_set", "WhatsApp belum disambungkan.", "Sambungkan akaun WhatsApp Business anda di bawah Saluran."),
    ("telegram_not_set", "Telegram belum disambungkan.", "Sambungkan bot Telegram anda di bawah Saluran."),
    ("telegram_helper_not_set", "Bot pembantu LARIS belum disediakan, jadi pemilik dan kakitangan tidak dapat memautkan akaun Telegram mereka.", "Tetapkan LARIS_HELPER_BOT_TOKEN dan LARIS_HELPER_WEBHOOK_SECRET dalam Secrets, kemudian daftarkan webhook-nya."),
    ("ocr_missing", "Pembacaan teks untuk dokumen imbasan (Tesseract) tidak dipasang.", "Pasang Tesseract pada pelayan, atau pasang paddleocr."),
    ("public_url_unset", "Alamat awam tapak belum ditetapkan, jadi pautan dalam e-mel mungkin salah.", "Tetapkan APP_PUBLIC_URL (contohnya https://yourshop.example) dalam Secrets."),
    ("secret_key_unset", "Tiada kunci rahsia ditetapkan, jadi kod keselamatan diterbitkan daripada alamat pangkalan data.", "Tetapkan SECRET_KEY kepada nilai rawak yang panjang dalam Secrets."),
    ("proxy_not_trusted", "Setiap pelawat kelihatan seperti alamat yang sama, jadi satu siri log masuk yang gagal boleh mengunci semua orang.", "Tetapkan TRUST_PROXY=1 dalam Secrets."),
    ("no_owner_email", "Tiada pemilik aktif mempunyai alamat e-mel, jadi tiada sesiapa dapat memulihkan kata laluan yang hilang.", "Tambah e-mel pada akaun pemilik di bawah Pasukan."),
    ("privacy_dpo_missing", "Tiada hubungan pegawai perlindungan data direkodkan (PDPA yang dipinda memintanya).", "Pemilik: tambah nama dan e-mel atau telefon pegawai di bawah Tetapan, Privasi."),
    ("breach_overdue", "{n} pelanggaran data terbuka telah melepasi 72 jam tanpa notis kepada Pesuruhjaya direkodkan.", "Pemilik: maklumkan Pesuruhjaya sekarang (sahkan peraturan di pdp.gov.my) dan rekodkan masanya dalam daftar pelanggaran."),
    ("ai_not_reviewed", "Pembantu masih berfungsi dalam mod lamanya kerana tetapan AI belum disemak.", "Pemilik: semak tetapan AI dan pilih Mati, Panduan sahaja, atau Panduan serta data saya."),
    ("privacy_requests_waiting", "{n} permintaan privasi pelanggan telah menunggu lebih daripada 3 hari.", "Pemilik: buka Tetapan, Privasi, dan padam atau ketepikan setiap permintaan."),
];

pub const SERVICES: &[(&str, &str, &str)] = &[
    ("database", "Database", "Pangkalan data"),
    ("licence", "Licence", "Lesen"),
    ("clock", "Trusted clock (NTP)", "Jam dipercayai (NTP)"),
    ("scheduler", "Background runner", "Penjalan latar belakang"),
    ("rag", "Record search (RAG)", "Carian rekod (RAG)"),
    ("mcp", "MCP server", "Pelayan MCP"),
    ("ilmu", "Reading messages and voice", "Bacaan mesej dan suara"),
    ("vision", "Photo reading", "Bacaan foto"),
    ("ocr", "Document OCR (Tesseract)", "OCR dokumen (Tesseract)"),
    ("email", "Email (Mailtrap)", "E-mel (Mailtrap)"),
    ("telegram", "Telegram bot", "Bot Telegram"),
    ("telegram_helper", "Telegram helper bot", "Bot pembantu Telegram"),
    ("backups", "Backups", "Sandaran"),
    ("whatsapp", "WhatsApp", "WhatsApp"),
];

pub const STATES: &[(&str, &str, &str)] = &[
    ("ok", "Working", "Berfungsi"),
    ("set", "Set up", "Disediakan"),
    ("warn", "Problem", "Masalah"),
    ("down", "Down", "Terhenti"),
    ("off", "Not set up", "Belum disediakan"),
];

pub const REASONS: &[(&str, &str, &str)] = &[
    ("timeout", "no answer in time", "tiada jawapan tepat pada masanya"),
    ("unreachable", "cannot be reached", "tidak dapat dihubungi"),
    ("key_rejected", "key rejected", "kunci ditolak"),
    ("http_error", "service error", "ralat perkhidmatan"),
    ("not_found", "address not found", "alamat tidak ditemui"),
    ("webhook_missing", "webhook not registered", "webhook belum didaftarkan"),
    ("webhook_error", "webhook failing", "webhook gagal"),
    ("rag_failed", "search failed", "carian gagal"),
    ("no_consent", "record reading not agreed", "bacaan rekod belum dipersetujui"),
];
