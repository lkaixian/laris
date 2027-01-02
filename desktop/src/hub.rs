//! The Settings home: every business, team and connection screen as a card with one line about it; and the groups of the menu.
use super::*;

const CARD: egui::Vec2 = egui::vec2(300.0, 88.0);

/// (heading, screens) in the order shown. A test keeps every settings screen listed exactly once, here or in the menu.
pub const SECTIONS: &[(i18n::L, &[&str])] = &[
    (("Your business and documents", "Perniagaan dan dokumen anda"), &["settings", "paper", "layout", "quote-rules", "numbers", "mail-words", "templates", "price-rules", "discounts", "currency", "approvals", "automation", "field-proposals", "permits", "target-sectors"]),
    (("Getting paid and tax", "Terima bayaran dan cukai"), &["duitnow", "billplz", "reminders", "einvoice-settings", "einvoices"]),
    (("How customers reach you", "Cara pelanggan menghubungi anda"), &["channels", "telegram", "bot"]),
    (("Sent by itself", "Dihantar secara automatik"), &["auto-followups", "briefing"]),
    (("People and sign-in", "Orang dan log masuk"), &["account", "team", "invites", "roles", "branches", "two-step", "known-devices", "ip-allowlist"]),
    (("Records and privacy", "Rekod dan privasi"), &["storage", "imports", "activity", "ai-activity", "privacy", "breaches", "erasure", "closing"]),
    (("Plan and connections", "Pelan dan sambungan"), &["licence", "plans", "bills", "usage", "features", "status", "ai-setup", "pdf-report", "buyer-link", "api-keys", "webhooks"]),
];

/// Always in the menu: what most people open every day.
pub const EVERYDAY: &[&str] = &["home", "inbox", "tracker", "jobs", "customers", "receivables", "stock", "assistant"];

/// The rest of the menu, folded: one group is open at a time, so the menu never needs scrolling.
pub const GROUPS: &[(i18n::L, style::Icon, &[&str])] = &[
    (("Sales", "Jualan"), style::Icon::Repeat, &["claims", "shops", "followups", "reorders", "recurring", "print3d", "contacts", "search"]),
    (("Shop and marketing", "Kedai dan pemasaran"), style::Icon::Store, &["shop", "web-form", "booking", "review", "loyalty"]),
    (("Making and delivery", "Buat dan hantar"), style::Icon::Truck, &["track", "agenda", "capacity", "machines", "route", "shipping"]),
    (("Suppliers and buying", "Pembekal dan belian"), style::Icon::Cart, &["supplier-docs", "suppliers", "products", "ask", "buying", "payables", "contracts", "nudges", "purchases", "scorecards", "portal"]),
    (("Costs and catalogue", "Kos dan katalog"), style::Icon::Box, &["costs", "alerts", "outdated", "forecast", "catalog", "catalog-products", "categories"]),
    (("Money reports", "Laporan wang"), style::Icon::Money, &["revenue", "cashflow", "profit", "margin", "supplier-summary", "bukku", "accounting", "sst", "sst-return"]),
    (("Customer reports", "Laporan pelanggan"), style::Icon::People, &["leads", "repeat", "quiet", "outcomes", "feedback"]),
    (("Business reports", "Laporan perniagaan"), style::Icon::Chart, &["health", "reports", "targets", "staff", "anomalies", "waste", "esg", "value", "readiness", "sectors"]),
];

/// The folded group a screen is in.
pub fn group_of(id: &str) -> Option<usize> {
    GROUPS.iter().position(|g| g.2.contains(&id))
}

/// Where a screen lives, in words, for the finder.
pub fn place(id: &str) -> Option<&'static str> {
    group_of(id).map(|g| t(GROUPS[g].0)).or_else(|| listed(id).then(|| t(("Settings", "Tetapan"))))
}

pub fn listed(id: &str) -> bool {
    SECTIONS.iter().any(|(_, ids)| ids.contains(&id))
}

/// Draws the cards. Returns a screen to open, or the command for this computer's own settings.
pub fn show(ui: &mut egui::Ui, me: &Value, search: &mut String) -> (Option<&'static str>, Option<Cmd>) {
    let (mut go, mut cmd) = (None, None);
    ui.heading(t(("Settings", "Tetapan")));
    ui.add(egui::TextEdit::singleline(search).align(egui::Align2::LEFT_CENTER).hint_text(t(("Search settings, for example: WhatsApp, password, tax", "Cari tetapan, contohnya: WhatsApp, kata laluan, cukai"))).desired_width(420.0));
    let q = search.trim().to_lowercase();
    let hit = |title: &str, about: &str| q.is_empty() || title.to_lowercase().contains(&q) || about.to_lowercase().contains(&q);
    egui::ScrollArea::vertical().id_salt("hub").auto_shrink(false).show(ui, |ui| {
        for (heading, ids) in SECTIONS {
            let cards: Vec<_> = ids
                .iter()
                .filter_map(|id| visible(me).find(|s| s.id == *id))
                .map(|s| (s.id, t(s.title), i18n::hint(s.id).unwrap_or("")))
                .filter(|(_, title, about)| hit(title, about))
                .collect();
            if cards.is_empty() {
                continue;
            }
            ui.add_space(14.0);
            ui.label(egui::RichText::new(t(*heading)).font(style::bold(17.0)));
            ui.horizontal_wrapped(|ui| {
                for (id, title, about) in cards {
                    if style::tile(ui, style::icon_for(id), title, about, CARD) {
                        go = Some(id);
                    }
                }
            });
        }
        let device = (t(("Language, look and accounts", "Bahasa, rupa dan akaun")), t(("Text size, colours, sign-ins and updates on this computer", "Saiz teks, warna, log masuk dan kemas kini pada komputer ini")));
        if hit(device.0, device.1) {
            ui.add_space(14.0);
            ui.label(egui::RichText::new(t(("This computer", "Komputer ini"))).font(style::bold(17.0)));
            if style::tile(ui, style::Icon::Gear, device.0, device.1, CARD) {
                cmd = Some(Cmd::Device);
            }
        }
    });
    (go, cmd)
}
