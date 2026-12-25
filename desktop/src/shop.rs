//! The online shop editor: looks, sections and address at the left, the page itself (shopview.rs) at the right. The same data and rules as the
//! website's editor (web/src/ShopStudio.tsx, shopLogic.ts). Sections are kept as the server sends them, so nothing made on the web is lost here.
use crate::api::{ApiError, Body, Client, Load};
use crate::i18n::{self, t, L};
use crate::shopview::{self, Page, Pics};
use crate::{style, toast};
use eframe::egui::{self, vec2, Color32, Rect, Sense};
use serde_json::{json, Value};
use std::sync::Arc;
use std::time::Duration;

type Rgb = [u8; 3];

#[derive(Clone, PartialEq)]
pub struct Draft {
    pub slug: String,
    pub show_logo: bool,
    /// background, words, buttons
    pub colors: [Rgb; 3],
    /// {font, corners, products, header}
    pub look: Value,
    pub tagline: String,
    pub notice: String,
    pub search: bool,
    pub blocks: Vec<Value>,
    /// The cover picture as a data address.
    pub banner: Option<Arc<str>>,
}

const COLOURS: [(&str, L); 3] = [("background", ("Background", "Latar")), ("text", ("Words", "Tulisan")), ("accent", ("Buttons", "Butang"))];
const STANDARD: [Rgb; 3] = [[255, 255, 255], [20, 33, 27], [11, 107, 74]];
const MOST: usize = 20;
const MB: usize = 1_000_000;

fn rgb(hex: &str) -> Option<Rgb> {
    let n = u32::from_str_radix(hex.strip_prefix('#')?, 16).ok()?;
    Some([(n >> 16) as u8, (n >> 8) as u8, n as u8])
}

fn colours(v: &Value) -> [Rgb; 3] {
    let mut out = STANDARD;
    for (slot, (key, _)) in out.iter_mut().zip(COLOURS) {
        *slot = v[key].as_str().and_then(rgb).unwrap_or(*slot);
    }
    out
}

fn draft(v: &Value) -> Draft {
    let page = &v["page"];
    let words = |key: &str| page[key].as_str().unwrap_or("").to_string();
    Draft {
        slug: v["slug"].as_str().unwrap_or("").into(),
        show_logo: page["show_logo"] == true,
        colors: colours(&page["colors"]),
        look: if page["look"].is_object() { page["look"].clone() } else { json!({"font": "modern", "corners": "soft", "products": "grid", "header": "left"}) },
        tagline: words("tagline"),
        notice: words("notice"),
        search: page["search"] != false,
        blocks: page["blocks"].as_array().cloned().unwrap_or_default(),
        banner: v["banner"].as_str().map(Arc::from),
    }
}

/// What PUT /api/settings/shop-page takes. A server from before the looks refuses the new keys, so it does not get them.
fn payload(d: &Draft, saved: &Draft, looks: bool) -> Value {
    let colors: serde_json::Map<String, Value> = COLOURS.iter().zip(d.colors).map(|((k, _), [r, g, b])| (k.to_string(), format!("#{r:02x}{g:02x}{b:02x}").into())).collect();
    let mut body = json!({ "slug": (!d.slug.is_empty()).then_some(&d.slug), "show_logo": d.show_logo, "colors": colors, "blocks": d.blocks });
    if looks {
        for (key, v) in [("look", d.look.clone()), ("tagline", d.tagline.clone().into()), ("notice", d.notice.clone().into()), ("search", d.search.into())] {
            body[key] = v;
        }
    }
    if d.banner != saved.banner {
        body["banner"] = d.banner.as_deref().into(); // left out = the saved picture stays
    }
    body
}

fn light(c: Rgb) -> f64 {
    c.iter().zip([0.2126, 0.7152, 0.0722]).map(|(v, w)| (f64::from(*v) / 255.0, w)).map(|(v, w)| w * if v <= 0.04045 { v / 12.92 } else { ((v + 0.055) / 1.055).powf(2.4) }).sum()
}

/// WCAG 2 contrast ratio, the same sum the server does.
fn contrast(a: Rgb, b: Rgb) -> f64 {
    let (a, b) = (light(a), light(b));
    (a.max(b) + 0.05) / (a.min(b) + 0.05)
}

const LEAST: f64 = 4.5;

/// The same colour made darker or lighter, just enough to read on the background.
pub fn readable(color: Rgb, background: Rgb) -> Rgb {
    let end = if contrast([0; 3], background) >= contrast([255; 3], background) { 0.0 } else { 255.0 };
    (0..=20).map(|k| color.map(|v| (f64::from(v) + (end - f64::from(v)) * f64::from(k) / 20.0).round() as u8)).find(|c| contrast(*c, background) >= LEAST).unwrap_or([end as u8; 3])
}

pub struct Has {
    pub banner: bool,
    pub form: bool,
}

fn words<'a>(b: &'a Value, key: &str) -> &'a str {
    b[key].as_str().unwrap_or("").trim()
}

fn list<'a>(b: &'a Value, key: &str) -> &'a [Value] {
    b[key].as_array().map_or(&[], Vec::as_slice)
}

/// The list under a key, to change it. (`b[key].as_array_mut()` would add an empty key to a section that has none.)
fn array<'a>(b: &'a mut Value, key: &str) -> Option<&'a mut Vec<Value>> {
    b.get_mut(key)?.as_array_mut()
}

/// What still has to be done before a section can be shown.
pub fn missing(b: &Value, all: &[Value], has: &Has) -> Option<L> {
    const TEXT: L = ("Write the text", "Tulis teksnya");
    const PICTURE: L = ("Choose a picture", "Pilih gambar");
    match b["type"].as_str().unwrap_or("") {
        "heading" | "text" => words(b, "text").is_empty().then_some(TEXT),
        "banner" => (!has.banner).then_some(PICTURE),
        "image" => words(b, "picture").is_empty().then_some(PICTURE),
        "gallery" => list(b, "pictures").is_empty().then_some(("Add at least one picture", "Tambah sekurang-kurangnya satu gambar")),
        "faq" => {
            let items = list(b, "items");
            (items.is_empty() || items.iter().any(|x| words(x, "q").is_empty() || words(x, "a").is_empty())).then_some(("Write every question and answer", "Tulis setiap soalan dan jawapan"))
        }
        "button" if words(b, "text").is_empty() => Some(TEXT),
        "button" if b["action"] == "whatsapp" => (!all.iter().any(|x| x["type"] == "contact" && !words(x, "phone").is_empty())).then_some(("Add contact details with a phone number", "Tambah butiran hubungan dengan nombor telefon")),
        "button" if b["action"] == "enquire" => (!has.form).then_some(NO_FORM),
        _ => None,
    }
}

/// Only leaves the button out of the page; it does not stop a save.
const NO_FORM: L = ("Hidden until you turn on the web enquiry form (Shop and marketing)", "Tersembunyi sehingga borang pertanyaan web dihidupkan (Kedai dan pemasaran)");

/// The products a section shows: hand-picked ones in their own order, else one category, else all.
pub fn block_items<'a>(items: &'a [Value], b: &Value) -> Vec<&'a Value> {
    let picked = list(b, "items");
    if !picked.is_empty() {
        return picked.iter().filter_map(|id| items.iter().find(|x| x["id"] == *id)).collect();
    }
    items.iter().filter(|x| b["category"].is_null() || x["category"] == b["category"]).collect()
}

const KINDS: [&str; 9] = ["products", "image", "gallery", "heading", "text", "faq", "button", "contact", "banner"];
/// What a server from before the looks knows.
const OLD_KINDS: [&str; 4] = ["products", "heading", "text", "banner"];

pub fn words_of(kind: &str) -> L {
    match kind {
        "products" => ("Products", "Produk"),
        "image" => ("Picture and text", "Gambar dan teks"),
        "gallery" => ("Gallery", "Galeri"),
        "heading" => ("Heading", "Tajuk"),
        "text" => ("Text", "Teks"),
        "faq" => ("Questions and answers", "Soal jawab"),
        "button" => ("Button", "Butang"),
        "contact" => ("Contact details", "Butiran hubungan"),
        "banner" => ("Cover picture, here", "Gambar utama, di sini"),
        _ => ("Section made on the website", "Bahagian yang dibuat di laman web"),
    }
}

fn fresh(kind: &str, contact: &Value, looks: bool) -> Value {
    match kind {
        "products" if looks => json!({"type": kind, "title": "", "category": null, "items": []}),
        "products" => json!({"type": kind, "title": "", "category": null}),
        "image" => json!({"type": kind, "picture": "", "title": "", "text": "", "side": "left"}),
        "gallery" => json!({"type": kind, "title": "", "pictures": []}),
        "faq" => json!({"type": kind, "title": "", "items": [{"q": "", "a": ""}]}),
        "button" => json!({"type": kind, "text": "", "action": "whatsapp"}),
        "contact" => {
            let mut b = json!({"type": kind, "phone": "", "email": "", "address": "", "hours": ""});
            for key in ["phone", "email", "address", "hours"] {
                b[key] = words(contact, key).into();
            }
            b
        }
        "banner" => json!({"type": kind}),
        _ => json!({"type": kind, "text": ""}),
    }
}

/// A name or starter text in several languages: the one the app is in, else English.
fn one_language(v: &Value) -> Value {
    match v {
        Value::Object(o) if o.contains_key("en") && o.contains_key("ms") => o.get(i18n::code()).or_else(|| o.get("en")).cloned().unwrap_or_default(),
        Value::Object(o) => Value::Object(o.iter().map(|(k, x)| (k.clone(), one_language(x))).collect()),
        Value::Array(a) => a.iter().map(one_language).collect(),
        _ => v.clone(),
    }
}

fn clean_slug(typed: &str) -> String {
    let mut out = String::new();
    for c in typed.split('@').next().unwrap_or("").to_lowercase().chars() {
        if c.is_ascii_lowercase() || c.is_ascii_digit() {
            out.push(c);
        } else if !out.is_empty() && !out.ends_with('-') {
            out.push('-');
        }
    }
    out.truncate(40);
    out
}

fn slug_ok(s: &str) -> bool {
    s.is_empty() || (3..=40).contains(&s.len()) && !s.starts_with('-') && !s.ends_with('-')
}

/// The dark squares of the server's QR drawing, as parts of its 0 to 1 square.
fn qr_squares(svg: &str) -> Vec<Rect> {
    let number = |tag: &str, key: &str| tag.split_once(&format!(" {key}=\""))?.1.split('"').next()?.parse::<f32>().ok();
    let mut side = 0.0;
    let mut out = Vec::new();
    for tag in svg.split("<rect").skip(2) {
        let (Some(x), Some(y), Some(w), Some(h)) = (number(tag, "x"), number(tag, "y"), number(tag, "width"), number(tag, "height")) else { continue };
        if side == 0.0 {
            side = w; // the first one after the clip is the whole square
        } else {
            out.push(Rect::from_min_size(egui::pos2(x / side, 1.0 - (y + h) / side), vec2(w / side, h / side)));
        }
    }
    out
}

/// The server's QR drawing, always black on white so that a phone can read it.
pub fn qr(ui: &mut egui::Ui, svg: &str, side: f32, name: &str) {
    let (rect, r) = ui.allocate_exact_size(vec2(side, side), Sense::hover());
    r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Image, true, name));
    ui.painter().rect_filled(rect, 0, Color32::WHITE);
    for q in qr_squares(svg) {
        ui.painter().rect_filled(Rect::from_min_size(rect.min + q.min.to_vec2() * side, q.size() * side), 0, Color32::BLACK);
    }
}

/// A photo turned the right way up and made smaller, as JPEG, until it fits. See-through parts become white.
fn fit(bytes: &[u8], side: u32, most: usize) -> Option<Vec<u8>> {
    use image::ImageDecoder;
    let mut decoder = image::ImageReader::new(std::io::Cursor::new(bytes)).with_guessed_format().ok()?.into_decoder().ok()?;
    let turn = decoder.orientation().ok();
    let mut img = image::DynamicImage::from_decoder(decoder).ok()?;
    if let Some(turn) = turn {
        img.apply_orientation(turn);
    }
    if img.width().max(img.height()) > side {
        img = img.resize(side, side, image::imageops::FilterType::Triangle);
    }
    let mut flat = image::RgbImage::from_pixel(img.width(), img.height(), image::Rgb([255; 3]));
    for (to, from) in flat.pixels_mut().zip(img.to_rgba8().pixels()) {
        let a = u32::from(from[3]);
        *to = image::Rgb([0, 1, 2].map(|i| ((u32::from(from[i]) * a + 255 * (255 - a)) / 255) as u8));
    }
    [85, 70, 55, 40].into_iter().find_map(|quality| {
        let mut out = Vec::new();
        image::codecs::jpeg::JpegEncoder::new_with_quality(&mut out, quality).encode_image(&flat).ok()?;
        (out.len() <= most).then_some(out)
    })
}

/// Where chosen pictures go.
#[derive(Clone, Copy)]
enum Spot {
    Cover,
    /// The picture of an "image" section
    One(usize),
    /// More pictures for a gallery
    Many(usize),
}

/// Pictures that arrived (ids, or the cover itself), and what stopped the rest.
struct Arrived {
    spot: Spot,
    got: Vec<String>,
    trouble: Option<ApiError>,
}

fn send_picture(client: &Client, path: &std::path::Path) -> Result<String, ApiError> {
    let mut bytes = std::fs::read(path).map_err(|e| ApiError::local(&e.to_string()))?;
    if bytes.len() > 5 * MB {
        bytes = fit(&bytes, 1600, 5 * MB).ok_or_else(bad_picture)?;
    }
    // the server looks at the bytes, not at the name
    let reply = client.call("POST", "/api/shop/pictures", Body::Multipart(vec![("file".into(), Some("picture.jpg".into()), bytes)]))?;
    reply.json()["id"].as_str().map(String::from).ok_or_else(bad_picture)
}

fn bad_picture() -> ApiError {
    ApiError::local(t(("This file is not a picture we can use. Choose a PNG or JPEG.", "Fail ini bukan gambar yang boleh digunakan. Pilih PNG atau JPEG.")))
}

#[derive(Clone, Copy, PartialEq, Default)]
enum Pane {
    #[default]
    Look,
    Sections,
    Address,
    Preview,
}

#[derive(Default)]
pub struct Editor {
    /// The page's own answer, to notice a newer one.
    seen: Value,
    /// The latest from the server, also after a save.
    data: Value,
    now: Option<Draft>,
    saved: Option<Draft>,
    logo: Option<Arc<str>>,
    past: Vec<Draft>,
    last_change: f64,
    pane: Pane,
    selected: Option<usize>,
    reveal: bool,
    /// Phone or computer; at first the one that can be read in the room there is.
    phone: Option<bool>,
    save: Load<Value>,
    turn: Load<Value>,
    pictures: Load<Arrived>,
    pics: Pics,
}

const SIDE: f32 = 350.0;

impl Editor {
    /// Changes that a save has not taken yet.
    pub fn unsaved(&self) -> bool {
        self.now != self.saved
    }

    fn read(&mut self, data: Value, keep: bool) {
        self.data = data;
        self.logo = self.data["logo_url"].as_str().map(Arc::from);
        let d = draft(&self.data);
        if !keep {
            self.now = Some(d.clone());
        }
        self.saved = Some(d);
    }

    /// Answers that arrived since the last frame.
    fn arrivals(&mut self, v: &Value) {
        if self.seen != *v {
            // the page was opened again: unsaved work stays, unless this is another business
            let keep = self.unsaved() && self.data["business"] == v["business"];
            let first = std::mem::replace(&mut self.seen, v.clone()).is_null();
            self.read(v.clone(), keep);
            if !keep && !first {
                (self.past, self.selected) = (Vec::new(), None);
            }
            self.pics.retry();
        }
        if self.save.poll() {
            match self.save.val.take() {
                Some(Ok(v)) => {
                    toast::push(toast::Kind::Success, t(("Shop page saved", "Halaman kedai disimpan")));
                    self.read(v, false);
                }
                Some(Err(e)) => {
                    if e.code == "slug_taken" {
                        self.pane = Pane::Address;
                    }
                    toast::push(toast::Kind::Error, e.text());
                }
                None => {}
            }
        }
        if self.turn.poll() {
            match self.turn.val.take() {
                Some(Ok(v)) => ["enabled", "path", "qr"].iter().for_each(|k| self.data[*k] = v[*k].clone()),
                Some(Err(e)) => toast::push(toast::Kind::Error, e.text()),
                None => {}
            }
        }
        if self.pictures.poll() {
            if let (Some(Ok(a)), Some(d)) = (self.pictures.val.take(), &mut self.now) {
                self.past.push(d.clone());
                match (a.spot, a.got.first()) {
                    (_, None) => {
                        self.past.pop();
                    }
                    (Spot::Cover, Some(url)) => {
                        d.banner = Some(url.as_str().into());
                        if self.data["designs"].is_array() && !d.blocks.iter().any(|b| b["type"] == "banner") {
                            d.look["header"] = "cover".into();
                        }
                    }
                    (Spot::One(i), Some(id)) => {
                        if let Some(b) = d.blocks.get_mut(i) {
                            b["picture"] = id.as_str().into();
                        }
                    }
                    (Spot::Many(i), Some(_)) => {
                        if let Some(all) = d.blocks.get_mut(i).and_then(|b| array(b, "pictures")) {
                            all.extend(a.got.iter().map(|id| Value::from(id.as_str())));
                        }
                    }
                }
                if let Some(e) = a.trouble {
                    toast::push(toast::Kind::Error, e.text());
                }
            }
        }
    }

    /// One step back for each change; typing in one box, or dragging a colour, is one step.
    fn remember(&mut self, before: Draft, ctx: &egui::Context) {
        if self.now.as_ref() == Some(&before) {
            return;
        }
        let now = ctx.input(|i| i.time);
        let going_on = ctx.text_edit_focused() || ctx.input(|i| i.pointer.any_down());
        if !going_on || now - self.last_change > 1.5 {
            self.past.push(before);
            let extra = self.past.len().saturating_sub(50);
            self.past.drain(..extra);
        }
        self.last_change = now;
    }

    pub fn show(&mut self, ui: &mut egui::Ui, client: &Client, v: &Value) {
        self.arrivals(v);
        let Some(before) = self.now.clone() else { return };
        let ctx = ui.ctx().clone();
        let looks = self.data["designs"].is_array();
        let busy = self.save.busy() || self.pictures.busy();
        if busy {
            ctx.request_repaint_after(Duration::from_millis(100));
        }
        self.bar(ui, client, looks, busy);
        if !looks {
            style::banner(ui, style::ORANGE, t(("Your LARIS server is older than this app. Ready-made looks, galleries and the other new sections appear here once it is updated.", "Pelayan LARIS anda lebih lama daripada aplikasi ini. Rupa sedia ada, galeri dan bahagian baharu lain muncul di sini selepas ia dikemas kini.")));
        }
        ui.add_space(4.0);
        let size = ui.available_size();
        let both = size.x >= 760.0;
        if both && self.pane == Pane::Preview {
            self.pane = Pane::Look;
        }
        ui.horizontal_top(|ui| {
            ui.spacing_mut().item_spacing.x = 12.0;
            let side = if both { SIDE } else { size.x };
            ui.allocate_ui_with_layout(vec2(side, size.y), egui::Layout::top_down(egui::Align::Min), |ui| {
                style::card(ui, |ui| {
                    ui.set_min_size(ui.available_size());
                    self.tabs(ui, both);
                    ui.add_space(4.0);
                    if self.pane == Pane::Preview {
                        return self.preview(ui, client);
                    }
                    egui::ScrollArea::vertical().id_salt(("shop", self.pane as u8)).auto_shrink(false).show(ui, |ui| {
                        ui.set_width(ui.available_width() - 8.0);
                        ui.add_enabled_ui(!busy, |ui| match self.pane {
                            Pane::Sections => self.sections(ui, client, looks),
                            Pane::Address => self.address(ui, client),
                            _ => self.look(ui, client, looks),
                        });
                        ui.add_space(24.0);
                    });
                });
            });
            if both {
                ui.allocate_ui_with_layout(ui.available_size(), egui::Layout::top_down(egui::Align::Min), |ui| {
                    style::card(ui, |ui| {
                        ui.set_min_size(ui.available_size());
                        self.preview(ui, client);
                    });
                });
            }
        });
        self.remember(before, &ctx);
    }

    fn bar(&mut self, ui: &mut egui::Ui, client: &Client, looks: bool, busy: bool) {
        let dirty = self.unsaved();
        ui.horizontal(|ui| {
            let (dot, _) = ui.allocate_exact_size(vec2(10.0, 10.0), Sense::hover());
            ui.painter().circle_filled(dot.center(), 5.0, style::shade(if dirty { style::ORANGE } else { style::GREEN }));
            ui.label(if dirty { t(("Changes not saved yet", "Perubahan belum disimpan")) } else { t(("All changes saved", "Semua perubahan disimpan")) });
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                if self.save.busy() {
                    ui.spinner();
                } else if ui.add_enabled(dirty && !busy, style::primary(t(("Save page", "Simpan halaman")))).clicked() {
                    self.start_save(ui.ctx(), client, looks);
                }
                if let Some(link) = self.link(client) {
                    if ui.button(t(("Open my shop", "Buka kedai saya"))).clicked() {
                        ui.ctx().open_url(egui::OpenUrl::new_tab(link));
                    }
                }
                if ui.add_enabled(!self.past.is_empty() && !busy, egui::Button::new(t(("Undo", "Buat asal")))).clicked() {
                    self.now = self.past.pop();
                    self.selected = None;
                }
                if self.pictures.busy() {
                    ui.label(t(("Uploading...", "Memuat naik...")));
                    ui.spinner();
                }
            });
        });
    }

    fn has(&self) -> Has {
        Has { banner: self.now.as_ref().is_some_and(|d| d.banner.is_some()), form: self.data["web_form"] == true }
    }

    fn start_save(&mut self, ctx: &egui::Context, client: &Client, looks: bool) {
        let has = self.has();
        let (Some(d), Some(saved)) = (&self.now, &self.saved) else { return };
        let stop = |words: L| toast::push(toast::Kind::Warning, t(words));
        if let Some(i) = d.blocks.iter().position(|b| missing(b, &d.blocks, &has).is_some_and(|m| m != NO_FORM)) {
            (self.pane, self.selected, self.reveal) = (Pane::Sections, Some(i), true);
            return stop(("One section is not finished. It is open for you.", "Satu bahagian belum siap. Ia sudah dibuka untuk anda."));
        }
        if !slug_ok(&d.slug) {
            self.pane = Pane::Address;
            return stop(("The name in your address needs 3 to 40 letters or numbers.", "Nama dalam alamat perlu 3 hingga 40 huruf atau nombor."));
        }
        if faint(d) {
            self.pane = Pane::Look;
            return stop(FAINT);
        }
        let (client, body) = (client.clone(), payload(d, saved, looks));
        self.save = Load::start(ctx, move || client.call("PUT", "/api/settings/shop-page", Body::Json(body)).map(|r| r.json()));
    }

    fn link(&self, client: &Client) -> Option<String> {
        self.data["path"].as_str().map(|p| format!("{}{p}", client.base()))
    }

    fn tabs(&mut self, ui: &mut egui::Ui, both: bool) {
        ui.horizontal(|ui| {
            ui.spacing_mut().item_spacing.x = 4.0;
            for (pane, name) in [(Pane::Look, t(("Look", "Rupa"))), (Pane::Sections, t(("Sections", "Bahagian"))), (Pane::Address, t(("Shop address", "Alamat kedai"))), (Pane::Preview, t(("Preview", "Pratonton")))] {
                if pane != Pane::Preview || !both {
                    choice(ui, &mut self.pane, pane, name);
                }
            }
        });
    }

    fn preview(&mut self, ui: &mut egui::Ui, client: &Client) {
        let narrow = ui.available_width() < 700.0;
        let phone = self.phone.get_or_insert(narrow);
        ui.horizontal(|ui| {
            ui.spacing_mut().item_spacing.x = 4.0;
            choice(ui, phone, true, t(("On a phone", "Pada telefon")));
            choice(ui, phone, false, t(("On a computer", "Pada komputer")));
            ui.add_space(8.0);
            ui.add(egui::Label::new(egui::RichText::new(t(("Click a part to change it.", "Klik satu bahagian untuk mengubahnya."))).color(ui.visuals().weak_text_color())).truncate())
                .on_hover_text(t(("Drawn by this app at the page's real width. On the website, words can break at slightly different places.", "Dilukis oleh aplikasi ini pada lebar sebenar halaman. Di laman web, perkataan mungkin terputus di tempat yang sedikit berbeza.")));
        });
        let phone = *phone;
        let Some(d) = &self.now else { return };
        let page = Page { d, data: &self.data, logo: self.logo.as_ref(), wide: !phone, selected: self.selected.filter(|_| self.pane == Pane::Sections), reveal: std::mem::take(&mut self.reveal) };
        let pics = &mut self.pics;
        let hit = egui::ScrollArea::vertical().id_salt(("page", phone)).auto_shrink(false).show(ui, |ui| shopview::show(ui, &page, pics, client)).inner;
        if let Some(part) = hit {
            self.selected = part;
            self.pane = if part.is_some() { Pane::Sections } else { Pane::Look };
        }
    }

    // ------------------------------------------------------------ the three panes

    fn look(&mut self, ui: &mut egui::Ui, client: &Client, looks: bool) {
        let Some(d) = &mut self.now else { return };
        if looks {
            style::section(ui, t(("Ready-made looks", "Rupa sedia ada")));
            let w = (ui.available_width() - 8.0) / 2.0;
            for pair in list(&self.data, "designs").chunks(2) {
                ui.horizontal(|ui| {
                    ui.spacing_mut().item_spacing.x = 8.0;
                    for x in pair {
                        if design(ui, x, w, colours(&x["colors"]) == d.colors && x["look"] == d.look) {
                            d.colors = colours(&x["colors"]);
                            d.look = x["look"].clone();
                        }
                    }
                });
            }
            ui.add_space(8.0);
        }
        style::section(ui, t(("Colours", "Warna")));
        ui.horizontal(|ui| {
            for ((_, name), value) in COLOURS.iter().zip(d.colors.iter_mut()) {
                ui.vertical(|ui| {
                    ui.set_width(90.0);
                    let name = ui.label(t(*name)).id;
                    ui.color_edit_button_srgb(value).labelled_by(name);
                });
            }
        });
        if faint(d) {
            style::banner(ui, style::ORANGE, t(FAINT));
            if ui.button(t(("Fix the colours", "Betulkan warna"))).clicked() {
                let bg = d.colors[0];
                d.colors = [bg, readable(d.colors[1], bg), readable(d.colors[2], bg)];
            }
        }
        if looks {
            pick(ui, &mut d.look, "header", t(("Top of the page", "Bahagian atas")), &[("left", t(("Left", "Kiri"))), ("centre", t(("Centre", "Tengah"))), ("cover", t(("Big picture", "Gambar besar")))]);
            if d.look["header"] == "cover" && d.banner.is_none() {
                note(ui, t(("Add a cover picture below to see this.", "Tambah gambar utama di bawah untuk melihatnya.")));
            }
        }
        ui.add_space(8.0);
        style::section(ui, t(("Cover picture", "Gambar utama")));
        if let Some(url) = &d.banner {
            let (rect, _) = ui.allocate_exact_size(vec2(ui.available_width(), 96.0), Sense::hover());
            match self.pics.data(&ui.ctx().clone(), url) {
                shopview::Pic::Ready(tex) => {
                    let uv = Rect::from_center_size(egui::pos2(0.5, 0.5), rect.size() / tex.resolution_vec2() / (rect.size() / tex.resolution_vec2()).max_elem());
                    ui.painter().add(egui::epaint::RectShape::filled(rect, 10, Color32::WHITE).with_texture(tex.id(), uv));
                }
                shopview::Pic::Waiting => {
                    ui.painter().rect_filled(rect, 10, ui.visuals().faint_bg_color);
                }
                shopview::Pic::Broken => {
                    ui.painter().text(rect.center(), egui::Align2::CENTER_CENTER, t(("This picture cannot be shown here", "Gambar ini tidak dapat dipaparkan di sini")), style::regular(14.0), ui.visuals().text_color());
                }
            }
        }
        let mut ask = false;
        ui.horizontal(|ui| {
            ask = ui.button(if d.banner.is_some() { t(("Change picture", "Tukar gambar")) } else { t(("Choose picture", "Pilih gambar")) }).clicked();
            if d.banner.is_some() && ui.button(t(("Remove", "Buang"))).clicked() {
                d.banner = None;
                d.blocks.retain(|b| b["type"] != "banner");
                if d.look["header"] == "cover" {
                    d.look["header"] = "left".into();
                }
            }
        });
        ui.add_space(8.0);
        if looks {
            field(ui, t(("One line about you", "Satu baris tentang anda")), true, |ui| line(ui, &mut d.tagline, 160));
            field(ui, t(("Notice at the top", "Notis di atas")), true, |ui| line(ui, &mut d.notice, 200));
            note(ui, t(("For example: Closed 28 to 30 March for Hari Raya", "Contoh: Tutup 28 hingga 30 Mac sempena Hari Raya")));
        }
        if self.logo.is_some() {
            style::check(ui, &mut d.show_logo, t(("Show my logo", "Tunjuk logo saya")));
        } else {
            note(ui, t(("You have no logo yet. Add it in Settings, Business.", "Anda belum ada logo. Tambah di Tetapan, Perniagaan.")));
        }
        if looks {
            pick(ui, &mut d.look, "products", t(("Products shown as", "Produk dipapar sebagai")), &[("grid", t(("Grid", "Grid"))), ("list", t(("List", "Senarai"))), ("large", t(("Large", "Besar")))]);
            pick(ui, &mut d.look, "font", t(("Lettering", "Gaya huruf")), &[("modern", t(("Modern", "Moden"))), ("classic", t(("Classic", "Klasik")))]);
            pick(ui, &mut d.look, "corners", t(("Corners", "Bucu")), &[("square", t(("Square", "Tajam"))), ("soft", t(("Soft", "Lembut"))), ("round", t(("Round", "Bulat")))]);
            ui.add_space(8.0);
            style::check(ui, &mut d.search, t(("Let customers search products", "Benarkan pelanggan mencari produk")));
            note(ui, t(("Appears with more than 6 products or 2 categories.", "Muncul apabila ada lebih 6 produk atau 2 kategori.")));
        }
        if ask {
            self.choose(ui.ctx(), client, Spot::Cover);
        }
    }

    fn sections(&mut self, ui: &mut egui::Ui, client: &Client, looks: bool) {
        let has = self.has();
        let Some(d) = &mut self.now else { return };
        if list(&self.data, "products").is_empty() && looks {
            style::banner(ui, style::ORANGE, t(("No product is shown in the shop yet. Open Products, choose one and press Show in shop.", "Belum ada produk dipaparkan. Buka Produk, pilih satu dan tekan Papar di kedai.")));
        }
        if d.blocks.is_empty() {
            if starters(ui, &self.data, &mut d.blocks) {
                self.selected = None;
            }
            note(ui, t(("No sections yet: the page shows all your products.", "Belum ada bahagian: halaman memaparkan semua produk.")));
        }
        let (mut swap, mut copy, mut remove, mut ask) = (None, None, None, None);
        let (count, all) = (d.blocks.len(), d.blocks.clone());
        for (i, b) in d.blocks.iter_mut().enumerate() {
            let open = self.selected == Some(i);
            let kind = b["type"].as_str().unwrap_or("").to_string();
            let gap = missing(b, &all, &has);
            let about = ["text", "title", "phone", "email"].iter().map(|k| words(b, k)).find(|w| !w.is_empty()).unwrap_or("").lines().next().unwrap_or("").to_string();
            let frame = egui::Frame::new().stroke(egui::Stroke::new(if open { 2.0 } else { 1.0 }, if open { style::accent() } else { ui.visuals().widgets.noninteractive.bg_stroke.color })).corner_radius(10).inner_margin(egui::Margin::symmetric(12, 8));
            frame.show(ui, |ui| {
                ui.set_width(ui.available_width());
                let name = t(words_of(&kind));
                if section_row(ui, name, match gap {
                    Some(words) => t(words),
                    None => &about,
                }, gap.is_some()).clicked() {
                    self.selected = (!open).then_some(i);
                    self.reveal = !open;
                }
                if !open {
                    return;
                }
                ui.add_space(4.0);
                if let Some(spot) = form(ui, b, i, &self.data, &mut self.pics, client) {
                    ask = Some(spot);
                }
                ui.separator();
                ui.horizontal_wrapped(|ui| {
                    if ui.add_enabled(i > 0, egui::Button::new(t(("Move up", "Naikkan")))).clicked() {
                        swap = Some((i, i - 1));
                    }
                    if ui.add_enabled(i + 1 < count, egui::Button::new(t(("Move down", "Turunkan")))).clicked() {
                        swap = Some((i, i + 1));
                    }
                    if !matches!(kind.as_str(), "banner" | "contact") && ui.add_enabled(count < MOST, egui::Button::new(t(("Copy", "Salin")))).clicked() {
                        copy = Some(i);
                    }
                    if ui.button(egui::RichText::new(t(("Remove", "Buang"))).color(style::shade(style::RED))).clicked() {
                        remove = Some(i);
                    }
                });
            });
        }
        if let Some((from, to)) = swap {
            d.blocks.swap(from, to);
            (self.selected, self.reveal) = (Some(to), true);
        }
        if let Some(i) = copy {
            let b = d.blocks[i].clone();
            d.blocks.insert(i + 1, b);
            (self.selected, self.reveal) = (Some(i + 1), true);
        }
        if let Some(i) = remove {
            d.blocks.remove(i);
            self.selected = None;
        }
        ui.add_space(8.0);
        style::section(ui, t(("Add a section", "Tambah bahagian")));
        ui.horizontal_wrapped(|ui| {
            for kind in if looks { &KINDS[..] } else { &OLD_KINDS[..] } {
                let once = matches!(*kind, "banner" | "contact") && d.blocks.iter().any(|b| b["type"] == *kind);
                if *kind == "banner" && (d.banner.is_none() || d.look["header"] == "cover") {
                    continue;
                }
                if ui.add_enabled(!once && d.blocks.len() < MOST, egui::Button::new(t(words_of(kind)))).clicked() {
                    d.blocks.push(fresh(kind, &self.data["contact"], looks));
                    (self.selected, self.reveal) = (Some(d.blocks.len() - 1), true);
                }
            }
        });
        if !d.blocks.is_empty() && looks {
            ui.add_space(8.0);
            ui.collapsing(t(("Start from a ready page", "Mula daripada halaman sedia ada")), |ui| {
                note(ui, t(("This replaces your sections. Undo brings them back.", "Ini menggantikan bahagian anda. Buat asal akan mengembalikannya.")));
                if starters(ui, &self.data, &mut d.blocks) {
                    self.selected = None;
                }
            });
        }
        if let Some(spot) = ask {
            self.choose(ui.ctx(), client, spot);
        }
    }

    fn address(&mut self, ui: &mut egui::Ui, client: &Client) {
        let on = self.data["enabled"] == true;
        style::banner(ui, if on { style::GREEN } else { style::ORANGE }, if on { t(("Your shop is open to the public.", "Kedai anda dibuka kepada umum.")) } else { t(("Your shop is closed. Only you can see this page.", "Kedai anda ditutup. Hanya anda boleh melihat halaman ini.")) });
        if self.turn.busy() {
            ui.spinner();
        } else {
            let press = if on { ui.button(t(("Close the shop", "Tutup kedai"))) } else { ui.add(style::primary(t(("Open the shop", "Buka kedai")))) };
            if press.clicked() {
                let client = client.clone();
                self.turn = Load::start(ui.ctx(), move || client.call("PUT", "/api/settings/shop", Body::Json(json!({ "enabled": !on }))).map(|r| r.json()));
            }
        }
        ui.add_space(8.0);
        let link = self.link(client);
        let Some(d) = &mut self.now else { return };
        field(ui, t(("Name in your address", "Nama dalam alamat anda")), true, |ui| {
            let r = line(ui, &mut d.slug, 40);
            if r.changed() {
                d.slug = clean_slug(&d.slug);
            }
            r
        });
        note(ui, t(("Small letters, numbers and dashes, 3 to 40. For example: ali-printing", "Huruf kecil, nombor dan sengkang, 3 hingga 40. Contoh: ali-printing")));
        if self.data["slug"].as_str().is_some_and(|s| s != d.slug) {
            style::banner(ui, style::ORANGE, t(("If you change it, old links and printed QR codes stop working.", "Jika ditukar, pautan lama dan kod QR yang dicetak tidak lagi berfungsi.")));
        }
        let Some(link) = link else { return };
        ui.add_space(8.0);
        style::section(ui, t(("Your shop address", "Alamat kedai anda")));
        ui.add(egui::Label::new(&link).wrap());
        if ui.button(t(("Copy link", "Salin pautan"))).clicked() {
            ui.ctx().copy_text(link);
            toast::push(toast::Kind::Info, t(("Link copied", "Pautan disalin")));
        }
        let Some(svg) = self.data["qr"].as_str() else { return };
        ui.add_space(8.0);
        style::section(ui, t(("QR code for your counter, van or name card", "Kod QR untuk kaunter, van atau kad nama")));
        qr(ui, svg, 180.0, t(("QR code for your counter, van or name card", "Kod QR untuk kaunter, van atau kad nama")));
        if ui.button(t(("Save QR code", "Simpan kod QR"))).clicked() {
            if let Some(path) = rfd::FileDialog::new().set_file_name("shop-qr.svg").add_filter("SVG", &["svg"]).save_file() {
                match std::fs::write(&path, svg) {
                    Ok(()) => toast::push(toast::Kind::Success, format!("{} {}", t(("Saved to", "Disimpan ke")), path.display())),
                    Err(e) => toast::push(toast::Kind::Error, format!("{}: {e}", t(("Could not save the file", "Fail tidak dapat disimpan")))),
                }
            }
        }
    }

    /// Asks for the files, then reads, shrinks and sends them on a worker thread.
    fn choose(&mut self, ctx: &egui::Context, client: &Client, spot: Spot) {
        let types: &[&str] = if matches!(spot, Spot::Cover) { &["png", "jpg", "jpeg"] } else { &["png", "jpg", "jpeg", "webp"] };
        let dialog = rfd::FileDialog::new().add_filter(t(("Pictures", "Gambar")), types);
        let files = if matches!(spot, Spot::Many(_)) { dialog.pick_files() } else { dialog.pick_file().map(|f| vec![f]) };
        let Some(mut files) = files else { return };
        if let (Spot::Many(i), Some(d)) = (spot, &self.now) {
            files.truncate(12usize.saturating_sub(d.blocks.get(i).map_or(0, |b| list(b, "pictures").len())));
        }
        let client = client.clone();
        self.pictures = Load::start(ctx, move || {
            let mut out = Arrived { spot, got: Vec::new(), trouble: None };
            for f in files {
                let one = match spot {
                    Spot::Cover => std::fs::read(&f).ok().and_then(|b| fit(&b, 1800, 480_000)).map(|b| crate::form::data_url(&b)).ok_or_else(bad_picture),
                    _ => send_picture(&client, &f),
                };
                match one {
                    Ok(x) => out.got.push(x),
                    Err(e) => {
                        out.trouble = Some(e); // the ones before it are kept
                        break;
                    }
                }
            }
            Ok(out)
        });
    }

    #[cfg(test)]
    pub fn demo(&mut self, pane: &str, selected: Option<usize>, phone: bool) {
        self.pane = if pane == "sections" { Pane::Sections } else if pane == "address" { Pane::Address } else { Pane::Look };
        (self.selected, self.reveal, self.phone) = (selected, true, Some(phone));
    }
}

const FAINT: L = ("Some words would be hard to read in these colours.", "Sesetengah tulisan sukar dibaca dengan warna ini.");

fn faint(d: &Draft) -> bool {
    contrast(d.colors[1], d.colors[0]) < LEAST || contrast(d.colors[2], d.colors[0]) < LEAST
}

// ---------------------------------------------------------------- small pieces of the panes

fn note(ui: &mut egui::Ui, text: &str) {
    ui.add(egui::Label::new(egui::RichText::new(text).size(13.5).color(ui.visuals().weak_text_color())).wrap());
}

fn choice<T: PartialEq>(ui: &mut egui::Ui, now: &mut T, value: T, name: &str) {
    let on = *now == value;
    let text = egui::RichText::new(name).font(if on { style::bold(15.0) } else { style::regular(15.0) });
    if ui.add(egui::Button::selectable(on, text).min_size(vec2(0.0, 34.0))).clicked() {
        *now = value;
    }
}

/// One of a few choices for a key of `v`, side by side.
fn pick(ui: &mut egui::Ui, v: &mut Value, key: &str, name: &str, options: &[(&str, &str)]) {
    ui.add_space(8.0);
    ui.label(egui::RichText::new(name).font(style::bold(15.0)));
    ui.horizontal_wrapped(|ui| {
        ui.spacing_mut().item_spacing.x = 4.0;
        let mut now = v[key].as_str().unwrap_or("").to_string();
        for (value, shown) in options {
            choice(ui, &mut now, value.to_string(), shown);
        }
        if v[key] != now.as_str() {
            v[key] = now.into();
        }
    });
}

/// A box with its name above it.
fn field(ui: &mut egui::Ui, name: &str, optional: bool, add: impl FnOnce(&mut egui::Ui) -> egui::Response) {
    let label = ui.horizontal(|ui| {
        ui.spacing_mut().item_spacing.x = 4.0;
        let label = ui.label(egui::RichText::new(name).font(style::bold(15.0))).id;
        if optional {
            ui.weak(format!("({})", t(("optional", "pilihan"))));
        }
        label
    });
    add(ui).labelled_by(label.inner);
    ui.add_space(4.0);
}

fn line(ui: &mut egui::Ui, text: &mut String, most: usize) -> egui::Response {
    ui.add(egui::TextEdit::singleline(text).align(egui::Align2::LEFT_CENTER).char_limit(most).margin(egui::Margin::symmetric(12, 8)).desired_width(f32::INFINITY))
}

/// A text of a section, edited in place. `rows` 1 is a single line.
fn typed(ui: &mut egui::Ui, b: &mut Value, key: &str, name: &str, optional: bool, rows: usize, most: usize) {
    field(ui, name, optional, |ui| {
        let mut text = b[key].as_str().unwrap_or("").to_string();
        let r = if rows == 1 {
            line(ui, &mut text, most)
        } else {
            ui.add(egui::TextEdit::multiline(&mut text).char_limit(most).desired_rows(rows).margin(egui::Margin::symmetric(12, 8)).desired_width(f32::INFINITY))
        };
        if r.changed() {
            b[key] = text.into();
        }
        r
    });
}

/// A ready-made look: its name in its own colours.
fn design(ui: &mut egui::Ui, x: &Value, width: f32, on: bool) -> bool {
    let [bg, text, accent] = colours(&x["colors"]).map(|[r, g, b]| Color32::from_rgb(r, g, b));
    let name = one_language(&x["name"]);
    let name = name.as_str().unwrap_or("");
    let (rect, r) = ui.allocate_exact_size(vec2(width, 60.0), Sense::click());
    r.widget_info(|| egui::WidgetInfo::selected(egui::Role::RadioButton, true, on, name));
    let r = r.on_hover_cursor(egui::CursorIcon::PointingHand);
    let line = if on || r.has_focus() { egui::Stroke::new(3.0, style::accent()) } else { egui::Stroke::new(1.0, ui.visuals().weak_text_color()) };
    let line = if r.hovered() && !on { egui::Stroke::new(2.0, ui.visuals().text_color()) } else { line };
    ui.painter().rect(rect, 10, bg, line, egui::StrokeKind::Inside);
    let font = if x["look"]["font"] == "classic" { egui::FontId::new(15.0, egui::FontFamily::Name("serif-bold".into())) } else { style::bold(15.0) };
    ui.painter().text(rect.min + vec2(14.0, 10.0), egui::Align2::LEFT_TOP, name, font, text);
    let r2 = match x["look"]["corners"].as_str() { Some("square") => 0, Some("round") => 6, _ => 3 };
    ui.painter().rect_filled(Rect::from_min_size(rect.min + vec2(14.0, 37.0), vec2(42.0, 12.0)), r2, accent);
    r.clicked()
}

/// The closed form of a section: its name, and either its words or what is still missing.
fn section_row(ui: &mut egui::Ui, name: &str, about: &str, wrong: bool) -> egui::Response {
    let (rect, r) = ui.allocate_exact_size(vec2(ui.available_width(), 42.0), Sense::click());
    let whole = format!("{name}. {about}");
    r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, whole.clone()));
    let r = r.on_hover_cursor(egui::CursorIcon::PointingHand);
    if r.has_focus() {
        ui.painter().rect_stroke(rect.expand(3.0), 6, egui::Stroke::new(2.0, style::accent()), egui::StrokeKind::Outside);
    }
    let (ink, weak) = (ui.visuals().text_color(), ui.visuals().weak_text_color());
    let single = about.is_empty();
    style::clipped(ui.painter(), rect.left_center() - vec2(0.0, if single { 0.0 } else { 10.0 }), rect.width() - 16.0, name, style::bold(15.0), ink);
    if !single {
        style::clipped(ui.painter(), rect.left_center() + vec2(0.0, 11.0), rect.width() - 16.0, about, style::regular(14.0), if wrong { style::shade(style::RED) } else { weak });
    }
    r
}

fn starters(ui: &mut egui::Ui, data: &Value, blocks: &mut Vec<Value>) -> bool {
    let mut used = false;
    let all = list(data, "templates");
    if !all.is_empty() && blocks.is_empty() {
        style::section(ui, t(("Start from a ready page", "Mula daripada halaman sedia ada")));
    }
    for x in all {
        if ui.button(one_language(&x["name"]).as_str().unwrap_or("")).clicked() {
            *blocks = one_language(&x["blocks"]).as_array().cloned().unwrap_or_default();
            used = true;
        }
    }
    used
}

/// The boxes of one section. Gives back where pictures should go when the person asks to add some.
fn form(ui: &mut egui::Ui, b: &mut Value, i: usize, data: &Value, pics: &mut Pics, client: &Client) -> Option<Spot> {
    let mut ask = None;
    let kind = b["type"].as_str().unwrap_or("").to_string();
    let heading = t(("Heading", "Tajuk"));
    match kind.as_str() {
        "heading" => typed(ui, b, "text", heading, false, 1, 120),
        "text" => typed(ui, b, "text", t(("Text", "Teks")), false, 6, 2000),
        "image" => {
            let id = words(b, "picture").to_string();
            if !id.is_empty() {
                thumb(ui, &id, 110.0, pics, client);
            }
            if ui.button(if id.is_empty() { t(("Choose picture", "Pilih gambar")) } else { t(("Change picture", "Tukar gambar")) }).clicked() {
                ask = Some(Spot::One(i));
            }
            note(ui, t(PICTURE_NOTE));
            typed(ui, b, "title", heading, true, 1, 120);
            typed(ui, b, "text", t(("Text", "Teks")), true, 4, 1000);
            pick(ui, b, "side", t(("Picture", "Gambar")), &[("left", t(("Left", "Kiri"))), ("right", t(("Right", "Kanan"))), ("full", t(("Full width", "Lebar penuh")))]);
        }
        "gallery" => {
            typed(ui, b, "title", heading, true, 1, 120);
            let mut gone = None;
            if let Some(all) = b["pictures"].as_array().cloned() {
                ui.horizontal_wrapped(|ui| {
                    for (n, id) in all.iter().enumerate() {
                        ui.vertical(|ui| {
                            ui.set_width(84.0);
                            thumb(ui, id.as_str().unwrap_or(""), 84.0, pics, client);
                            if style::icon_button(ui, style::Icon::Cross, &format!("{} {}", t(("Remove", "Buang")), n + 1)).clicked() {
                                gone = Some(n);
                            }
                        });
                    }
                });
                if all.len() < 12 && ui.button(t(("Add pictures", "Tambah gambar"))).clicked() {
                    ask = Some(Spot::Many(i));
                }
            }
            if let (Some(n), Some(all)) = (gone, array(b, "pictures")) {
                all.remove(n);
            }
            note(ui, t(PICTURE_NOTE));
        }
        "faq" => {
            typed(ui, b, "title", heading, true, 1, 120);
            let mut gone = None;
            let Some(items) = array(b, "items") else { return None };
            let count = items.len();
            for (n, x) in items.iter_mut().enumerate() {
                ui.push_id(n, |ui| {
                    typed(ui, x, "q", &format!("{} {}", t(("Question", "Soalan")), n + 1), false, 1, 200);
                    typed(ui, x, "a", t(("Answer", "Jawapan")), false, 3, 1000);
                    if count > 1 && ui.small_button(t(("Remove this question", "Buang soalan ini"))).clicked() {
                        gone = Some(n);
                    }
                    ui.add_space(6.0);
                });
            }
            if let Some(n) = gone {
                items.remove(n);
            }
            if count < 12 && ui.button(t(("Add a question", "Tambah soalan"))).clicked() {
                items.push(json!({"q": "", "a": ""}));
            }
        }
        "button" => {
            typed(ui, b, "text", t(("Words on the button", "Tulisan pada butang")), false, 1, 60);
            let options = [
                ("whatsapp", t(("Open a WhatsApp chat", "Buka sembang WhatsApp"))),
                ("enquire", t(("Open the enquiry form", "Buka borang pertanyaan"))),
                ("products", t(("Go to the products", "Pergi ke produk"))),
            ];
            drop_down(ui, b, "action", t(("What it does", "Fungsinya")), &options);
        }
        "contact" => {
            typed(ui, b, "phone", t(("Phone (also used for WhatsApp)", "Telefon (juga untuk WhatsApp)")), true, 1, 30);
            typed(ui, b, "email", t(("Email", "E-mel")), true, 1, 120);
            typed(ui, b, "address", t(("Address", "Alamat")), true, 3, 300);
            typed(ui, b, "hours", t(("Opening hours", "Waktu operasi")), true, 1, 120);
            let own = &data["contact"];
            if ["phone", "email", "address"].iter().any(|k| !words(own, k).is_empty()) && ui.button(t(("Fill in from my business settings", "Isi daripada tetapan perniagaan saya"))).clicked() {
                for key in ["phone", "email", "address"] {
                    b[key] = own[key].clone();
                }
            }
        }
        "products" => {
            typed(ui, b, "title", heading, true, 1, 120);
            which(ui, b, data);
        }
        "banner" => note(ui, t(("Change the picture under Look.", "Tukar gambar di bawah Rupa."))),
        _ => note(ui, t(("This app cannot edit this section yet. It stays as it is.", "Aplikasi ini belum boleh mengubah bahagian ini. Ia kekal seperti sedia ada."))),
    }
    ask
}

const PICTURE_NOTE: L = ("Pictures are made smaller, and the place a phone stored in them is removed.", "Gambar dikecilkan, dan lokasi yang disimpan telefon dibuang.");

fn thumb(ui: &mut egui::Ui, id: &str, side: f32, pics: &mut Pics, client: &Client) {
    let (rect, _) = ui.allocate_exact_size(vec2(side, side), Sense::hover());
    ui.painter().rect_filled(rect, 8, ui.visuals().faint_bg_color);
    if !ui.is_rect_visible(rect) {
        return;
    }
    match pics.get(&ui.ctx().clone(), client, &shopview::picture_path(id)) {
        shopview::Pic::Ready(tex) => {
            let part = (rect.size() / tex.resolution_vec2()) / (rect.size() / tex.resolution_vec2()).max_elem();
            ui.painter().add(egui::epaint::RectShape::filled(rect, 8, Color32::WHITE).with_texture(tex.id(), Rect::from_center_size(egui::pos2(0.5, 0.5), part)));
        }
        shopview::Pic::Waiting => {}
        shopview::Pic::Broken => {
            ui.painter().text(rect.center(), egui::Align2::CENTER_CENTER, "?", style::bold(20.0), ui.visuals().text_color());
        }
    }
}

fn drop_down(ui: &mut egui::Ui, b: &mut Value, key: &str, name: &str, options: &[(&str, &str)]) {
    field(ui, name, false, |ui| {
        let now = b[key].as_str().unwrap_or("").to_string();
        let shown = options.iter().find(|o| o.0 == now).map_or("", |o| o.1);
        let mut chosen = None;
        let r = egui::ComboBox::from_id_salt(key).width(ui.available_width()).selected_text(shown).show_ui(ui, |ui| {
            for (value, words) in options {
                if ui.selectable_label(now == *value, *words).clicked() {
                    chosen = Some(value.to_string());
                }
            }
        });
        if let Some(v) = chosen {
            b[key] = v.into();
        }
        r.response
    });
}

/// All products, one category, or the ones ticked below (in the order they were ticked).
fn which(ui: &mut egui::Ui, b: &mut Value, data: &Value) {
    let products = list(data, "products");
    let hand = !list(b, "items").is_empty();
    let now = b["category"].as_str().unwrap_or("").to_string();
    let (all, own) = (t(("All products", "Semua produk")), t(("I choose them", "Saya pilih sendiri")));
    let mut categories: Vec<&str> = list(data, "categories").iter().filter_map(Value::as_str).collect();
    if !now.is_empty() && !categories.contains(&now.as_str()) {
        categories.push(&now);
    }
    let mut chosen: Option<(Value, bool)> = None;
    field(ui, t(("Products to show", "Produk untuk dipapar")), false, |ui| {
        let shown = if hand { own } else if now.is_empty() { all } else { &now };
        let r = egui::ComboBox::from_id_salt("which").width(ui.available_width()).selected_text(shown).show_ui(ui, |ui| {
            if ui.selectable_label(!hand && now.is_empty(), all).clicked() {
                chosen = Some((Value::Null, false));
            }
            for c in &categories {
                if ui.selectable_label(!hand && now == *c, *c).clicked() {
                    chosen = Some(((*c).into(), false));
                }
            }
            if !products.is_empty() && ui.selectable_label(hand, own).clicked() {
                chosen = Some((Value::Null, true));
            }
        });
        r.response
    });
    if let Some((category, by_hand)) = chosen {
        if by_hand && !hand {
            b["items"] = block_items(products, b).iter().take(4).map(|x| x["id"].clone()).collect();
        } else if !by_hand && b.get("items").is_some() {
            b["items"] = json!([]);
        }
        b["category"] = category;
    }
    let Some(items) = array(b, "items").filter(|x| !x.is_empty()) else { return };
    note(ui, &format!("{} {}", items.len(), t(("chosen", "dipilih"))));
    for x in products {
        let mut on = items.contains(&x["id"]);
        // the last one cannot be unticked: an empty choice would mean all products
        let free = if on { items.len() > 1 } else { items.len() < 24 };
        if ui.add_enabled_ui(free, |ui| style::check(ui, &mut on, x["description"].as_str().unwrap_or(""))).inner.changed() {
            if on {
                items.push(x["id"].clone());
            } else {
                items.retain(|id| *id != x["id"]);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_page_built_on_the_web_is_saved_back_unchanged() {
        let blocks = json!([{"type": "heading", "text": "Hi"}, {"type": "banner"}, {"type": "products", "title": "", "category": "Signs", "items": []}, {"type": "from-the-future", "x": [1]}]);
        let look = json!({"font": "classic", "corners": "round", "products": "list", "header": "centre"});
        let server = json!({"slug": "kedai-maju", "banner": "data:x", "designs": [], "page": {"show_logo": true, "colors": {"background": "#ffffff", "text": "#111111", "accent": "#0866ff"},
            "blocks": blocks, "look": look, "tagline": "Signs", "notice": "", "search": false}});
        let d = draft(&server);
        let sent = payload(&d, &d, true);
        assert_eq!((sent["slug"].as_str(), &sent["blocks"], &sent["colors"]), (Some("kedai-maju"), &blocks, &server["page"]["colors"]));
        assert_eq!((&sent["look"], sent["tagline"].as_str(), &sent["search"]), (&look, Some("Signs"), &json!(false)));
        assert!(sent.get("banner").is_none(), "an untouched picture is not sent");
        let mut other = d.clone();
        (other.banner, other.slug) = (None, String::new());
        let sent = payload(&other, &d, false);
        assert!(sent["slug"].is_null() && sent.get("banner").is_some_and(Value::is_null));
        assert!(["look", "tagline", "notice", "search"].iter().all(|k| sent.get(*k).is_none()), "a server from before the looks refuses keys it does not know");
    }

    #[test]
    fn colours_that_are_hard_to_read_are_found_and_fixed() {
        assert!((contrast([0; 3], [255; 3]) - 21.0).abs() < 0.01);
        for (c, bg) in [([255, 230, 0], [255; 3]), ([90, 90, 90], [20, 24, 27]), ([128; 3], [128; 3])] {
            assert!(contrast(c, bg) < LEAST && contrast(readable(c, bg), bg) >= LEAST, "{c:?} on {bg:?}");
        }
        assert_eq!(readable(STANDARD[2], STANDARD[0]), STANDARD[2], "a readable colour stays");
    }

    /// Only looking at every part of a page must not change it: a server from before the looks refuses keys it does not know.
    #[test]
    fn looking_changes_nothing() {
        let blocks = json!([{"type": "products", "title": "", "category": null}, {"type": "heading", "text": "Hi"}, {"type": "contact", "phone": ""}, {"type": "gallery", "title": ""}, {"type": "faq"}, {"type": "from-the-future"}]);
        let answer = json!({"page": {"show_logo": false, "colors": null, "blocks": blocks}});
        let (client, mut ready) = (Client::new("http://127.0.0.1:9".into()), false);
        let mut h = egui_kittest::Harness::builder().with_size(vec2(1000.0, 800.0)).build_ui_state(
            move |ui, e: &mut Editor| {
                if !std::mem::replace(&mut ready, true) {
                    return crate::add_system_fonts(ui.ctx());
                }
                e.show(ui, &client, &answer);
            },
            Editor::default(),
        );
        h.run_steps(2);
        for i in 0..6 {
            for pane in [Pane::Look, Pane::Sections, Pane::Address] {
                (h.state_mut().selected, h.state_mut().pane) = (Some(i), pane);
                h.run_steps(2);
                assert!(!h.state().unsaved(), "section {i}");
            }
        }
    }

    #[test]
    fn unfinished_sections_are_named() {
        let has = Has { banner: false, form: false };
        let whatsapp = json!({"type": "button", "text": "Chat", "action": "whatsapp"});
        for kind in KINDS.iter().filter(|k| !matches!(**k, "products" | "contact")) {
            assert!(missing(&fresh(kind, &Value::Null, true), &[], &has).is_some(), "{kind}");
        }
        assert!(missing(&whatsapp, &[], &has).is_some());
        assert!(missing(&whatsapp, &[json!({"type": "contact", "phone": "012-345 6789"})], &has).is_none());
        assert_eq!(missing(&json!({"type": "button", "text": "Ask", "action": "enquire"}), &[], &has), Some(NO_FORM));
    }

    #[test]
    fn addresses_starter_texts_and_products() {
        assert_eq!(clean_slug("Kedai  Maju & Co"), "kedai-maju-co");
        assert!(slug_ok("") && slug_ok("ali-printing") && !slug_ok("ab") && !slug_ok("ali-"));
        assert_eq!(one_language(&json!([{"title": {"en": "Our work", "ms": "Hasil"}, "items": []}])), json!([{"title": "Our work", "items": []}]));
        let items = [json!({"id": "1", "category": "A"}), json!({"id": "2", "category": "B"})];
        let ids = |b: Value| block_items(&items, &b).iter().map(|x| x["id"].as_str().unwrap().to_string()).collect::<String>();
        assert_eq!((ids(json!({"category": null})), ids(json!({"category": "B"})), ids(json!({"category": null, "items": ["2", "9", "1"]}))), ("12".into(), "2".into(), "21".into()));
    }

    #[test]
    fn a_cover_picture_is_made_small_enough_and_the_qr_code_is_read() {
        let mut big = std::io::Cursor::new(Vec::new());
        image::DynamicImage::new_rgba8(2400, 900).write_to(&mut big, image::ImageFormat::Png).unwrap();
        let small = fit(big.get_ref(), 1800, 480_000).unwrap();
        let back = image::load_from_memory(&small).unwrap().to_rgb8();
        assert_eq!((back.width(), back.height()), (1800, 675));
        assert!(back.get_pixel(5, 5)[0] > 250, "see-through becomes white");
        assert!(fit(b"no", 10, 10).is_none());
        let svg = r#"<rect x="0" y="0" width="240" height="240"/><rect x="0" y="0" width="100" height="100" style="fill: none"/><rect x="10" y="80" width="20" height="10" style="fill: rgb(0%,0%,0%)"/>"#;
        let q = qr_squares(svg);
        assert!(q.len() == 1 && (q[0].min - egui::pos2(0.1, 0.1)).length() < 0.001 && (q[0].size() - vec2(0.2, 0.1)).length() < 0.001);
    }

    /// A look, a click on the page itself, an unfinished section stopping the save, and Undo. LARIS_SHOT_SERVER (a test server) also saves for real.
    #[test]
    fn click_through() {
        use egui_kittest::{kittest::Queryable, Harness};
        let live = std::env::var("LARIS_SHOT_SERVER").ok();
        let client = Client::new(live.clone().unwrap_or_else(|| "http://127.0.0.1:9".into()));
        let answer = match &live {
            Some(_) => client.call("GET", "/api/shop", Body::None).map(|r| r.json()).unwrap_or_default(),
            None => json!({"business": "Kedai", "web_form": false, "contact": {"phone": "012-345 6789"}, "categories": [], "templates": [], "products": [{"id": "1", "description": "Banner", "sizes": [], "category": null, "image": null}],
                "designs": [{"id": "night", "name": {"en": "Night", "ms": "Malam"}, "colors": {"background": "#14181b", "text": "#f2f5f4", "accent": "#5fd0a0"}, "look": {"font": "modern", "corners": "soft", "products": "grid", "header": "left"}}],
                "page": {"show_logo": false, "colors": null, "blocks": [{"type": "text", "text": "Hello"}], "tagline": "", "notice": "", "search": true}}),
        };
        let mut ready = false;
        let c = client.clone();
        let mut h = Harness::builder().with_size(vec2(1100.0, 900.0)).build_ui_state(
            move |ui, e: &mut Editor| {
                if !std::mem::replace(&mut ready, true) {
                    crate::add_system_fonts(ui.ctx());
                    return;
                }
                e.show(ui, &c, &answer);
            },
            Editor::default(),
        );
        h.run_steps(3);
        assert!(!h.state().unsaved());
        h.get_by_label("Night").click();
        h.run_steps(3);
        assert!(h.state().unsaved() && h.state().now.as_ref().unwrap().colors[0] == [20, 24, 27]);
        h.get_by_label("Undo").click();
        h.run_steps(3);
        assert!(!h.state().unsaved(), "one step back");
        h.get_by_label("Night").click();
        h.run_steps(3);
        // the first section, on the page itself (the test server's is taller than the window, so there by its row)
        if live.is_some() {
            h.get_by_label("Sections").click();
            h.run_steps(3);
            h.get_by_label("Products. Our products").click();
        } else {
            h.get_by_label("Text").click();
        }
        h.run_steps(3);
        assert!(h.state().pane == Pane::Sections && h.state().selected == Some(0), "a click on the page opens that part");
        if live.is_some() {
            h.state_mut().now.as_mut().unwrap().blocks.push(fresh("heading", &Value::Null, true)); // its button is below the fold there
        } else {
            h.get_by_label("Heading").click();
        }
        h.run_steps(3);
        h.get_by_label("Save page").click();
        h.run_steps(3);
        assert!(!h.state().save.busy() && h.state().selected == Some(h.state().now.as_ref().unwrap().blocks.len() - 1), "an empty heading stops the save and is opened");
        let Some(_) = live else { return };
        h.state_mut().now.as_mut().unwrap().blocks.pop();
        let file = std::env::temp_dir().join("laris-shop-test.png");
        image::DynamicImage::new_rgb8(3000, 2000).save(&file).unwrap();
        let id = send_picture(&client, &file).map_err(|e| e.text()).unwrap();
        h.state_mut().now.as_mut().unwrap().blocks.push(json!({"type": "gallery", "title": "New", "pictures": [id]}));
        h.run_steps(2);
        h.get_by_label("Save page").click();
        for _ in 0..60 {
            std::thread::sleep(Duration::from_millis(50));
            h.run_steps(1);
        }
        assert!(!h.state().unsaved(), "saved");
        let now = client.call("GET", "/api/shop", Body::None).map(|r| r.json()).unwrap_or_default();
        assert!(now["page"]["colors"]["background"] == "#14181b" && now["page"]["blocks"].as_array().unwrap().last().unwrap()["pictures"][0] == id.as_str(), "{}", now["page"]);
    }

    /// Leaving the page and coming back reads it again; work that is not saved must survive that.
    #[test]
    fn unsaved_work_survives_a_new_answer() {
        let answer = |n: u32| json!({"business": "A", "items": n, "page": {"tagline": "old"}});
        let mut e = Editor::default();
        e.arrivals(&answer(1));
        assert!(!e.unsaved());
        e.now.as_mut().unwrap().tagline = "new".into();
        e.arrivals(&answer(2));
        assert!(e.unsaved() && e.now.as_ref().unwrap().tagline == "new");
        e.arrivals(&json!({"business": "B", "page": {"tagline": "theirs"}}));
        assert_eq!(e.now.as_ref().unwrap().tagline, "theirs", "another business starts clean");
    }
}
