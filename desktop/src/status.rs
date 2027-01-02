//! System status in plain words: each service with what its state means, each problem with what to do.
use crate::i18n::{self, t};
use crate::status_words::{CODES, REASONS, SERVICES, STATES};
use crate::style;
use eframe::egui::{self, Color32};
use serde_json::Value;

fn word(table: &[(&'static str, &'static str, &'static str)], key: &str) -> Option<&'static str> {
    table.iter().find(|x| x.0 == key).map(|x| t((x.1, x.2)))
}

/// A readable name even for something newer than this program.
fn name(table: &[(&'static str, &'static str, &'static str)], key: &str) -> String {
    word(table, key).map_or_else(|| i18n::label(key), str::to_string)
}

fn hue(state: &str) -> Color32 {
    match state {
        "ok" => style::GREEN,
        "set" => style::SLATE,
        "warn" => style::ORANGE,
        "down" => style::RED,
        _ => Color32::GRAY,
    }
}

/// What the state means for the person, in one line.
fn meaning(service: &Value) -> String {
    if let Some(why) = service["why"].as_str() {
        return format!("{}: {}", t(("Check failed", "Semakan gagal")), name(REASONS, why));
    }
    match service["state"].as_str().unwrap_or("") {
        "ok" => match service["ms"].as_u64() {
            Some(ms) => format!("{} ({ms} ms)", t(("Checked, it answered", "Disemak, ia menjawab"))),
            None => t(("Checked and working", "Disemak dan berfungsi")).into(),
        },
        "set" => t(("Ready, but not tested yet. Press Check now.", "Sedia, tetapi belum diuji. Tekan Semak sekarang.")).into(),
        "off" => t(("Not switched on. LARIS works without it.", "Belum dihidupkan. LARIS berfungsi tanpanya.")).into(),
        "warn" => t(("Working, with a problem", "Berfungsi, tetapi ada masalah")).into(),
        "down" => t(("Not working", "Tidak berfungsi")).into(),
        _ => String::new(),
    }
}

/// (message, how to fix) in the person's language.
fn text(item: &Value) -> (String, String) {
    let part = |k: &str| item[k].as_str().unwrap_or("").to_string();
    let (message, fix, code) = (part("message"), part("fix"), part("code"));
    let leveled = format!("{code}:{}", part("level"));
    let found = CODES.iter().find(|x| x.0 == leveled).or_else(|| CODES.iter().find(|x| x.0 == code));
    match found {
        Some((_, m, f)) if i18n::malay() => {
            let n: String = message.chars().skip_while(|c| !c.is_ascii_digit()).take_while(char::is_ascii_digit).collect();
            let v = fix.strip_prefix("Set ").and_then(|s| s.split_once(" in Secrets")).map_or("", |x| x.0);
            let fill = |s: &str| s.replace("{n}", &n).replace("{v}", v);
            (fill(m), fill(f))
        }
        _ => (message, fix),
    }
}

/// True when "Check now" was pressed.
pub fn page(ui: &mut egui::Ui, v: &Value) -> bool {
    let empty = Vec::new();
    let items = v["items"].as_array().unwrap_or(&empty);
    let mut check = false;
    let (tone, summary) = match v["level"].as_str().unwrap_or("ok") {
        "critical" => (style::RED, t(("Something important needs fixing", "Ada perkara penting perlu dibaiki"))),
        "warn" => (style::ORANGE, t(("Working, but some things need attention", "Berfungsi, tetapi ada perkara perlu diberi perhatian"))),
        _ => (style::GREEN, t(("Everything important is working", "Semua yang penting berfungsi"))),
    };
    style::banner(ui, tone, summary);

    if let Some(services) = v["services"].as_array() {
        ui.add_space(12.0);
        ui.horizontal(|ui| {
            ui.label(egui::RichText::new(t(("Services", "Perkhidmatan"))).font(style::bold(18.0)));
            check = ui.add(style::primary(t(("Check now", "Semak sekarang")))).clicked();
        });
        let mut sorted: Vec<&Value> = services.iter().collect();
        let rank = |s: &&Value| ["down", "warn", "set", "ok", "off"].iter().position(|x| s["state"] == **x);
        sorted.sort_by_key(rank);
        style::rows(ui, &sorted, 250.0, |ui, s| {
                let state = s["state"].as_str().unwrap_or("");
                style::card(ui, |ui| {
                    ui.vertical(|ui| {
                        ui.set_width(250.0);
                        ui.set_min_height(86.0);
                        let by = s["by"].as_str().map(|b| format!(" ({b})")).unwrap_or_default();
                        ui.label(egui::RichText::new(format!("{}{by}", name(SERVICES, s["key"].as_str().unwrap_or("")))).font(style::bold(15.0)));
                        style::chip(ui, &name(STATES, state), hue(state));
                        ui.add(egui::Label::new(egui::RichText::new(meaning(s)).weak()).wrap());
                    });
                });
        });
    }

    for (level, title, colour) in [
        ("critical", ("Fix now", "Baiki sekarang"), style::RED),
        ("warn", ("Needs attention", "Perlu perhatian"), style::ORANGE),
        ("info", ("Good to know", "Untuk makluman"), style::SLATE),
    ] {
        let mine: Vec<&Value> = items.iter().filter(|i| i["level"] == level).collect();
        if mine.is_empty() {
            continue;
        }
        ui.add_space(14.0);
        ui.label(egui::RichText::new(t(title)).font(style::bold(18.0)));
        for item in mine {
            let (message, fix) = text(item);
            style::card(ui, |ui| {
                ui.set_width(ui.available_width().min(820.0));
                ui.horizontal(|ui| {
                    let (dot, _) = ui.allocate_exact_size(egui::Vec2::splat(12.0), egui::Sense::hover());
                    ui.painter().circle_filled(dot.center(), 5.0, colour);
                    ui.add(egui::Label::new(egui::RichText::new(message).font(style::bold(15.0))).wrap());
                });
                ui.add(egui::Label::new(format!("{} {fix}", t(("How to fix:", "Cara membetulkan:")))).wrap());
            });
        }
    }
    check
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A check added to the server must get its wording here too.
    #[test]
    fn every_server_code_and_service_has_wording() {
        let server = include_str!("../../src/health.py");
        let quoted = |after: &str| -> Vec<&str> {
            server.split(after).skip(1).filter_map(|rest| rest.split('"').nth(1)).filter(|c| !c.is_empty()).collect()
        };
        let codes: Vec<&str> = server
            .split("_item(")
            .skip(2) // the first is the definition
            // the code is the first quoted word with an underscore (the level before it has none)
            .filter_map(|rest| rest.split("\ndef ").next().unwrap_or("").split('"').skip(1).step_by(2).find(|c| c.contains('_') && c.chars().all(|c| c.is_ascii_lowercase() || c == '_')))
            .collect();
        assert!(codes.len() > 15, "{codes:?}");
        for c in codes {
            assert!(CODES.iter().any(|x| x.0 == c || x.0.starts_with(&format!("{c}:"))), "no Malay wording for {c}");
        }
        // src/backup_state.py holds the backup codes (health.py passes them on as they are)
        let backup = include_str!("../../src/backup_state.py");
        for c in backup.split("out(\"").skip(1).filter_map(|r| r.split('"').nth(2)).filter(|c| c.contains('_')) {
            assert!(CODES.iter().any(|x| x.0 == c) || c == "backup_ok" || c == "restore_drill_failed", "no Malay wording for {c}");
        }
        let services = quoted("add(");
        assert!(services.len() > 8, "{services:?}");
        for s in services.iter().filter(|s| s.chars().all(|c| c.is_ascii_lowercase() || c == '_')) {
            assert!(word(SERVICES, s).is_some(), "no name for service {s}");
        }
    }
}
