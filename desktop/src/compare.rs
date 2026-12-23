//! A price comparison as an answer: who to buy from, what it costs, how that compares, and the other suppliers.
use crate::i18n::{self, t};
use crate::style;
use eframe::egui;
use serde_json::Value;

/// The server sends money as text with up to four decimals.
fn number(v: &Value) -> Option<f64> {
    v.as_f64().or_else(|| v.as_str()?.parse().ok())
}

fn rm(n: f64) -> String {
    let s = format!("{:.2}", n.abs());
    let (whole, cents) = s.split_once('.').unwrap_or((&s, "00"));
    let mut grouped = String::new();
    for (i, c) in whole.chars().enumerate() {
        if i > 0 && (whole.len() - i) % 3 == 0 {
            grouped.push(',');
        }
        grouped.push(c);
    }
    format!("RM {grouped}.{cents}")
}

fn unit(uom: &str) -> &str {
    match uom {
        "pc" => t(("piece", "unit")),
        "l" => t(("litre", "liter")),
        "m" => t(("metre", "meter")),
        other => other,
    }
}

/// Why a supplier is left out.
fn reason(code: &str) -> String {
    let words = match code {
        "blocked" => ("Blocked supplier", "Pembekal disekat"),
        "below_moq" => ("Order is below their minimum", "Pesanan di bawah minimum mereka"),
        "over_stock" => ("Not enough stock", "Stok tidak cukup"),
        "too_slow" => ("Cannot arrive in time", "Tidak sempat sampai"),
        "expired" => ("Their price has expired", "Harga mereka telah tamat"),
        "missing_cert" => ("Certificate missing", "Sijil tiada"),
        "low_reliability" => ("Not reliable enough", "Kurang boleh dipercayai"),
        _ => return i18n::label(code),
    };
    t(words).to_string()
}

fn days(n: u64) -> String {
    match n {
        0 => t(("Same day", "Hari yang sama")).into(),
        1 => t(("Arrives in 1 day", "Sampai dalam 1 hari")).into(),
        n => format!("{} {n} {}", t(("Arrives in", "Sampai dalam")), t(("days", "hari"))),
    }
}

fn price_line(ui: &mut egui::Ui, row: &Value, uom: &str) {
    let l = &row["landed"];
    let mut parts = vec![days(row["offer"]["lead_days"].as_u64().unwrap_or(0))];
    if let Some(each) = number(&l["per_base_unit"]) {
        parts.push(format!("{} {} {}", rm(each), t(("per", "setiap")), unit(uom)));
    }
    let delivery = number(&l["delivery"]).unwrap_or(0.0);
    let unknown = l["missing"].as_array().is_some_and(|m| m.iter().any(|x| x == "delivery_fee"));
    parts.push(if unknown {
        t(("delivery charge not known", "caj penghantaran tidak diketahui")).into()
    } else if delivery == 0.0 {
        t(("free delivery", "penghantaran percuma")).into()
    } else {
        format!("{} {}", t(("delivery", "penghantaran")), rm(delivery))
    });
    ui.add(egui::Label::new(egui::RichText::new(parts.join("  ·  ")).weak()).wrap());
}

pub fn show(ui: &mut egui::Ui, v: &Value) {
    let uom = v["product"]["base_uom"].as_str().unwrap_or("");
    let rows = |k: &str| v[k].as_array().cloned().unwrap_or_default();
    let (good, out) = (rows("qualified"), rows("disqualified"));
    let best = &v["recommended"];
    let card = |ui: &mut egui::Ui, add: &mut dyn FnMut(&mut egui::Ui)| {
        style::card(ui, |ui| {
            ui.set_width(ui.available_width().min(760.0));
            add(ui);
        });
    };

    if best.is_object() {
        card(ui, &mut |ui| {
            style::chip(ui, t(("Best price", "Harga terbaik")), style::GREEN);
            ui.add(egui::Label::new(egui::RichText::new(best["offer"]["supplier"].as_str().unwrap_or("-")).font(style::bold(20.0))).wrap());
            if let Some(total) = number(&best["landed"]["total"]) {
                ui.label(egui::RichText::new(rm(total)).font(style::bold(28.0)));
                let got = number(&best["landed"]["base_qty"]).unwrap_or(1.0);
                ui.weak(format!("{} {got} {}, {}", t(("for", "untuk")), unit(uom), t(("delivered, tax included", "dihantar, termasuk cukai"))));
            }
            price_line(ui, best, uom);
        });
        // how the best price compares, in sentences
        let mut facts = Vec::new();
        if let Some(n) = number(&v["savings"]["vs_last_paid"]).filter(|n| n.abs() >= 0.005) {
            let how = if n > 0.0 { t(("cheaper than your last purchase", "lebih murah daripada belian terakhir anda")) } else { t(("dearer than your last purchase", "lebih mahal daripada belian terakhir anda")) };
            facts.push((if n > 0.0 { style::GREEN } else { style::ORANGE }, format!("{} {how}", rm(n))));
        }
        if let Some(n) = number(&v["savings"]["vs_market_avg"]).filter(|n| *n >= 0.005) {
            facts.push((style::GREEN, format!("{} {}", rm(n), t(("cheaper than the average supplier", "lebih murah daripada purata pembekal")))));
        }
        let c = &v["contract"];
        if let (Some(name), Some(price)) = (c["name"].as_str(), number(&c["price_per_base"])) {
            let with = c["supplier_name"].as_str().unwrap_or("");
            facts.push((style::SLATE, format!("{} \"{name}\" {} {with}: {} {} {}", t(("Your contract", "Kontrak anda")), t(("with", "dengan")), rm(price), t(("per", "setiap")), unit(uom))));
            if c["insight"]["market_cheaper"] == true {
                facts.push((style::ORANGE, t(("Buying outside the contract is cheaper right now. Worth raising at the next review.", "Membeli di luar kontrak lebih murah sekarang. Patut dibincangkan pada semakan seterusnya.")).into()));
            }
        }
        for (hue, text) in facts {
            style::banner(ui, hue, &text);
        }
    } else {
        style::banner(ui, style::ORANGE, t(("No supplier can fill this right now. See why below.", "Tiada pembekal dapat memenuhi pesanan ini sekarang. Lihat sebabnya di bawah.")));
    }

    let others: Vec<&Value> = good.iter().filter(|r| r["offer"]["id"] != best["offer"]["id"]).collect();
    if !others.is_empty() {
        ui.add_space(8.0);
        ui.label(egui::RichText::new(t(("Other suppliers", "Pembekal lain"))).font(style::bold(16.0)));
        for r in others {
            card(ui, &mut |ui| {
                ui.add(egui::Label::new(egui::RichText::new(r["offer"]["supplier"].as_str().unwrap_or("-")).font(style::bold(15.0))).wrap());
                if let Some(total) = number(&r["landed"]["total"]) {
                    let more = number(&r["delta_vs_lowest"]).filter(|n| *n >= 0.005);
                    ui.label(match more {
                        Some(n) => format!("{}  ({} {})", rm(total), rm(n), t(("more", "lebih mahal"))),
                        None => rm(total),
                    });
                }
                price_line(ui, r, uom);
            });
        }
    }
    if !out.is_empty() {
        ui.add_space(8.0);
        ui.label(egui::RichText::new(t(("Cannot be used this time", "Tidak boleh digunakan kali ini"))).font(style::bold(16.0)));
        for r in &out {
            card(ui, &mut |ui| {
                ui.add(egui::Label::new(egui::RichText::new(r["offer"]["supplier"].as_str().unwrap_or("-")).font(style::bold(15.0))).wrap());
                let why: Vec<String> = r["why_not"].as_array().into_iter().flatten().filter_map(Value::as_str).map(reason).collect();
                ui.add(egui::Label::new(why.join(", ")).wrap());
            });
        }
    }
    if best.is_object() {
        ui.weak(t(("Cheapest means the lowest total to your door. Prices are those on record; confirm with the supplier before ordering.", "Termurah bermaksud jumlah terendah sampai ke pintu anda. Harga mengikut rekod; sahkan dengan pembekal sebelum memesan.")));
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn money_reads_like_money() {
        assert_eq!(super::rm(11.5), "RM 11.50");
        assert_eq!(super::rm(-1234567.891), "RM 1,234,567.89");
    }
}
