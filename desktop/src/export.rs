//! Any report as a spreadsheet: what is on screen, written as CSV that Excel opens directly.
use crate::i18n;
use crate::view;
use serde_json::Value;

/// A cell that cannot break the row, and cannot run as a formula when opened.
fn cell(s: &str) -> String {
    let formula = s.starts_with(['=', '+', '-', '@', '\t', '\r']) && s.replace(',', "").parse::<f64>().is_err();
    let s = if formula { format!("'{s}") } else { s.to_string() };
    if s.contains([',', '"', '\n', '\r']) {
        format!("\"{}\"", s.replace('"', "\"\""))
    } else {
        s
    }
}

fn internal(key: &str) -> bool {
    key == "id" || key.ends_with("_id") || key.ends_with("_url") || ["item_key", "svg", "sparkline", "radar", "bbox", "photo"].contains(&key)
}

fn line(out: &mut String, cells: &[String]) {
    out.push_str(&cells.iter().map(|c| cell(c)).collect::<Vec<_>>().join(","));
    out.push_str("\r\n");
}

/// Single figures as "name, value" lines; each list as its own table under its title.
fn part(out: &mut String, title: &str, v: &Value) {
    match v {
        Value::Array(rows) if rows.iter().any(Value::is_object) => {
            let cols = view::columns(rows, "");
            // columns() keeps the first few for the screen; a file takes every one
            let mut all = cols;
            for r in rows.iter().filter_map(Value::as_object) {
                for k in r.keys() {
                    if !internal(k) && !all.contains(k) {
                        all.push(k.clone());
                    }
                }
            }
            all.retain(|k| !internal(k));
            out.push_str("\r\n");
            if !title.is_empty() {
                line(out, &[title.to_string()]);
            }
            line(out, &all.iter().map(|k| i18n::label(k)).collect::<Vec<_>>());
            for r in rows {
                line(out, &all.iter().map(|k| view::show(k, &r[k.as_str()])).collect::<Vec<_>>());
            }
        }
        Value::Object(o) => {
            let nested = |v: &Value| v.is_object() || v.as_array().is_some_and(|a| a.iter().any(Value::is_object));
            if !title.is_empty() {
                out.push_str("\r\n");
                line(out, &[title.to_string()]);
            }
            for (k, v) in o.iter().filter(|(k, v)| !internal(k) && !nested(v)) {
                line(out, &[i18n::label(k), view::show(k, v)]);
            }
            for (k, v) in o.iter().filter(|(k, v)| !internal(k) && nested(v)) {
                let under = if title.is_empty() { i18n::label(k) } else { format!("{title} - {}", i18n::label(k)) };
                part(out, &under, v);
            }
        }
        v => line(out, &[title.to_string(), view::show("", v)]),
    }
}

pub fn csv(title: &str, v: &Value) -> Vec<u8> {
    // the mark at the start makes Excel read Malay, Chinese and Tamil names correctly
    let mut out = String::from("\u{feff}");
    line(&mut out, &[title.to_string()]);
    part(&mut out, "", v);
    out.into_bytes()
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    #[test]
    fn a_report_becomes_rows_that_are_safe_to_open() {
        let out = String::from_utf8(super::csv("Health", &json!({"score": 78, "owner_id": "x", "checks": [{"name": "=HYPERLINK(\"x\")", "value": "-2.50"}, {"name": "Cash, flow"}]}))).unwrap();
        assert!(out.starts_with('\u{feff}') && out.contains("Score,78\r\n"));
        assert!(out.contains("\"'=HYPERLINK(\"\"x\"\")\",-2.50") && out.contains("\"Cash, flow\""), "{out}");
        assert!(!out.contains("owner_id") && !out.contains("Owner id"));
    }
}
