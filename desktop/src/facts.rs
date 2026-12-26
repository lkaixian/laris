//! What a report or settings page shows of the server's answer: which facts, in what order, in plain words. A page that is not here shows everything.
use crate::i18n::{t, L};
use crate::{style, view};
use eframe::egui;
use serde_json::{json, Value};

/// (where it is in the answer, its name, the columns when it is a list)
type Fact = (&'static str, L, &'static str);

const PAGES: &[(&str, &[Fact])] = &[
    ("revenue", &[
        ("sales", ("Sales", "Jualan"), ""),
        ("goods", ("Cost of goods", "Kos barang"), ""),
        ("gross", ("Gross profit", "Untung kasar"), ""),
        ("running", ("Running costs", "Kos operasi"), ""),
        ("net", ("Net profit", "Untung bersih"), ""),
        ("money_in", ("Money in", "Wang masuk"), ""),
        ("money_out", ("Money out", "Wang keluar"), ""),
        ("to_collect", ("Still to collect", "Belum dikutip"), ""),
        ("previous.sales", ("Sales, the period before", "Jualan, tempoh sebelumnya"), ""),
        ("previous.net", ("Net profit, the period before", "Untung bersih, tempoh sebelumnya"), ""),
        ("orders_without_cost", ("Orders with no cost recorded", "Pesanan tanpa kos direkodkan"), ""),
        ("orders", ("Orders", "Pesanan"), "ref customer on sales cost gross"),
        ("expenses_by_category", ("Running costs by kind", "Kos operasi mengikut jenis"), "category amount"),
        ("series", ("Days with money in or out", "Hari ada wang masuk atau keluar"), "from money_in money_out left_over"),
    ]),
    ("reports", &[
        ("from", ("From", "Dari"), ""),
        ("to", ("To", "Hingga"), ""),
        ("figures.sales", ("Sales", "Jualan"), ""),
        ("figures.sales_before", ("Sales, the period before", "Jualan, tempoh sebelumnya"), ""),
        ("ops.quotes_sent", ("Quotes sent", "Sebut harga dihantar"), ""),
        ("ops.quotes_accepted", ("Quotes accepted", "Sebut harga dipersetujui"), ""),
        ("figures.outstanding", ("Waiting to be paid", "Menunggu bayaran"), ""),
        ("figures.late_amount", ("Of which overdue", "Daripadanya lewat"), ""),
        ("figures.supplier_cost", ("Spent with suppliers", "Dibelanjakan pada pembekal"), ""),
        ("notes.new_customers", ("New customers", "Pelanggan baharu"), ""),
        ("notes.orders_without_cost", ("Orders with no cost recorded", "Pesanan tanpa kos direkodkan"), ""),
        ("goals", ("Against your targets", "Berbanding sasaran anda"), "item so_far goal state"),
        ("funnel", ("What happened to the quotes", "Apa yang berlaku pada sebut harga"), "stage count"),
        ("analytics.customers", ("Biggest customers", "Pelanggan terbesar"), "name amount pct"),
        ("analytics.products", ("Products", "Produk"), "name amount margin_pct"),
        ("analytics.suppliers", ("Suppliers", "Pembekal"), "name amount"),
        ("aging", ("Unpaid bills by age", "Bil belum dibayar mengikut umur"), "bucket count amount"),
    ]),
    ("margin", &[
        ("quotes", ("Quotes", "Sebut harga"), ""),
        ("won", ("Won", "Menang"), ""),
        ("lost", ("Lost", "Kalah"), ""),
        ("revenue", ("Sales", "Jualan"), ""),
        ("cost", ("Cost", "Kos"), ""),
        ("margin", ("Margin", "Margin"), ""),
        ("margin_pct", ("Margin (%)", "Margin (%)"), ""),
        ("stale_quotes", ("Quotes priced on an old cost", "Sebut harga dengan kos lama"), ""),
        ("stale_margin_lost", ("Margin at risk from old costs", "Margin berisiko kerana kos lama"), ""),
        ("lowest_margin", ("Lowest margins", "Margin terendah"), "quote_no revenue margin margin_pct"),
    ]),
    ("health", &[
        ("score", ("Score out of 100", "Skor daripada 100"), ""),
        ("parts.collections", ("Money collected on time (%)", "Wang dikutip tepat masa (%)"), ""),
        ("parts.on_time", ("Jobs finished by their date (%)", "Kerja siap mengikut tarikh (%)"), ""),
        ("parts.quotes_won", ("Quotes won (%)", "Sebut harga berjaya (%)"), ""),
        ("parts.sales_trend", ("Sales against the 30 days before (%)", "Jualan berbanding 30 hari sebelumnya (%)"), ""),
    ]),
    ("value", &[
        ("enquiries", ("Enquiries", "Pertanyaan"), ""),
        ("quotes_sent", ("Quotes sent", "Sebut harga dihantar"), ""),
        ("quotes_from_enquiries", ("Quotes made from an enquiry", "Sebut harga daripada pertanyaan"), ""),
        ("median_minutes", ("Minutes from enquiry to quote (middle)", "Minit daripada pertanyaan ke sebut harga (tengah)"), ""),
        ("after_hours_enquiries", ("Enquiries after hours", "Pertanyaan selepas waktu kerja"), ""),
        ("after_hours_quoted_within_15_min", ("After hours, quoted in 15 minutes", "Selepas waktu kerja, disebut harga dalam 15 minit"), ""),
        ("hours_saved_estimate", ("Hours saved (estimate)", "Jam dijimatkan (anggaran)"), ""),
        ("manual_minutes", ("Minutes a quote takes by hand (assumed)", "Minit sebut harga dibuat sendiri (andaian)"), ""),
        ("cost_alerts.quotes", ("Quotes warned about a cost change", "Sebut harga diberi amaran perubahan kos"), ""),
        ("cost_alerts.margin_at_risk", ("Margin at risk in them", "Margin berisiko di dalamnya"), ""),
    ]),
    ("two-step", &[
        ("required", ("Asked of everybody", "Diminta daripada semua orang"), ""),
        ("mine", ("You have it on", "Anda sudah menghidupkannya"), ""),
        ("people", ("People who sign in with a password", "Orang yang log masuk dengan kata laluan"), ""),
        ("without", ("Not yet", "Belum"), ""),
    ]),
    ("known-devices", &[("on", ("Only approved devices may sign in", "Hanya peranti yang diluluskan boleh log masuk"), "")]),
    ("sst", &[
        ("totals.taxable", ("Taxable sales", "Jualan bercukai"), ""),
        ("totals.not_taxed", ("Sales without SST", "Jualan tanpa SST"), ""),
        ("totals.sst", ("SST", "SST"), ""),
        ("totals.documents", ("Documents", "Dokumen"), ""),
        ("months", ("Month by month", "Bulan demi bulan"), "month taxable not_taxed sst documents"),
    ]),
    ("supplier-summary", &[
        ("spend_90d", ("Spent in 90 days", "Dibelanjakan dalam 90 hari"), ""),
        ("in_contract_spend", ("Under a contract", "Dalam kontrak"), ""),
        ("not_in_contract_spend", ("Without a contract", "Tanpa kontrak"), ""),
        ("off_contract_pct", ("Without a contract (%)", "Tanpa kontrak (%)"), ""),
        ("savings_this_month", ("Saved this month", "Dijimatkan bulan ini"), ""),
        ("suppliers", ("Suppliers", "Pembekal"), ""),
        ("active_contracts", ("Contracts running", "Kontrak berjalan"), ""),
        ("expiring_90", ("Ending within 90 days", "Tamat dalam 90 hari"), ""),
        ("needs_you.contracts_waiting_approval", ("Contracts waiting for approval", "Kontrak menunggu kelulusan"), ""),
        ("needs_you.off_contract_orders_pending", ("Purchases waiting for approval", "Belian menunggu kelulusan"), ""),
        ("needs_you.expiring", ("Contracts ending soon", "Kontrak hampir tamat"), "name supplier_name end days_left"),
    ]),
    ("readiness", &[
        ("score", ("Score (%)", "Skor (%)"), ""),
        ("done", ("In place", "Sudah ada"), ""),
        ("total", ("Out of", "Daripada"), ""),
        ("checks", ("What to do", "Apa perlu dibuat"), "item state next"),
    ]),
    ("esg", &[
        ("estimate_kg", ("Carbon estimate, 12 months (kg)", "Anggaran karbon, 12 bulan (kg)"), ""),
        ("without_factor", ("Readings with no carbon factor", "Bacaan tanpa faktor karbon"), ""),
        ("suggested_factor.factor", ("Suggested factor for electricity (kg per kWh)", "Faktor dicadangkan untuk elektrik (kg setiap kWh)"), ""),
        ("suggested_factor.source", ("Where that factor comes from", "Sumber faktor itu"), ""),
        ("sedg", ("What buyers ask for", "Apa yang pembeli minta"), "label answered"),
        ("waste", ("Waste", "Pembaziran"), ""),
    ]),
    ("licence", &[
        ("status", ("Status", "Status"), ""),
        ("plan", ("Plan", "Pelan"), ""),
        ("seats_used", ("People signed up", "Orang berdaftar"), ""),
        ("seats", ("People who can sign in", "Bilangan orang"), ""),
        ("quotes.used", ("Quotes sent this month", "Sebut harga dihantar bulan ini"), ""),
        ("quotes.limit", ("Quotes a month", "Sebut harga sebulan"), ""),
        ("quotes.resets_at", ("Counting starts again on", "Kiraan bermula semula pada"), ""),
        ("expires_at", ("Expires", "Tamat"), ""),
        ("days_left", ("Days left", "Baki hari"), ""),
        ("halts_at", ("Changes pause on", "Perubahan dihentikan pada"), ""),
        ("read_only", ("Paused, only reading works", "Dihentikan, hanya boleh dibaca"), ""),
    ]),
    ("usage", &[
        ("period", ("Month", "Bulan"), ""),
        ("approved_quotes", ("Quotes approved", "Sebut harga diluluskan"), ""),
        ("quotes_sent", ("Quotes sent", "Sebut harga dihantar"), ""),
        ("free_allowance", ("Free quotes a month", "Sebut harga percuma sebulan"), ""),
        ("api_calls", ("Requests from other software", "Permintaan daripada perisian lain"), ""),
        ("note", ("Please note", "Sila ambil perhatian"), ""),
    ]),
    ("ai-setup", &[
        ("mode", ("What the AI may do", "Apa yang AI boleh buat"), ""),
        ("provider", ("AI provider", "Penyedia AI"), ""),
        ("consent.at", ("You agreed on", "Anda bersetuju pada"), ""),
        ("custom.base_url", ("Your own AI service", "Perkhidmatan AI anda sendiri"), ""),
        ("custom.model", ("Its model", "Modelnya"), ""),
        ("disclosure.text", ("What is sent, guide only", "Apa yang dihantar, panduan sahaja"), ""),
        ("rag_disclosure.text", ("What is sent with your data", "Apa yang dihantar bersama data anda"), ""),
    ]),
    ("channels", &[
        ("connected", ("Your WhatsApp is connected", "WhatsApp anda disambung"), ""),
        ("number", ("Number", "Nombor"), ""),
        ("name", ("Name", "Nama"), ""),
        ("can_receive", ("Messages can come in", "Mesej boleh masuk"), ""),
        ("heard_at", ("Last heard from Meta", "Kali terakhir Meta menghubungi"), ""),
        ("callback", ("Callback URL, for Meta", "Callback URL, untuk Meta"), ""),
        ("verify_token", ("Verify token, for Meta", "Verify token, untuk Meta"), ""),
    ]),
    ("telegram", &[
        ("bot.connected", ("Your bot is connected", "Bot anda disambung"), ""),
        ("bot.name", ("Bot name", "Nama bot"), ""),
        ("bot.username", ("Bot user name", "Nama pengguna bot"), ""),
        ("bot.last_error", ("Last problem", "Masalah terakhir"), ""),
        ("helper.configured", ("Staff can link their Telegram", "Staf boleh pautkan Telegram mereka"), ""),
        ("staff", ("Staff", "Staf"), "name role linked"),
    ]),
    ("price-rules", &[
        ("rules.markup_pct", ("Added on top of cost (%)", "Tambahan atas kos (%)"), ""),
        ("rules.minimum_charge", ("Smallest order (RM)", "Pesanan minimum (RM)"), ""),
        ("rules.rush_pct", ("Extra for rush work (%)", "Tambahan kerja segera (%)"), ""),
        ("rules.peak_pct", ("Extra in the busy season (%)", "Tambahan musim sibuk (%)"), ""),
        ("rules.peak_from", ("Busy season starts", "Musim sibuk bermula"), ""),
        ("rules.peak_to", ("Busy season ends", "Musim sibuk tamat"), ""),
        ("rules.volume", ("Discounts for quantity", "Diskaun kuantiti"), ""),
        ("rules.area", ("Prices by area", "Harga mengikut kawasan"), ""),
        ("rules.loyalty", ("Discounts for regular customers", "Diskaun pelanggan tetap"), ""),
        ("products", ("Products these apply to", "Produk yang terlibat"), "name uom"),
    ]),
    ("print3d", &[
        ("note", ("Please note", "Sila ambil perhatian"), ""),
        ("rates.target_margin_pct", ("Margin you want %", "Margin yang anda mahu %"), ""),
        ("rates.min_order_charge", ("Smallest order (RM)", "Pesanan minimum (RM)"), ""),
        ("rates.labour_rate_hour", ("Labour, RM an hour", "Upah kerja, RM sejam"), ""),
        ("rates.design_rate_hour", ("Design work, RM an hour", "Kerja reka bentuk, RM sejam"), ""),
        ("max_mb", ("Largest file (MB)", "Fail terbesar (MB)"), ""),
        ("materials", ("Materials", "Bahan"), "item price_per_kg colours"),
    ]),
    ("agenda", &[
        ("overdue", ("Late from before", "Lewat dari sebelumnya"), "title customer due_on status"),
        ("days", ("This week", "Minggu ini"), "date weekday jobs"),
        ("unscheduled", ("No date yet", "Belum ada tarikh"), "title customer status"),
    ]),
];

/// Left out of a page that keeps its form's order (view::facts): for the server, not for a person.
const SKIP: &[(&str, &str)] = &[
    ("privacy", "notice_version require_optin configured"),
    ("einvoice-settings", "states"),
    ("bot", "defaults"),
    ("loyalty", "points_per_order"),
];

/// The server's checks (src/readiness.py): (key, name, what to do when it is not in place). The words of web/src/Readiness.tsx.
const CHECKS: &[(&str, L, L)] = &[
    ("sst", ("SST registration", "Pendaftaran SST"), ("Business details: add your SST number, only if you must register", "Butiran perniagaan: tambah nombor SST, hanya jika anda wajib daftar")),
    ("einvoice", ("E-invoice details", "Butiran e-invois"), ("E-invoice setup: fill it in, then check your TIN with LHDN", "Tetapan e-invois: isikannya, kemudian semak TIN anda dengan LHDN")),
    ("quote_speed", ("Quote turnaround", "Masa siapkan sebut harga"), ("Enquiries: answer the open ones", "Pertanyaan: jawab yang belum dijawab")),
    ("on_time", ("On-time delivery", "Penghantaran tepat masa"), ("Jobs: give each job a due date and close it when delivered", "Kerja: tetapkan tarikh siap setiap kerja dan tutup apabila dihantar")),
    ("chain", ("Complete paperwork", "Dokumen lengkap"), ("Jobs: issue the missing documents on finished orders", "Kerja: keluarkan dokumen yang tertinggal pada pesanan siap")),
    ("terms", ("Payment terms", "Terma bayaran"), ("Quote rules: write your payment terms", "Peraturan sebut harga: tulis terma bayaran anda")),
    ("pdpa", ("Data protection contact", "Hubungan perlindungan data"), ("Privacy officer: name a contact", "Pegawai privasi: namakan pegawai")),
    ("waste", ("Waste log", "Log sisa"), ("Waste: record what you throw away", "Pembaziran: rekod apa yang dibuang")),
    ("esg", ("ESG records", "Rekod ESG"), ("Energy and carbon: add electricity for 3 months, and log your waste", "Tenaga dan karbon: tambah elektrik untuk 3 bulan, dan rekod sisa anda")),
    ("sgd", ("Quoting in SGD", "Sebut harga dalam SGD"), ("Quote currency: set SGD and your exchange rate", "Mata wang sebut harga: tetapkan SGD dan kadar tukaran anda")),
];

const GOALS: &[(&str, L)] = &[
    ("revenue", ("Sales (RM)", "Jualan (RM)")),
    ("margin", ("Gross profit margin (%)", "Margin untung kasar (%)")),
    ("profit", ("Net profit (RM)", "Untung bersih (RM)")),
    ("cac", ("Cost to win a customer (RM)", "Kos mendapatkan pelanggan (RM)")),
    ("runway", ("Months the cash lasts", "Bulan wang tunai bertahan")),
];

fn list(v: &Value) -> &[Value] {
    v.as_array().map_or(&[], Vec::as_slice)
}

/// The answer with codes and lists inside lists turned into rows a person can read.
pub fn tidy(id: &str, v: &Value) -> Value {
    let mut v = v.clone();
    let money = |x: &Value| x.as_f64().map_or(Value::Null, |n| format!("{n:.2}").into());
    match id {
        "revenue" => {
            let moved = |r: &Value| ["money_in", "money_out"].iter().any(|k| r[*k].as_str().and_then(|s| s.parse::<f64>().ok()).is_some_and(|n| n != 0.0));
            v["series"] = list(&v["series"]).iter().filter(|r| moved(r)).cloned().collect();
        }
        "reports" => {
            let o = &v["ops"];
            v["figures"] = json!({"sales": money(&o["sales"]), "sales_before": money(&o["sales_prev"]), "outstanding": money(&o["waiting"]), "late_amount": money(&o["late_amount"]), "supplier_cost": money(&o["supplier_spend"])});
            v["goals"] = GOALS.iter().filter_map(|(k, name)| {
                let r = list(&v["kpis"]).iter().find(|r| r["key"] == *k)?;
                Some(json!({"item": t(*name), "so_far": money(&r["actual"]), "goal": money(&r["target"]), "state": r["status"]}))
            }).collect();
            v["funnel"] = list(&v["analytics"]["funnel"]).iter().map(|r| json!({"stage": r["k"], "count": r["n"]})).collect();
            v["aging"] = list(&v["analytics"]["aging"]).iter().filter(|r| r["count"] != 0).map(|r| json!({"bucket": r["k"], "count": r["count"], "amount": money(&r["amount"])})).collect();
            for (part, from) in [("customers", "amount"), ("products", "amount"), ("suppliers", "amount")] {
                for r in v["analytics"][part].as_array_mut().into_iter().flatten() {
                    r[from] = money(&r[from]);
                    if part == "products" {
                        r["margin_pct"] = r["margin"].clone();
                    }
                }
            }
        }
        "readiness" => {
            v["checks"] = list(&v["checks"]).iter().map(|c| {
                let known = CHECKS.iter().find(|x| c["key"] == x.0);
                let name = known.map_or_else(|| view::plain(&c["key"]), |x| t(x.1).to_string());
                let next = known.filter(|_| c["state"] != "ok" && c["state"] != "info").map_or("", |x| t(x.2));
                json!({"item": name, "state": c["state"], "next": next})
            }).collect();
        }
        "agenda" => {
            let titles = |jobs: &Value| list(jobs).iter().map(|j| ["title", "ref", "customer"].iter().find_map(|k| j[*k].as_str()).unwrap_or("").to_string()).collect::<Vec<_>>().join(", ");
            for d in v["days"].as_array_mut().into_iter().flatten() {
                d["jobs"] = titles(&d["jobs"]).into();
            }
        }
        "reminders" => {
            let days: Vec<i64> = v["ladder"].as_object().into_iter().flatten().filter_map(|x| x.1.as_i64()).collect();
            let line = |n: &i64| match n {
                n if *n < 0 => format!("{} {}", -n, t(("days before the due date", "hari sebelum tarikh akhir"))),
                n => format!("{n} {}", t(("days after", "hari selepas"))),
            };
            v["ladder"] = days.iter().map(line).collect::<Vec<_>>().join(", ").into();
        }
        "print3d" => {
            let each: Vec<Value> = v["materials"].as_object().into_iter().flatten().map(|(k, m)| json!({"item": m["name"], "price_per_kg": money(&v["rates"]["price_per_kg"][k]), "colours": m["colours"]})).collect();
            v["materials"] = each.into();
            if v["sample_rates"] == true {
                v["note"] = t(("These are sample rates, not yours yet. Check a price before you send it.", "Ini kadar contoh, bukan kadar anda. Semak harga sebelum menghantarnya.")).into();
            }
        }
        "ai-setup" => {
            // the longer text only matters to a business that has not switched it on or lets the AI read its data
            v["mode"] = crate::i18n::word("ai_mode", v["mode"].as_str().unwrap_or("")).map_or_else(|| v["mode"].clone(), Value::from);
            v["provider"] = if v["provider"] == "ilmu" { t(("AI service of your LARIS", "Perkhidmatan AI LARIS anda")).into() } else { v["provider"].clone() };
        }
        _ => {}
    }
    if let (Some((_, skip)), Some(o)) = (SKIP.iter().find(|x| x.0 == id), v.as_object_mut()) {
        skip.split(' ').for_each(|k| {
            o.remove(k);
        });
    }
    v
}

/// The answer as the buttons above a page see it: a button that needs something shows only when it is there.
pub fn for_buttons(id: &str, v: &Value) -> Value {
    let mut v = v.clone();
    match id {
        "telegram" => v["has_bot"] = v["bot"]["connected"].clone(),
        "licence" => v["has_offer"] = (!v["offer"].is_null()).into(),
        _ => {}
    }
    v
}

fn at<'a>(v: &'a Value, path: &str) -> Option<&'a Value> {
    path.split('.').try_fold(v, |v, k| v.get(k))
}

/// Draws a page listed above from its tidied answer. False when it is not listed.
pub fn show(ui: &mut egui::Ui, id: &str, v: &Value) -> bool {
    let Some((_, facts)) = PAGES.iter().find(|p| p.0 == id) else { return false };
    let own = |path: &'static str| path.rsplit('.').next().unwrap_or(path);
    let report = crate::screens::SCREENS.iter().any(|s| s.id == id && s.group == 2);
    let (mut big, mut lines, mut lists) = (Vec::new(), Vec::new(), Vec::new());
    for (path, name, cols) in *facts {
        // a figure this person may not see is not sent
        let Some(x) = at(v, path) else { continue };
        match x {
            Value::Array(a) if a.iter().any(Value::is_object) => lists.push((*path, *name, *cols, a)),
            Value::Array(_) => {}
            x if report && (x.is_null() || view::figure(x)) => big.push((t(*name).to_string(), view::show(own(path), x))),
            Value::Null => {}
            x => lines.push((t(*name).to_string(), own(path), x)),
        }
    }
    if !lines.is_empty() {
        view::lines(ui, &lines);
        ui.add_space(8.0);
    }
    if !big.is_empty() {
        style::stats(ui, &big);
    }
    for (path, name, cols, rows) in lists {
        ui.add_space(12.0);
        ui.label(egui::RichText::new(t(name)).font(style::bold(16.0)));
        view::table(ui, &format!("{id}.{path}"), rows, cols, "", None, &[], &Value::Null, &Value::Null, &mut Vec::new());
    }
    true
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_page_is_a_screen_with_words_in_three_languages() {
        let zh: std::collections::HashSet<&str> = include_str!("zh.tsv").lines().filter_map(|l| l.split_once('\t')).map(|l| l.0).collect();
        for (id, facts) in PAGES {
            assert!(crate::screens::SCREENS.iter().any(|s| s.id == *id && s.rows == "."), "{id} is not a page of facts");
            for (_, name, cols) in *facts {
                assert!(zh.contains(name.0), "no Chinese for {}", name.0);
                for c in cols.split_whitespace() {
                    assert!(crate::i18n::known(c), "no label for column {c}");
                }
            }
        }
        for l in CHECKS.iter().flat_map(|c| [c.1, c.2]).chain(GOALS.iter().map(|g| g.1)) {
            assert!(zh.contains(l.0), "no Chinese for {}", l.0);
        }
    }

    #[test]
    fn answers_become_plain_rows() {
        let v = tidy("readiness", &json!({"checks": [{"key": "sst", "state": "info", "data": {}}, {"key": "terms", "state": "todo", "data": {}}, {"key": "brand_new", "state": "todo"}]}));
        assert_eq!(v["checks"][0]["next"], "");
        assert_eq!(v["checks"][1]["item"], "Payment terms");
        assert_eq!(v["checks"][2]["item"], "brand_new", "a check this app does not know yet still shows");
        assert_eq!(tidy("reminders", &json!({"ladder": {"1": -3, "2": 7}}))["ladder"], "3 days before the due date, 7 days after");
        let r = tidy("reports", &json!({"ops": {"sales": 322.0}, "kpis": [{"key": "revenue", "actual": 322.0, "target": null, "status": "no_target"}], "analytics": {"funnel": [{"k": "sent", "n": 1}]}}));
        assert_eq!((r["figures"]["sales"].as_str(), r["goals"][0]["so_far"].as_str(), r["funnel"][0]["count"].as_u64()), (Some("322.00"), Some("322.00"), Some(1)));
        assert_eq!(tidy("revenue", &json!({"series": [{"money_in": "0.00", "money_out": "0.00"}, {"money_in": "5.00", "money_out": "0.00"}]}))["series"].as_array().unwrap().len(), 1);
        assert!(tidy("einvoice-settings", &json!({"states": {"01": "Johor"}, "tin": "C1"})).get("states").is_none());
    }
}
