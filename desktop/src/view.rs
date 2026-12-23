//! The generic renderer: tables, record details and action forms, driven by `screens.rs`.

use crate::api::{self, Body, Client, Load, Reply};
use crate::i18n::{self, label, t};
use crate::screens::{Action, Sub};
use eframe::egui;
use serde_json::{Map, Value};

/// Rows drawn at once. ponytail: no virtual scrolling; use the search box or filters past this.
const MAX_ROWS: usize = 500;

// ------------------------------------------------------------------ who may do what

/// "" = anyone; "owner"; a permission key; `a+b` needs both; `a|b` needs one.
pub fn allowed(me: &Value, perm: &str) -> bool {
    let has = |k: &str| match k {
        "" => true,
        "owner" => me["role"] == "owner",
        k => me["permissions"].as_array().is_some_and(|p| p.iter().any(|x| x == k)),
    };
    perm.split('|').any(|any| any.split('+').all(has))
}

/// False for a screen of a part the owner switched off (GET /api/me `hidden_screens`).
pub fn switched_on(me: &Value, id: &str) -> bool {
    !me["hidden_screens"].as_array().is_some_and(|h| h.iter().any(|x| x == id))
}

/// A value as the text used in conditions, paths and form fields.
pub fn plain(v: &Value) -> String {
    match v {
        Value::Null => String::new(),
        Value::String(s) => s.clone(),
        Value::Array(a) => a.iter().map(plain).collect::<Vec<_>>().join(", "),
        Value::Object(o) => o.get("id").map(plain).unwrap_or_default(),
        v => v.to_string(),
    }
}

/// `status=draft|approved&direction=out`. A row without the key does not match.
pub fn matches(when: &str, row: &Value) -> bool {
    when.split('&').filter(|c| !c.is_empty()).all(|c| {
        let (k, want) = c.split_once('=').unwrap_or((c, ""));
        row.get(k).is_some_and(|v| want.split('|').any(|w| plain(v) == w))
    })
}

/// Fill `{x}` from the row and `{p.x}` from the parent. None when a value is missing.
pub fn fill(path: &str, row: &Value, parent: &Value) -> Option<String> {
    substitute(path, row, parent, api::encode)
}

fn substitute(path: &str, row: &Value, parent: &Value, escape: fn(&str) -> String) -> Option<String> {
    let mut out = String::new();
    let mut rest = path;
    while let Some((head, tail)) = rest.split_once('{') {
        let (name, after) = tail.split_once('}')?;
        let v = match name.strip_prefix("p.") {
            Some(k) => parent.get(k),
            None => row.get(name),
        };
        let v = plain(v?);
        if v.is_empty() {
            return None;
        }
        out.push_str(head);
        out.push_str(&escape(&v));
        rest = after;
    }
    out.push_str(rest);
    Some(out)
}

pub fn offered(a: &Action, me: &Value, row: &Value, parent: &Value) -> bool {
    allowed(me, a.perm) && matches(a.when, row) && fill(a.path, row, parent).is_some()
}

// ------------------------------------------------------------------ field specs

#[derive(Debug, Default, Clone)]
pub struct Field {
    pub key: &'static str,
    pub required: bool,
    pub kind: &'static str,
    pub options: Vec<&'static str>,
    pub default: &'static str,
    pub source: &'static str,
    pub source_rows: &'static str,
    pub value_key: &'static str,
    pub label_key: &'static str,
}

pub fn parse_fields(spec: &'static str) -> Vec<Field> {
    spec.split_whitespace()
        .map(|token| {
            let mut f = Field {
                value_key: "id",
                label_key: "name",
                ..Default::default()
            };
            let (head, source) = token.split_once('>').unwrap_or((token, ""));
            if !source.is_empty() {
                let (source, keys) = source.split_once('@').unwrap_or((source, ""));
                if let Some((v, l)) = keys.split_once(',') {
                    (f.value_key, f.label_key) = (v, l);
                }
                (f.source, f.source_rows) = source.split_once('#').unwrap_or((source, ""));
            }
            let (head, default) = head.split_once('~').unwrap_or((head, ""));
            let (head, options) = head.split_once('=').unwrap_or((head, ""));
            let (key, kind) = head.split_once(':').unwrap_or((head, ""));
            f.default = default;
            f.options = options.split('|').filter(|o| !o.is_empty()).collect();
            f.kind = kind;
            f.required = key.ends_with('*');
            f.key = key.trim_end_matches('*');
            f
        })
        .collect()
}

/// (year, month, day, hour, minute) of a Unix time in Malaysia (UTC+8).
fn civil(unix: i64) -> (i64, i64, i64, i64, i64) {
    let s = unix + 8 * 3600;
    let (days, secs) = (s.div_euclid(86400), s.rem_euclid(86400));
    // Howard Hinnant's civil_from_days
    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    (yoe + era * 400 + i64::from(m <= 2), m, d, secs / 3600, secs % 3600 / 60)
}

fn days_from_civil(y: i64, m: i64, d: i64) -> i64 {
    let y = y - i64::from(m <= 2);
    let era = y.div_euclid(400);
    let yoe = y - era * 400;
    let doy = (153 * (if m > 2 { m - 3 } else { m + 9 }) + 2) / 5 + d - 1;
    era * 146_097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719_468
}

/// An ISO timestamp with a zone, shown in Malaysian time. Anything else is returned as it is.
pub fn local_time(s: &str) -> String {
    let parse = || -> Option<String> {
        let n = |a: usize, b: usize| s.get(a..b)?.parse::<i64>().ok();
        if s.get(10..11)? != "T" {
            return None;
        }
        let tail = s.get(19..)?;
        let offset = if tail.ends_with('Z') {
            0
        } else {
            let at = tail.rfind(['+', '-'])?;
            let z = &tail[at..];
            let secs = z.get(1..3)?.parse::<i64>().ok()? * 3600 + z.get(4..6)?.parse::<i64>().ok()? * 60;
            if z.starts_with('-') {
                -secs
            } else {
                secs
            }
        };
        let unix = days_from_civil(n(0, 4)?, n(5, 7)?, n(8, 10)?) * 86400 + n(11, 13)? * 3600 + n(14, 16)? * 60 - offset;
        let (y, m, d, h, min) = civil(unix);
        Some(format!("{y:04}-{m:02}-{d:02} {h:02}:{min:02}"))
    };
    parse().unwrap_or_else(|| s.to_string())
}

pub fn today() -> String {
    let unix = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_secs() as i64);
    let (y, m, d, ..) = civil(unix);
    format!("{y:04}-{m:02}-{d:02}")
}

pub fn default_value(f: &Field) -> String {
    match f.default {
        "today" => today(),
        "month" => format!("{}01", &today()[..8]),
        v => v.to_string(),
    }
}

/// The request for an action: path (with query for downloads) and body.
/// `files` holds the chosen file for each `file` field.
pub fn build(
    a: &Action,
    fields: &[Field],
    values: &[String],
    original: &[String],
    files: &[Option<(String, Vec<u8>)>],
    row: &Value,
    parent: &Value,
) -> Result<(String, Body), String> {
    let mut path = fill(a.path, row, parent).ok_or_else(|| t(("Something is missing on this record.", "Ada maklumat yang tiada pada rekod ini.")).to_string())?;
    let multipart = fields.iter().any(|f| f.kind == "file");
    let mut json = Map::new();
    let mut parts: Vec<(String, Option<String>, Vec<u8>)> = Vec::new();
    for (i, f) in fields.iter().enumerate() {
        let value = if f.kind == "const" {
            substitute(f.default, row, parent, str::to_string).unwrap_or_default()
        } else {
            values[i].trim().to_string()
        };
        let value = if f.kind == "pw" { values[i].clone() } else { value };
        let empty = value.is_empty() && files[i].is_none();
        if f.required && empty {
            return Err(format!("{}: {}", label(f.key), t(("required", "diperlukan"))));
        }
        // an edit leaves untouched fields alone (a PUT replaces, so it sends them all)
        if a.edit && a.method != "PUT" && f.kind != "const" && value == original[i] {
            continue;
        }
        if f.kind == "file" {
            if let Some((name, bytes)) = &files[i] {
                parts.push((f.key.into(), Some(name.clone()), bytes.clone()));
            }
            continue;
        }
        if empty {
            if a.edit && !original[i].is_empty() {
                json.insert(f.key.into(), Value::Null);
            }
            continue;
        }
        let list = || value.split(',').map(str::trim).filter(|s| !s.is_empty()).map(str::to_string).collect::<Vec<_>>();
        let v = match f.kind {
            "bool" => Value::Bool(value == "true"),
            "list" | "multi" => Value::from(list()),
            k if k.starts_with("rows(") => {
                let names: Vec<&str> = k[5..].trim_end_matches(')').split(',').collect();
                let rows: Vec<Value> = value
                    .lines()
                    .filter(|l| !l.trim().is_empty())
                    .map(|line| {
                        let cells = line.split('|').map(str::trim);
                        Value::Object(
                            names
                                .iter()
                                .zip(cells)
                                .filter(|(_, c)| !c.is_empty())
                                .map(|(n, c)| (n.to_string(), Value::from(c)))
                                .collect(),
                        )
                    })
                    .collect();
                // price tiers go as pairs, everything else as objects
                if names == ["min_packs", "price"] {
                    Value::from(rows.iter().map(|r| Value::from(vec![r["min_packs"].clone(), r["price"].clone()])).collect::<Vec<_>>())
                } else {
                    Value::from(rows)
                }
            }
            _ => Value::from(value.clone()),
        };
        if multipart {
            match v {
                Value::Array(items) => parts.extend(items.iter().map(|x| (f.key.to_string(), None, plain(x).into_bytes()))),
                v => parts.push((f.key.into(), None, plain(&v).into_bytes())),
            }
        } else {
            match f.key.split_once('.') {
                // "limits.id" sends {"limits": {the row's id: value}}
                Some((outer, of)) => json.insert(outer.into(), Value::Object(Map::from_iter([(plain(&row[of]), v)]))),
                None => json.insert(f.key.into(), v),
            };
        }
    }
    if a.method == "FILE" || a.method == "GET" {
        for (k, v) in &json {
            path.push(if path.contains('?') { '&' } else { '?' });
            path.push_str(&format!("{k}={}", api::encode(&plain(v))));
        }
        return Ok((path, Body::None));
    }
    let body = if multipart {
        Body::Multipart(parts)
    } else if a.method == "DELETE" || fields.is_empty() {
        Body::None
    } else {
        Body::Json(Value::Object(json))
    };
    Ok((path, body))
}

// ------------------------------------------------------------------ showing values

fn grouped(s: &str) -> Option<String> {
    let (sign, s) = s.strip_prefix('-').map_or(("", s), |r| ("-", r));
    let (int, frac) = s.split_once('.').unwrap_or((s, ""));
    if int.is_empty() || !int.bytes().chain(frac.bytes()).all(|b| b.is_ascii_digit()) {
        return None;
    }
    let mut frac = frac.trim_end_matches('0').to_string();
    while frac.len() < 2 {
        frac.push('0');
    }
    let mut out = String::new();
    for (i, c) in int.chars().enumerate() {
        if i > 0 && (int.len() - i) % 3 == 0 {
            out.push(',');
        }
        out.push(c);
    }
    Some(format!("{sign}{out}.{frac}"))
}

fn is_money(key: &str) -> bool {
    const WORDS: &[&str] = &[
        "amount",
        "total",
        "price",
        "cost",
        "balance",
        "value",
        "outstanding",
        "sales",
        "gross",
        "net",
        "money_in",
        "money_out",
        "revenue",
        "profit",
        "subtotal",
        "paid",
        "margin_delta",
        "credit_limit",
        "running",
        "goods",
        "left_over",
        "owed",
        "cash_on_hand",
        "current",
    ];
    !key.ends_with("pct") && !key.ends_with("_id") && WORDS.iter().any(|w| key == *w || key.ends_with(&format!("_{w}")) || key.starts_with(&format!("{w}_")))
}

pub fn show(key: &str, v: &Value) -> String {
    const WORDS: &[&str] = &["status", "state", "role", "kind", "priority", "heat", "stage", "standing", "coverage", "base_uom"];
    match v {
        Value::Null => "-".into(),
        Value::Bool(b) => t(if *b { ("Yes", "Ya") } else { ("No", "Tidak") }).into(),
        Value::Number(n) => n.to_string(),
        Value::String(s) if s.is_empty() => "-".into(),
        Value::String(s) if is_money(key) => grouped(s).unwrap_or_else(|| local_time(s)),
        Value::String(s) if WORDS.contains(&key) => i18n::status(s).map_or_else(|| s.clone(), str::to_string),
        Value::String(s) if key == "language" => i18n::status(s).map_or_else(|| s.clone(), str::to_string),
        Value::String(s) => local_time(s),
        // days of the week (1 = Monday) and the briefing's lines, by name
        Value::Array(a) if key == "days" => {
            const DAYS: [(&str, &str); 7] = [("Mon", "Isn"), ("Tue", "Sel"), ("Wed", "Rab"), ("Thu", "Kha"), ("Fri", "Jum"), ("Sat", "Sab"), ("Sun", "Ahd")];
            a.iter().filter_map(|d| DAYS.get(d.as_u64()?.checked_sub(1)? as usize)).map(|d| t(*d)).collect::<Vec<_>>().join(", ")
        }
        Value::Array(a) if key == "lines" && a.iter().all(Value::is_string) => {
            let names: Vec<&str> = a.iter().filter_map(|x| i18n::choice(key, x.as_str()?)).collect();
            if names.is_empty() { "-".into() } else { names.join(", ") }
        }
        Value::Array(a) if a.iter().all(|x| !x.is_object() && !x.is_array()) => {
            if a.is_empty() {
                "-".into()
            } else {
                a.iter().map(|x| show(key, x)).collect::<Vec<_>>().join(", ")
            }
        }
        Value::Array(a) => format!("{} {}", a.len(), t(("entries", "entri"))),
        Value::Object(o) => match o.get("name") {
            Some(n) => show("name", n),
            None => o
                .iter()
                .filter(|(k, v)| !hidden(k) && !v.is_null())
                .map(|(k, v)| format!("{}: {}", label(k), show(k, v)))
                .collect::<Vec<_>>()
                .join(", "),
        },
    }
}

fn hidden(key: &str) -> bool {
    key == "id" || key == "item_key" || key.ends_with("_id") || key.ends_with("_url") || ["logo_data_url", "svg", "sparkline", "radar", "bbox", "photo", "has_mark", "idempotency_key"].contains(&key)
}

/// Declared columns that some row actually has (cost fields may be absent); otherwise whatever the rows hold.
pub fn columns(rows: &[Value], cols: &str) -> Vec<String> {
    let has = |c: &str| rows.iter().any(|r| r.get(c).is_some());
    let mut out: Vec<String> = cols.split_whitespace().filter(|c| has(c)).map(str::to_string).collect();
    if out.is_empty() {
        for r in rows.iter().take(20) {
            if let Some(o) = r.as_object() {
                for k in o.keys() {
                    if !hidden(k) && !out.iter().any(|x| x == k) {
                        out.push(k.clone());
                    }
                }
            }
        }
        out.truncate(8);
    }
    out
}

/// What a record is most often opened for. The first of these that is offered becomes the main button, the second stays beside it.
const LEAD: &[&str] = &[
    "Approve quote", "Record customer accepted", "Send to customer", "Create job", "Mark parsed", "Mark reviewed", "Approve supplier quote", "Add prices to cost book",
    "Draft a quote", "Start", "Mark done", "Approve", "Approve or reject", "Decide", "Edit", "Change", "Record payment", "Raise invoice now", "Mark answered",
];
/// Takes something away: at the end of the list, in red.
const TAKES_AWAY: &[&str] = &["Cancel", "Void", "Remove", "Erase", "Reject", "Record customer rejected", "Reverse", "Discard", "Disconnect", "Unlink", "Reset", "Revoke"];

fn takes_away(a: &Action) -> bool {
    a.method == "DELETE" || TAKES_AWAY.iter().any(|w| a.label.0.starts_with(w))
}

/// The buttons of a record in four parts: up to two in sight, files to save, the rest, and what takes something away.
pub fn arrange(offered: Vec<&'static Action>) -> [Vec<&'static Action>; 4] {
    let (files, rest): (Vec<&'static Action>, Vec<&'static Action>) = offered.into_iter().partition(|a| a.method == "FILE");
    let (danger, mut rest): (Vec<&'static Action>, Vec<&'static Action>) = rest.into_iter().partition(|a| takes_away(a));
    rest.sort_by_key(|a| LEAD.iter().position(|l| *l == a.label.0).unwrap_or(LEAD.len()));
    let more = rest.split_off(rest.len().min(2));
    [rest, files, more, danger]
}

/// One or two buttons in sight, the others under "Download" and "More". `filled`: the first is the main button of the page.
pub fn action_bar(ui: &mut egui::Ui, offered: Vec<&'static Action>, filled: bool, ready: impl Fn(&Action) -> bool) -> Option<&'static Action> {
    let mut hit = None;
    let [main, files, more, danger] = arrange(offered);
    let red = |a: &Action| egui::RichText::new(t(a.label)).color(crate::style::shade(crate::style::RED));
    ui.horizontal_wrapped(|ui| {
        for (i, a) in main.iter().enumerate() {
            let button = if filled && i == 0 { crate::style::primary(t(a.label)) } else { egui::Button::new(t(a.label)) };
            if ui.add_enabled(ready(a), button).clicked() {
                hit = Some(*a);
            }
        }
        if !files.is_empty() {
            crate::style::menu(ui, t(("Download", "Muat turun")), |ui| {
                for a in &files {
                    if ui.button(t(a.label)).clicked() {
                        hit = Some(*a);
                    }
                }
            });
        }
        // a menu of one would only hide it
        if more.len() + danger.len() == 1 {
            for a in more.iter().chain(&danger) {
                let text = if takes_away(a) { red(a) } else { egui::RichText::new(t(a.label)) };
                if ui.add_enabled(ready(a), egui::Button::new(text)).clicked() {
                    hit = Some(*a);
                }
            }
        } else if !more.is_empty() || !danger.is_empty() {
            crate::style::menu(ui, t(("More", "Lagi")), |ui| {
                for a in &more {
                    if ui.add_enabled(ready(a), egui::Button::new(t(a.label))).clicked() {
                        hit = Some(*a);
                    }
                }
                if !more.is_empty() && !danger.is_empty() {
                    ui.separator();
                }
                for a in &danger {
                    if ui.add_enabled(ready(a), egui::Button::new(red(a))).clicked() {
                        hit = Some(*a);
                    }
                }
            });
        }
    });
    hit
}

/// The plain facts of a record, in the order of `first`. A fact the person may change opens its form: returns its name.
pub fn facts(ui: &mut egui::Ui, v: &Value, first: &[&str], editable: &[&str], skip: &[&str]) -> Option<String> {
    let o = v.as_object()?;
    let known = |k: &str| editable.contains(&k);
    // an empty fact is only worth a line when it can be filled in
    let mut keys: Vec<&String> = o.iter().filter(|(k, v)| !hidden(k) && !nested(v) && !skip.contains(&k.as_str()) && (known(k) || !matches!(show(k, v).as_str(), "-"))).map(|(k, _)| k).collect();
    keys.sort_by_key(|k| first.iter().position(|f| f == k).unwrap_or(first.len()));
    if keys.is_empty() {
        return None;
    }
    let mut hit = None;
    crate::style::card(ui, |ui| {
        ui.set_width(ui.available_width().min(760.0));
        ui.spacing_mut().item_spacing.y = 0.0;
        let name_width = (ui.available_width() * 0.36).min(180.0);
        for k in keys {
            let (v, weak, ink) = (&o[k], ui.visuals().weak_text_color(), ui.visuals().text_color());
            let empty = show(k, v) == "-";
            let text = if empty { t(("Add", "Tambah")).to_string() } else { show(k, v) };
            let color = if empty { crate::style::accent() } else { ink };
            let name = ui.painter().layout(label(k), crate::style::regular(14.0), weak, name_width - 12.0);
            let body = ui.painter().layout(text, crate::style::regular(14.5), color, (ui.available_width() - name_width - 60.0).max(60.0));
            let height = name.size().y.max(body.size().y) + 14.0;
            let sense = if known(k) { egui::Sense::click() } else { egui::Sense::hover() };
            let (rect, r) = ui.allocate_exact_size(egui::vec2(ui.available_width(), height), sense);
            let said = format!("{}: {}", label(k), show(k, v));
            if known(k) {
                r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, format!("{}, {said}", t(("Edit", "Edit")))));
                if r.hovered() || r.has_focus() {
                    ui.painter().rect_filled(rect.expand2(egui::vec2(6.0, 0.0)), 8.0, ui.visuals().faint_bg_color);
                    ui.painter().text(rect.right_center(), egui::Align2::RIGHT_CENTER, t(("Edit", "Edit")), crate::style::bold(13.0), crate::style::accent());
                }
            } else {
                r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Label, true, &said));
            }
            ui.painter().galley(rect.left_top() + egui::vec2(0.0, 7.0), name, weak);
            ui.painter().galley(rect.left_top() + egui::vec2(name_width, 7.0), body, color);
            if known(k) && r.on_hover_cursor(egui::CursorIcon::PointingHand).clicked() {
                hit = Some(k.clone());
            }
        }
    });
    hit
}

/// The lists and groups inside a record, each under its own name.
pub fn nested_parts(ui: &mut egui::Ui, id: &str, v: &Value) {
    for (k, v) in v.as_object().into_iter().flatten().filter(|(k, v)| !hidden(k) && nested(v)) {
        ui.add_space(12.0);
        crate::style::section(ui, &label(k));
        value(ui, &format!("{id}.{k}"), v);
    }
}

/// A button was pressed on a row.
pub struct Click {
    pub action: &'static Action,
    pub row: Value,
    pub parent: Value,
    /// The field to put the cursor in.
    pub focus: Option<String>,
}

impl Click {
    pub fn new(action: &'static Action, row: Value) -> Self {
        Click { action, row, parent: Value::Null, focus: None }
    }
}

/// Rows with their cells and any row buttons. Returns the index of a row the person picked.
#[allow(clippy::too_many_arguments)]
pub fn table(
    ui: &mut egui::Ui,
    id: &str,
    rows: &[Value],
    cols: &str,
    search: &str,
    selected: Option<&Value>,
    actions: &'static [Action],
    me: &Value,
    parent: &Value,
    clicks: &mut Vec<Click>,
) -> Option<usize> {
    if rows.is_empty() {
        crate::style::empty(ui, crate::style::Icon::Box, t(("Nothing here yet", "Belum ada apa-apa")), t(("New entries will appear here.", "Rekod baharu akan muncul di sini.")));
        return None;
    }
    let cols = columns(rows, cols);
    let shown = shown(rows, search);
    if shown.is_empty() {
        crate::style::empty(ui, crate::style::Icon::Search, t(("Nothing matches", "Tiada yang sepadan")), t(("Try fewer letters in the filter.", "Cuba kurangkan huruf dalam tapisan.")));
        return None;
    }
    let mut picked = None;
    let person = |c: &str| ["name", "party", "customer", "supplier"].contains(&c);
    crate::style::card(ui, |ui| {
        egui::ScrollArea::horizontal().id_salt((id, "h")).show(ui, |ui| {
            // the first column is the widest; many columns scroll sideways instead of squeezing
            let room = if actions.is_empty() { 0.0 } else { 116.0 };
            // wider columns for longer text; many columns scroll sideways instead of squeezing
            let weight: Vec<f32> = cols.iter().map(|c| shown.iter().take(40).map(|&i| show(c, &rows[i][c.as_str()]).chars().count()).max().unwrap_or(0).clamp(9, 44) as f32).collect();
            let free = (ui.available_width() - room - 16.0).max(0.0);
            let widths: Vec<f32> = weight.iter().enumerate().map(|(n, w)| (free * w / weight.iter().sum::<f32>()).max(if n == 0 { 170.0 } else { 112.0 })).collect();
            // beside an open record the list keeps only the columns that fit; the record shows the rest
            let mut fits = cols.len();
            while selected.is_some() && fits > 1 && widths[..fits].iter().sum::<f32>() + room + 16.0 > ui.available_width() + 1.0 {
                fits -= 1;
            }
            let (cols, mut widths) = (&cols[..fits], widths[..fits].to_vec());
            if fits < weight.len() {
                widths[0] += (free - widths.iter().sum::<f32>()).max(0.0);
            }
            let total = widths.iter().sum::<f32>() + room + 16.0;
            let weak = ui.visuals().weak_text_color();
            let ink = ui.visuals().text_color();
            let lay = |ui: &egui::Ui, text: String, font: egui::FontId, color: egui::Color32, width: f32| ui.painter().layout(text, font, color, width.max(24.0));
            let titles: Vec<_> = cols.iter().zip(&widths).map(|(c, w)| lay(ui, label(c), crate::style::bold(12.5), weak, w - 12.0)).collect();
            let tallest = titles.iter().map(|g| g.size().y).fold(0.0, f32::max);
            let (head, _) = ui.allocate_exact_size(egui::vec2(total, tallest + 8.0), egui::Sense::hover());
            let mut x = head.left() + 8.0;
            for (g, w) in titles.into_iter().zip(&widths) {
                ui.painter().galley(egui::pos2(x, head.top() + 4.0), g, weak);
                x += w;
            }
            ui.spacing_mut().item_spacing.y = 0.0;
            for &i in shown.iter().take(MAX_ROWS) {
                let row = &rows[i];
                let cells: Vec<_> = cols
                    .iter()
                    .zip(&widths)
                    .enumerate()
                    .map(|(n, (c, w))| {
                        let avatar = n == 0 && person(c);
                        let pill = (c == "status" || c == "state") && row[c.as_str()].is_string();
                        let font = if n == 0 { crate::style::bold(15.0) } else if pill { crate::style::bold(12.5) } else { crate::style::regular(14.5) };
                        let room = w - 12.0 - if avatar { 44.0 } else { 0.0 } - if pill { 18.0 } else { 0.0 };
                        let color = if pill { crate::style::status_hue(row[c.as_str()].as_str().unwrap_or("")) } else { ink };
                        (lay(ui, show(c, &row[c.as_str()]), font, color, room), avatar, pill, color)
                    })
                    .collect();
                let height = cells.iter().map(|x| x.0.size().y + 24.0).fold(if actions.is_empty() { 52.0 } else { 60.0 }, f32::max);
                let (rect, r) = ui.allocate_exact_size(egui::vec2(total, height), egui::Sense::click());
                r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, show(&cols[0], &row[cols[0].as_str()])));
                if !ui.is_rect_visible(rect) {
                    continue;
                }
                if selected.is_some_and(|s| same(s, row)) {
                    let accent = crate::theme::accent(crate::theme::current());
                    ui.painter().rect_filled(rect, 10.0, crate::style::tint(accent));
                } else if r.hovered() {
                    ui.painter().rect_filled(rect, 10.0, ui.visuals().faint_bg_color);
                } else {
                    ui.painter().hline(rect.x_range(), rect.top(), ui.visuals().widgets.noninteractive.bg_stroke);
                }
                let mut x = rect.left() + 8.0;
                let y = rect.center().y;
                for ((g, avatar, pill, color), w) in cells.into_iter().zip(&widths) {
                    let mut at = x;
                    if avatar {
                        crate::photo::avatar(ui.painter(), egui::pos2(x + 17.0, y), 17.0, g.text(), row["photo"].as_str());
                        at += 44.0;
                    }
                    let top = y - g.size().y / 2.0;
                    if pill {
                        let back = egui::Rect::from_min_size(egui::pos2(at, top - 4.0), g.size() + egui::vec2(18.0, 8.0));
                        ui.painter().rect_filled(back, 11.0, crate::style::tint(color));
                        at += 9.0;
                    }
                    ui.painter().galley(egui::pos2(at, top), g, color);
                    x += w;
                }
                if r.on_hover_cursor(egui::CursorIcon::PointingHand).clicked() {
                    picked = Some(i);
                }
                let mine: Vec<&'static Action> = actions.iter().filter(|a| offered(a, me, row, parent)).collect();
                let at = egui::Rect::from_min_size(egui::pos2(x, y - 18.0), egui::vec2(108.0, 36.0));
                let mut hit = None;
                if let [a] = mine[..] {
                    hit = ui.put(at, egui::Button::new(t(a.label)).truncate()).clicked().then_some(a);
                } else if !mine.is_empty() {
                    ui.scope_builder(egui::UiBuilder::new().max_rect(at).id_salt(("row", i)), |ui| {
                        crate::style::menu(ui, t(("Actions", "Tindakan")), |ui| {
                            for a in &mine {
                                let text = egui::RichText::new(t(a.label));
                                if ui.button(if takes_away(a) { text.color(crate::style::shade(crate::style::RED)) } else { text }).clicked() {
                                    hit = Some(*a);
                                }
                            }
                        });
                    });
                }
                if let Some(action) = hit {
                    clicks.push(Click { action, row: row.clone(), parent: parent.clone(), focus: None });
                }
            }
        });
    });
    if shown.len() > MAX_ROWS {
        ui.weak(t((
            "Only the first 500 rows are shown. Use search to narrow the list.",
            "Hanya 500 baris pertama dipaparkan. Guna carian.",
        )));
    }
    picked
}

/// The positions of the rows that match the filter box, in table order.
pub fn shown(rows: &[Value], search: &str) -> Vec<usize> {
    let needle = search.to_lowercase();
    (0..rows.len()).filter(|&i| needle.is_empty() || rows[i].to_string().to_lowercase().contains(&needle)).collect()
}

/// The row to open after J / Down (`step` 1) or K / Up (`step` -1) from `current`: the first or last shown row when nothing is open, and the ends stay put.
pub fn step_row(rows: &[Value], search: &str, current: Option<&Value>, step: i32) -> Option<usize> {
    let shown = shown(rows, search);
    let at = current.and_then(|c| shown.iter().position(|&i| same(c, &rows[i])));
    let next = match (at, step > 0) {
        (None, true) => 0,
        (None, false) => shown.len().checked_sub(1)?,
        (Some(p), true) => (p + 1).min(shown.len() - 1),
        (Some(p), false) => p.saturating_sub(1),
    };
    shown.get(next).copied()
}

pub fn same(a: &Value, b: &Value) -> bool {
    match (a.get("id"), b.get("id")) {
        (Some(x), Some(y)) => x == y,
        _ => a == b,
    }
}

/// A number worth showing large on a report.
fn figure(v: &Value) -> bool {
    match v {
        Value::Number(_) => true,
        Value::String(s) => s.parse::<f64>().is_ok(),
        _ => false,
    }
}

/// Any JSON object or list, readable. Keys the server did not send are simply not there.
pub fn value(ui: &mut egui::Ui, id: &str, v: &Value) {
    let screen = id.split('.').next().unwrap_or(id);
    let report = crate::screens::SCREENS.iter().any(|s| s.id == screen && s.group == 2);
    match v {
        Value::Object(o) if o.is_empty() => crate::style::empty(ui, crate::style::Icon::Box, t(("Nothing here yet", "Belum ada apa-apa")), ""),
        Value::Object(o) => {
            let plain_fields: Vec<_> = o.iter().filter(|(k, v)| !hidden(k) && !nested(v)).collect();
            let (figures, rest): (Vec<_>, Vec<_>) = plain_fields.into_iter().partition(|(_, v)| report && figure(v));
            if !figures.is_empty() {
                crate::style::stats(ui, &figures.iter().map(|(k, v)| (label(k), show(k, v))).collect::<Vec<_>>());
            }
            if !rest.is_empty() {
                crate::style::card(ui, |ui| {
                    ui.set_width(ui.available_width().min(760.0));
                    ui.spacing_mut().item_spacing.y = 14.0;
                    for (k, v) in rest {
                        ui.horizontal_top(|ui| {
                            ui.allocate_ui_with_layout(egui::vec2(180.0, 0.0), egui::Layout::top_down(egui::Align::Min), |ui| {
                                ui.set_width(180.0);
                                ui.add(egui::Label::new(egui::RichText::new(label(k)).weak()).wrap());
                            });
                            ui.vertical(|ui| match v {
                                Value::Bool(b) => crate::style::chip(ui, &show(k, v), if *b { crate::style::GREEN } else { crate::style::ORANGE }),
                                Value::String(s) if s.starts_with("https://") => {
                                    ui.hyperlink(s);
                                }
                                _ => {
                                    ui.add(egui::Label::new(show(k, v)).wrap());
                                }
                            });
                        });
                    }
                });
            }
            for (k, v) in o.iter().filter(|(k, v)| !hidden(k) && nested(v)) {
                ui.add_space(12.0);
                ui.label(egui::RichText::new(label(k)).font(crate::style::bold(16.0)));
                value(ui, &format!("{id}.{k}"), v);
            }
        }
        Value::Array(a) if a.iter().any(Value::is_object) => {
            table(ui, id, a, "", "", None, &[], &Value::Null, &Value::Null, &mut Vec::new());
        }
        v => {
            ui.label(show("", v));
        }
    }
}

fn nested(v: &Value) -> bool {
    match v {
        Value::Object(o) => !o.is_empty() && !o.contains_key("name"),
        Value::Array(a) => a.iter().any(|x| x.is_object() || x.is_array()),
        _ => false,
    }
}

pub fn error_line(ui: &mut egui::Ui, e: &api::ApiError) {
    match e.trouble() {
        // the server, not the request, is the problem: say what and what to do, with a button
        Some(t) => {
            if crate::style::trouble_card(ui, t, &e.request_id) {
                api::ask_retry();
            }
        }
        None => crate::style::banner(ui, crate::style::RED, &e.text()),
    }
}

/// Spinner, error or content.
pub fn loaded(ui: &mut egui::Ui, load: &Load<Value>, add: impl FnOnce(&mut egui::Ui, &Value)) {
    match &load.val {
        Some(Ok(v)) => add(ui, v),
        Some(Err(e)) => error_line(ui, e),
        None => {
            crate::style::card(ui, |ui| {
                ui.set_width(ui.available_width());
                ui.vertical_centered(|ui| {
                    ui.add_space(24.0);
                    ui.add(egui::Spinner::new().size(32.0).color(crate::style::accent()));
                    ui.weak(t(("Loading...", "Memuatkan...")));
                    ui.add_space(24.0);
                });
            });
        }
    }
}

// ------------------------------------------------------------------ tables under a record

pub struct Subs {
    list: Vec<(&'static Sub, Option<Load<Value>>)>,
}

impl Subs {
    /// Made-up data for the screen pictures.
    #[cfg(test)]
    pub fn demo(&mut self, load: Load<Value>) {
        if let Some(first) = self.list.first_mut() {
            first.1 = Some(load);
        }
    }

    pub fn load(ctx: &egui::Context, client: &Client, me: &Value, subs: &'static [Sub], row: &Value) -> Self {
        let list = subs
            .iter()
            .filter(|s| allowed(me, s.perm))
            .map(|s| {
                let load = (!s.get.is_empty()).then(|| fill(s.get, row, &Value::Null).map(|p| api::get(ctx, client, p))).flatten();
                (s, load)
            })
            .collect();
        Subs { list }
    }

    pub fn poll(&mut self) {
        for (_, l) in &mut self.list {
            if let Some(l) = l {
                l.poll();
            }
        }
    }

    /// `record` is the merged row; lists without their own GET are read from it.
    pub fn show(&self, ui: &mut egui::Ui, me: &Value, record: &Value, clicks: &mut Vec<Click>) {
        for (i, (sub, load)) in self.list.iter().enumerate() {
            let title = t(sub.title);
            let id = format!("sub{i}{title}");
            let mut body = |ui: &mut egui::Ui, v: &Value| {
                let v = if sub.rows.is_empty() || sub.rows == "." {
                    v
                } else {
                    v.get(sub.rows).unwrap_or(&Value::Null)
                };
                if sub.get.contains("/compare") {
                    crate::compare::show(ui, v);
                    return;
                }
                match v.as_array() {
                    Some(rows) if sub.rows != "." => {
                        table(ui, &id, rows, sub.cols, "", None, sub.actions, me, record, clicks);
                    }
                    _ => value(ui, &id, v),
                }
            };
            ui.add_space(14.0);
            ui.label(egui::RichText::new(title).font(crate::style::bold(16.0)));
            match load {
                Some(l) => loaded(ui, l, body),
                None if sub.get.is_empty() => body(ui, record),
                None => {
                    ui.weak("-");
                }
            }
        }
    }
}

// ------------------------------------------------------------------ action forms

pub struct Form {
    pub action: &'static Action,
    row: Value,
    parent: Value,
    fields: Vec<Field>,
    values: Vec<String>,
    original: Vec<String>,
    sources: Vec<Load<Value>>,
    submit: Load<Reply>,
    error: String,
    /// The field to put the cursor in on the next frame.
    focus: Option<String>,
    /// Nothing to ask: send at once.
    auto: bool,
}

pub enum FormResult {
    Open,
    Closed,
    Done(Reply),
}

/// `data:image/...;base64,` for a picture the person chose; the server checks the real type.
pub fn data_url(bytes: &[u8]) -> String {
    const ABC: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mime = if bytes.starts_with(b"\x89PNG") { "png" } else if bytes.starts_with(b"RIFF") { "webp" } else { "jpeg" };
    let mut s = format!("data:image/{mime};base64,");
    for c in bytes.chunks(3) {
        let n = c.iter().enumerate().fold(0u32, |n, (i, b)| n | u32::from(*b) << (16 - 8 * i));
        for i in 0..4 {
            s.push(if i <= c.len() { ABC[(n >> (18 - 6 * i) & 63) as usize] as char } else { '=' });
        }
    }
    s
}

fn key_now() -> String {
    let nanos = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_nanos());
    format!("desktop-{nanos:x}")
}

impl Form {
    pub fn open(ctx: &egui::Context, client: &Client, click: Click) -> Self {
        let Click { action, row, parent, focus } = click;
        let fields = parse_fields(action.fields);
        let values: Vec<String> = fields
            .iter()
            .map(|f| match row.get(f.key) {
                _ if f.kind == "key" => key_now(),
                Some(v) if action.edit => plain(v),
                // a job carries `assignee: {id, name}` while the form field is `assignee_id`
                None if action.edit && f.key.ends_with("_id") => row.get(f.key.trim_end_matches("_id")).map(plain).unwrap_or_default(),
                // a tick box always says yes or no, except where an edit leaves it alone
                _ if f.kind == "bool" && !action.edit && f.default.is_empty() => "false".into(),
                _ => default_value(f),
            })
            .collect();
        let sources = fields
            .iter()
            .map(|f| match fill(f.source, &row, &parent) {
                Some(p) if !f.source.is_empty() => api::get(ctx, client, p),
                _ => Load::default(),
            })
            .collect();
        let auto = !action.confirm && fields.iter().all(|f| f.kind == "const" || f.kind == "key");
        Form {
            action,
            original: values.clone(),
            values,
            sources,
            fields,
            row,
            parent,
            submit: Load::default(),
            error: String::new(),
            focus,
            auto,
        }
    }

    fn send(&mut self, ctx: &egui::Context, client: &Client) {
        let mut files = Vec::new();
        for (f, v) in self.fields.iter().zip(&self.values) {
            if f.kind != "file" || v.is_empty() {
                files.push(None);
                continue;
            }
            let path = std::path::Path::new(v);
            let name = path.file_name().map_or_else(|| "file".into(), |n| n.to_string_lossy().into_owned());
            // the server's largest limit is 10 MB: stop early instead of reading something huge
            let read = std::fs::metadata(path).and_then(|m| {
                if m.len() > 12 * 1024 * 1024 {
                    Err(std::io::Error::other("file over 12 MB"))
                } else {
                    std::fs::read(path)
                }
            });
            match read {
                Ok(bytes) => files.push(Some((name, bytes))),
                Err(e) => {
                    self.error = e.to_string();
                    return;
                }
            }
        }
        // a chosen picture travels inside the request as a data URL; an unchanged one is already in that form
        let mut values = self.values.clone();
        for (f, v) in self.fields.iter().zip(&mut values) {
            if f.kind == "image" && !v.is_empty() && !v.starts_with("data:") {
                match std::fs::read(v.as_str()) {
                    Ok(bytes) if bytes.len() <= 2 * 1024 * 1024 => *v = data_url(&bytes),
                    Ok(_) => {
                        self.error = t(("Choose a picture under 2 MB.", "Pilih gambar bawah 2 MB.")).into();
                        return;
                    }
                    Err(e) => {
                        self.error = e.to_string();
                        return;
                    }
                }
            }
        }
        match build(self.action, &self.fields, &values, &self.original, &files, &self.row, &self.parent) {
            Ok((path, body)) => {
                self.error.clear();
                let method = if self.action.method == "FILE" { "GET" } else { self.action.method };
                let c = client.clone();
                self.submit = Load::start(ctx, move || c.call(method, &path, body));
            }
            Err(e) => self.error = e,
        }
    }

    pub fn show(&mut self, ctx: &egui::Context, client: &Client) -> FormResult {
        for s in &mut self.sources {
            s.poll();
        }
        if self.submit.poll() {
            match self.submit.val.take() {
                Some(Ok(r)) => return FormResult::Done(r),
                Some(Err(e)) => self.error = e.text(),
                None => {}
            }
        }
        if self.auto {
            self.auto = false;
            self.send(ctx, client);
        }
        let mut result = FormResult::Open;
        let busy = self.submit.busy();
        let modal = egui::Modal::new(egui::Id::unique("action-form")).show(ctx, |ui| {
            ui.set_width(460.0);
            ui.heading(t(self.action.label));
            ui.add_space(4.0);
            if self.action.confirm {
                ui.label(t((
                    "Please check, then confirm. This may not be undone.",
                    "Sila semak, kemudian sahkan. Ini mungkin tidak boleh dibatalkan.",
                )));
            }
            egui::ScrollArea::vertical().max_height(460.0).show(ui, |ui| {
                ui.add_enabled_ui(!busy, |ui| self.inputs(ui));
            });
            if !self.error.is_empty() {
                ui.colored_label(ui.visuals().error_fg_color, &self.error);
            }
            ui.separator();
            ui.horizontal(|ui| {
                let ok = if self.action.confirm { ("Confirm", "Sahkan") } else { ("Save", "Simpan") };
                if ui.add_enabled(!busy, crate::style::primary(t(ok))).clicked() {
                    self.send(ctx, client);
                }
                if ui.button(t(("Cancel", "Batal"))).clicked() {
                    result = FormResult::Closed;
                }
                if busy {
                    ui.spinner();
                }
            });
        });
        // Escape closes; a stray click outside must not throw typed text away
        if modal.is_top_modal && ctx.input(|i| i.key_pressed(egui::Key::Escape)) {
            result = FormResult::Closed;
        }
        result
    }

    fn inputs(&mut self, ui: &mut egui::Ui) {
        for (i, f) in self.fields.iter().enumerate() {
            if f.kind == "const" || f.kind == "key" {
                continue;
            }
            let value = &mut self.values[i];
            let name = format!("{}{}", label(f.key), if f.required { " *" } else { "" });
            if f.kind == "bool" {
                let mut on = value == "true";
                if ui.checkbox(&mut on, name).changed() {
                    *value = if on { "true".into() } else { "false".into() };
                }
                continue;
            }
            let shown = ui.label(name).id;
            let choices: Vec<(String, String)> = if !f.options.is_empty() {
                f.options
                    .iter()
                    .map(|o| (o.to_string(), i18n::choice(f.key, o).map_or_else(|| o.to_string(), str::to_string)))
                    .collect()
            } else {
                match &self.sources[i].val {
                    Some(Ok(v)) => {
                        let rows = if f.source_rows.is_empty() { v } else { &v[f.source_rows] };
                        rows.as_array()
                            .map(|a| a.iter().map(|r| (plain(&r[f.value_key]), show(f.label_key, &r[f.label_key]))).collect())
                            .unwrap_or_default()
                    }
                    Some(Err(e)) => {
                        error_line(ui, e);
                        Vec::new()
                    }
                    None => Vec::new(),
                }
            };
            if self.sources[i].busy() {
                ui.spinner();
            }
            if f.kind == "multi" {
                let mut chosen: Vec<String> = value.split(',').map(str::trim).filter(|s| !s.is_empty()).map(str::to_string).collect();
                egui::ScrollArea::vertical().id_salt(f.key).max_height(140.0).show(ui, |ui| {
                    for (v, text) in &choices {
                        let mut on = chosen.contains(v);
                        if ui.checkbox(&mut on, text).changed() {
                            if on {
                                chosen.push(v.clone());
                            } else {
                                chosen.retain(|x| x != v);
                            }
                            *value = chosen.join(", ");
                        }
                    }
                });
            } else if !f.options.is_empty() || !f.source.is_empty() {
                let current = choices.iter().find(|c| c.0 == *value).map_or_else(|| value.clone(), |c| c.1.clone());
                egui::ComboBox::from_id_salt(f.key).width(420.0).selected_text(current).show_ui(ui, |ui| {
                    if !f.required {
                        ui.selectable_value(value, String::new(), "-");
                    }
                    for (v, text) in &choices {
                        ui.selectable_value(value, v.clone(), text);
                    }
                });
            } else if f.kind == "image" {
                ui.horizontal(|ui| {
                    if ui.button(t(("Choose picture...", "Pilih gambar..."))).clicked() {
                        if let Some(p) = rfd::FileDialog::new().add_filter("PNG, JPEG, WebP", &["png", "jpg", "jpeg", "webp"]).pick_file() {
                            *value = p.display().to_string();
                        }
                    }
                    if !value.is_empty() && ui.button(t(("Remove", "Buang"))).clicked() {
                        value.clear();
                    }
                });
                ui.weak(match value.as_str() {
                    "" => t(("No picture", "Tiada gambar")),
                    v if v.starts_with("data:") => t(("A picture is saved", "Gambar sudah disimpan")),
                    v => v,
                });
            } else if f.kind == "file" {
                ui.horizontal(|ui| {
                    if ui.button(t(("Choose file...", "Pilih fail..."))).clicked() {
                        if let Some(p) = rfd::FileDialog::new().pick_file() {
                            *value = p.display().to_string();
                        }
                    }
                    if !value.is_empty() && ui.small_button(t(("Clear", "Kosongkan"))).clicked() {
                        value.clear();
                    }
                });
                ui.weak(value.as_str());
            } else if f.kind == "long" || f.kind.starts_with("rows(") {
                if let Some(cols) = f.kind.strip_prefix("rows(") {
                    let names: Vec<String> = cols.trim_end_matches(')').split(',').map(label).collect();
                    ui.weak(format!("{}: {}", t(("One per line", "Satu setiap baris")), names.join(" | ")));
                }
                ui.add(egui::TextEdit::multiline(value).desired_rows(3).desired_width(f32::INFINITY)).labelled_by(shown);
            } else {
                let mut edit = egui::TextEdit::singleline(value).password(f.kind == "pw").margin(egui::Margin::symmetric(12, 8)).desired_width(f32::INFINITY);
                if f.kind == "date" {
                    edit = edit.hint_text("YYYY-MM-DD");
                }
                let r = ui.add(edit).labelled_by(shown);
                if self.focus.as_deref() == Some(f.key) {
                    self.focus = None;
                    r.request_focus();
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn j_and_k_move_through_the_rows_that_match_the_filter() {
        let rows = vec![json!({"id": 1, "name": "Ali"}), json!({"id": 2, "name": "Bina"}), json!({"id": 3, "name": "Alia"}), json!({"id": 4, "name": "Chong"})];
        assert_eq!(step_row(&rows, "", None, 1), Some(0), "nothing open: J opens the first");
        assert_eq!(step_row(&rows, "", None, -1), Some(3), "nothing open: K opens the last");
        assert_eq!(step_row(&rows, "", Some(&rows[1]), 1), Some(2));
        assert_eq!(step_row(&rows, "", Some(&rows[1]), -1), Some(0));
        assert_eq!(step_row(&rows, "", Some(&rows[3]), 1), Some(3), "the end stays put");
        assert_eq!(step_row(&rows, "", Some(&rows[0]), -1), Some(0));
        assert_eq!(step_row(&rows, "ali", Some(&rows[0]), 1), Some(2), "rows the filter hides are skipped");
        assert_eq!(step_row(&rows, "zzz", None, 1), None);
    }

    #[test]
    fn a_record_shows_two_buttons_and_hides_what_takes_away_at_the_end() {
        let all: Vec<&'static Action> = crate::screens::DOC_ACTIONS.iter().filter(|a| matches(a.when, &json!({"status": "draft", "direction": "out"}))).collect();
        let n = all.len();
        let [main, files, more, danger] = arrange(all);
        let names = |v: &[&Action]| v.iter().map(|a| a.label.0).collect::<Vec<_>>();
        assert_eq!(names(&main)[0], "Approve quote");
        assert_eq!((main.len(), names(&danger)), (2, vec!["Cancel quote"]));
        assert!(files.iter().all(|a| a.method == "FILE") && more.iter().all(|a| a.method != "FILE"));
        assert_eq!(main.len() + files.len() + more.len() + danger.len(), n, "nothing is lost");
        let labels: Vec<_> = crate::screens::all_actions().iter().map(|a| a.label.0).collect();
        assert!(LEAD.iter().all(|l| labels.contains(l)), "a name in LEAD that no button has");
    }

    #[test]
    fn permissions_and_conditions() {
        let staff = json!({"role": "staff", "permissions": ["view_costs", "manage_contacts"]});
        assert!(allowed(&staff, ""));
        assert!(allowed(&staff, "view_costs|manage_contracts"));
        assert!(!allowed(&staff, "view_revenue+view_costs"));
        assert!(!allowed(&staff, "owner"));
        assert!(!allowed(&Value::Null, "view_costs"));
        let row = json!({"status": "draft", "direction": "out", "is_header": false});
        assert!(matches("status=draft|approved&direction=out", &row));
        assert!(matches("is_header=false", &row));
        assert!(!matches("status=sent", &row));
        assert!(!matches("missing=1", &row));
        assert_eq!(fill("/a/{p.id}/b/{id}", &json!({"id": "x/y"}), &json!({"id": 7})).unwrap(), "/a/7/b/x%2Fy");
        assert!(fill("/a/{id}", &json!({}), &Value::Null).is_none());
        assert_eq!(substitute("{name}", &json!({"name": "Big signs"}), &Value::Null, str::to_string).unwrap(), "Big signs");
    }

    #[test]
    fn field_spec() {
        let f = parse_fields("a* b:long c=x|y~y d*:multi>/api/roles#catalog@key,label e:date~today g>/api/contacts?role=customer");
        assert!(f[0].required && f[0].key == "a" && f[0].kind.is_empty());
        assert_eq!((f[1].kind, f[2].options.len(), f[2].default), ("long", 2, "y"));
        assert_eq!((f[3].source, f[3].source_rows, f[3].value_key, f[3].label_key), ("/api/roles", "catalog", "key", "label"));
        assert_eq!(default_value(&f[4]).len(), 10);
        assert_eq!((f[5].source, f[5].value_key), ("/api/contacts?role=customer", "id"));
    }

    fn body(a: Action, values: &[&str], original: &[&str], row: Value) -> (String, Value) {
        let fields = parse_fields(a.fields);
        let own = |v: &[&str]| v.iter().map(|s| s.to_string()).collect::<Vec<_>>();
        let (path, b) = build(&a, &fields, &own(values), &own(original), &vec![None; fields.len()], &row, &Value::Null).unwrap();
        (path, if let Body::Json(v) = b { v } else { Value::Null })
    }

    fn action(method: &'static str, fields: &'static str, edit: bool) -> Action {
        Action {
            label: ("", ""),
            method,
            path: "/api/x/{id}",
            fields,
            perm: "",
            when: "",
            confirm: false,
            edit,
        }
    }

    #[test]
    fn requests() {
        let row = json!({"id": "1"});
        let (_, b) = body(action("POST", "name notes", true), &["same", ""], &["same", "old"], row.clone());
        assert_eq!(b, json!({"notes": null}), "an edit sends only what changed");
        let (_, b) = body(action("PUT", "name notes", true), &["same", "n"], &["same", "n"], row.clone());
        assert_eq!(b, json!({"name": "same", "notes": "n"}));
        let (_, b) = body(
            action("POST", "to:const~sent on:bool ids:list lines:rows(description,qty) q:const~{id}", false),
            &["", "true", "a, b", "Banner | 2\n\nCard|", ""],
            &["", "", "", "", ""],
            row.clone(),
        );
        assert_eq!(
            b,
            json!({"to": "sent", "on": true, "ids": ["a", "b"], "lines": [{"description": "Banner", "qty": "2"}, {"description": "Card"}], "q": "1"})
        );
        let (path, _) = body(action("FILE", "format:const~pdf q", false), &["", "a b"], &["", ""], row.clone());
        assert_eq!(path, "/api/x/1?format=pdf&q=a%20b");
        let a = action("POST", "reason*", false);
        assert!(build(&a, &parse_fields(a.fields), &[String::new()], &[String::new()], &[None], &row, &Value::Null).is_err());
    }

    #[test]
    fn pictures_become_data_urls() {
        assert_eq!(data_url(b"\x89PNG!"), "data:image/png;base64,iVBORyE=");
        assert_eq!(data_url(b"abc"), "data:image/jpeg;base64,YWJj");
    }

    #[test]
    fn display() {
        assert_eq!(show("total", &json!("1234567.5000")), "1,234,567.50");
        assert_eq!(show("unit_price", &json!("0.1250")), "0.125");
        assert_eq!(show("doc_no", &json!("12345")), "12345");
        assert_eq!(local_time("2026-12-31T20:30:00+00:00"), "2027-01-01 04:30");
        assert_eq!(local_time("2026-03-01T00:00:00.123456+08:00"), "2026-03-01 00:00");
        assert_eq!(local_time("2026-03-01"), "2026-03-01");
        // cost columns that the server withheld are not drawn
        assert_eq!(columns(&[json!({"name": "a"})], "name unit_cost"), vec!["name"]);
    }
}
