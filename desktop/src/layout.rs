//! What each paper shows and in what order: the desktop side of web/src/LayoutEditor.tsx (rules in src/doc_layout.py).
use crate::api::{self, Body, Client, Load};
use crate::i18n::{t, L};
use crate::screens::Screen;
use crate::view::Click;
use crate::{style, toast};
use eframe::egui::{self, RichText};
use serde_json::{json, Value};

const KINDS: [(&str, L); 6] = [
    ("quotation", ("Quotation", "Sebut harga")),
    ("proforma", ("Proforma (deposit)", "Proforma (deposit)")),
    ("delivery_order", ("Delivery order", "Pesanan penghantaran")),
    ("invoice", ("Invoice", "Invois")),
    ("receipt", ("Receipt", "Resit")),
    ("credit_note", ("Credit note", "Nota kredit")),
];
const BLOCKS: [(&str, L); 11] = [
    ("header", ("Your business header", "Pengepala perniagaan")),
    ("meta", ("Title, number and dates", "Tajuk, nombor dan tarikh")),
    ("parties", ("Customer", "Pelanggan")),
    ("lines", ("Items", "Item")),
    ("totals", ("Totals", "Jumlah")),
    ("deposit", ("Deposit and balance", "Deposit dan baki")),
    ("terms", ("Terms", "Terma")),
    ("bank", ("Bank details", "Butiran bank")),
    ("signature", ("Signature", "Tandatangan")),
    ("chop", ("Company chop", "Cop syarikat")),
    ("footer", ("Footer", "Kaki")),
];
const COLS: [(&str, L); 7] = [
    ("no", ("Number", "Nombor")),
    ("description", ("Description", "Perihal")),
    ("qty", ("Quantity", "Kuantiti")),
    ("uom", ("Unit", "Unit")),
    ("unit_price", ("Unit price", "Harga seunit")),
    ("discount", ("Discount", "Diskaun")),
    ("amount", ("Amount", "Jumlah")),
];
const STYLES: [(&str, L); 3] = [("simple", ("Simple", "Ringkas")), ("classic", ("Classic", "Klasik")), ("band", ("Colour band", "Jalur warna"))];

pub struct Editor {
    kind: &'static str,
    /// As the server has it, and as it is being changed.
    kept: Load<Value>,
    now: Value,
    saving: Load<Value>,
}

impl Default for Editor {
    fn default() -> Self {
        Editor { kind: KINDS[0].0, kept: Load::default(), now: Value::Null, saving: Load::default() }
    }
}

fn names(v: &Value) -> Vec<String> {
    v.as_array().into_iter().flatten().filter_map(|x| x.as_str().map(Into::into)).collect()
}

fn word(list: &[(&str, L)], key: &str) -> String {
    list.iter().find(|x| x.0 == key).map_or_else(|| key.to_string(), |x| t(x.1).to_string())
}

/// Ticks one name on or off. Parts go to the end of the paper; columns keep their fixed order.
fn flip(list: &Value, name: &str, order: Option<&[(&str, L)]>) -> Value {
    let mut out = names(list);
    match out.iter().position(|x| x == name) {
        Some(i) => {
            out.remove(i);
        }
        None => out.push(name.into()),
    }
    if let Some(order) = order {
        out.sort_by_key(|x| order.iter().position(|o| o.0 == x));
    }
    json!(out)
}

/// What is sent: the kind is in the address, and an empty footer text is left out.
fn to_send(now: &Value) -> Value {
    let mut v = now.clone();
    if let Some(o) = v.as_object_mut() {
        o.remove("kind");
        if o.get("footer_text").and_then(Value::as_str).is_none_or(|s| s.trim().is_empty()) {
            o.remove("footer_text");
        }
    }
    v
}

impl Editor {
    /// Fills the choices from a photo of the shop's own paper. Nothing is saved yet.
    pub fn take(&mut self, spec: Value) {
        if spec["kind"] == self.kind && spec["blocks"].is_array() {
            self.now = spec;
        }
    }

    #[cfg(test)]
    pub fn demo(&mut self) {
        let v = json!({"kind": "quotation", "blocks": ["header", "meta", "parties", "lines", "totals", "terms", "bank", "footer"], "columns": ["no", "description", "qty", "uom", "unit_price", "amount"], "style": "simple", "font_size": 10, "show_prices": true, "footer_text": "Thank you"});
        (self.now, self.kept) = (v.clone(), Load::done(Ok(v)));
    }

    /// The screen's actions, in order: match my paper, save a sample.
    pub fn show(&mut self, ui: &mut egui::Ui, client: &Client, s: &Screen) -> Option<Click> {
        let path = format!("/api/settings/doc-layout/{}", self.kind);
        if self.kept.val.is_none() && !self.kept.busy() {
            self.kept = api::get(ui.ctx(), client, path.clone());
        }
        if self.kept.poll() {
            self.now = self.kept.ok().cloned().unwrap_or_default();
        }
        if self.saving.poll() {
            match self.saving.val.take() {
                Some(Ok(v)) => {
                    toast::push(toast::Kind::Success, t(("Saved. Papers already issued do not change.", "Disimpan. Dokumen yang sudah dikeluarkan tidak berubah.")));
                    self.now = v.clone();
                    self.kept.val = Some(Ok(v));
                }
                Some(Err(e)) => toast::push(toast::Kind::Error, e.text()),
                None => {}
            }
        }
        let mut hit = None;
        ui.horizontal_wrapped(|ui| {
            for (k, name) in KINDS {
                if ui.selectable_label(self.kind == k, t(name)).clicked() && self.kind != k {
                    *self = Editor { kind: k, ..Default::default() };
                }
            }
        });
        ui.add_space(8.0);
        let Some(Ok(kept)) = &self.kept.val else {
            match &self.kept.val {
                Some(Err(e)) => style::banner(ui, style::RED, &e.text()),
                _ => drop(ui.spinner()),
            }
            return None;
        };
        let changed = to_send(&self.now) != to_send(kept);
        let busy = self.saving.busy();
        let mut put = None;
        ui.set_max_width(760.0);
        style::card(ui, |ui| {
            ui.set_width(ui.available_width());
            style::section(ui, t(("Parts, top to bottom", "Bahagian, atas ke bawah")));
            let shown = names(&self.now["blocks"]);
            let hidden = BLOCKS.iter().map(|b| b.0.to_string()).filter(|b| !shown.contains(b));
            for (i, b) in shown.iter().cloned().chain(hidden).enumerate() {
                let (mut on, name) = (i < shown.len(), word(&BLOCKS, &b));
                ui.horizontal(|ui| {
                    if style::check(ui, &mut on, RichText::new(&name).font(style::bold(14.5))).changed() {
                        self.now["blocks"] = flip(&self.now["blocks"], &b, None);
                    }
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        for (words, to) in [(("Move down", "Turunkan"), i as i64 + 1), (("Move up", "Naikkan"), i as i64 - 1)] {
                            let can = i < shown.len() && (0..shown.len() as i64).contains(&to);
                            let r = ui.add_enabled(can, egui::Button::new(t(words)).min_size(egui::vec2(96.0, 32.0)));
                            r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, can, format!("{}: {name}", t(words))));
                            if r.clicked() {
                                let mut order = shown.clone();
                                order.swap(i, to as usize);
                                self.now["blocks"] = json!(order);
                            }
                        }
                    });
                });
            }
        });
        ui.add_space(8.0);
        style::card(ui, |ui| {
            ui.set_width(ui.available_width());
            style::section(ui, t(("Item columns", "Lajur item")));
            ui.horizontal_wrapped(|ui| {
                let now = names(&self.now["columns"]);
                for (c, name) in COLS {
                    let mut on = now.iter().any(|x| x == c);
                    if style::check(ui, &mut on, t(name)).changed() {
                        self.now["columns"] = flip(&self.now["columns"], c, Some(&COLS));
                    }
                }
            });
            let mut prices = self.now["show_prices"] == true;
            if style::check(ui, &mut prices, t(("Show prices", "Papar harga"))).changed() {
                self.now["show_prices"] = json!(prices);
            }
            style::section(ui, t(("Look", "Gaya")));
            ui.horizontal_wrapped(|ui| {
                for (k, name) in STYLES {
                    if ui.radio(self.now["style"] == k, t(name)).clicked() {
                        self.now["style"] = json!(k);
                    }
                }
            });
            let mut size = self.now["font_size"].as_f64().unwrap_or(10.0);
            if ui.add(egui::Slider::new(&mut size, 7.0..=14.0).step_by(0.5).text(t(("Text size", "Saiz teks")))).changed() {
                self.now["font_size"] = json!(size);
            }
            ui.add_space(4.0);
            let l = ui.label(t(("Footer text", "Teks kaki")));
            let mut foot = self.now["footer_text"].as_str().unwrap_or("").to_string();
            ui.scope(|ui| {
                style::outlined(ui);
                if ui.add(egui::TextEdit::multiline(&mut foot).char_limit(300).desired_rows(2).margin(egui::Margin::symmetric(12, 8)).desired_width(f32::INFINITY)).labelled_by(l.id).changed() {
                    self.now["footer_text"] = json!(foot);
                }
            });
        });
        ui.add_space(10.0);
        ui.horizontal_wrapped(|ui| {
            let blank = names(&self.now["blocks"]).is_empty();
            if blank {
                ui.label(RichText::new(t(("Tick at least one part, or the paper is blank.", "Tanda sekurang-kurangnya satu bahagian, jika tidak dokumen kosong."))).color(style::shade(style::ORANGE)));
            }
            if ui.add_enabled(changed && !busy && !blank, style::primary(t(("Save layout", "Simpan susun atur")))).clicked() {
                put = Some(to_send(&self.now));
            }
            if ui.add_enabled(!busy, egui::Button::new(t(("Back to standard", "Kembali ke standard")))).clicked() {
                put = Some(json!({}));
            }
            for a in s.row {
                if ui.button(t(a.label)).clicked() {
                    hit = Some(Click::new(a, json!({ "kind": self.kind })));
                }
            }
            if changed {
                ui.weak(t(("Not saved yet", "Belum disimpan")));
            }
        });
        ui.add_space(4.0);
        ui.weak(t(("The sample shows the saved layout. A photo goes to the AI service, so use a blank or old paper.", "Contoh menunjukkan susun atur yang disimpan. Foto dihantar ke perkhidmatan AI, jadi guna dokumen kosong atau lama.")));
        if let Some(body) = put {
            let c = client.clone();
            self.saving = Load::start(ui.ctx(), move || c.call("PUT", &path, Body::Json(body)).map(|r| r.json()));
        }
        hit
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ticking_keeps_the_order_and_only_real_changes_are_sent() {
        assert_eq!(flip(&json!(["header", "lines"]), "header", None), json!(["lines"]));
        assert_eq!(flip(&json!(["lines"]), "bank", None), json!(["lines", "bank"]));
        assert_eq!(flip(&json!(["no", "amount"]), "qty", Some(&COLS)), json!(["no", "qty", "amount"]));
        let spec = json!({"kind": "invoice", "blocks": ["lines"], "footer_text": " "});
        assert_eq!(to_send(&spec), json!({"blocks": ["lines"]}));
        let mut e = Editor::default();
        e.take(spec);
        assert!(e.now.is_null(), "the answer for another paper is not used");
    }
}
