//! What an order needs next: the papers it has gone through, the money, and one step. The same rules as web/src/Order.tsx and orderStage.ts.
use crate::i18n::{t, L};
use crate::screens::Action;
use crate::{style, view};
use eframe::egui;
use serde_json::{json, Value};

/// An order paid in full early still has to be delivered and invoiced.
fn stage(c: &Value) -> &str {
    let st = c["stage"].as_str().unwrap_or("");
    let lines = c["delivery"]["lines"].as_array().is_some_and(|l| !l.is_empty());
    if st != "paid" || c["job"]["status"] == "done" || !lines {
        st
    } else if c["delivery"]["complete"] != true {
        "in_production"
    } else if c["invoice"].is_object() {
        "paid"
    } else {
        "delivered"
    }
}

fn has(c: &Value, kind: &str) -> bool {
    c["documents"].as_array().is_some_and(|d| d.iter().any(|d| d["kind"] == kind && d["status"] != "void"))
}

fn number(v: &Value) -> f64 {
    v.as_f64().or_else(|| v.as_str()?.parse().ok()).unwrap_or(0.0)
}

/// (what to do, the button of the order that does it). No button: nothing for the shop to press now.
fn next(c: &Value) -> (L, &'static str) {
    let left = c["delivery"]["lines"].as_array().is_some_and(|l| l.iter().any(|x| number(&x["issued"]) < number(&x["ordered"])));
    match stage(c) {
        "awaiting_deposit" if !has(c, "proforma") => (("Ask for the deposit", "Minta deposit"), "Issue proforma"),
        "awaiting_deposit" => (("Check your bank, then record the deposit", "Semak bank anda, kemudian rekod deposit"), "Record payment"),
        "in_production" if left => (("When it is ready, make the delivery order", "Apabila siap, buat pesanan penghantaran"), "Create delivery order"),
        "in_production" => (("Waiting for the customer to sign for the delivery", "Menunggu pelanggan menandatangani penghantaran"), ""),
        "delivered" => (("Everything has arrived. Issue the invoice", "Semua sudah sampai. Keluarkan invois"), "Issue invoice"),
        "awaiting_payment" => (("Check your bank, then record the payment that is left", "Semak bank anda, kemudian rekod baki bayaran"), "Record payment"),
        "paid" => (("This order is finished", "Pesanan ini sudah selesai"), ""),
        _ => (("Open the documents below", "Buka dokumen di bawah"), ""),
    }
}

/// What the form of the next step starts with.
fn facts(c: &Value) -> Value {
    let deposit = stage(c) == "awaiting_deposit";
    let due = if deposit { number(&c["deposit"]["amount"]) - number(&c["deposit"]["paid"]) } else { number(&c["balance"]) };
    // 50 is the server's own default when nothing was agreed on the quote
    let pct = Some(number(&c["job"]["quote_deposit_pct"])).filter(|p| *p > 0.0).unwrap_or(50.0);
    json!({"due_amount": if due > 0.0 { format!("{due:.2}") } else { String::new() }, "due_for": if deposit { "deposit" } else { "balance" }, "agreed_pct": pct.to_string()})
}

/// `offered`: the order's own buttons this person may press. Returns the one pressed and the row for its form.
pub fn show(ui: &mut egui::Ui, c: &Value, order: &Value, offered: &[&'static Action], claims: &[&'static Action]) -> Option<(&'static Action, Value)> {
    let mut hit = None;
    ui.add_space(6.0);
    ui.horizontal_wrapped(|ui| {
        ui.spacing_mut().item_spacing.x = 4.0;
        const PAPERS: [(L, &str); 4] = [(("Proforma", "Proforma"), "proforma"), (("Delivery", "Penghantaran"), ""), (("Invoice", "Invois"), "invoice"), (("Receipt", "Resit"), "receipt")];
        for (i, (name, kind)) in PAPERS.iter().enumerate() {
            if i > 0 {
                ui.weak("\u{203a}");
            }
            let done = if kind.is_empty() { c["delivery"]["complete"] == true } else { has(c, kind) };
            // never by colour alone
            if done {
                let (rect, _) = ui.allocate_exact_size(egui::vec2(15.0, 15.0), egui::Sense::hover());
                style::draw(ui.painter(), rect, style::Icon::Check, style::shade(style::GREEN));
            }
            style::chip(ui, t(*name), if done { style::GREEN } else { style::SLATE }).on_hover_text(t(if done { ("Done", "Siap") } else { ("Not yet", "Belum") }));
        }
    });
    let (total, paid) = (number(&c["total"]), number(&c["paid"]));
    if total > 0.0 {
        ui.add(egui::ProgressBar::new((paid / total).clamp(0.0, 1.0) as f32).desired_height(6.0).fill(style::accent()));
        ui.weak(format!("RM {} / RM {}  \u{b7}  {} RM {}", view::show("paid", &c["paid"]), view::show("total", &c["total"]), t(("Balance", "Baki")), view::show("balance", &c["balance"])));
    }
    ui.add_space(4.0);
    style::card(ui, |ui| {
        ui.set_width(ui.available_width());
        ui.weak(t(("Next step", "Langkah seterusnya")));
        let claim = &c["claim"];
        if claim.is_object() && !claims.is_empty() {
            let mut row = claim.clone();
            row["job_id"] = c["job"]["id"].clone();
            ui.label(egui::RichText::new(format!("{} RM {}", t(("The customer says they paid", "Pelanggan kata sudah bayar")), view::show("amount", &claim["amount"]))).font(style::bold(16.0)));
            ui.weak(format!("{}  \u{b7}  {}", view::show("method", &claim["method"]), view::show("paid_on", &claim["paid_on"])));
            ui.horizontal_wrapped(|ui| {
                for (i, a) in claims.iter().filter(|a| view::matches(a.when, &row)).enumerate() {
                    if ui.add(if i == 0 { style::primary(t(a.label)) } else { egui::Button::new(t(a.label)) }).clicked() {
                        hit = Some((*a, row.clone()));
                    }
                }
            });
            return;
        }
        let (words, button) = next(c);
        ui.add(egui::Label::new(egui::RichText::new(t(words)).font(style::bold(16.0))).wrap());
        if let Some(a) = offered.iter().find(|a| a.label.0 == button) {
            if ui.add(style::primary(t(a.label))).clicked() {
                let mut row = order.clone();
                if let (Some(r), Value::Object(f)) = (row.as_object_mut(), facts(c)) {
                    r.extend(f);
                }
                hit = Some((*a, row));
            }
        } else if !button.is_empty() {
            ui.weak(t(("Someone with that permission does this step.", "Orang yang mempunyai kebenaran itu membuat langkah ini.")));
        }
    });
    hit
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_order_asks_for_one_step_at_a_time() {
        let line = |issued: i32| json!([{"ordered": "5", "issued": issued.to_string()}]);
        let c = |stage: &str, docs: Value, issued: i32, complete: bool, invoice: Value| json!({"stage": stage, "job": {"status": "doing"}, "documents": docs, "delivery": {"lines": line(issued), "complete": complete}, "invoice": invoice});
        let pf = json!([{"kind": "proforma", "status": "issued"}]);
        let button = |c: Value| next(&c).1;
        assert_eq!(button(c("awaiting_deposit", json!([]), 0, false, Value::Null)), "Issue proforma");
        assert_eq!(button(c("awaiting_deposit", json!([{"kind": "proforma", "status": "void"}]), 0, false, Value::Null)), "Issue proforma");
        assert_eq!(button(c("awaiting_deposit", pf.clone(), 0, false, Value::Null)), "Record payment");
        assert_eq!(button(c("in_production", pf.clone(), 0, false, Value::Null)), "Create delivery order");
        assert_eq!(button(c("in_production", pf.clone(), 5, false, Value::Null)), "");
        // paid in full early: still delivered, then invoiced, then finished
        assert_eq!(button(c("paid", pf.clone(), 0, false, Value::Null)), "Create delivery order");
        assert_eq!(button(c("paid", pf.clone(), 5, true, Value::Null)), "Issue invoice");
        assert_eq!(next(&c("paid", pf, 5, true, json!({"id": "x"}))).0 .0, "This order is finished");
    }

    #[test]
    fn the_form_starts_with_what_is_owed() {
        let f = facts(&json!({"stage": "awaiting_deposit", "job": {"quote_deposit_pct": "30.00"}, "deposit": {"amount": "90.00", "paid": "40.00"}, "balance": "260.00"}));
        assert_eq!(f, json!({"due_amount": "50.00", "due_for": "deposit", "agreed_pct": "30"}));
        let f = facts(&json!({"stage": "awaiting_payment", "job": {}, "balance": "260.00"}));
        assert_eq!(f, json!({"due_amount": "260.00", "due_for": "balance", "agreed_pct": "50"}));
        let buttons: Vec<&str> = crate::screens::SCREENS.iter().find(|s| s.id == "jobs").unwrap().row.iter().map(|a| a.label.0).collect();
        for b in ["Issue proforma", "Record payment", "Create delivery order", "Issue invoice"] {
            assert!(buttons.contains(&b), "the order has no button {b}");
        }
    }
}
