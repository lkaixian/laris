//! The form behind every button: a sheet at the right for typing, a small question for a yes or no.
use crate::api::{self, Client, Load, Reply};
use crate::i18n::{self, label, t};
use crate::screens::Action;
use crate::style;
use crate::view::{build, civil_day, days_from_civil, default_value, error_line, fill, parse_fields, plain, show, takes_away, today, Click, Field};
use eframe::egui;
use serde_json::Value;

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
    /// What is wrong with which field, shown under it.
    bad: Vec<(usize, String)>,
    /// The optional fields are unfolded.
    more: bool,
    /// Asked to close with something typed: keep it or throw it away?
    leaving: bool,
    /// The month (year, month) the open calendar shows.
    calendar: Option<(i64, i64)>,
    /// Nothing to ask: send at once.
    auto: bool,
}

pub enum FormResult {
    Open,
    Closed,
    Done(Reply),
}

/// A choice without a name of its own: "head_office" reads as "Head office".
fn in_words(o: &str) -> String {
    let mut c = o.chars();
    c.next().map_or_else(String::new, |f| f.to_uppercase().collect::<String>() + &c.as_str().replace('_', " "))
}

/// A field the person fills in (the others go along unseen).
fn asked(f: &Field) -> bool {
    f.kind != "const" && f.kind != "key"
}

/// A plain box to type in.
fn typed(f: &Field) -> bool {
    ["", "pw", "list", "date"].contains(&f.kind) && f.options.is_empty() && f.source.is_empty()
}

/// Short answers stand two in a row.
fn half(f: &Field) -> bool {
    const SHORT: &[&str] = &["contact", "attention", "tin", "postcode", "city", "state_code", "currency", "rate", "points", "uom", "qty", "amount", "hours", "lat", "lng", "reference", "referred_by"];
    f.kind == "date" || !f.options.is_empty() || (typed(f) && (SHORT.contains(&f.key) || ["_no", "_pct", "_price", "_days", "_cost", "_limit"].iter().any(|e| f.key.ends_with(e))))
}

/// What is wrong with an answer before it is sent.
fn wrong(f: &Field, value: &str) -> Option<String> {
    let v = value.trim();
    if f.required && asked(f) && v.is_empty() {
        return Some(t(("Fill this in.", "Isi ruangan ini.")).into());
    }
    if f.kind == "date" && !v.is_empty() && day(v).is_none() {
        return Some(t(("Write the date as 2026-12-31.", "Tulis tarikh sebagai 2026-12-31.")).into());
    }
    None
}

/// "2026-12-31" as (year, month, day), only when that day exists.
fn day(s: &str) -> Option<(i64, i64, i64)> {
    let p: Vec<i64> = s.split('-').map(|x| x.parse().ok()).collect::<Option<_>>()?;
    let [y, m, d] = p[..] else { return None };
    (s.len() == 10 && (1..=12).contains(&m) && (1..=31).contains(&d) && civil_day(days_from_civil(y, m, d)) == (y, m, d)).then_some((y, m, d))
}

/// The grid of a `rows(..)` field is kept as text, one line each with " | " between: what `build` reads.
fn cells(value: &str, columns: usize) -> Vec<Vec<String>> {
    value
        .split('\n')
        .map(|l| {
            let mut c: Vec<String> = l.split('|').map(|x| x.trim_start().to_string()).collect();
            c.resize(columns, String::new());
            c
        })
        .collect()
}

/// A list of records from the server as the text of a grid. Numbers lose the zeros after the point: "5.000" is 5.
fn as_grid(list: &[Value], names: &[&str]) -> String {
    let short = |n: &str, v: String| match v.parse::<f64>() {
        Ok(_) if ["qty", "price", "unit_price", "discount_pct"].contains(&n) && v.contains('.') => v.trim_end_matches('0').trim_end_matches('.').to_string(),
        _ => v,
    };
    joined(&list.iter().map(|r| names.iter().map(|n| if r[*n].is_null() { String::new() } else { short(n, plain(&r[*n])) }).collect()).collect::<Vec<_>>())
}

/// The columns of a `rows(a,b)` field.
fn columns(kind: &str) -> Option<Vec<&str>> {
    Some(kind.strip_prefix("rows(")?.trim_end_matches(')').split(',').collect())
}

fn joined(rows: &[Vec<String>]) -> String {
    rows.iter().map(|r| r.iter().map(|c| c.replace(['|', '\n'], "/")).collect::<Vec<_>>().join("| ")).collect::<Vec<_>>().join("\n")
}

/// Lines copied from a spreadsheet, put in the grid from `row` on.
fn pasted(rows: &mut Vec<Vec<String>>, row: usize, columns: usize, text: &str) {
    for (i, line) in text.lines().filter(|l| !l.trim().is_empty()).enumerate() {
        let mut c: Vec<String> = line.split('\t').map(|x| x.trim().to_string()).collect();
        c.resize(columns, String::new());
        match rows.get_mut(row + i) {
            Some(r) => *r = c,
            None => rows.push(c),
        }
    }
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
                _ if f.default.starts_with('{') && f.kind.starts_with("rows(") => {
                    let list = row[f.default.trim_matches(['{', '}'])].as_array();
                    list.zip(columns(f.kind)).map(|(l, names)| as_grid(l, &names)).unwrap_or_default()
                }
                // `~{amount}`: starts as what the row says, and is always sent
                _ if f.kind != "const" && f.default.starts_with('{') => row.get(f.default.trim_matches(['{', '}'])).filter(|v| !v.is_null()).map(plain).unwrap_or_default(),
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
        // the cursor starts in the first box of a new record
        let focus = focus.or_else(|| (!action.edit).then(|| fields.iter().find(|f| typed(f)).map(|f| f.key.to_string())).flatten());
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
            bad: Vec::new(),
            more: false,
            leaving: false,
            calendar: None,
            auto,
        }
    }

    /// Puts what was read from a photo or a file in the boxes, for the person to check.
    pub fn fill(&mut self, read: &Value) {
        for (f, v) in self.fields.iter().zip(&mut self.values) {
            if !read[f.key].is_null() {
                *v = plain(&read[f.key]);
            }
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

    #[cfg(test)]
    pub fn value(&self, key: &str) -> &str {
        self.fields.iter().position(|f| f.key == key).map_or("", |i| &self.values[i])
    }

    /// Made-up answers for the screen pictures.
    #[cfg(test)]
    pub fn demo(&mut self, name: &str, ctx: &egui::Context, client: &Client) {
        self.sources.iter_mut().for_each(|s| *s = Load::default());
        if name == "form-bad" {
            self.save(ctx, client);
            self.error = "The server refused this: the due date is in the past.".into();
        }
        if let Some(i) = self.fields.iter().position(|f| f.kind.starts_with("rows(")).filter(|_| name == "form-lines") {
            self.values[i] = "Vinyl banner 3x6 ft| 5| pcs| 180.00\nInstallation| 1| job| 350.00\n| | | ".into();
        }
    }

    fn changed(&self) -> bool {
        self.values.iter().zip(&self.original).zip(&self.fields).any(|((v, o), f)| asked(f) && v != o)
    }

    /// Checks the answers first; the first wrong one gets the cursor and nothing is sent.
    fn save(&mut self, ctx: &egui::Context, client: &Client) {
        self.bad = self.fields.iter().zip(&self.values).enumerate().filter_map(|(i, (f, v))| Some((i, wrong(f, v)?))).collect();
        match self.bad.first() {
            Some((i, _)) => {
                self.more = true;
                self.focus = Some(self.fields[*i].key.into());
            }
            None => self.send(ctx, client),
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
        if self.fields.iter().any(asked) {
            self.sheet(ctx, client)
        } else {
            self.question(ctx, client)
        }
    }

    /// Nothing to fill in: say what will happen and wait for a yes.
    fn question(&mut self, ctx: &egui::Context, client: &Client) -> FormResult {
        let mut result = FormResult::Open;
        let busy = self.submit.busy();
        let modal = egui::Modal::new(egui::Id::unique("action-form")).frame(egui::Frame::popup(&ctx.global_style()).inner_margin(20)).show(ctx, |ui| {
            ui.set_width(400.0);
            ui.label(egui::RichText::new(t(self.action.label)).font(style::bold(20.0)));
            let name = self.about();
            if !name.is_empty() {
                ui.weak(name);
            }
            ui.add_space(6.0);
            if self.action.confirm {
                ui.label(t(("Please check, then confirm. This may not be undone.", "Sila semak, kemudian sahkan. Ini mungkin tidak boleh dibatalkan.")));
            }
            self.trouble(ui);
            ui.add_space(12.0);
            ui.horizontal(|ui| {
                if ui.add_enabled(!busy, self.go_button()).clicked() {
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
        if modal.is_top_modal && ctx.input(|i| i.key_pressed(egui::Key::Escape)) {
            result = FormResult::Closed;
        }
        result
    }

    /// The sheet: the name on top, the boxes in the middle, and the buttons always in sight at the bottom.
    fn sheet(&mut self, ctx: &egui::Context, client: &Client) -> FormResult {
        let mut result = FormResult::Open;
        let busy = self.submit.busy();
        let screen = ctx.content_rect();
        // asked before anything is drawn: Escape closes an open calendar or list first, then the form
        let inner_open = egui::Popup::is_any_open(ctx);
        let grid = self.fields.iter().any(|f| f.kind.starts_with("rows("));
        let width = if grid { 680.0f32 } else { 500.0 }.min(screen.width());
        let mut leave = false;
        let id = egui::Id::unique("action-form");
        let area = egui::Modal::default_area(id).anchor(egui::Align2::RIGHT_TOP, egui::Vec2::ZERO);
        let frame = egui::Frame::new().fill(ctx.global_style().visuals.window_fill);
        let modal = egui::Modal::new(id).area(area).frame(frame).show(ctx, |ui| {
            ui.set_width(width);
            ui.set_height(screen.height());
            ui.spacing_mut().item_spacing.y = 0.0;
            let pad = egui::Margin::symmetric(24, 16);
            egui::Frame::new().inner_margin(pad).show(ui, |ui| {
                ui.horizontal(|ui| {
                    ui.vertical(|ui| {
                        ui.set_width((ui.available_width() - 48.0).max(80.0));
                        ui.label(egui::RichText::new(t(self.action.label)).font(style::bold(21.0)));
                        let name = self.about();
                        ui.weak(if name.is_empty() { t(("* must be filled in", "* wajib diisi")).to_string() } else { name });
                    });
                    leave = style::round_button(ui, style::Icon::Cross, t(("Close", "Tutup")));
                });
            });
            ui.separator();
            let foot = if self.error.is_empty() { 72.0 } else { 150.0 };
            let room = (ui.available_height() - foot).max(120.0);
            egui::ScrollArea::vertical().id_salt("form").max_height(room).min_scrolled_height(room).auto_shrink(false).show(ui, |ui| {
                egui::Frame::new().inner_margin(pad).show(ui, |ui| {
                    ui.spacing_mut().item_spacing.y = 6.0;
                    ui.add_enabled_ui(!busy, |ui| self.inputs(ui));
                });
            });
            ui.separator();
            egui::Frame::new().inner_margin(egui::Margin::symmetric(24, 14)).show(ui, |ui| {
                self.trouble(ui);
                ui.horizontal(|ui| {
                    if self.leaving {
                        ui.label(t(("Throw away what you typed?", "Buang apa yang anda taip?")));
                        let red = egui::RichText::new(t(("Throw away", "Buang"))).color(style::shade(style::RED));
                        if ui.button(red).clicked() {
                            result = FormResult::Closed;
                        }
                        if ui.button(t(("Keep typing", "Terus menaip"))).clicked() {
                            self.leaving = false;
                        }
                        return;
                    }
                    if ui.add_enabled(!busy, self.go_button()).on_hover_text("Ctrl+S").clicked() {
                        self.save(ctx, client);
                    }
                    leave |= ui.button(t(("Cancel", "Batal"))).clicked();
                    if busy {
                        ui.spinner();
                    }
                });
            });
        });
        if modal.is_top_modal {
            let (esc, save) = ctx.input_mut(|i| (i.key_pressed(egui::Key::Escape), i.consume_key(egui::Modifiers::COMMAND, egui::Key::S) || i.consume_key(egui::Modifiers::COMMAND, egui::Key::Enter)));
            leave |= esc && !inner_open;
            if save && !busy {
                self.save(ctx, client);
            }
        }
        // a stray click outside must not throw typed text away, and neither must Escape
        if leave && !busy {
            if self.changed() && !self.leaving {
                self.leaving = true;
            } else if matches!(result, FormResult::Open) {
                result = FormResult::Closed;
            }
        }
        result
    }

    /// Whose record this is, in words.
    fn about(&self) -> String {
        ["name", "label", "doc_no", "title", "description", "customer", "email"].iter().find_map(|k| self.row[*k].as_str()).unwrap_or("").to_string()
    }

    /// The button says what it does.
    fn go_button(&self) -> egui::Button<'static> {
        let text = match self.action.label.0 {
            _ if self.action.edit => t(("Save changes", "Simpan perubahan")),
            l if l.starts_with("New ") || l.starts_with("Key in") => t(("Save", "Simpan")),
            _ => t(self.action.label),
        };
        let b = style::primary(text);
        if takes_away(self.action) {
            return b.fill(style::shade(style::RED));
        }
        b
    }

    fn trouble(&self, ui: &mut egui::Ui) {
        if !self.error.is_empty() {
            style::banner(ui, style::RED, &self.error);
            ui.add_space(8.0);
        }
    }

    fn inputs(&mut self, ui: &mut egui::Ui) {
        let all: Vec<usize> = (0..self.fields.len()).filter(|&i| asked(&self.fields[i])).collect();
        // a long form for a new record starts with what matters; the rest is one click away
        let first = 5;
        let folded = !self.action.edit && all.len() > first + 2 && !self.more;
        let (now, later): (Vec<usize>, Vec<usize>) = all.iter().enumerate().map(|(n, &i)| (n, i)).fold((vec![], vec![]), |mut s, (n, i)| {
            if folded && n >= first && !self.fields[i].required { s.1.push(i) } else { s.0.push(i) }
            s
        });
        let mut n = 0;
        while n < now.len() {
            let (i, next) = (now[n], now.get(n + 1).copied());
            match next.filter(|&j| half(&self.fields[i]) && half(&self.fields[j])) {
                Some(j) => {
                    let w = (ui.available_width() - 16.0) / 2.0;
                    ui.horizontal_top(|ui| {
                        ui.spacing_mut().item_spacing.x = 16.0;
                        for k in [i, j] {
                            ui.allocate_ui_with_layout(egui::vec2(w, 0.0), egui::Layout::top_down(egui::Align::Min), |ui| {
                                ui.set_width(w);
                                self.input(ui, k);
                            });
                        }
                    });
                    n += 2;
                }
                None => {
                    self.input(ui, i);
                    n += 1;
                }
            }
            ui.add_space(8.0);
        }
        if !later.is_empty() {
            let address = self.fields.iter().any(|x| x.key == "postcode");
            let names: Vec<String> = later.iter().map(|&i| i18n::label_near(self.fields[i].key, address)).collect();
            if ui.button(format!("{} ({})", t(("More details", "Butiran lanjut")), later.len())).on_hover_text(names.join(", ")).clicked() {
                self.more = true;
                self.focus = Some(self.fields[later[0]].key.into());
            }
        }
    }

    /// One field: its name, its box, and what is wrong with it.
    fn input(&mut self, ui: &mut egui::Ui, i: usize) {
        let f = self.fields[i].clone();
        let before = self.values[i].clone();
        let wrong = self.bad.iter().find(|b| b.0 == i).map(|b| b.1.clone());
        let line = style::shade(if wrong.is_some() { style::RED } else { style::LINE });
        let name = format!("{}{}", i18n::label_near(f.key, self.fields.iter().any(|x| x.key == "postcode")), if f.required { " *" } else { "" });
        ui.push_id(f.key, |ui| {
            let v = ui.visuals_mut();
            v.extreme_bg_color = v.window_fill;
            v.widgets.inactive.bg_stroke = egui::Stroke::new(1.0, line);
            v.widgets.hovered.bg_stroke = egui::Stroke::new(1.0, v.text_color());
            if f.kind == "bool" {
                let mut on = self.values[i] == "true";
                if style::check(ui, &mut on, name).changed() {
                    self.values[i] = on.to_string();
                }
                return;
            }
            let shown = ui.label(egui::RichText::new(name).font(style::bold(13.5))).id;
            if self.sources[i].busy() {
                ui.spinner();
            }
            if let Some(Err(e)) = &self.sources[i].val {
                error_line(ui, e);
            }
            let r = if f.kind == "multi" {
                self.ticks(ui, &f, i);
                None
            } else if !f.options.is_empty() || !f.source.is_empty() {
                self.choose(ui, &f, i);
                None
            } else if f.kind == "image" || f.kind == "file" {
                self.file(ui, &f, i);
                None
            } else if let Some(names) = columns(f.kind) {
                grid(ui, &names, &mut self.values[i]);
                None
            } else if f.kind == "long" {
                Some(ui.add(egui::TextEdit::multiline(&mut self.values[i]).desired_rows(3).margin(egui::Margin::symmetric(12, 8)).desired_width(f32::INFINITY)))
            } else if f.kind == "date" {
                Some(self.date(ui, i))
            } else {
                Some(ui.add(egui::TextEdit::singleline(&mut self.values[i]).align(egui::Align2::LEFT_CENTER).password(f.kind == "pw").margin(egui::Margin::symmetric(12, 8)).desired_width(f32::INFINITY)))
            };
            if let Some(r) = r {
                if self.focus.as_deref() == Some(f.key) {
                    self.focus = None;
                    r.request_focus();
                    r.scroll_to_me(None);
                }
                r.labelled_by(shown);
            }
            if let Some(w) = &wrong {
                ui.label(egui::RichText::new(w).font(style::regular(13.0)).color(style::shade(style::RED)));
            }
        });
        // the complaint goes as soon as the answer changes
        if self.values[i] != before {
            self.bad.retain(|b| b.0 != i);
            self.leaving = false;
        }
    }

    /// (what is sent, what is shown) for a field with a fixed list or a list from the server.
    fn choices(&self, f: &Field, i: usize) -> Vec<(String, String)> {
        if !f.options.is_empty() {
            return f.options.iter().map(|o| (o.to_string(), i18n::choice(f.key, o).map_or_else(|| in_words(o), str::to_string))).collect();
        }
        let Some(Ok(v)) = &self.sources[i].val else { return Vec::new() };
        let rows = if f.source_rows.is_empty() { v } else { &v[f.source_rows] };
        rows.as_array().map(|a| a.iter().map(|r| (plain(&r[f.value_key]), show(f.label_key, &r[f.label_key]))).collect()).unwrap_or_default()
    }

    fn ticks(&mut self, ui: &mut egui::Ui, f: &Field, i: usize) {
        let choices = self.choices(f, i);
        let value = &mut self.values[i];
        let mut chosen: Vec<String> = value.split(',').map(str::trim).filter(|s| !s.is_empty()).map(str::to_string).collect();
        egui::ScrollArea::vertical().id_salt(f.key).max_height(220.0).show(ui, |ui| {
            for (v, text) in &choices {
                let mut on = chosen.contains(v);
                if style::check(ui, &mut on, text).changed() {
                    if on {
                        chosen.push(v.clone());
                    } else {
                        chosen.retain(|x| x != v);
                    }
                    *value = chosen.join(", ");
                }
            }
        });
    }

    /// A drop-down. A long list (customers, products) has a box to type in.
    fn choose(&mut self, ui: &mut egui::Ui, f: &Field, i: usize) {
        let choices = self.choices(f, i);
        let value = &mut self.values[i];
        let current = match choices.iter().find(|c| c.0 == *value) {
            Some(c) => c.1.clone(),
            None if value.is_empty() => t(("Choose...", "Pilih...")).to_string(),
            None => value.clone(),
        };
        let key = ui.scope_id().with("find");
        let long = choices.len() > 8;
        let combo = egui::ComboBox::from_id_salt(f.key).width(ui.available_width()).selected_text(current).truncate().close_behavior(egui::PopupCloseBehavior::CloseOnClickOutside);
        let open = combo.show_ui(ui, |ui| {
            let mut find: String = ui.data_mut(|d| d.get_temp(key).unwrap_or_default());
            if long {
                let r = ui.add(egui::TextEdit::singleline(&mut find).align(egui::Align2::LEFT_CENTER).hint_text(t(("Type to find", "Taip untuk cari"))).desired_width(f32::INFINITY));
                r.request_focus();
                ui.data_mut(|d| d.insert_temp(key, find.clone()));
            }
            if !f.required && find.is_empty() && ui.selectable_label(value.is_empty(), "-").clicked() {
                value.clear();
                ui.close();
            }
            let want = find.trim().to_lowercase();
            let mut any = false;
            for (v, text) in choices.iter().filter(|c| want.is_empty() || c.1.to_lowercase().contains(&want)).take(60) {
                any = true;
                if ui.selectable_label(v == value, text).clicked() {
                    value.clone_from(v);
                    ui.close();
                }
            }
            if !any {
                ui.weak(t(("Nothing matches", "Tiada yang sepadan")));
            }
        });
        if open.inner.is_none() {
            ui.data_mut(|d| d.remove::<String>(key));
        }
    }

    fn file(&mut self, ui: &mut egui::Ui, f: &Field, i: usize) {
        let value = &mut self.values[i];
        let picture = f.kind == "image";
        ui.horizontal(|ui| {
            if ui.button(if picture { t(("Choose picture...", "Pilih gambar...")) } else { t(("Choose file...", "Pilih fail...")) }).clicked() {
                let mut d = rfd::FileDialog::new();
                if picture {
                    d = d.add_filter("PNG, JPEG, WebP", &["png", "jpg", "jpeg", "webp"]);
                }
                if let Some(p) = d.pick_file() {
                    *value = p.display().to_string();
                }
            }
            if !value.is_empty() && ui.button(t(("Remove", "Buang"))).clicked() {
                value.clear();
            }
        });
        let name = std::path::Path::new(value.as_str()).file_name().map(|n| n.to_string_lossy().into_owned());
        ui.weak(match value.as_str() {
            "" if picture => t(("No picture", "Tiada gambar")).to_string(),
            "" => t(("No file chosen", "Tiada fail dipilih")).to_string(),
            v if v.starts_with("data:") => t(("A picture is saved", "Gambar sudah disimpan")).to_string(),
            v => name.unwrap_or_else(|| v.to_string()),
        });
    }

    /// A date can be typed or picked from a month.
    fn date(&mut self, ui: &mut egui::Ui, i: usize) -> egui::Response {
        let value = &mut self.values[i];
        let r = ui
            .horizontal(|ui| {
                ui.spacing_mut().item_spacing.x = 6.0;
                let r = ui.add(egui::TextEdit::singleline(value).align(egui::Align2::LEFT_CENTER).hint_text("2026-12-31").margin(egui::Margin::symmetric(12, 8)).desired_width(ui.available_width() - 44.0));
                let b = style::icon_button(ui, style::Icon::Calendar, t(("Pick a day", "Pilih hari")));
                if b.clicked() {
                    let (y, m, _) = day(value).or_else(|| day(&today())).unwrap_or((2026, 1, 1));
                    self.calendar = Some((y, m));
                }
                egui::Popup::menu(&b).close_behavior(egui::PopupCloseBehavior::CloseOnClickOutside).show(|ui| {
                    if let Some(d) = month(ui, self.calendar.get_or_insert((2026, 1)), value) {
                        *value = d;
                        ui.close();
                    }
                });
                r
            })
            .inner;
        r
    }
}

/// One month to pick a day from. Returns the day that was picked.
fn month(ui: &mut egui::Ui, at: &mut (i64, i64), chosen: &str) -> Option<String> {
    let (y, m) = *at;
    let start = days_from_civil(y, m, 1);
    let next = if m == 12 { (y + 1, 1) } else { (y, m + 1) };
    let length = days_from_civil(next.0, next.1, 1) - start;
    let mut hit = None;
    ui.horizontal(|ui| {
        if ui.button("<").clicked() {
            *at = if m == 1 { (y - 1, 12) } else { (y, m - 1) };
        }
        ui.label(egui::RichText::new(format!("{y}-{m:02}")).font(style::bold(15.0)));
        if ui.button(">").clicked() {
            *at = next;
        }
        if ui.button(t(("Today", "Hari ini"))).clicked() {
            hit = Some(today());
        }
    });
    let now = today();
    egui::Grid::new("month").spacing([2.0, 2.0]).show(ui, |ui| {
        for d in [("Mon", "Isn"), ("Tue", "Sel"), ("Wed", "Rab"), ("Thu", "Kha"), ("Fri", "Jum"), ("Sat", "Sab"), ("Sun", "Ahd")] {
            ui.weak(t(d));
        }
        ui.end_row();
        // day 0 (1970-01-01) was a Thursday; the week starts on Monday
        let lead = (start + 3).rem_euclid(7);
        for c in 0..lead + length {
            if c >= lead {
                let d = format!("{y:04}-{m:02}-{:02}", c - lead + 1);
                let mut text = egui::RichText::new((c - lead + 1).to_string());
                if d == now {
                    text = text.font(style::bold(15.0)).color(style::accent());
                }
                if ui.add(egui::Button::selectable(d == chosen, text).min_size(egui::vec2(36.0, 32.0))).clicked() {
                    hit = Some(d);
                }
            } else {
                ui.label("");
            }
            if c % 7 == 6 {
                ui.end_row();
            }
        }
    });
    hit
}

/// Real rows and columns for a list of lines (a quote's items, stages, price steps).
fn grid(ui: &mut egui::Ui, names: &[&str], value: &mut String) {
    let mut rows = cells(value, names.len());
    let was = rows.clone();
    // the id of a line goes back to the server but is nothing to read or type
    let wide = |n: &str| match n {
        "id" => 0.0,
        "description" | "name" | "details" => 3.0,
        "kind" => 3.0,
        _ => 1.0,
    };
    let gap = 6.0;
    let free = ui.available_width() - 40.0 - gap * names.len() as f32;
    let unit = free / names.iter().map(|n| wide(n)).sum::<f32>();
    ui.spacing_mut().item_spacing = egui::vec2(gap, 6.0);
    ui.horizontal(|ui| {
        for n in names.iter().filter(|n| **n != "id") {
            let (rect, _) = ui.allocate_exact_size(egui::vec2(unit * wide(n), 18.0), egui::Sense::hover());
            style::clipped(ui.painter(), rect.left_center(), rect.width(), &label(n), style::regular(13.0), ui.visuals().weak_text_color());
        }
    });
    let (mut remove, mut paste) = (None, None);
    let many = rows.len() > 1;
    for (r, row) in rows.iter_mut().enumerate() {
        ui.horizontal(|ui| {
            for (c, n) in names.iter().enumerate().filter(|(_, n)| **n != "id") {
                let id = ui.scope_id().with((r, c));
                if *n == "kind" {
                    if row[c].is_empty() && row.iter().any(|x| !x.trim().is_empty()) {
                        row[c] = "addon".into();
                    }
                    let shown = i18n::choice(n, if row[c] == "tier" { "tier" } else { "addon" }).unwrap_or_default();
                    ui.allocate_ui(egui::vec2(unit * wide(n), 36.0), |ui| {
                        egui::ComboBox::from_id_salt(id).width(unit * wide(n)).selected_text(shown).truncate().show_ui(ui, |ui| {
                            for k in ["addon", "tier"] {
                                ui.selectable_value(&mut row[c], k.to_string(), i18n::choice(n, k).unwrap_or(k));
                            }
                        });
                    });
                    continue;
                }
                // several cells copied from a spreadsheet fill the grid, not one box
                if ui.memory(|m| m.has_focus(id)) {
                    ui.input_mut(|i| {
                        i.events.retain(|e| match e {
                            egui::Event::Paste(text) if text.trim_end().contains(['\t', '\n']) => {
                                paste = Some((r, text.clone()));
                                false
                            }
                            _ => true,
                        })
                    });
                }
                let edit = egui::TextEdit::singleline(&mut row[c]).align(egui::Align2::LEFT_CENTER).id(id).margin(egui::Margin::symmetric(10, 8));
                let at = ui.add_sized(egui::vec2(unit * wide(n), 36.0), edit);
                at.widget_info(|| egui::WidgetInfo::labeled(egui::Role::TextInput, true, format!("{} {}", label(n), r + 1)));
            }
            if many && style::icon_button(ui, style::Icon::Cross, t(("Remove this line", "Buang baris ini"))).clicked() {
                remove = Some(r);
            }
        });
    }
    if let Some((r, text)) = paste {
        pasted(&mut rows, r, names.len(), &text);
    }
    if let Some(r) = remove {
        rows.remove(r);
    }
    ui.horizontal(|ui| {
        if ui.button(t(("Add a line", "Tambah baris"))).clicked() {
            rows.push(vec![String::new(); names.len()]);
        }
        if names.contains(&"kind") {
            ui.weak(t(("The price is what it adds to the quote.", "Harga ialah tambahan kepada sebut harga.")));
        } else if names.len() > 1 {
            ui.weak(t(("You can paste rows from Excel.", "Anda boleh tampal baris dari Excel.")));
        }
    });
    if rows != was {
        *value = joined(&rows);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn dates_are_real_days() {
        assert_eq!(day("2028-02-29"), Some((2028, 2, 29)));
        for bad in ["2026-02-29", "2026-13-01", "2026-1-1", "31-12-2026", "tomorrow", ""] {
            assert_eq!(day(bad), None, "{bad}");
        }
    }

    #[test]
    fn a_grid_becomes_the_lines_the_server_wants() {
        let mut rows = cells("", 4);
        pasted(&mut rows, 0, 4, "Banner | A\t2\tpcs\t180\r\nInstall\t1\tjob\t350\n");
        rows.push(vec![String::new(); 4]);
        let text = joined(&rows);
        assert_eq!(cells(&text, 4)[0], ["Banner / A", "2", "pcs", "180"], "a bar inside a cell cannot split it");
        let a: &'static Action = crate::screens::all_actions().into_iter().find(|a| a.label.0 == "Key in by hand").unwrap();
        let fields = parse_fields(a.fields);
        let values: Vec<String> = fields.iter().map(|f| if f.kind.starts_with("rows(") { text.clone() } else { "2026-01-01".into() }).collect();
        let (_, body) = build(a, &fields, &values, &values, &vec![None; fields.len()], &json!({}), &Value::Null).unwrap();
        let api::Body::Json(v) = body else { panic!() };
        assert_eq!(v["lines"], json!([{"description": "Banner / A", "qty": "2", "uom": "pcs", "unit_price": "180"}, {"description": "Install", "qty": "1", "uom": "job", "unit_price": "350"}]));
    }

    #[test]
    fn every_box_of_every_form_has_a_name() {
        let mut bare = std::collections::BTreeSet::new();
        for a in crate::screens::all_actions() {
            for f in parse_fields(a.fields).iter().filter(|f| asked(f)) {
                bare.extend(std::iter::once(f.key).chain(columns(f.kind).unwrap_or_default()).filter(|k| *k != "id" && !i18n::known(k)));
            }
        }
        assert!(bare.is_empty(), "add to LABELS: {bare:?}");
    }

    #[test]
    fn a_new_version_starts_from_the_lines_of_the_old_one() {
        let sent = |label: &str, row: Value, change: fn(String) -> String| {
            let a: &'static Action = crate::screens::all_actions().into_iter().find(|a| a.label.0 == label).unwrap();
            let client = Client::new("http://127.0.0.1:9".into());
            let f = Form::open(&egui::Context::default(), &client, Click::new(a, row.clone()));
            assert!(!f.auto, "it is looked at before it is sent");
            let values: Vec<String> = f.values.into_iter().map(change).collect();
            match build(a, &f.fields, &values, &f.original, &vec![None; f.fields.len()], &row, &Value::Null).unwrap() {
                (path, api::Body::Json(v)) => (path, v),
                _ => panic!(),
            }
        };
        let row = json!({"id": "q1", "lines": [{"id": "l1", "description": "Banner", "qty": "5.000", "uom": "pcs", "unit_price": "180.5000", "discount_pct": null}],
            "options": [{"id": "x", "kind": "tier", "name": "Better", "details": "", "price": "50.00"}]});
        let (path, v) = sent("Make a new version", row.clone(), |v| v + "\nInstall| 1| job| 10| | ");
        assert_eq!(path, "/api/documents/q1/revise");
        assert_eq!(v["lines"], json!([{"id": "l1", "description": "Banner", "qty": "5", "uom": "pcs", "unit_price": "180.5"}, {"description": "Install", "qty": "1", "uom": "job", "unit_price": "10"}]));
        assert_eq!(sent("Upgrades and add-ons", row.clone(), |v| v).1, json!({"options": [{"kind": "tier", "name": "Better", "price": "50"}]}));
        assert_eq!(sent("Upgrades and add-ons", row, |_| String::new()).1, json!({"options": []}));
    }

    /// Clicks through a real form: pick a day, pick from a long list by typing, then try to leave.
    #[test]
    fn the_calendar_the_list_and_leaving_work_by_mouse_and_keyboard() {
        use egui_kittest::kittest::Queryable;
        let action = crate::screens::all_actions().into_iter().find(|a| a.label.0 == "New job").unwrap();
        let state = std::rc::Rc::new(std::cell::RefCell::new((None::<Form>, false)));
        let inner = state.clone();
        let mut h = egui_kittest::Harness::builder().with_size(egui::vec2(1000.0, 760.0)).with_accessibility_check(false).build_ui(move |ui| {
            let ctx = ui.ctx().clone();
            let client = Client::new("http://127.0.0.1:9".into());
            let mut s = inner.borrow_mut();
            if s.0.is_none() && !s.1 {
                crate::add_system_fonts(&ctx);
                i18n::set_code("en");
                let mut f = Form::open(&ctx, &client, Click::new(action, Value::Null));
                let names: Vec<Value> = (0..30).map(|n| json!({"id": format!("c{n}"), "name": format!("Customer {n}")})).collect();
                let i = f.fields.iter().position(|x| x.key == "customer_id").unwrap();
                f.sources.iter_mut().for_each(|s| *s = Load::default());
                f.sources[i].val = Some(Ok(Value::from(names)));
                f.values.iter_mut().zip(&f.fields).filter(|(_, x)| x.key == "due_on").for_each(|(v, _)| *v = "2026-05-02".into());
                f.original = f.values.clone();
                s.0 = Some(f);
            }
            if let Some(f) = &mut s.0 {
                if matches!(f.show(&ctx, &client), FormResult::Closed) {
                    *s = (None, true);
                }
            }
        });
        let value = |key: &str| {
            let s = state.borrow();
            let f = s.0.as_ref().expect("the form is open");
            f.values[f.fields.iter().position(|x| x.key == key).unwrap()].clone()
        };
        h.run_steps(3);
        h.get_by_label("Pick a day").click();
        h.run_steps(3);
        h.get_by_label("2026-05");
        h.key_press(egui::Key::Escape);
        h.run_steps(3);
        assert_eq!(value("due_on"), "2026-05-02", "Escape closes the calendar, not the form");
        h.get_by_label("Pick a day").click();
        h.run_steps(3);
        h.get_by_label("15").click();
        h.run_steps(3);
        assert_eq!(value("due_on"), "2026-05-15");

        h.get_all_by_value("Choose...").next().expect("the customer list").click();
        h.run_steps(3);
        h.event(egui::Event::Text("mer 27".into()));
        h.run_steps(3);
        assert!(h.query_by_label("Customer 3").is_none(), "the list follows what is typed");
        h.get_by_label("Customer 27").click();
        h.run_steps(3);
        assert_eq!(value("customer_id"), "c27");

        h.key_press(egui::Key::Escape);
        h.run_steps(3);
        assert!(!state.borrow().1, "something was typed: Escape asks first");
        h.get_by_label("Keep typing").click();
        h.run_steps(3);
        h.key_press(egui::Key::Escape);
        h.run_steps(3);
        h.get_by_label("Throw away").click();
        h.run_steps(3);
        assert!(state.borrow().1);
    }

    #[test]
    fn a_missing_answer_is_named_at_its_field_and_nothing_is_sent() {
        let ctx = egui::Context::default();
        let client = Client::new("http://127.0.0.1:9".into());
        let action = crate::screens::all_actions().into_iter().find(|a| a.label.0 == "Add customer").unwrap();
        let mut f = Form::open(&ctx, &client, Click::new(action, Value::Null));
        f.save(&ctx, &client);
        let name = f.fields.iter().position(|x| x.key == "name").unwrap();
        assert!(f.bad.len() == 1 && f.bad[0].0 == name && !f.submit.busy() && f.focus.as_deref() == Some("name"));
        assert!(!f.changed());
        f.values[name] = "Kedai Ali".into();
        assert!(f.changed(), "closing now must ask first");
        f.save(&ctx, &client);
        assert!(f.bad.is_empty() && f.submit.busy());
    }
}
