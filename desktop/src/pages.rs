//! Two settings pages with a look of their own: the storage used, and the shop's own words in its emails.
use crate::i18n::{t, L};
use crate::screens::Screen;
use crate::view::{self, Click};
use crate::{style, theme};
use eframe::egui::{self, Color32, Rect};
use serde_json::{json, Value};

/// 1024 based, as the plans are.
fn size(n: f64) -> String {
    const K: f64 = 1024.0;
    if n < K * K {
        format!("{:.0} KB", n / K)
    } else if n < K * K * K {
        format!("{:.1} MB", n / K / K)
    } else {
        format!("{:.2} GB", n / K / K / K)
    }
}

/// The colours of web/src/theme.css, light and dark.
const PARTS: [(&str, L, u32, u32); 4] = [
    ("files", ("Photos and files", "Foto dan fail"), 0x257de0, 0x338ced),
    ("records", ("Quotes, orders, customers and other records", "Sebut harga, pesanan, pelanggan dan rekod lain"), 0xf47230, 0xe76624),
    ("chats", ("Customer messages", "Mesej pelanggan"), 0x00b894, 0x00a888),
    ("history", ("Activity log", "Log aktiviti"), 0xf2a600, 0xd28e05),
];

pub fn storage(ui: &mut egui::Ui, v: &Value) {
    let used = v["used"].as_f64().unwrap_or(0.0);
    let limit = v["limit"].as_f64();
    let whole = limit.unwrap_or(0.0).max(used).max(1.0);
    let color = |light: u32, dark: u32| {
        let c = if theme::current() == theme::Theme::Light { light } else { dark };
        Color32::from_rgb((c >> 16) as u8, (c >> 8) as u8, c as u8)
    };
    let words = match limit {
        Some(l) => format!("{} / {}", size(used), size(l)),
        None => size(used),
    };
    style::card(ui, |ui| {
        ui.set_width(ui.available_width().min(760.0));
        ui.weak(t(("Storage used", "Storan digunakan")));
        ui.label(egui::RichText::new(&words).font(style::bold(24.0)));
        let (bar, r) = ui.allocate_exact_size(egui::vec2(ui.available_width(), 22.0), egui::Sense::hover());
        r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::ProgressIndicator, true, &words));
        ui.painter().rect_filled(bar, 6.0, ui.visuals().faint_bg_color);
        let mut x = bar.left();
        for (key, _, light, dark) in PARTS {
            let n = v["parts"][key].as_f64().unwrap_or(0.0);
            if n <= 0.0 {
                continue;
            }
            // even a tiny part can be seen
            let w = ((n / whole) as f32 * bar.width()).max(4.0).min(bar.right() - x);
            ui.painter().rect_filled(Rect::from_min_size(egui::pos2(x, bar.top()), egui::vec2((w - 2.0).max(1.0), bar.height())), 4.0, color(light, dark));
            x += w;
        }
        ui.add_space(6.0);
        for (key, name, light, dark) in PARTS {
            ui.horizontal(|ui| {
                let (dot, _) = ui.allocate_exact_size(egui::vec2(12.0, 12.0), egui::Sense::hover());
                ui.painter().rect_filled(dot, 3.0, color(light, dark));
                ui.label(t(name));
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| ui.label(egui::RichText::new(size(v["parts"][key].as_f64().unwrap_or(0.0))).font(style::bold(14.5))));
            });
        }
    });
    ui.add_space(10.0);
    if limit.is_some_and(|l| used >= l) {
        style::banner(ui, style::RED, t(("The storage of your plan is full. Remove old photos and files, or choose a larger plan.", "Storan pelan anda penuh. Buang foto dan fail lama, atau pilih pelan yang lebih besar.")));
    } else if limit.is_some_and(|l| used >= l * 0.8) {
        style::banner(ui, style::ORANGE, t(("Your storage is nearly full.", "Storan anda hampir penuh.")));
    }
    ui.weak(format!("{} {}", view::plain(&v["rows"]), t(("records belong to your business.", "rekod milik perniagaan anda."))));
}

/// One line for each kind of paper. Returns the one to change.
pub fn words(ui: &mut egui::Ui, s: &Screen, v: &Value) -> Option<Click> {
    const KINDS: [(&str, L); 5] = [
        ("quote", ("Quotation", "Sebut harga")),
        ("proforma", ("Proforma (deposit)", "Proforma (deposit)")),
        ("delivery_order", ("Delivery order", "Pesanan penghantaran")),
        ("invoice", ("Invoice", "Invois")),
        ("receipt", ("Receipt", "Resit")),
    ];
    let mut hit = None;
    for (kind, name) in KINDS {
        let own = v["words"][kind].as_str().unwrap_or("");
        style::card(ui, |ui| {
            ui.set_width(ui.available_width().min(760.0));
            ui.horizontal(|ui| {
                ui.label(egui::RichText::new(t(name)).font(style::bold(16.0)));
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    let change = &s.row[0];
                    let r = ui.button(t(change.label));
                    r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, format!("{}: {}", t(change.label), t(name))));
                    if r.clicked() {
                        hit = Some(Click::new(change, json!({ "kind": kind, "text": own })));
                    }
                });
            });
            if own.is_empty() {
                ui.weak(t(("Standard words", "Kata-kata biasa")));
            } else {
                ui.add(egui::Label::new(own).wrap());
            }
        });
        ui.add_space(8.0);
    }
    hit
}

#[cfg(test)]
mod tests {
    #[test]
    fn sizes_read_like_the_website() {
        assert_eq!([512.0, 5_242_880.0, 1_610_612_736.0].map(super::size), ["0 KB", "5.0 MB", "1.50 GB"]);
    }
}
