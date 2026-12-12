//! The Settings home: every business, team and connection screen as a card with one line about it.
use super::*;

/// (heading, screens) in the order shown. A test keeps every settings screen listed exactly once.
pub const SECTIONS: &[(i18n::L, &[&str])] = &[
    (("Your business and documents", "Perniagaan dan dokumen anda"), &["settings", "paper", "quote-rules", "templates", "price-rules", "discounts", "currency", "approvals", "automation", "field-proposals", "permits"]),
    (("Getting paid and tax", "Terima bayaran dan cukai"), &["duitnow", "stripe", "reminders", "einvoice-settings", "einvoices"]),
    (("How customers reach you", "Cara pelanggan menghubungi anda"), &["channels", "telegram", "bot", "web-form", "booking", "shop"]),
    (("Keeping customers", "Mengekalkan pelanggan"), &["auto-followups", "briefing", "review", "loyalty"]),
    (("People and sign-in", "Orang dan log masuk"), &["account", "team", "invites", "roles", "branches", "ip-allowlist"]),
    (("Records and privacy", "Rekod dan privasi"), &["activity", "ai-activity", "privacy", "breaches", "erasure"]),
    (("Plan and connections", "Pelan dan sambungan"), &["licence", "usage", "status", "ai-setup", "pdf-report", "buyer-link", "api-keys", "webhooks"]),
];

pub fn listed(id: &str) -> bool {
    SECTIONS.iter().any(|(_, ids)| ids.contains(&id))
}

/// Draws the cards. Returns a screen to open, or the command for this computer's own settings.
pub fn show(ui: &mut egui::Ui, me: &Value, search: &mut String) -> (Option<&'static str>, Option<Cmd>) {
    let (mut go, mut cmd) = (None, None);
    ui.heading(t(("Settings", "Tetapan")));
    ui.add(egui::TextEdit::singleline(search).hint_text(t(("Search settings, for example: WhatsApp, password, tax", "Cari tetapan, contohnya: WhatsApp, kata laluan, cukai"))).desired_width(420.0));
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
            ui.label(egui::RichText::new(t(*heading)).strong().size(17.0));
            ui.horizontal_wrapped(|ui| {
                for (id, title, about) in cards {
                    if card(ui, title, about) {
                        go = Some(id);
                    }
                }
            });
        }
        let device = (t(("Language, look and accounts", "Bahasa, rupa dan akaun")), t(("Text size, colours, sign-ins and updates on this computer", "Saiz teks, warna, log masuk dan kemas kini pada komputer ini")));
        if hit(device.0, device.1) {
            ui.add_space(14.0);
            ui.label(egui::RichText::new(t(("This computer", "Komputer ini"))).strong().size(17.0));
            if card(ui, device.0, device.1) {
                cmd = Some(Cmd::Device);
            }
        }
    });
    (go, cmd)
}

pub fn card(ui: &mut egui::Ui, title: &str, about: &str) -> bool {
    let mut text = egui::text::LayoutJob::default();
    text.append(title, 0.0, egui::TextFormat { font_id: egui::FontId::proportional(17.0), color: ui.visuals().text_color(), ..Default::default() });
    text.append(&format!("\n{about}"), 0.0, egui::TextFormat { font_id: egui::FontId::proportional(13.0), color: ui.visuals().weak_text_color(), ..Default::default() });
    text.wrap.max_width = 262.0;
    ui.allocate_ui_with_layout(egui::vec2(290.0, 84.0), egui::Layout::top_down_justified(egui::Align::Min), |ui| ui.add(egui::Button::new(text).wrap().min_size(egui::vec2(290.0, 84.0))).clicked()).inner
}
