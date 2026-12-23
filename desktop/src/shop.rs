//! The online shop page: own address, logo, banner, colours and blocks, the same things as the website's builder.
//! Blocks are kept as the server sends them, so a page built on the web is saved back without loss.
use crate::api::{Body, Client, Load};
use crate::i18n::t;
use crate::{style, toast};
use eframe::egui;
use serde_json::{json, Value};

#[derive(Clone, Default)]
struct Draft {
    slug: String,
    show_logo: bool,
    /// background, text, buttons; None = the standard colours
    colors: Option<[[u8; 3]; 3]>,
    blocks: Vec<Value>,
    /// None = leave the saved picture alone; Some("") = remove it; else a data URL
    banner: Option<String>,
}

const COLOURS: [(&str, (&str, &str)); 3] = [("background", ("Background", "Latar")), ("text", ("Text", "Teks")), ("accent", ("Buttons", "Butang"))];

fn rgb(hex: &str) -> Option<[u8; 3]> {
    let n = u32::from_str_radix(hex.strip_prefix('#')?, 16).ok()?;
    Some([(n >> 16) as u8, (n >> 8) as u8, n as u8])
}

fn draft(v: &Value) -> Draft {
    let page = &v["page"];
    let c = &page["colors"];
    Draft {
        slug: v["slug"].as_str().unwrap_or("").into(),
        show_logo: page["show_logo"] == true,
        colors: c.is_object().then(|| COLOURS.map(|(k, _)| c[k].as_str().and_then(rgb).unwrap_or([0; 3]))),
        blocks: page["blocks"].as_array().cloned().unwrap_or_default(),
        banner: None,
    }
}

/// What PUT /api/settings/shop-page takes.
fn payload(d: &Draft) -> Value {
    let colors = d.colors.map(|c| {
        Value::Object(COLOURS.iter().zip(c).map(|((k, _), [r, g, b])| (k.to_string(), format!("#{r:02x}{g:02x}{b:02x}").into())).collect())
    });
    let slug = d.slug.trim().to_lowercase();
    let mut body = json!({ "slug": (!slug.is_empty()).then_some(slug), "show_logo": d.show_logo, "colors": colors, "blocks": d.blocks });
    if let Some(banner) = &d.banner {
        body["banner"] = (!banner.is_empty()).then_some(banner.as_str()).into();
    }
    body
}

#[derive(Default)]
pub struct Editor {
    /// The answer the draft was made from.
    source: Value,
    draft: Draft,
    save: Load<Value>,
}

impl Editor {
    /// True once a save went through, so that the page is read again.
    pub fn show(&mut self, ui: &mut egui::Ui, client: &Client, v: &Value) -> bool {
        if self.source != *v {
            self.source = v.clone();
            self.draft = draft(v);
        }
        let mut saved = false;
        if self.save.poll() {
            match self.save.val.take() {
                Some(Ok(_)) => {
                    toast::push(toast::Kind::Success, t(("Shop page saved", "Halaman kedai disimpan")));
                    self.source = Value::Null;
                    saved = true;
                }
                Some(Err(e)) => toast::push(toast::Kind::Error, e.text()),
                None => {}
            }
        }
        let d = &mut self.draft;
        let on = v["enabled"] == true;
        style::banner(ui, if on { style::GREEN } else { style::ORANGE }, if on { t(("Your shop is open to the public.", "Kedai anda dibuka kepada umum.")) } else { t(("Your shop is off. Press Edit above to switch it on.", "Kedai anda ditutup. Tekan Edit di atas untuk membukanya.")) });
        if let Some(path) = v["path"].as_str() {
            let link = format!("{}{path}", client.base());
            ui.horizontal_wrapped(|ui| {
                ui.hyperlink(&link);
                if ui.button(t(("Copy link", "Salin pautan"))).clicked() {
                    ui.ctx().copy_text(link.clone());
                    toast::push(toast::Kind::Info, t(("Link copied", "Pautan disalin")));
                }
            });
        }
        ui.add_space(8.0);
        style::card(ui, |ui| {
            ui.set_width(ui.available_width().min(760.0));
            ui.label(egui::RichText::new(t(("Your own address", "Alamat anda sendiri"))).font(style::bold(16.0)));
            ui.horizontal(|ui| {
                ui.weak("/#/shop/");
                ui.add(egui::TextEdit::singleline(&mut d.slug).hint_text("kedai-saya").char_limit(40).margin(egui::Margin::symmetric(12, 8)).desired_width(300.0));
            });
            ui.weak(t(("3 to 40 small letters, numbers or dashes. Leave empty for the private-looking link.", "3 hingga 40 huruf kecil, nombor atau sengkang. Biarkan kosong untuk pautan rawak.")));
            ui.add_space(10.0);
            ui.checkbox(&mut d.show_logo, t(("Show my logo", "Tunjuk logo saya")));
            ui.horizontal(|ui| {
                let has = d.banner.as_ref().map_or_else(|| self.source["banner"].is_string(), |b| !b.is_empty());
                ui.label(if has { t(("Banner picture: added", "Gambar sepanduk: ada")) } else { t(("Banner picture: none", "Gambar sepanduk: tiada")) });
                if ui.button(t(("Choose picture...", "Pilih gambar..."))).clicked() {
                    if let Some(p) = rfd::FileDialog::new().add_filter("PNG, JPEG, WebP", &["png", "jpg", "jpeg", "webp"]).pick_file() {
                        match std::fs::read(p) {
                            Ok(bytes) if bytes.len() <= 500_000 => d.banner = Some(crate::form::data_url(&bytes)),
                            Ok(_) => toast::push(toast::Kind::Warning, t(("The banner must be smaller than 500 kB.", "Sepanduk mesti kurang daripada 500 kB."))),
                            Err(e) => toast::push(toast::Kind::Error, e.to_string()),
                        }
                    }
                }
                if has && ui.button(t(("Remove", "Buang"))).clicked() {
                    d.banner = Some(String::new());
                    d.blocks.retain(|b| b["type"] != "banner");
                }
            });
            let mut own = d.colors.is_some();
            if ui.checkbox(&mut own, t(("Use my own colours", "Guna warna saya sendiri"))).changed() {
                d.colors = own.then_some([[255, 255, 255], [17, 17, 17], [8, 102, 255]]);
            }
            if let Some(c) = &mut d.colors {
                ui.horizontal(|ui| {
                    for ((_, name), value) in COLOURS.iter().zip(c.iter_mut()) {
                        ui.label(t(*name));
                        ui.color_edit_button_srgb(value);
                    }
                });
            }
        });
        ui.add_space(12.0);
        ui.label(egui::RichText::new(t(("What is on the page", "Apa yang ada pada halaman"))).font(style::bold(18.0)));
        let categories: Vec<&str> = v["categories"].as_array().map(|a| a.iter().filter_map(Value::as_str).collect()).unwrap_or_default();
        let count = d.blocks.len();
        let (mut remove, mut up) = (None, None);
        for (i, block) in d.blocks.iter_mut().enumerate() {
            style::card(ui, |ui| {
                ui.set_width(ui.available_width().min(760.0));
                let kind = block["type"].as_str().unwrap_or("").to_string();
                ui.horizontal(|ui| {
                    let name = match kind.as_str() {
                        "heading" => t(("Heading", "Tajuk")),
                        "text" => t(("Paragraph", "Perenggan")),
                        "banner" => t(("Banner picture", "Gambar sepanduk")),
                        _ => t(("Products", "Produk")),
                    };
                    ui.label(egui::RichText::new(name).font(style::bold(15.0)));
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        if ui.button(t(("Remove", "Buang"))).clicked() {
                            remove = Some(i);
                        }
                        if i > 0 && ui.button(t(("Move up", "Naikkan"))).clicked() {
                            up = Some(i);
                        }
                    });
                });
                let key = match kind.as_str() {
                    "heading" | "text" => "text",
                    "products" => "title",
                    _ => return,
                };
                let mut words = block[key].as_str().unwrap_or("").to_string();
                let edit = if kind == "text" { egui::TextEdit::multiline(&mut words).desired_rows(3).char_limit(2000) } else { egui::TextEdit::singleline(&mut words).char_limit(120) };
                if ui.add(edit.id_salt(("block", i)).desired_width(f32::INFINITY)).changed() {
                    block[key] = words.into();
                }
                if kind == "products" {
                    let now = block["category"].as_str().unwrap_or("").to_string();
                    let all = t(("All shown products", "Semua produk yang dipaparkan"));
                    egui::ComboBox::from_id_salt(("category", i)).selected_text(if now.is_empty() { all } else { &now }).show_ui(ui, |ui| {
                        if ui.selectable_label(now.is_empty(), all).clicked() {
                            block["category"] = Value::Null;
                        }
                        for c in &categories {
                            if ui.selectable_label(now == *c, *c).clicked() {
                                block["category"] = (*c).into();
                            }
                        }
                    });
                }
            });
        }
        if let Some(i) = up {
            d.blocks.swap(i - 1, i);
        }
        if let Some(i) = remove {
            d.blocks.remove(i);
        }
        if count < 20 {
            ui.horizontal_wrapped(|ui| {
                if ui.button(t(("Add heading", "Tambah tajuk"))).clicked() {
                    d.blocks.push(json!({"type": "heading", "text": ""}));
                }
                if ui.button(t(("Add paragraph", "Tambah perenggan"))).clicked() {
                    d.blocks.push(json!({"type": "text", "text": ""}));
                }
                if ui.button(t(("Add products", "Tambah produk"))).clicked() {
                    d.blocks.push(json!({"type": "products", "title": "", "category": null}));
                }
                if ui.button(t(("Add About us", "Tambah Tentang kami"))).clicked() {
                    d.blocks.push(json!({"type": "heading", "text": t(("About us", "Tentang kami"))}));
                    d.blocks.push(json!({"type": "text", "text": ""}));
                }
                if !d.blocks.iter().any(|b| b["type"] == "banner") && ui.button(t(("Add banner here", "Tambah sepanduk di sini"))).clicked() {
                    d.blocks.push(json!({"type": "banner"}));
                }
            });
        }
        ui.add_space(12.0);
        if self.save.busy() {
            ui.spinner();
        } else if ui.add(style::primary(t(("Save shop page", "Simpan halaman kedai")))).clicked() {
            if d.blocks.iter().any(|b| matches!(b["type"].as_str(), Some("heading" | "text")) && b["text"].as_str().is_none_or(|s| s.trim().is_empty())) {
                toast::push(toast::Kind::Warning, t(("A heading or paragraph is still empty.", "Ada tajuk atau perenggan yang masih kosong.")));
            } else {
                let (client, body) = (client.clone(), payload(d));
                self.save = Load::start(ui.ctx(), move || client.call("PUT", "/api/settings/shop-page", Body::Json(body)).map(|r| r.json()));
            }
        }
        saved
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_page_built_on_the_web_is_saved_back_unchanged() {
        let blocks = json!([{"type": "heading", "text": "Hi"}, {"type": "banner"}, {"type": "products", "title": "", "category": "Signs"}]);
        let server = json!({"slug": "kedai-maju", "banner": "data:x", "page": {"show_logo": true, "colors": {"background": "#ffffff", "text": "#111111", "accent": "#0866ff"}, "blocks": blocks}});
        let sent = payload(&draft(&server));
        assert_eq!((sent["slug"].as_str(), &sent["blocks"], &sent["colors"]), (Some("kedai-maju"), &blocks, &server["page"]["colors"]));
        assert!(sent.get("banner").is_none(), "an untouched picture is not sent");
        let mut d = draft(&json!({"slug": null, "page": {}}));
        d.banner = Some(String::new());
        let sent = payload(&d);
        assert!(sent["slug"].is_null() && sent["colors"].is_null() && sent["banner"].is_null());
    }
}
