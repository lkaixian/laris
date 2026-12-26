//! What was read from a file, to check before anything is saved: money in from a bank statement, a list of customers, a supplier's price list.
//! Same rules as web/src/Finance.tsx (BankMatch), ContactImport.tsx and Extras.tsx (PriceImport).
use crate::api::{self, Body, Client, Load};
use crate::i18n::{self, t};
use crate::{style, view};
use eframe::egui::{self, RichText};
use serde_json::{json, Value};

/// How many rows are drawn; all of them are sent.
const SHOWN: usize = 100;

enum Kind {
    Bank,
    Contacts { twice: &'static str },
    /// The column of the item, price, unit and quantity.
    Prices { supplier: String, cols: [Option<usize>; 4] },
}

pub struct Review {
    kind: Kind,
    read: Value,
    /// The row being recorded (bank only) and its answer.
    sending: (usize, Load<Value>),
    error: String,
    saved: bool,
}

pub enum Next {
    Stay,
    /// Closed; true when something was saved.
    Close(bool),
    Say(String),
    OpenDoc(String),
}

fn say(l: i18n::L, parts: &[&str]) -> String {
    parts.iter().enumerate().fold(t(l).to_string(), |s, (i, p)| s.replace(&format!("{{{i}}}"), p))
}

fn n(v: &Value) -> String {
    v.as_i64().unwrap_or(0).to_string()
}

fn cell(row: &Value, col: Option<usize>) -> &str {
    col.and_then(|c| row[c].as_str()).unwrap_or("").trim()
}

/// Which column is which, from the names in the first row.
fn guess(head: &Value) -> [Option<usize>; 4] {
    let names: Vec<String> = head.as_array().into_iter().flatten().map(|h| h.as_str().unwrap_or("").to_lowercase()).collect();
    let find = |words: &[&str], not: &str| names.iter().position(|h| words.iter().any(|w| h.contains(w)) && (not.is_empty() || !h.contains(not)));
    [
        find(&["item", "desc", "product", "name", "barang"], "").or(Some(0)),
        find(&["price", "harga", "cost", "rate"], ""),
        find(&["uom", "unit"], "price"),
        find(&["qty", "quantity", "kuantiti", "moq"], ""),
    ]
}

/// The lines with an item, a price and a quantity; the rest is left out.
fn price_lines(rows: &[Value], cols: [Option<usize>; 4]) -> Vec<Value> {
    let number = |s: &str| s.bytes().all(|b| b.is_ascii_digit() || b == b'.') && s.parse::<f64>().is_ok();
    let cut = |s: &str, n: usize| s.chars().take(n).collect::<String>();
    rows.iter()
        .skip(1)
        .filter_map(|r| {
            let item = cell(r, cols[0]);
            let price: String = cell(r, cols[1]).chars().filter(|c| *c != ',' && !c.is_whitespace()).collect();
            let price = if price.to_lowercase().starts_with("rm") { price[2..].to_string() } else { price };
            let qty = Some(cell(r, cols[3]).replace(',', "")).filter(|q| !q.is_empty()).unwrap_or_else(|| "1".into());
            let unit = Some(cell(r, cols[2])).filter(|u| !u.is_empty()).unwrap_or("pcs");
            let good = !item.is_empty() && number(&price) && number(&qty) && qty.parse::<f64>().is_ok_and(|q| q > 0.0);
            good.then(|| json!({ "description": cut(item, 500), "qty": qty, "uom": cut(unit, 20), "unit_price": price }))
        })
        .collect()
}

impl Review {
    /// The answer of an upload that only reads, by its address.
    pub fn of(path: &str, read: Value) -> Option<Self> {
        let kind = match path {
            "/api/bank/preview" => Kind::Bank,
            "/api/import/contacts/preview" => Kind::Contacts { twice: "skip" },
            "/api/import/price-list/preview" => Kind::Prices { supplier: String::new(), cols: guess(&read["rows"][0]) },
            _ => return None,
        };
        let read = if read.is_array() { json!({ "rows": read }) } else { read };
        read["rows"].is_array().then(|| Review { kind, read, sending: (0, Load::default()), error: String::new(), saved: false })
    }

    fn send(&mut self, ctx: &egui::Context, client: &Client, row: usize, path: String, body: Value) {
        let c = client.clone();
        self.error.clear();
        self.sending = (row, Load::start(ctx, move || c.call("POST", &path, Body::Json(body)).map(|r| r.json())));
    }

    fn arrived(&mut self) -> Next {
        if !self.sending.1.poll() {
            return Next::Stay;
        }
        match self.sending.1.val.take() {
            Some(Err(e)) => self.error = e.text(),
            Some(Ok(v)) => {
                self.saved = true;
                match self.kind {
                    Kind::Bank => self.read["rows"][self.sending.0]["recorded"] = json!(true),
                    Kind::Contacts { .. } => return Next::Say(say(("{0} added, {1} updated, {2} skipped.", "{0} ditambah, {1} dikemas kini, {2} dilangkau."), &[&n(&v["added"]), &n(&v["updated"]), &n(&v["skipped"])])),
                    Kind::Prices { .. } => return Next::OpenDoc(v["id"].as_str().unwrap_or("").into()),
                }
            }
            None => {}
        }
        Next::Stay
    }

    pub fn show(&mut self, ctx: &egui::Context, client: &Client) -> Next {
        let next = self.arrived();
        if !matches!(next, Next::Stay) {
            return next;
        }
        let busy = self.sending.1.busy();
        let mut post = None;
        let mut close = false;
        let window = egui::Modal::new(egui::Id::unique("review")).show(ctx, |ui| {
            ui.set_width((ctx.content_rect().width() - 60.0).min(780.0));
            let (title, about) = match self.kind {
                Kind::Bank => (("Money in, from your statement", "Wang masuk, daripada penyata anda"), ("Check each match, then record it. Nothing is recorded before that.", "Semak setiap padanan, kemudian rekod. Tiada apa direkodkan sebelum itu.")),
                Kind::Contacts { .. } => (("Import customers", "Import pelanggan"), ("Nothing is saved until you press Import. An import can be undone for 24 hours.", "Tiada apa disimpan sehingga anda tekan Import. Import boleh dibatalkan dalam 24 jam.")),
                Kind::Prices { .. } => (("Import a price list", "Import senarai harga"), ("Match the columns, then import. No price is used before you review it.", "Padankan lajur, kemudian import. Tiada harga digunakan sebelum anda semak.")),
            };
            ui.label(RichText::new(t(title)).font(style::bold(20.0)));
            ui.weak(t(about));
            ui.add_space(8.0);
            if !self.error.is_empty() {
                style::banner(ui, style::RED, &self.error);
                ui.add_space(8.0);
            }
            let rows = self.read["rows"].as_array().map_or(&[][..], Vec::as_slice);
            let tall = (ctx.content_rect().height() - 330.0).clamp(140.0, 460.0);
            let mut go = None;
            match &mut self.kind {
                Kind::Bank => {
                    if rows.is_empty() {
                        ui.label(t(("No money-in lines were found in this file.", "Tiada baris wang masuk dalam fail ini.")));
                    }
                    egui::ScrollArea::vertical().max_height(tall).show(ui, |ui| {
                        for (i, x) in rows.iter().enumerate() {
                            if let Some(m) = bank_row(ui, x, busy) {
                                post = Some((i, format!("/api/jobs/{}/payments", m["job_id"].as_str().unwrap_or("")), json!({
                                    "amount": x["amount"], "method": "transfer", "reference": x["text"], "paid_on": x["date"], "purpose": m["purpose"], "idempotency_key": x["key"]
                                })));
                            }
                        }
                    });
                }
                Kind::Contacts { twice } => {
                    let c = &self.read["counts"];
                    ui.label(say(("{0} rows. {1} cannot be imported. {2} look like customers you already have.", "{0} baris. {1} tidak boleh diimport. {2} nampak seperti pelanggan sedia ada."), &[&n(&c["total"]), &n(&c["errors"]), &n(&c["duplicates"])]));
                    if self.read["truncated"] == true {
                        ui.label(say(("Only the first {0} rows are read.", "Hanya {0} baris pertama dibaca."), &[&n(&self.read["max_rows"])]));
                    }
                    if c["duplicates"].as_i64().unwrap_or(0) > 0 {
                        ui.add_space(4.0);
                        ui.label(RichText::new(t(("When a row matches a customer you have", "Jika baris sama dengan pelanggan sedia ada"))).font(style::bold(14.0)));
                        ui.horizontal_wrapped(|ui| {
                            for (k, l) in [("skip", ("Skip it", "Langkau")), ("update", ("Update the one I have", "Kemas kini yang sedia ada")), ("add", ("Add as a new customer", "Tambah sebagai pelanggan baharu"))] {
                                ui.radio_value(twice, k, t(l));
                            }
                        });
                    }
                    ui.add_space(6.0);
                    egui::ScrollArea::vertical().max_height(tall - 60.0).show(ui, |ui| rows.iter().take(SHOWN).for_each(|r| contact_row(ui, r)));
                    let good = rows.iter().filter(|r| r["errors"].as_array().is_none_or(Vec::is_empty)).count();
                    go = Some((say(("Import {0} customers", "Import {0} pelanggan"), &[&good.to_string()]), good > 0, "/api/import/contacts", json!({ "rows": rows, "on_duplicate": *twice })));
                }
                Kind::Prices { supplier, cols } => {
                    let r = ui.label(RichText::new(t(("Supplier name", "Nama pembekal"))).font(style::bold(14.0)));
                    ui.scope(|ui| {
                        style::outlined(ui);
                        ui.add(egui::TextEdit::singleline(supplier).align(egui::Align2::LEFT_CENTER).char_limit(120).desired_width(320.0)).labelled_by(r.id);
                    });
                    ui.horizontal_wrapped(|ui| {
                        const NAMES: [i18n::L; 4] = [("Item column", "Lajur barang"), ("Price column", "Lajur harga"), ("Unit column", "Lajur unit"), ("Quantity column", "Lajur kuantiti")];
                        for (i, name) in NAMES.into_iter().enumerate() {
                            ui.vertical(|ui| {
                                ui.set_width(170.0);
                                let l = ui.label(t(name));
                                column(ui, i, &rows.first().cloned().unwrap_or_default(), &mut cols[i], l.id);
                            });
                        }
                    });
                    let lines = price_lines(rows, *cols);
                    ui.add_space(4.0);
                    ui.label(say(("{0} lines ready, {1} left out (no item or no price).", "{0} baris sedia, {1} ditinggalkan (tiada barang atau harga)."), &[&lines.len().to_string(), &(rows.len().saturating_sub(1) - lines.len()).to_string()]));
                    if self.read["more"] == true {
                        ui.label(say(("Only the first {0} rows are read.", "Hanya {0} baris pertama dibaca."), &["200"]));
                    }
                    egui::ScrollArea::vertical().max_height(tall - 110.0).show(ui, |ui| {
                        for l in lines.iter().take(SHOWN) {
                            let much = format!("{} {}   {}", view::plain(&l["qty"]), view::plain(&l["uom"]), view::show("unit_price", &l["unit_price"]));
                            split(ui, &view::plain(&l["description"]), &much);
                        }
                    });
                    let ready = !lines.is_empty() && !supplier.trim().is_empty();
                    if supplier.trim().is_empty() {
                        ui.add_space(4.0);
                        ui.label(RichText::new(t(("Type the supplier's name to import.", "Taip nama pembekal untuk import."))).color(style::shade(style::ORANGE)));
                    }
                    go = Some((say(("Import {0} lines", "Import {0} baris"), &[&lines.len().to_string()]), ready, "/api/documents/manual", json!({ "supplier": supplier.trim(), "lines": lines })));
                }
            }
            ui.add_space(12.0);
            ui.horizontal(|ui| {
                if let Some((words, ready, path, body)) = go {
                    if ui.add_enabled(ready && !busy, style::primary(&words)).clicked() {
                        post = Some((0, path.into(), body));
                    }
                }
                close = ui.add_enabled(!busy, egui::Button::new(t(("Close", "Tutup"))).min_size(egui::vec2(84.0, 36.0))).clicked();
                if busy {
                    ui.spinner();
                }
            });
        });
        if let Some((row, path, body)) = post {
            self.send(ctx, client, row, path, body);
        } else if !busy && (close || window.should_close()) {
            return Next::Close(self.saved);
        }
        Next::Stay
    }
}

/// A text that wraps, with a short one at the right.
fn split(ui: &mut egui::Ui, left: &str, right: &str) {
    ui.horizontal(|ui| {
        ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
            ui.label(RichText::new(right).font(style::bold(14.0)));
            ui.with_layout(egui::Layout::left_to_right(egui::Align::Center), |ui| ui.add(egui::Label::new(left).truncate()));
        });
    });
    ui.separator();
}

/// One line of the statement. Returns the order the person records it for.
fn bank_row<'a>(ui: &mut egui::Ui, x: &'a Value, busy: bool) -> Option<&'a Value> {
    let mut hit = None;
    style::card(ui, |ui| {
        ui.set_width(ui.available_width());
        ui.horizontal_wrapped(|ui| {
            ui.label(RichText::new(view::show("amount", &x["amount"])).font(style::bold(16.0)));
            ui.weak(view::show("date", &x["date"]));
            ui.label(view::plain(&x["text"]));
        });
        let matches = x["matches"].as_array().map_or(&[][..], Vec::as_slice);
        if x["recorded"] == true {
            style::chip(ui, t(("Recorded", "Direkodkan")), style::GREEN);
            return;
        }
        if x["maybe_recorded"] == true {
            style::banner(ui, style::ORANGE, t(("A payment of this amount on this date was already entered by hand.", "Bayaran jumlah dan tarikh ini sudah dimasukkan secara manual.")));
        }
        if matches.is_empty() {
            ui.weak(t(("No matching order", "Tiada pesanan sepadan")));
        }
        for m in matches {
            let who = format!("{} ({}, {})", view::plain(&m["customer"]), view::plain(&m["ref"]), view::show("balance", &m["balance"]));
            if ui.add_enabled(!busy, egui::Button::new(say(("Record for {0}", "Rekod untuk {0}"), &[&who])).wrap()).clicked() {
                hit = Some(m);
            }
        }
    });
    ui.add_space(6.0);
    hit
}

fn contact_row(ui: &mut egui::Ui, r: &Value) {
    let name = view::plain(&r["name"]);
    let reach = [&r["phone"], &r["email"]].map(view::plain).into_iter().filter(|s| !s.is_empty()).collect::<Vec<_>>().join("   ");
    ui.horizontal_wrapped(|ui| {
        ui.label(RichText::new(if name.is_empty() { "-" } else { &name }).font(style::bold(14.5)));
        ui.label(reach);
    });
    let mut notes: Vec<String> = ["errors", "warnings"].iter().flat_map(|k| r[*k].as_array().into_iter().flatten()).map(|v| match v.as_str() {
        Some("no name") => t(("No name", "Tiada nama")).to_string(),
        Some("name is over 120 characters") => t(("The name is too long", "Nama terlalu panjang")).to_string(),
        _ => view::plain(v),
    }).collect();
    if let Some(row) = r["dup"]["in_file"].as_i64() {
        notes.push(say(("Repeated in this file (row {0})", "Berulang dalam fail ini (baris {0})"), &[&row.to_string()]));
    } else if let Some(kind) = r["dup"]["kind"].as_str() {
        notes.push(say(("{0}: same as {1}", "{0}: sama dengan {1}"), &[&i18n::label(kind), &view::plain(&r["dup"]["with"])]));
    }
    if !notes.is_empty() {
        let hue = if r["errors"].as_array().is_some_and(|e| !e.is_empty()) { style::RED } else { style::ORANGE };
        ui.add(egui::Label::new(RichText::new(notes.join("; ")).color(style::shade(hue))).wrap());
    }
    ui.separator();
}

fn column(ui: &mut egui::Ui, id: usize, head: &Value, picked: &mut Option<usize>, label: egui::Id) {
    let name = |i: usize| Some(cell(head, Some(i))).filter(|s| !s.is_empty()).map_or_else(|| (i + 1).to_string(), Into::into);
    let none = match id {
        2 => t(("none (use pcs)", "tiada (guna pcs)")),
        3 => t(("none (use 1)", "tiada (guna 1)")),
        _ => "-",
    };
    let now = picked.map_or_else(|| none.to_string(), name);
    let r = egui::ComboBox::from_id_salt(("column", id)).width(160.0).selected_text(now).truncate().show_ui(ui, |ui| {
        if id > 1 {
            ui.selectable_value(picked, None, none);
        }
        for i in 0..head.as_array().map_or(0, Vec::len) {
            ui.selectable_value(picked, Some(i), name(i));
        }
    });
    r.response.labelled_by(label);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_price_list_finds_its_columns_and_leaves_bad_lines_out() {
        let rows = [json!(["No", "Unit price", "Product", "UOM", "MOQ"]), json!(["1", "RM 1,250.50", "Steel plate", "sheet", "1,000"]), json!(["2", "ask", "Bolt", "", ""]), json!(["3", "0.40", "Nut", "", ""]), json!(["4", "2", "", "", ""]), json!(["5", "2", "Washer", "", "0"])];
        let cols = guess(&rows[0]);
        assert_eq!(cols, [Some(2), Some(1), Some(3), Some(4)]);
        let l = price_lines(&rows, cols);
        assert_eq!(l, [json!({"description": "Steel plate", "qty": "1000", "uom": "sheet", "unit_price": "1250.50"}), json!({"description": "Nut", "qty": "1", "uom": "pcs", "unit_price": "0.40"})]);
    }

    #[test]
    fn only_a_recorded_line_is_marked_and_a_refusal_keeps_the_window_open() {
        let mut r = Review::of("/api/bank/preview", json!([{"key": "bank:1"}, {"key": "bank:2"}])).unwrap();
        r.sending = (1, Load::start(&egui::Context::default(), || Ok(json!({"payment": {}}))));
        let wait = |r: &mut Review| while r.sending.1.busy() { let _ = r.arrived(); std::thread::yield_now(); };
        wait(&mut r);
        assert!(r.saved && r.read["rows"][1]["recorded"] == true && r.read["rows"][0]["recorded"].is_null());
        r.sending = (0, Load::start(&egui::Context::default(), || Err(api::ApiError::local("more than the balance"))));
        wait(&mut r);
        assert!(r.error.contains("more than the balance") && r.read["rows"][0]["recorded"].is_null());
        assert!(Review::of("/api/bank/preview", json!({"error": 1})).is_none());
    }
}
