//! English and Malay. Every piece of text is an (en, ms) pair, so a missing translation does not compile.

use std::sync::atomic::{AtomicBool, Ordering};

pub type L = (&'static str, &'static str);

static MALAY: AtomicBool = AtomicBool::new(false);

static ZH: AtomicBool = AtomicBool::new(false);

pub fn set_malay(on: bool) {
    MALAY.store(on, Ordering::Relaxed);
    if on {
        ZH.store(false, Ordering::Relaxed);
    }
}

/// Simplified Chinese. Every text is looked up by its English wording in `zh.tsv`; a text with no entry stays in English, never blank.
pub fn set_zh(on: bool) {
    ZH.store(on, Ordering::Relaxed);
    if on {
        MALAY.store(false, Ordering::Relaxed);
    }
}

pub fn zh() -> bool {
    ZH.load(Ordering::Relaxed)
}

/// "en", "ms" or "zh": the value kept in the preferences file.
pub fn code() -> &'static str {
    if zh() {
        "zh"
    } else if malay() {
        "ms"
    } else {
        "en"
    }
}

pub const LANGUAGES: [(&str, &str); 3] = [("en", "English"), ("ms", "Bahasa Melayu"), ("zh", "中文")];

/// The language after the current one, for the command that switches language.
pub fn next_code() -> &'static str {
    let i = LANGUAGES.iter().position(|x| x.0 == code()).unwrap_or(0);
    LANGUAGES[(i + 1) % LANGUAGES.len()].0
}

pub fn set_code(c: &str) {
    set_zh(c == "zh");
    set_malay(c == "ms");
}

static CHOSEN: AtomicBool = AtomicBool::new(false);

/// The person picked a language here. The next look of the app sends it to their account (`take_chosen`), where the website and the phone read it.
pub fn choose(c: &str) {
    set_code(c);
    CHOSEN.store(true, Ordering::Relaxed);
}

pub fn take_chosen() -> bool {
    CHOSEN.swap(false, Ordering::Relaxed)
}

/// The language kept with the account, unless one was just picked here. Tamil is not on the desktop: the present one stays.
pub fn from_account(c: Option<&str>) {
    if let Some((c, _)) = LANGUAGES.iter().find(|l| Some(l.0) == c).filter(|_| !CHOSEN.load(Ordering::Relaxed)) {
        set_code(c);
    }
}

fn chinese(en: &'static str) -> Option<&'static str> {
    static TABLE: std::sync::OnceLock<std::collections::HashMap<&'static str, &'static str>> = std::sync::OnceLock::new();
    TABLE
        .get_or_init(|| include_str!("zh.tsv").lines().filter_map(|l| l.split_once('\t')).collect())
        .get(en)
        .copied()
}

pub fn malay() -> bool {
    MALAY.load(Ordering::Relaxed)
}

pub fn t(l: L) -> &'static str {
    if zh() {
        return chinese(l.0).unwrap_or(l.0);
    }
    if malay() {
        l.1
    } else {
        l.0
    }
}

/// One plain sentence under a screen's title, saying what it is for.
pub fn hint(id: &str) -> Option<&'static str> {
    let l: L = match id {
        "inbox" => ("Messages from customers asking for a price. Turn one into a quote.", "Mesej pelanggan yang bertanya harga. Jadikan ia sebut harga."),
        "imports" => ("Lists you brought in from a file. Undo one within 24 hours.", "Senarai yang dibawa masuk daripada fail. Boleh dibatalkan dalam 24 jam."),
        "layout" => ("Choose the parts, columns and look of each PDF.", "Pilih bahagian, lajur dan gaya setiap PDF."),
        "features" => ("Untick what your business does not need. It is hidden for everyone; nothing already saved is deleted.", "Nyahtanda yang perniagaan anda tidak perlukan. Ia disembunyikan untuk semua; tiada data dipadam."),
        "closing" => ("Erase the business and everything in it.", "Padam perniagaan dan semua di dalamnya."),
        "storage" => ("How much room your records and files take.", "Berapa banyak ruang yang digunakan oleh rekod dan fail anda."),
        "mail-words" => ("A short text of yours under the first line of an email. Write it in the language of your documents.", "Teks pendek anda di bawah baris pertama e-mel. Tulis dalam bahasa dokumen anda."),
        "tracker" => ("Your quotes and where each one is. Click a row to open it.", "Sebut harga anda dan kedudukannya. Klik baris untuk buka."),
        "supplier-docs" => ("Quotes and bills from suppliers. Check what was read before using it.", "Sebut harga dan bil pembekal. Semak bacaan sebelum diguna."),
        "customers" => ("Everyone who buys from you. Click a name for their details.", "Semua pembeli anda. Klik nama untuk butiran."),
        "payables" => ("What you owe your suppliers, the earliest due first. LARIS only writes it down: pay from your own bank.", "Hutang anda kepada pembekal, yang paling awal perlu dibayar di atas. LARIS hanya merekodkannya: bayar melalui bank anda sendiri."),
        "bukku" => ("Your invoices, payments and credit notes go into your own Bukku account. Connect it once in the browser, under Money owed. The list shows what Bukku did not take.", "Invois, bayaran dan nota kredit anda masuk ke akaun Bukku anda sendiri. Sambungkannya sekali dalam pelayar, di bawah Wang tertunggak. Senarai menunjukkan apa yang tidak diterima oleh Bukku."),
        "shops" => ("A customer who uses LARIS sends you their supplier link. Connect it once, then take their orders with one press.", "Pelanggan yang guna LARIS menghantar pautan pembekal mereka. Sambung sekali, kemudian ambil pesanan mereka dengan satu tekan."),
        "claims" => ("Customers who say they have paid. Look in your bank first, then answer them.", "Pelanggan yang kata sudah bayar. Semak bank anda dahulu, kemudian jawab mereka."),
        "receivables" => ("Bills not paid yet, oldest first.", "Bil yang belum dibayar, paling lama dahulu."),
        "recurring" => ("Bills that repeat every month or so.", "Bil yang berulang setiap bulan."),
        "jobs" => ("Work to do, being done and finished.", "Kerja belum mula, sedang dibuat dan siap."),
        "followups" => ("Customers who have not answered. Send a polite reminder.", "Pelanggan yang belum menjawab. Hantar peringatan."),
        "route" => ("Deliveries still waiting for a signature.", "Penghantaran yang belum ditandatangani."),
        "stock" => ("What is on your shelves and what is running low.", "Apa yang ada di rak dan yang hampir habis."),
        "costs" => ("What you pay your suppliers. Quotes are priced from this.", "Harga daripada pembekal. Sebut harga dikira daripadanya."),
        "settings" => ("Your name, address, tax numbers and bank details.", "Nama, alamat, nombor cukai dan butiran bank."),
        "templates" => ("How your quotes and invoices look.", "Rupa sebut harga dan invois anda."),
        "field-proposals" => ("Extra details the AI suggests you record.", "Butiran tambahan yang dicadangkan AI."),
        "currency" => ("Quote customers in another currency.", "Sebut harga dalam mata wang lain."),
        "price-rules" => ("Quantity, rush and customer discounts.", "Diskaun kuantiti, segera dan pelanggan."),
        "permits" => ("Licences and permits with their expiry dates.", "Lesen dan permit serta tarikh tamat."),
        "duitnow" => ("Let customers pay by QR.", "Pelanggan bayar dengan QR."),
        "billplz" => ("Take deposits online, into your own account.", "Terima deposit dalam talian, terus ke akaun anda."),
        "reminders" => ("When unpaid bills are chased.", "Bila bil tertunggak diingatkan."),
        "einvoice-settings" => ("Set up LHDN e-invoicing.", "Sediakan e-invois LHDN."),
        "einvoices" => ("E-invoices sent and their result.", "E-invois dihantar dan keputusannya."),
        "channels" => ("Connect WhatsApp.", "Sambungkan WhatsApp."),
        "telegram" => ("Connect a Telegram bot.", "Sambungkan bot Telegram."),
        "bot" => ("What the bot says to customers.", "Apa yang bot kata kepada pelanggan."),
        "web-form" => ("An enquiry form for your website.", "Borang pertanyaan untuk laman web anda."),
        "booking" => ("Let customers book a time.", "Pelanggan tempah masa."),
        "shop" => ("Design the page your customers see.", "Reka halaman yang dilihat pelanggan anda."),
        "auto-followups" => ("Remind quiet customers automatically.", "Ingatkan pelanggan secara automatik."),
        "briefing" => ("A summary sent to you each morning.", "Ringkasan dihantar setiap pagi."),
        "review" => ("Ask happy customers for a review.", "Minta ulasan daripada pelanggan."),
        "loyalty" => ("Points for returning customers.", "Mata untuk pelanggan setia."),
        "account" => ("Your password and two-step sign-in.", "Kata laluan dan log masuk dua langkah."),
        "team" => ("Who works here and what they can do.", "Siapa bekerja dan apa mereka boleh buat."),
        "invites" => ("Invite someone to join.", "Jemput seseorang."),
        "roles" => ("Groups of permissions, such as Sales.", "Kumpulan kebenaran, contohnya Jualan."),
        "ip-allowlist" => ("Only allow sign-in from your networks.", "Benarkan log masuk dari rangkaian anda sahaja."),
        "activity" => ("Who did what, and when.", "Siapa buat apa dan bila."),
        "ai-activity" => ("Everything the AI was asked to do.", "Semua yang diminta daripada AI."),
        "privacy" => ("Your privacy officer under PDPA.", "Pegawai privasi anda di bawah PDPA."),
        "breaches" => ("Record and report a data leak.", "Rekod dan lapor kebocoran data."),
        "erasure" => ("Customers asking to be deleted.", "Pelanggan minta data dipadam."),
        "licence" => ("Your plan and seats.", "Pelan dan tempat duduk anda."),
        "usage" => ("How much you have used this month.", "Penggunaan bulan ini."),
        "status" => ("Is everything working.", "Adakah semuanya berfungsi."),
        "api-keys" => ("Let other software talk to LARIS.", "Benarkan perisian lain berhubung."),
        "webhooks" => ("Tell other software when something happens.", "Maklumkan perisian lain apabila sesuatu berlaku."),
        "quote-rules" => ("Margin, validity, wording and document numbers.", "Margin, tempoh sah, ayat dan nombor dokumen."),
        "paper" => ("Pictures printed on your quotes and invoices.", "Gambar yang dicetak pada sebut harga dan invois."),
        "discounts" => ("The biggest discount each role may give.", "Diskaun tertinggi setiap peranan."),
        "approvals" => ("Who must sign big quotes.", "Siapa perlu tandatangan sebut harga besar."),
        "automation" => ("Do things for you when something happens.", "Buat sesuatu apabila sesuatu berlaku."),
        "branches" => ("Your shops or workshops.", "Kedai atau bengkel anda."),
        "ai-setup" => ("Turn the AI helper on or off.", "Buka atau tutup pembantu AI."),
        "pdf-report" => ("A weekly or monthly PDF summary.", "Ringkasan PDF mingguan atau bulanan."),
        "buyer-link" => ("A page that shows buyers who you are.", "Halaman yang memperkenalkan anda kepada pembeli."),
        "agenda" => ("Jobs for each day of the week.", "Kerja untuk setiap hari."),
        "print3d" => ("Price a 3D model file.", "Harga fail model 3D."),
        "scorecards" => ("Which suppliers are on time and how prices moved.", "Pembekal mana tepat masa dan harga berubah."),
        "supplier-summary" => ("What you spend and which contracts need you.", "Perbelanjaan dan kontrak yang perlu tindakan."),
        "catalog-products" => ("Every product read from your photos, in one list.", "Semua produk daripada foto anda dalam satu senarai."),
        "sectors" => ("Your business against what buyers in a sector ask for.", "Perniagaan anda berbanding permintaan pembeli dalam sesuatu sektor."),
        "target-sectors" => ("Pick up to 3 kinds of buyers to prepare for.", "Pilih hingga 3 jenis pembeli untuk disediakan."),
        "plans" => ("What each plan gives and costs.", "Apa yang setiap pelan beri dan harganya."),
        "bills" => ("Bills for your LARIS plan, and stopping them.", "Bil pelan LARIS anda, dan cara menghentikannya."),
        "nudges" => ("Things you buy often without a contract.", "Barang kerap dibeli tanpa kontrak."),
        "value" => ("Time and money saved.", "Masa dan wang dijimatkan."),
        "readiness" => ("What is still missing before everything works.", "Apa yang masih belum lengkap."),
        "esg" => ("Record electricity, water and fuel use.", "Rekod elektrik, air dan bahan api."),
        _ => return None,
    };
    Some(t(l))
}

/// Labels for JSON keys and form fields: (key, English, Malay).
const LABELS: &[(&str, &str, &str)] = &[
    ("lang", "Language", "Bahasa"),
    ("added", "Added", "Ditambah"),
    ("updated", "Updated", "Dikemas kini"),
    ("skipped", "Left out", "Ditinggalkan"),
    ("undone_at", "Undone", "Dibatalkan pada"),
    ("offers", "Supplier prices", "Harga pembekal"),
    ("aliases", "Also known as", "Juga dikenali sebagai"),
    ("photo", "Photo", "Foto"),
    ("has_photo", "Photo", "Foto"),
    ("has_slip", "Slip", "Slip"),
    ("what", "Paid for", "Bayaran untuk"),
    ("sending", "Sending", "Penghantaran"),
    ("lat", "Latitude (optional)", "Latitud (pilihan)"),
    ("lng", "Longitude (optional)", "Longitud (pilihan)"),
    ("rate", "Exchange rate", "Kadar tukaran"),
    ("category_suggestion", "Suggested category", "Kategori dicadangkan"),
    ("suggested", "Only with a suggestion", "Yang ada cadangan sahaja"),
    ("uncategorised", "Only without a category", "Yang tiada kategori sahaja"),
    ("quotes", "Quotes", "Sebut harga"),
    ("vs_last_paid", "Against last time", "Berbanding kali terakhir"),
    ("why", "Why", "Sebab"),
    ("rank", "Place", "Kedudukan"),
    ("best", "Best price", "Harga terbaik"),
    ("fastest", "Fastest", "Paling cepat"),
    ("warnings", "Warnings", "Amaran"),
    ("environment", "Sent to", "Dihantar ke"),
    ("totals", "Totals", "Jumlah"),
    ("people", "People", "Orang"),
    ("entries", "Entries", "Entri"),
    ("modules", "Kinds of records", "Jenis rekod"),
    ("week_of", "Week of", "Minggu bermula"),
    ("score", "Score", "Skor"),
    ("address_state", "State", "Negeri"),
    ("done", "In place", "Sudah ada"),
    ("median_quote_minutes", "Minutes to quote (middle)", "Minit untuk sebut harga (tengah)"),
    ("chain_pct", "Orders with full papers (%)", "Pesanan lengkap dokumen (%)"),
    ("sector", "Sector", "Sektor"),
    ("sectors", "Sectors", "Sektor"),
    ("targets", "Chosen now", "Pilihan sekarang"),
    ("max", "Most you can choose", "Paling banyak boleh dipilih"),
    ("checks", "Checks", "Semakan"),
    ("source", "Where the rate comes from", "Sumber kadar"),
    ("link", "Rate link (empty keeps the saved one)", "Pautan kadar (kosong kekalkan yang disimpan)"),
    ("field", "Which number in the link", "Nombor yang mana dalam pautan"),
    ("flip", "The link shows it the other way round", "Pautan tunjuk secara terbalik"),
    ("checked_at", "Last read", "Kali terakhir dibaca"),
    ("link_host", "Rate website", "Laman kadar"),
    ("bnm", "Bank Negara rates available", "Kadar Bank Negara tersedia"),
    ("business", "Your currency", "Mata wang anda"),
    ("numbers", "Numbers found", "Nombor dijumpai"),
    ("quotes_month", "Quotes a month", "Sebut harga sebulan"),
    ("amount_sen", "Amount", "Jumlah"),
    ("value_sen", "Full price", "Harga penuh"),
    ("credit_sen", "Taken off for unused days", "Ditolak untuk hari belum diguna"),
    ("covers_from", "Covers from", "Meliputi dari"),
    ("covers_to", "Covers to", "Meliputi hingga"),
    ("paid_at", "Paid on", "Dibayar pada"),
    ("photos", "Photo reads", "Bacaan foto"),
    ("ai", "AI messages", "Mesej AI"),
    ("used", "Used", "Digunakan"),
    ("limit", "Limit", "Had"),
    ("limited", "Has a limit", "Ada had"),
    ("resets_at", "Starts again on", "Bermula semula pada"),
    ("sell_total", "Selling total", "Jumlah jualan"),
    ("cost_total", "Cost total", "Jumlah kos"),
    ("target_pct", "Margin you want %", "Margin dikehendaki %"),
    ("max_discount_pct", "Biggest discount %", "Diskaun tertinggi %"),
    ("limits.id", "Biggest discount %", "Diskaun tertinggi %"),
    ("quote_validity_days", "Quotes stay valid (days)", "Sebut harga sah (hari)"),
    ("quote_payment_terms", "Payment terms", "Terma bayaran"),
    ("quote_terms_text", "Terms printed on quotes", "Terma pada sebut harga"),
    ("doc_language", "Language of documents", "Bahasa dokumen"),
    ("logo_data_url", "Logo", "Logo"),
    ("chop_data_url", "Company chop", "Cop syarikat"),
    ("letterhead_data_url", "Letterhead", "Kepala surat"),
    ("quote_prefix", "Quote number starts with", "Nombor sebut harga bermula"),
    ("proforma_prefix", "Proforma number starts with", "Nombor proforma bermula"),
    ("delivery_order_prefix", "Delivery order starts with", "Pesanan hantar bermula"),
    ("invoice_prefix", "Invoice number starts with", "Nombor invois bermula"),
    ("receipt_prefix", "Receipt number starts with", "Nombor resit bermula"),
    ("to_user", "Who signs for you", "Siapa tandatangan bagi pihak anda"),
    ("starts_on", "From", "Dari"),
    ("ends_on", "Until", "Hingga"),
    ("trigger", "When this happens", "Apabila ini berlaku"),
    ("threshold", "Amount or days", "Jumlah atau hari"),
    ("approve", "Approve", "Luluskan"),
    ("branch_id", "Branch", "Cawangan"),
    ("unit", "Unit", "Unit"),
    ("accept_disclosure", "I agree my questions go to the AI provider", "Saya setuju soalan dihantar kepada pembekal AI"),
    ("every", "How often", "Kekerapan"),
    ("about", "About your business", "Tentang perniagaan"),
    ("factor", "Carbon factor (optional)", "Faktor karbon (pilihan)"),
    ("accepted", "Accepted", "Diterima"),
    ("action", "Action", "Tindakan"),
    ("active", "Active", "Aktif"),
    ("actor", "By", "Oleh"),
    ("address", "Address", "Alamat"),
    ("addresses", "Allowed addresses", "Alamat dibenarkan"),
    ("after", "After", "Selepas"),
    ("agree", "Agree", "Setuju"),
    ("amount", "Amount", "Amaun"),
    ("assignee", "Assigned to", "Ditugaskan kepada"),
    ("assignee_id", "Assigned to", "Ditugaskan kepada"),
    ("assigned_to", "Assigned to", "Ditugaskan kepada"),
    ("at", "When", "Bila"),
    ("attention", "Attention", "Untuk perhatian"),
    ("available", "Available", "Tersedia"),
    ("balance", "Balance", "Baki"),
    ("bank_details", "Bank details", "Butiran bank"),
    ("barcode", "Barcode", "Kod bar"),
    ("batch", "Batch", "Kelompok"),
    ("before", "Before", "Sebelum"),
    ("body", "Message", "Mesej"),
    ("bought_on", "Bought on", "Dibeli pada"),
    ("last_activity", "Last message", "Mesej terakhir"),
    ("brand_color", "Brand colour (#rrggbb)", "Warna jenama (#rrggbb)"),
    ("bucket", "Age band", "Kumpulan usia"),
    ("buckets", "Age bands", "Kumpulan usia"),
    ("category", "Category", "Kategori"),
    ("channel", "Channel", "Saluran"),
    ("city", "City", "Bandar"),
    ("code", "Code", "Kod"),
    ("commissioner_due", "Commissioner due", "Tarikh akhir Pesuruhjaya"),
    ("contact", "Phone / chat", "Telefon / sembang"),
    ("contract_status", "Contract", "Kontrak"),
    ("cost", "Cost", "Kos"),
    ("coverage", "Contract", "Kontrak"),
    ("created_at", "Created", "Dicipta"),
    ("credit_limit", "Credit limit (RM)", "Had kredit (RM)"),
    ("currency", "Currency", "Mata wang"),
    ("current", "Current", "Semasa"),
    ("current_cost", "Current cost", "Kos semasa"),
    ("current_password", "Current password", "Kata laluan semasa"),
    ("customer", "Customer", "Pelanggan"),
    ("customer_id", "Customer", "Pelanggan"),
    ("data_types", "Data types", "Jenis data"),
    ("day", "Day", "Hari"),
    ("days", "Days", "Hari"),
    ("days_in_stage", "Days in stage", "Hari dalam peringkat"),
    ("days_overdue", "Days overdue", "Hari lewat"),
    ("days_waiting", "Days waiting", "Hari menunggu"),
    ("decision", "Decision", "Keputusan"),
    ("deposit_pct", "Deposit (%)", "Deposit (%)"),
    ("description", "Description", "Keterangan"),
    ("detected_at", "Detected (YYYY-MM-DDTHH:MM)", "Dikesan (YYYY-MM-DDTHH:MM)"),
    ("direction", "Direction", "Arah"),
    ("display_name", "Business name shown", "Nama perniagaan dipaparkan"),
    ("doc_no", "Number", "Nombor"),
    ("documents", "Documents", "Dokumen"),
    ("dpo_email", "DPO email", "E-mel DPO"),
    ("dpo_name", "DPO name", "Nama DPO"),
    ("dpo_phone", "DPO phone", "Telefon DPO"),
    ("dry_run", "Preview only (send nothing)", "Pratonton sahaja (tiada dihantar)"),
    ("due_at", "Due", "Tarikh akhir"),
    ("bill_no", "Bill number", "Nombor bil"),
    ("billed_on", "Date on the bill", "Tarikh pada bil"),
    ("due_on", "Due date", "Tarikh akhir"),
    ("days_late", "Days late", "Hari lewat"),
    ("po_id", "Supplier order", "Pesanan pembekal"),
    ("po_no", "Supplier order", "Pesanan pembekal"),
    ("email", "Email", "E-mel"),
    ("enabled", "Switched on", "Diaktifkan"),
    ("end", "Ends", "Tamat"),
    ("entity", "Area", "Bahagian"),
    ("event", "What happened", "Apa berlaku"),
    ("every_months", "Every (months)", "Setiap (bulan)"),
    ("expires_at", "Expires", "Tamat tempoh"),
    ("expires_on", "Expiry date", "Tarikh luput"),
    ("failures", "Failures", "Kegagalan"),
    ("file", "File", "Fail"),
    ("filename", "File name", "Nama fail"),
    ("fmt", "Format", "Format"),
    ("format", "Format", "Format"),
    ("from", "From", "Dari"),
    ("has_password", "Has password", "Ada kata laluan"),
    ("heat", "Age", "Umur"),
    ("hours", "Hours", "Jam"),
    ("hours_per_day", "Hours per day", "Jam sehari"),
    ("id", "ID", "ID"),
    ("image", "Photo or image file", "Fail foto atau imej"),
    ("issued_at", "Issued", "Dikeluarkan"),
    ("issued_on", "Issued on", "Tarikh dikeluarkan"),
    ("issuer_email", "Email on quotes", "E-mel pada sebut harga"),
    ("issuer_phone", "Phone on quotes", "Telefon pada sebut harga"),
    ("item_key", "Item key", "Kunci item"),
    ("items", "Items", "Item"),
    ("key", "Key", "Kunci"),
    ("kind", "Type", "Jenis"),
    ("label", "Label", "Label"),
    ("last_activity", "Last activity", "Aktiviti terakhir"),
    ("last_seen_at", "Last seen", "Kali terakhir dilihat"),
    ("late", "Late", "Lewat"),
    ("lead_days", "Lead time (days)", "Tempoh bekalan (hari)"),
    ("lines", "Lines", "Baris"),
    ("location", "Location", "Lokasi"),
    ("location_id", "Location", "Lokasi"),
    ("margin", "Margin", "Margin"),
    ("margin_delta", "Margin change", "Perubahan margin"),
    ("margin_pct", "Margin (%)", "Margin (%)"),
    ("materials_missing", "Materials not recorded yet", "Bahan belum direkodkan"),
    ("max_value", "Largest value (RM)", "Nilai tertinggi (RM)"),
    ("daily_max", "Most per day", "Paling banyak sehari"),
    ("method", "Method", "Kaedah"),
    ("min_margin_pct", "Margin floor (%)", "Lantai margin (%)"),
    ("min_redeem", "Smallest redemption (points)", "Tebusan minimum (mata)"),
    ("minutes", "Minutes", "Minit"),
    ("mode", "Mode", "Mod"),
    ("month", "Month (YYYY-MM)", "Bulan (YYYY-MM)"),
    ("name", "Name", "Nama"),
    ("country", "Country", "Negara"),
    ("services", "Services", "Perkhidmatan"),
    ("licences_verified_on", "Licences checked on", "Lesen disemak pada"),
    ("referral_fee", "LARIS may get a fee", "LARIS mungkin dapat yuran"),
    ("new", "New password", "Kata laluan baharu"),
    ("next_on", "Next on", "Seterusnya pada"),
    ("note", "Note", "Nota"),
    ("notes", "Notes", "Nota"),
    ("number", "Number", "Nombor"),
    ("old_cost", "Old cost", "Kos lama"),
    ("on", "Date", "Tarikh"),
    ("on_hand", "On hand", "Dalam tangan"),
    ("outstanding", "Outstanding", "Tertunggak"),
    ("overdue", "Overdue", "Lewat tempoh"),
    ("override_reason", "Override reason (owner)", "Sebab mengatasi (pemilik)"),
    ("pack_label", "Pack", "Pek"),
    ("pack_size", "Pack size", "Saiz pek"),
    ("paid_on", "Paid on", "Dibayar pada"),
    ("party", "Party", "Pihak"),
    ("party_id", "Customer", "Pelanggan"),
    ("party_name", "Supplier", "Pembekal"),
    ("password", "Password", "Kata laluan"),
    ("payment_days", "Payment days", "Hari bayaran"),
    ("payment_terms_days", "Payment terms (days)", "Terma bayaran (hari)"),
    ("period", "Period", "Tempoh"),
    ("permissions", "Permissions", "Kebenaran"),
    ("phone", "Phone", "Telefon"),
    ("points", "Points", "Mata"),
    ("points_per_rm", "Points per RM", "Mata setiap RM"),
    ("postcode", "Postcode", "Poskod"),
    ("price", "Price", "Harga"),
    ("doc_type", "Kind of document", "Jenis dokumen"),
    ("file_name", "File", "Fail"),
    ("estimate_kg", "Carbon estimate (kg)", "Anggaran karbon (kg)"),
    ("payer", "Paid by", "Dibayar oleh"),
    ("notice", "Please note", "Sila ambil perhatian"),
    ("confidence", "How sure the reading is", "Tahap keyakinan bacaan"),
    ("cac", "Cost to win a customer", "Kos mendapatkan pelanggan"),
    ("cash_on_hand", "Cash on hand", "Tunai dalam tangan"),
    ("categories", "What they supply", "Apa yang dibekalkan"),
    ("certs", "Certificates", "Sijil"),
    ("distance_km", "Distance (km)", "Jarak (km)"),
    ("item", "Item", "Barang"),
    ("job_id", "Job", "Kerja"),
    ("msic", "Business code (MSIC)", "Kod perniagaan (MSIC)"),
    ("msic_desc", "What the business does", "Aktiviti perniagaan"),
    ("needs_review", "Needs a check", "Perlu disemak"),
    ("no", "No.", "No."),
    ("on_time_pct", "On time (%)", "Tepat masa (%)"),
    ("pct", "Percent", "Peratus"),
    ("people_affected", "People affected", "Bilangan orang terjejas"),
    ("plan", "Plan", "Pelan"),
    ("production", "Send real e-invoices (not a trial)", "Hantar e-invois sebenar (bukan percubaan)"),
    ("profit_month", "Profit this month", "Untung bulan ini"),
    ("quick_replies", "Quick replies", "Balasan pantas"),
    ("reactions", "React to messages", "Beri reaksi pada mesej"),
    ("revenue_month", "Sales this month", "Jualan bulan ini"),
    ("runway_months", "Months the cash lasts", "Bulan tunai boleh bertahan"),
    ("seats", "People who can sign in", "Bilangan pengguna"),
    ("sent_on", "Sent on", "Dihantar pada"),
    ("shown", "Show it", "Tunjukkan"),
    ("significant_harm", "Could cause serious harm", "Boleh menyebabkan kemudaratan besar"),
    ("sst_rate", "SST rate (%)", "Kadar SST (%)"),
    ("state_code", "State code", "Kod negeri"),
    ("tax_type", "Tax type code", "Kod jenis cukai"),
    ("wa_phone_number_id", "WhatsApp phone number ID", "ID nombor telefon WhatsApp"),
    ("wasted_on", "Wasted on", "Tarikh dibazirkan"),
    ("options", "Options", "Pilihan"),
    ("details", "Details", "Butiran"),
    ("priority", "Priority", "Keutamaan"),
    ("product_id", "Product", "Produk"),
    ("product_name", "Product", "Produk"),
    ("problems", "Problems", "Masalah"),
    ("merchant", "Name customers see", "Nama yang dilihat pelanggan"),
    ("bank", "Bank", "Bank"),
    ("codes", "QR codes", "Kod QR"),
    ("duitnow", "DuitNow QR", "QR DuitNow"),
    ("as_is", "Show the bank's QR without the amount", "Tunjuk QR bank tanpa jumlah"),
    ("fixed", "Sealed by the bank (the customer types the amount)", "Dikunci oleh bank (pelanggan menaip jumlah)"),
    ("purpose", "For", "Untuk"),
    ("q", "Search for", "Cari"),
    ("qc_result", "Quality check", "Semakan kualiti"),
    ("qty", "Quantity", "Kuantiti"),
    ("rating", "Rating", "Penilaian"),
    ("reason", "Reason", "Sebab"),
    ("reference", "Reference", "Rujukan"),
    ("ref", "Their reference", "Rujukan mereka"),
    ("referred_by", "Referred by", "Dirujuk oleh"),
    ("reorder_point", "Reorder point", "Takat pesan semula"),
    ("reorder_qty", "Reorder quantity", "Kuantiti pesan semula"),
    ("resource_id", "Machine or person", "Mesin atau orang"),
    ("rm_per_point", "RM per point", "RM setiap mata"),
    ("role", "Role", "Peranan"),
    ("role_id", "Role", "Peranan"),
    ("role_name", "Role", "Peranan"),
    ("api_key", "API secret key", "Kunci rahsia API"),
    ("x_signature", "X Signature key", "Kunci X Signature"),
    ("sandbox", "These are sandbox (test) keys", "Ini kunci sandbox (ujian)"),
    ("send", "Send to the customer now", "Hantar kepada pelanggan sekarang"),
    ("sizes", "Sizes", "Saiz"),
    ("sku", "SKU", "SKU"),
    ("source_channel", "Channel", "Saluran"),
    ("spent_on", "Spent on", "Dibelanjakan pada"),
    ("ssm_no", "SSM number", "Nombor SSM"),
    ("sst_no", "SST number", "Nombor SST"),
    ("sst_registered", "SST registered", "Berdaftar SST"),
    ("stage", "Stage", "Peringkat"),
    ("stage_label", "Stage", "Peringkat"),
    ("stages", "Stages (one per line)", "Peringkat (satu setiap baris)"),
    ("standing", "Standing", "Kedudukan"),
    ("starts_at", "Starts (YYYY-MM-DDTHH:MM)", "Mula (YYYY-MM-DDTHH:MM)"),
    ("start", "Starts", "Mula"),
    ("state", "Status", "Status"),
    ("status", "Status", "Status"),
    ("summary", "Summary", "Ringkasan"),
    ("supplier", "Supplier", "Pembekal"),
    ("supplier_id", "Supplier", "Pembekal"),
    ("supplier_ids", "Suppliers", "Pembekal"),
    ("supplier_name", "Supplier", "Pembekal"),
    ("tax_label", "Tax label", "Label cukai"),
    ("account_code", "Account code", "Kod akaun"),
    ("terms_note", "Terms", "Terma"),
    ("text", "Text", "Teks"),
    ("tiers", "Price tiers (min packs | price)", "Peringkat harga (pek minimum | harga)"),
    ("tin", "Tax number (TIN)", "Nombor cukai (TIN)"),
    ("title", "Title", "Tajuk"),
    ("to", "To", "Kepada"),
    ("to_location_id", "To location", "Ke lokasi"),
    ("token", "Bot token", "Token bot"),
    ("total", "Total", "Jumlah"),
    ("to_review", "To review", "Untuk disemak"),
    ("type", "Type", "Jenis"),
    ("unit_cost", "Unit cost", "Kos seunit"),
    ("unit_price", "Unit price", "Harga seunit"),
    ("supplier_link", "Their supplier link", "Pautan pembekal mereka"),
    ("host", "Their address", "Alamat mereka"),
    ("expected_on", "Wanted by", "Diperlukan pada"),
    ("supplier_date", "Date promised", "Tarikh dijanjikan"),
    ("delivery_date", "Delivery date you promise", "Tarikh hantar yang anda janjikan"),
    ("refund_method", "If money goes back: how", "Jika wang dipulangkan: cara"),
    ("refund_reference", "Refund reference", "Rujukan bayaran balik"),
    ("refunded_on", "Paid back on", "Dipulangkan pada"),
    ("is_refund", "Money given back", "Wang dipulangkan"),
    ("uom", "Unit", "Unit"),
    ("updated_at", "Updated", "Dikemas kini"),
    ("url", "Web address", "Alamat web"),
    ("username", "User name", "Nama pengguna"),
    ("valid_until", "Valid until", "Sah sehingga"),
    ("value", "Value", "Nilai"),
    ("vendor_id", "Supplier", "Pembekal"),
    ("weekday", "Weekday", "Hari"),
    ("weeks", "Weeks", "Minggu"),
    ("waiting_minutes", "Waiting (minutes)", "Menunggu (minit)"),
    ("welcome", "Welcome message", "Mesej alu-aluan"),
    ("help", "Help message", "Mesej bantuan"),
    ("language", "Language", "Bahasa"),
    ("message", "Message", "Mesej"),
    ("web", "Web", "Web"),
    ("booked_at", "Booked", "Ditempah pada"),
    ("vendor", "Supplier", "Pembekal"),
    ("product", "Product", "Produk"),
    ("min_packs", "Minimum packs", "Pek minimum"),
    ("old_price", "Old price", "Harga lama"),
    ("base_uom", "Counted in", "Dikira dalam"),
    ("quote_no", "Quote", "Sebut harga"),
    ("auto", "Automatic", "Automatik"),
    ("avg_lead_days", "Average lead time (days)", "Purata tempoh bekalan (hari)"),
    ("by", "By", "Oleh"),
    ("class", "Class", "Kelas"),
    ("closed_at", "Closed", "Ditutup"),
    ("copy_of", "Copy of", "Salinan"),
    ("count", "Count", "Bilangan"),
    ("days_left", "Days left", "Hari berbaki"),
    ("defective", "Defective", "Rosak"),
    ("detail", "Details", "Butiran"),
    ("done_at", "Done", "Siap pada"),
    ("effective_date", "Effective", "Berkuat kuasa"),
    ("hours_left", "Hours left", "Jam berbaki"),
    ("invoice_no", "Invoice", "Invois"),
    ("invited_by_name", "Invited by", "Dijemput oleh"),
    ("job", "Job", "Kerja"),
    ("last_error", "Last error", "Ralat terakhir"),
    ("last_order_on", "Last order", "Pesanan terakhir"),
    ("min_qty", "Minimum quantity", "Kuantiti minimum"),
    ("notifiable", "Must be reported", "Mesti dilaporkan"),
    ("position", "No.", "No."),
    ("price_stability_pct", "Price stability (%)", "Kestabilan harga (%)"),
    ("reliability", "Reliability", "Kebolehpercayaan"),
    ("resolution", "Resolution", "Penyelesaian"),
    ("reversed", "Reversed", "Diterbalikkan"),
    ("sample_values", "Sample values", "Nilai contoh"),
    ("seq", "Step", "Langkah"),
    ("size", "Size", "Saiz"),
    ("source_doc_no", "Source document", "Dokumen sumber"),
    ("stock_qty", "Stock", "Stok"),
    ("suggested_text", "Suggested message", "Mesej dicadangkan"),
    ("telegram_linked", "Telegram linked", "Telegram dipaut"),
    ("uploaded_at", "Uploaded", "Dimuat naik"),
    ("user_agent", "Device", "Peranti"),
    ("users", "People", "Orang"),
    ("review_reason", "Why flagged", "Sebab ditanda"),
    ("discount_pct", "Discount (%)", "Diskaun (%)"),
    ("tax_rate", "Tax rate", "Kadar cukai"),
    ("line_no", "No.", "No."),
    ("subtotal", "Subtotal", "Jumlah kecil"),
    ("tax_total", "Tax", "Cukai"),
];

/// `state` is how far a thing is, except beside an address, where it is Johor or Selangor.
pub fn label_near(key: &str, address: bool) -> String {
    label(if address && key == "state" { "address_state" } else { key })
}

pub fn label(key: &str) -> String {
    if let Some((_, en, ms)) = LABELS.iter().find(|x| x.0 == key) {
        return t((en, ms)).to_string();
    }
    let s = key.replace('_', " ");
    let mut c = s.chars();
    c.next().map(|f| f.to_uppercase().chain(c).collect()).unwrap_or_default()
}

/// A choice in a form, worded for the field it belongs to.
pub fn choice(field: &str, v: &str) -> Option<&'static str> {
    match (field, v) {
        ("lines", "due_today") => Some(t(("Jobs due today", "Kerja perlu siap hari ini"))),
        ("lines", "overdue") => Some(t(("Invoices overdue", "Invois tertunggak"))),
        ("lines", "followups") => Some(t(("Follow-ups to decide", "Susulan perlu diputuskan"))),
        ("lines", "permits") => Some(t(("Licences or permits expiring", "Lesen atau permit hampir tamat"))),
        ("lines", "late") => Some(t(("Jobs overdue", "Kerja lewat"))),
        ("lines", "waiting") => Some(t(("Quotes waiting for the customer", "Sebut harga menunggu pelanggan"))),
        _ => status(v),
    }
}

#[cfg(test)]
pub fn known(key: &str) -> bool {
    LABELS.iter().any(|x| x.0 == key)
}

/// Status words, the same wording as web/src/strings.ts.
const STATUSES: &[(&str, &str, &str)] = &[
    ("info", "Not needed yet", "Belum perlu"),
    ("no_data", "Nothing recorded yet", "Belum ada rekod"),
    ("pro", "Pro", "Pro"),
    ("standard", "Standard", "Standard"),
    ("starter", "Lite", "Lite"),
    ("ok", "In order", "Baik"),
    ("typed", "I type it", "Saya taip sendiri"),
    ("bnm", "Bank Negara, every day", "Bank Negara, setiap hari"),
    ("link", "A link I give", "Pautan saya"),
    ("year", "Year", "Tahun"),
    ("month", "Month", "Bulan"),
    ("change", "Plan change", "Tukar pelan"),
    ("renew", "Next period", "Tempoh seterusnya"),
    ("later", "Starts with the next bill", "Bermula dengan bil seterusnya"),
    ("same", "You have this now", "Pelan anda sekarang"),
    // choices that are not statuses but are shown the same way
    ("below_target", "Below your target", "Bawah sasaran anda"),
    ("loss", "A loss", "Rugi"),
    ("ssm_certificate", "SSM certificate", "Sijil SSM"),
    ("sst_registration", "SST registration", "Pendaftaran SST"),
    ("bank_letter", "Bank letter", "Surat bank"),
    ("insurance", "Insurance", "Insurans"),
    ("iso_certificate", "ISO certificate", "Sijil ISO"),
    ("safety_certificate", "Safety certificate", "Sijil keselamatan"),
    ("tier", "Upgrade (pick one)", "Naik taraf (pilih satu)"),
    ("addon", "Add-on", "Tambahan"),
    ("awaiting_deposit", "Waiting for the deposit", "Menunggu deposit"),
    ("in_production", "In production", "Dalam pengeluaran"),
    ("delivered", "Delivered", "Telah dihantar"),
    ("awaiting_payment", "Waiting for payment", "Menunggu bayaran"),
    ("paid", "Paid", "Dibayar"),
    ("deposit", "Deposit", "Deposit"),
    ("balance", "Balance", "Baki"),
    ("cash", "Cash", "Tunai"),
    ("transfer", "Bank transfer", "Pindahan bank"),
    ("duitnow", "DuitNow QR", "QR DuitNow"),
    ("ewallet", "Touch 'n Go or other e-wallet", "Touch 'n Go atau e-dompet lain"),
    ("cheque", "Cheque", "Cek"),
    ("card", "Card", "Kad"),
    ("other", "Other", "Lain-lain"),
    ("email", "Email", "E-mel"),
    ("telegram", "Telegram", "Telegram"),
    ("whatsapp", "WhatsApp", "WhatsApp"),
    ("proforma", "Proforma", "Proforma"),
    ("delivery_order", "Delivery order", "Pesanan penghantaran"),
    ("invoice", "Invoice", "Invois"),
    ("receipt", "Receipt", "Resit"),
    ("credit_note", "Credit note", "Nota kredit"),
    ("skipped", "Not sent", "Tidak dihantar"),
    ("failed", "Could not be sent", "Tidak dapat dihantar"),
    ("not_delivered", "Did not arrive", "Tidak sampai"),
    ("auto", "Automatic", "Automatik"),
    ("in_contract", "Under contract", "Dalam kontrak"),
    ("not_in_contract", "No contract", "Tiada kontrak"),
    ("partial", "Partly under contract", "Sebahagian dalam kontrak"),
    ("expiring", "Contract ending soon", "Kontrak hampir tamat"),
    ("pc", "Piece", "Unit"),
    ("kg", "Kilogram", "Kilogram"),
    ("l", "Litre", "Liter"),
    ("m", "Metre", "Meter"),
    ("received", "Received", "Diterima masuk"),
    ("draft", "Draft", "Draf"),
    ("parsed", "Parsed", "Telah dibaca"),
    ("reviewed", "Reviewed", "Telah disemak"),
    ("accepted", "Accepted", "Dipersetujui"),
    ("in_cost_book", "In cost book", "Dalam buku kos"),
    ("approved", "Approved", "Diluluskan"),
    ("sent", "Sent", "Dihantar"),
    ("read", "Opened", "Dibuka"),
    ("job_created", "Job created", "Kerja dicipta"),
    ("expired", "Expired", "Tamat tempoh"),
    ("rejected", "Rejected", "Ditolak"),
    ("cancelled", "Cancelled", "Dibatalkan"),
    ("superseded", "Superseded", "Digantikan"),
    ("waiting", "Waiting", "Menunggu"),
    ("needs_review", "Needs review", "Perlu disemak"),
    ("ready", "Ready", "Sedia"),
    ("confirmed", "Confirmed", "Disahkan"),
    ("discarded", "Discarded", "Dibuang"),
    ("todo", "To do", "Belum mula"),
    ("doing", "Doing", "Sedang dibuat"),
    ("done", "Done", "Siap"),
    ("pending", "Pending", "Belum selesai"),
    ("closed", "Closed", "Ditutup"),
    ("open", "Open", "Buka"),
    ("void", "Void", "Terbatal"),
    ("low", "Low", "Rendah"),
    ("normal", "Normal", "Biasa"),
    ("high", "High", "Tinggi"),
    ("fresh", "Fresh", "Baharu"),
    ("late", "Late", "Lambat"),
    ("stale", "Stale", "Terbiar"),
    ("owner", "Owner", "Pemilik"),
    ("staff", "Staff", "Staf"),
    ("customer", "Customer", "Pelanggan"),
    ("supplier", "Supplier", "Pembekal"),
    ("contractor", "Contractor", "Kontraktor"),
];

pub fn status(v: &str) -> Option<&'static str> {
    STATUSES.iter().find(|x| x.0 == v).map(|x| t((x.1, x.2)))
}

#[cfg(test)]
mod zh_tests {
    use super::*;

    #[test]
    fn chinese_comes_from_the_table_and_a_missing_text_stays_english() {
        assert_eq!(chinese("Reports"), Some("报表"));
        assert_eq!(chinese("Lock the screen"), Some("锁定屏幕"));
        assert_eq!(chinese("a text nobody translated"), None);
    }

    #[test]
    fn every_chinese_entry_is_filled_in_and_unique() {
        let mut seen = std::collections::HashSet::new();
        for l in include_str!("zh.tsv").lines() {
            let (en, zh) = l.split_once('\t').unwrap_or_else(|| panic!("no tab in {l:?}"));
            assert!(!en.is_empty() && !zh.trim().is_empty(), "empty side in {l:?}");
            assert!(seen.insert(en), "{en:?} twice");
            assert!(!zh.contains('\u{2014}'), "no long dash in {zh:?}");
        }
        assert!(seen.len() > 900);
    }

    /// Every ("English", "Malay") pair in the code has a Chinese line.
    #[test]
    fn no_text_is_left_without_chinese() {
        let have: std::collections::HashSet<&str> = include_str!("zh.tsv").lines().filter_map(|l| l.split_once('\t')).map(|l| l.0).collect();
        let mut missing = Vec::new();
        for file in std::fs::read_dir("src").unwrap().flatten().filter(|f| f.path().extension().is_some_and(|e| e == "rs")) {
            let text = std::fs::read_to_string(file.path()).unwrap();
            let code = text.split("mod tests {").next().unwrap_or("");
            let parts: Vec<&str> = code.split("t((").collect();
            for (before, part) in parts.iter().zip(&parts[1..]) {
                if before.ends_with(|c: char| c.is_alphanumeric() || c == '_') {
                    continue; // the end of another name, such as id_salt((..))
                }
                // t(("English", "Malay")); an escaped quote inside is rare enough to be skipped
                let mut q = part.split('"');
                let (Some(lead), Some(en)) = (q.next(), q.next()) else { continue };
                if lead.trim().is_empty() && !en.ends_with('\\') && !have.contains(en) {
                    missing.push(en.to_string());
                }
            }
        }
        assert!(missing.is_empty(), "add to zh.tsv: {missing:#?}");
    }

    #[test]
    fn language_codes_round_trip() {
        for (code, _) in LANGUAGES {
            assert!(["en", "ms", "zh"].contains(&code));
        }
        assert_eq!(LANGUAGES.len(), 3);
    }
}
