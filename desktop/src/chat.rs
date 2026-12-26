//! The Assistant as a chat: bubbles, suggestions, a box at the bottom, and a privacy agreement before the first message.
use crate::api::{Body, Client, Load};
use crate::i18n::t;
use crate::style;
use eframe::egui::{self, Color32};
use serde_json::{json, Value};

pub enum Turn {
    Me(String),
    Bot(Value),
    Note(String),
    Problem(String),
}

#[derive(Default)]
pub struct Chat {
    agreed: bool,
    ticked: bool,
    turns: Vec<Turn>,
    text: String,
    ask: Load<Value>,
    act: Load<Value>,
    /// An offered change waiting for "Yes".
    pending: Option<Value>,
    acted: String,
}

/// Something in an answer the person can open.
pub enum Open {
    Screen(&'static str),
    Doc(String),
}

/// The server sends website addresses ("#/doc/<id>", "#/jobs"); find the same place in this app.
fn target(href: &str) -> Option<Open> {
    let mut parts = href.strip_prefix("#/")?.split('/');
    let (first, id) = (parts.next()?, parts.next());
    if first == "doc" {
        return id.map(|i| Open::Doc(i.into()));
    }
    let name = if first == "contact" || first == "contacts" { "customers" } else { first };
    crate::screens::SCREENS.iter().find(|s| s.id == name).map(|s| Open::Screen(s.id))
}

/// The one request an offered change may make. Built here from its kind: the answer never supplies a path or a body.
fn request(a: &Value) -> Option<(String, Value)> {
    let id = a["id"].as_str().filter(|i| !i.is_empty() && i.len() <= 64 && i.chars().all(|c| c.is_ascii_alphanumeric() || c == '-'))?;
    match (a["kind"].as_str()?, a["to"].as_str()) {
        ("job_move", Some(to @ ("todo" | "doing" | "done"))) => Some((format!("/api/jobs/{id}"), json!({ "status": to }))),
        ("followup_skip", _) => Some((format!("/api/followups/{id}"), json!({ "action": "skip" }))),
        _ => None,
    }
}

/// The assistant's side: on the left, up to three quarters of the width.
fn bubble(ui: &mut egui::Ui, fill: Color32, add: impl FnOnce(&mut egui::Ui)) {
    let width = (ui.available_width() * 0.75).min(620.0);
    egui::Frame::new().fill(fill).corner_radius(crate::theme::r(16.0)).inner_margin(egui::Margin::symmetric(14, 10)).show(ui, |ui| {
        ui.vertical(|ui| {
            ui.set_max_width(width);
            add(ui);
        });
    });
}

/// What the person said: on the right, only as wide as the words.
fn mine(ui: &mut egui::Ui, text: &str) {
    let font = egui::TextStyle::Body.resolve(ui.style());
    let words = ui.painter().layout(text.to_string(), font, crate::theme::on_accent(crate::theme::current()), (ui.available_width() * 0.75).min(560.0));
    ui.horizontal(|ui| {
        ui.add_space((ui.available_width() - words.size().x - 36.0).max(0.0));
        egui::Frame::new().fill(style::accent()).corner_radius(crate::theme::r(16.0)).inner_margin(egui::Margin::symmetric(14, 10)).show(ui, |ui| {
            ui.add(egui::Label::new(words));
        });
    });
}

impl Chat {
    /// A made-up conversation, for the screen pictures.
    #[cfg(test)]
    pub fn demo(&mut self, turns: Vec<Turn>) {
        (self.agreed, self.turns) = (true, turns);
    }

    pub fn show(&mut self, ui: &mut egui::Ui, client: &Client, suggestions: &Value) -> Option<Open> {
        if !self.agreed {
            self.consent(ui);
            return None;
        }
        if self.ask.poll() {
            match self.ask.val.take() {
                Some(Ok(v)) => self.turns.push(Turn::Bot(v)),
                Some(Err(e)) => self.turns.push(Turn::Problem(e.text())),
                None => {}
            }
        }
        if self.act.poll() {
            match self.act.val.take() {
                Some(Ok(_)) => self.turns.push(Turn::Note(format!("{}: {}", t(("Done", "Selesai")), self.acted))),
                Some(Err(e)) => self.turns.push(Turn::Problem(e.text())),
                None => {}
            }
        }
        let mut open = None;
        let mut say = None;
        let room = (ui.available_height() - 76.0).max(160.0);
        egui::ScrollArea::vertical().id_salt("chat").max_height(room).min_scrolled_height(room).auto_shrink(false).stick_to_bottom(true).show(ui, |ui| {
            let grey = ui.visuals().widgets.inactive.weak_bg_fill;
            if self.turns.is_empty() {
                bubble(ui, grey, |ui| {
                    ui.label(t(("Hello! Ask me about your quotes, jobs, customers and suppliers.", "Helo! Tanya saya tentang sebut harga, kerja, pelanggan dan pembekal.")));
                });
                ui.horizontal_wrapped(|ui| {
                    for s in suggestions.as_array().into_iter().flatten().filter_map(Value::as_str) {
                        if ui.button(s).clicked() {
                            say = Some(s.to_string());
                        }
                    }
                });
            }
            for turn in &self.turns {
                match turn {
                    Turn::Me(text) => mine(ui, text),
                    Turn::Note(text) => bubble(ui, style::tint(style::GREEN), |ui| {
                        ui.label(text);
                    }),
                    Turn::Problem(text) => bubble(ui, style::tint(style::RED), |ui| {
                        ui.add(egui::Label::new(text).wrap());
                    }),
                    Turn::Bot(a) => bubble(ui, grey, |ui| {
                        ui.add(egui::Label::new(a["reply"].as_str().unwrap_or("")).wrap());
                        for item in a["items"].as_array().into_iter().flatten() {
                            let label = item["label"].as_str().unwrap_or("");
                            match item["href"].as_str().and_then(target) {
                                Some(to) => {
                                    if ui.link(label).clicked() {
                                        open = Some(to);
                                    }
                                }
                                None => {
                                    ui.label(label);
                                }
                            }
                        }
                        for action in a["actions"].as_array().into_iter().flatten() {
                            if request(action).is_some() && ui.button(format!("{}...", action["label"].as_str().unwrap_or(""))).clicked() {
                                self.pending = Some(action.clone());
                            }
                        }
                        if let Some(hidden) = a["hidden"].as_object().filter(|h| !h.is_empty()) {
                            let what: Vec<String> = hidden.iter().map(|(k, n)| format!("{n} {}", k.to_lowercase())).collect();
                            ui.weak(format!("{}: {}", t(("Hidden from the AI", "Disembunyikan daripada AI")), what.join(", ")));
                        }
                    }),
                }
                ui.add_space(4.0);
            }
            if self.ask.busy() || self.act.busy() {
                bubble(ui, grey, |ui| {
                    ui.horizontal(|ui| {
                        ui.spinner();
                        ui.weak(t(("Thinking...", "Sedang berfikir...")));
                    });
                });
            }
        });

        ui.add_space(8.0);
        ui.horizontal(|ui| {
            let box_width = (ui.available_width() - 110.0).max(120.0);
            let edit = egui::TextEdit::singleline(&mut self.text).align(egui::Align2::LEFT_CENTER).hint_text(t(("Type a message", "Taip mesej"))).char_limit(500).margin(egui::Margin::symmetric(16, 12)).desired_width(box_width);
            let r = ui.add(edit);
            let enter = r.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter));
            if (ui.add(style::primary(t(("Send", "Hantar"))).min_size(egui::vec2(90.0, 42.0))).clicked() || enter) && !self.text.trim().is_empty() {
                say = Some(std::mem::take(&mut self.text));
                r.request_focus();
            }
        });

        if let Some(action) = self.pending.clone() {
            let answer = egui::Modal::new(egui::Id::unique("chat-confirm")).show(ui.ctx(), |ui| {
                ui.set_width(380.0);
                ui.heading(t(("Do this?", "Buat ini?")));
                ui.add(egui::Label::new(action["label"].as_str().unwrap_or("")).wrap());
                ui.horizontal(|ui| (ui.add(style::primary(t(("Yes", "Ya")))).clicked(), ui.button(t(("Cancel", "Batal"))).clicked())).inner
            });
            let (yes, no) = answer.inner;
            if yes {
                if let Some((path, body)) = request(&action) {
                    self.acted = action["label"].as_str().unwrap_or("").to_string();
                    let client = client.clone();
                    self.act = Load::start(ui.ctx(), move || client.call("POST", &path, Body::Json(body)).map(|r| r.json()));
                }
            }
            if yes || no {
                self.pending = None;
            }
        }
        if let Some(message) = say.map(|s| s.trim().to_string()).filter(|s| !s.is_empty() && !self.ask.busy()) {
            self.turns.push(Turn::Me(message.clone()));
            let client = client.clone();
            self.ask = Load::start(ui.ctx(), move || client.call("POST", "/api/assistant", Body::Json(json!({ "message": message }))).map(|r| r.json()));
        }
        open
    }

    /// Nothing can be sent before this is ticked.
    fn consent(&mut self, ui: &mut egui::Ui) {
        style::card(ui, |ui| {
            ui.set_width(ui.available_width().min(640.0));
            ui.label(egui::RichText::new(t(("Before you chat: personal information", "Sebelum berbual: maklumat peribadi"))).font(style::bold(18.0)));
            ui.add_space(4.0);
            for line in [
                ("What you type is read by the AI service your business uses, to work out what you are asking.", "Apa yang anda taip dibaca oleh perkhidmatan AI yang digunakan perniagaan anda, untuk memahami soalan anda."),
                ("Do not type IC or passport numbers, bank details or passwords.", "Jangan taip nombor IC atau pasport, butiran bank atau kata laluan."),
                ("LARIS hides personal details it recognises before the AI reads them, but it may miss some.", "LARIS menyembunyikan butiran peribadi yang dikenali sebelum AI membacanya, tetapi mungkin terlepas sebahagian."),
                ("Only type other people's details if you are allowed to use them for this (PDPA).", "Taip butiran orang lain hanya jika anda dibenarkan menggunakannya untuk tujuan ini (PDPA)."),
            ] {
                ui.add(egui::Label::new(t(line)).wrap());
            }
            ui.add_space(8.0);
            style::check(ui, &mut self.ticked, t(("I understand and agree", "Saya faham dan bersetuju")));
            if ui.add_enabled(self.ticked, style::primary(t(("Start chatting", "Mula berbual")))).clicked() {
                self.agreed = true;
            }
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_known_changes_and_places() {
        assert_eq!(request(&json!({"kind": "job_move", "id": "a-1", "to": "done"})).unwrap().0, "/api/jobs/a-1");
        assert!(request(&json!({"kind": "job_move", "id": "a-1", "to": "gone"})).is_none());
        assert!(request(&json!({"kind": "followup_skip", "id": "../users"})).is_none());
        assert!(request(&json!({"kind": "delete", "id": "a-1"})).is_none());
        assert!(matches!(target("#/doc/abc"), Some(Open::Doc(d)) if d == "abc"));
        assert!(matches!(target("#/jobs"), Some(Open::Screen("jobs"))));
        assert!(target("https://elsewhere.example").is_none());
    }

    #[test]
    fn nothing_is_sent_before_agreeing() {
        let ctx = egui::Context::default();
        crate::add_system_fonts(&ctx);
        let mut chat = Chat { text: "hello".into(), ..Default::default() };
        let client = Client::new("http://127.0.0.1:9".into());
        let mut out = ctx.run_ui(Default::default(), |ui| {
            chat.show(ui, &client, &Value::Null);
        });
        out.textures_delta.clear();
        assert!(!chat.agreed && chat.turns.is_empty() && !chat.ask.busy());
    }
}
