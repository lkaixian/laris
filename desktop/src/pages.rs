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

/// Deleting the whole business (src/api/closing.py): what happens and when, or how long there is to stop it.
pub fn closing(ui: &mut egui::Ui, v: &Value) {
    let name = v["name"].as_str().unwrap_or("-");
    if !v["delete_after"].is_null() {
        let day = crate::view::show("valid_until", &v["delete_after"]);
        style::banner(ui, style::RED, &t(("{0} will be deleted on {1}. Press Keep my business to stop it.", "{0} akan dipadam pada {1}. Tekan Kekalkan perniagaan saya untuk menghentikannya.")).replace("{0}", name).replace("{1}", &day));
        return;
    }
    let days = crate::view::plain(&v["wait_days"]);
    style::banner(ui, style::ORANGE, &t(("This erases {0} and everything in it, for every user. It happens after {1} days, and you can stop it until then.", "Ini memadam {0} dan semua di dalamnya, untuk setiap pengguna. Ia berlaku selepas {1} hari, dan anda boleh menghentikannya sebelum itu.")).replace("{0}", name).replace("{1}", &days));
    ui.add_space(8.0);
    ui.label(t(("Save the records you must keep first: invoices, receipts and tax papers.", "Simpan dahulu rekod yang perlu anda simpan: invois, resit dan dokumen cukai.")));
    ui.label(match v["method"].as_str() {
        Some("app") => t(("You need your password and a code from your authenticator app.", "Anda perlukan kata laluan dan kod daripada aplikasi pengesah.")),
        _ => t(("You need your password and a code we e-mail you. Ask for the code first.", "Anda perlukan kata laluan dan kod yang kami e-melkan. Minta kod itu dahulu.")),
    });
}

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

/// The parts of LARIS a business can switch off, as tick boxes that save at once. Same as web/src/Features.tsx.
pub fn features(ui: &mut egui::Ui, s: &Screen, v: &Value) -> Option<Click> {
    const NAMES: [(&str, L); 9] = [
        ("enquiries", ("Enquiries inbox", "Peti pertanyaan")),
        ("jobs", ("Jobs and delays", "Kerja dan kelewatan")),
        ("bookings", ("Bookings and capacity", "Tempahan dan kapasiti")),
        ("readiness", ("JS-SEZ readiness and ESG", "Kesediaan JS-SEZ dan ESG")),
        ("finance", ("Money, revenue and reports", "Wang, hasil dan laporan")),
        ("suppliers", ("Suppliers and buying", "Pembekal dan pembelian")),
        ("stock", ("Stock", "Stok")),
        ("print3d", ("3D print quotes", "Sebut harga cetakan 3D")),
        ("assistant", ("Ask Laris assistant", "Pembantu Ask Laris")),
    ];
    let list = |k: &str| v[k].as_array().into_iter().flatten().filter_map(Value::as_str).collect::<Vec<_>>();
    let (off, locked) = (list("off"), list("locked"));
    let mut hit = None;
    style::card(ui, |ui| {
        ui.set_width(ui.available_width().min(760.0));
        for k in list("all") {
            let name = NAMES.iter().find(|n| n.0 == k).map_or_else(|| crate::i18n::label(k), |n| t(n.1).to_string());
            let missing = locked.contains(&k);
            let mut on = !off.contains(&k) && !missing;
            ui.horizontal(|ui| {
                if ui.add_enabled_ui(!missing, |ui| style::check(ui, &mut on, egui::RichText::new(name).font(style::bold(15.0)))).inner.changed() {
                    let mut now: Vec<&str> = off.iter().copied().filter(|x| *x != k).collect();
                    if !on {
                        now.push(k);
                    }
                    hit = Some(Click::new(&s.row[0], json!({ "off": now })));
                }
                if missing {
                    ui.weak(t(("not in your licence", "tiada dalam lesen anda")));
                }
            });
        }
    });
    hit
}

/// The two-month SST periods with their last filing day. Same rules as web/src/SstWorksheet.tsx: figures to file on MySST by hand, nothing is sent.
/// The screen's actions, in order: show the figures, save as CSV, save as PDF, the two cycles.
pub fn sst(ui: &mut egui::Ui, s: &Screen, v: &Value) -> Option<Click> {
    let mut hit = None;
    if v["registered"] != true {
        style::empty(ui, style::Icon::Money, t(("Not registered for SST", "Tidak berdaftar SST")), t(("Your business is not marked as SST registered, so there is nothing to prepare.", "Perniagaan anda tidak ditandakan berdaftar SST, jadi tiada yang perlu disediakan.")));
        return None;
    }
    let cycles = &s.row[3..];
    if v["parity"].is_null() {
        style::card(ui, |ui| {
            ui.set_width(ui.available_width().min(760.0));
            ui.label(egui::RichText::new(t(("Which two months does your SST period cover?", "Tempoh SST anda meliputi dua bulan yang mana?"))).font(style::bold(16.0)));
            for a in cycles {
                if ui.button(t(a.label)).clicked() {
                    hit = Some(Click::new(a, Value::Null));
                }
            }
        });
        return hit;
    }
    if let Some(day) = v["next_deadline"]["deadline"].as_str() {
        style::banner(ui, style::ORANGE, &t(("Next filing deadline: {0}. We email you 7 days before.", "Tarikh akhir seterusnya: {0}. Kami e-mel anda 7 hari sebelum itu.")).replace("{0}", day));
        ui.add_space(8.0);
    }
    for p in v["periods"].as_array().into_iter().flatten() {
        let [start, end, due] = ["start", "end", "deadline"].map(|k| view::plain(&p[k]));
        style::card(ui, |ui| {
            ui.set_width(ui.available_width().min(760.0));
            ui.label(egui::RichText::new(format!("{start}  {}  {end}", t(("to", "hingga")))).font(style::bold(16.0)));
            ui.weak(t(("File by {0}", "Failkan sebelum {0}")).replace("{0}", &due));
            ui.horizontal_wrapped(|ui| {
                if p["ended"] != true {
                    style::chip(ui, t(("Still running", "Masih berjalan")), style::SLATE);
                }
                for a in &s.row[..3] {
                    let r = ui.button(t(a.label));
                    r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, format!("{}: {start}", t(a.label))));
                    if r.clicked() {
                        hit = Some(Click::new(a, p.clone()));
                    }
                }
            });
        });
        ui.add_space(8.0);
    }
    if let Some(day) = v["last_prepared"].as_str() {
        ui.weak(format!("{} {}", t(("Last prepared", "Terakhir disediakan")), day.get(..10).unwrap_or(day)));
    }
    ui.add_space(6.0);
    for a in cycles.iter().enumerate().filter(|(i, _)| v["parity"] != *i as i64 + 1).map(|x| x.1) {
        ui.horizontal_wrapped(|ui| {
            ui.weak(t(("Wrong months?", "Bulan salah?")));
            if ui.button(format!("{} {}", t(("Change to", "Tukar kepada")), t(a.label))).clicked() {
                hit = Some(Click::new(a, Value::Null));
            }
        });
    }
    ui.weak(t(("Prepared from LARIS records for you to file on MySST yourself. Check with your tax agent.", "Disediakan daripada rekod LARIS untuk anda failkan sendiri di MySST. Semak dengan ejen cukai anda.")));
    hit
}

/// Supplier quotes side by side, the best one first, each with the reason for its place.
pub fn compared(ui: &mut egui::Ui, v: &Value) {
    for q in v["quotes"].as_array().map_or(&[][..], Vec::as_slice) {
        style::card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(egui::RichText::new(view::plain(&q["supplier"])).font(style::bold(15.0)));
                if q["best"] == true {
                    style::chip(ui, &crate::i18n::label("best"), style::GREEN);
                }
                if q["supplier"] == v["fastest"] {
                    style::chip(ui, &crate::i18n::label("fastest"), style::SLATE);
                }
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| ui.label(egui::RichText::new(format!("RM {}", view::show("total", &q["total"]))).font(style::bold(15.0))));
            });
            ui.label(view::plain(&q["why"]));
            ui.weak(["lead_days", "on_time_pct"].map(|k| format!("{}: {}", crate::i18n::label(k), view::plain(&q[k]))).join("   "));
        });
        ui.add_space(6.0);
    }
    ui.weak(view::plain(&v["note"]));
}

/// The figures of one SST period, each with the papers behind it.
pub fn sst_sheet(ui: &mut egui::Ui, v: &Value) {
    let line = |ui: &mut egui::Ui, name: &str, amount: String, size: f32| {
        ui.horizontal(|ui| {
            ui.label(egui::RichText::new(name).font(style::bold(size)));
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| ui.label(egui::RichText::new(amount).font(style::bold(size))));
        });
    };
    let money = |x: &Value| view::show("amount", x);
    let papers = |ui: &mut egui::Ui, id: &str, list: &Value| {
        let list = list.as_array().map_or(&[][..], Vec::as_slice);
        egui::CollapsingHeader::new(format!("{} ({})", t(("Papers behind this figure", "Dokumen di sebalik angka ini")), list.len())).id_salt(id).show(ui, |ui| {
            for d in list {
                ui.horizontal_wrapped(|ui| {
                    ui.label(["doc_no", "issued_on", "customer"].map(|k| view::plain(&d[k])).join("   "));
                    ui.weak(format!("{}   SST {}", money(&d["net"]), money(&d["tax"])));
                });
            }
        });
    };
    ui.weak(format!("{}  {}  {}", view::plain(&v["period"]["from"]), t(("to", "hingga")), view::plain(&v["period"]["to"])));
    ui.add_space(6.0);
    let sections = v["sections"].as_array().map_or(&[][..], Vec::as_slice);
    let has = |k: &str| v[k]["documents"].as_array().is_some_and(|d| !d.is_empty());
    if sections.is_empty() && !has("not_taxed") && !has("credit_notes") {
        ui.label(t(("No invoices in this period.", "Tiada invois dalam tempoh ini.")));
    }
    for g in sections {
        let rate = view::plain(&g["rate"]);
        line(ui, &format!("{} {rate}%", t(("Taxable sales at", "Jualan bercukai pada"))), money(&g["net"]), 15.0);
        line(ui, t(("SST charged", "SST dikenakan")), money(&g["tax"]), 14.0);
        papers(ui, &rate, &g["documents"]);
        ui.separator();
    }
    if has("not_taxed") {
        line(ui, t(("Sales without SST (exempt or not taxed)", "Jualan tanpa SST (dikecualikan atau tidak dikenakan)")), money(&v["not_taxed"]["net"]), 15.0);
        papers(ui, "none", &v["not_taxed"]["documents"]);
        ui.separator();
    }
    if has("credit_notes") {
        line(ui, t(("Credit notes taken off", "Nota kredit ditolak")), format!("-{}", money(&v["totals"]["credit_notes_taxed"])), 15.0);
        line(ui, t(("SST taken off", "SST ditolak")), format!("-{}", money(&v["totals"]["credit_notes_tax"])), 14.0);
        papers(ui, "credit", &v["credit_notes"]["documents"]);
        ui.separator();
    }
    line(ui, t(("SST to declare", "SST untuk diisytihar")), money(&v["totals"]["tax_payable"]), 19.0);
    ui.weak(t(("The grouping follows the meaning of each figure. Compare it with the boxes of the official form.", "Pengumpulan mengikut maksud setiap angka. Bandingkan dengan kotak pada borang rasmi.")));
}

#[cfg(test)]
mod tests {
    #[test]
    fn sizes_read_like_the_website() {
        assert_eq!([512.0, 5_242_880.0, 1_610_612_736.0].map(super::size), ["0 KB", "5.0 MB", "1.50 GB"]);
    }
}
