//! The shop page drawn beside its editor: the same parts, sizes and colours as the website's page (web/src/ShopView.tsx, shop.css),
//! laid out at the real width of a phone or a computer and then scaled to fit. A drawing, not a browser: words may break a little differently.
use crate::api::{ApiError, Body, Client, Load};
use crate::i18n::t;
use crate::shop::{block_items, missing, readable, words_of, Draft, Has};
use crate::style;
use eframe::egui::{self, pos2, text::LayoutJob, vec2, Align, Color32, CornerRadius, Pos2, Rect, Sense, Shape, Stroke, StrokeKind, TextureHandle};
use eframe::epaint::RectShape;
use serde_json::Value;
use std::collections::HashMap;
use std::sync::Arc;

/// Pictures behind the sign-in (by address) and pictures inside the draft (by their data), each read once on a worker thread.
#[derive(Default)]
pub struct Pics {
    fetched: HashMap<String, Load<TextureHandle>>,
    own: Vec<(Arc<str>, Load<TextureHandle>)>,
}

pub enum Pic {
    Ready(TextureHandle),
    Waiting,
    Broken,
}

fn texture(ctx: &egui::Context, bytes: &[u8], side: u32) -> Result<TextureHandle, ApiError> {
    let img = image::load_from_memory(bytes).map_err(|e| ApiError::local(&e.to_string()))?;
    let rgba = if img.width().max(img.height()) > side { img.thumbnail(side, side) } else { img }.to_rgba8();
    let pixels = egui::ColorImage::from_rgba_unmultiplied([rgba.width() as usize, rgba.height() as usize], rgba.as_raw());
    Ok(ctx.load_texture("shop", pixels, egui::TextureOptions::LINEAR))
}

fn state(load: &mut Load<TextureHandle>) -> Pic {
    load.poll();
    match &load.val {
        Some(Ok(t)) => Pic::Ready(t.clone()),
        Some(Err(_)) => Pic::Broken,
        None => Pic::Waiting,
    }
}

impl Pics {
    pub fn get(&mut self, ctx: &egui::Context, client: &Client, path: &str) -> Pic {
        if !self.fetched.contains_key(path) {
            let (c, p, own) = (client.clone(), path.to_string(), ctx.clone());
            self.fetched.insert(path.into(), Load::start(ctx, move || c.call("GET", &p, Body::None).and_then(|r| texture(&own, &r.bytes, 480))));
        }
        self.fetched.get_mut(path).map_or(Pic::Broken, state)
    }

    pub fn data(&mut self, ctx: &egui::Context, url: &Arc<str>) -> Pic {
        let at = self.own.iter().position(|(u, _)| Arc::ptr_eq(u, url)).unwrap_or_else(|| {
            if self.own.len() >= 6 {
                self.own.remove(0);
            }
            let (u, own) = (url.clone(), ctx.clone());
            let load = Load::start(ctx, move || crate::photo::bytes_of(&u).ok_or_else(|| ApiError::local("picture")).and_then(|b| texture(&own, &b, 1200)));
            self.own.push((url.clone(), load));
            self.own.len() - 1
        });
        state(&mut self.own[at].1)
    }

    /// Asks again for the pictures that did not arrive.
    pub fn retry(&mut self) {
        self.fetched.retain(|_, l| !matches!(l.val, Some(Err(_))));
    }
}

/// The address of an uploaded picture, as PNG or JPEG.
pub fn picture_path(id: &str) -> String {
    format!("/api/shop/pictures/{id}?plain=1")
}

pub struct Page<'a> {
    pub d: &'a Draft,
    /// GET /api/shop
    pub data: &'a Value,
    pub logo: Option<&'a Arc<str>>,
    pub wide: bool,
    pub selected: Option<usize>,
    /// The selection changed: bring that part into view.
    pub reveal: bool,
}

pub const PHONE: f32 = 390.0;
pub const COMPUTER: f32 = 1120.0;

/// Everything below measures in the page's own pixels; `k` turns them into the screen's.
struct Pen<'a> {
    ui: &'a mut egui::Ui,
    pics: &'a mut Pics,
    client: &'a Client,
    origin: Pos2,
    k: f32,
    bg: Color32,
    ink: Color32,
    accent: Color32,
    edge: Color32,
    panel: Color32,
    r: f32,
    serif: bool,
    align: Align,
}

fn mix(a: Color32, b: Color32, part: f32) -> Color32 {
    let m = |x: u8, y: u8| (f32::from(x) * part + f32::from(y) * (1.0 - part)).round() as u8;
    Color32::from_rgb(m(a.r(), b.r()), m(a.g(), b.g()), m(a.b(), b.b()))
}

impl Pen<'_> {
    fn rect(&self, x: f32, y: f32, w: f32, h: f32) -> Rect {
        Rect::from_min_size(self.origin + vec2(x, y) * self.k, vec2(w, h) * self.k)
    }

    fn round(&self, r: f32) -> CornerRadius {
        CornerRadius::same((r * self.k).round().clamp(0.0, 255.0) as u8)
    }

    fn font(&self, size: f32, bold: bool) -> egui::FontId {
        let family = match (self.serif, bold) {
            (true, true) => egui::FontFamily::Name("serif-bold".into()),
            (true, false) => egui::FontFamily::Name("serif".into()),
            (false, true) => egui::FontFamily::Name("bold".into()),
            (false, false) => egui::FontFamily::Proportional,
        };
        egui::FontId::new(size * self.k, family)
    }

    /// How wide a button with these words is.
    fn button_width(&self, words: &str) -> f32 {
        self.ui.painter().layout_no_wrap(words.into(), self.font(16.0, true), self.ink).size().x / self.k + 40.0
    }

    /// Lays words out in `w`, draws them from the top left and returns the size they took.
    fn text(&mut self, x: f32, y: f32, w: f32, words: &str, size: f32, bold: bool, color: Color32) -> egui::Vec2 {
        let mut job = LayoutJob::simple(words.into(), self.font(size, bold), color, w * self.k);
        job.halign = self.align;
        let tall = if size >= 20.0 { 1.25 } else { 1.5 };
        job.sections.iter_mut().for_each(|s| s.format.line_height = Some(size * self.k * tall));
        let galley = self.ui.painter().layout_job(job);
        let took = galley.size() / self.k;
        let left = if self.align == Align::Center { x + w / 2.0 } else { x };
        self.ui.painter().galley(self.rect(left, y, 0.0, 0.0).min, galley, color);
        took
    }

    /// A button as on the page. Returns its size; in a centred line give the left edge.
    fn button(&mut self, x: f32, y: f32, words: &str, filled: bool) -> egui::Vec2 {
        let back = std::mem::replace(&mut self.align, Align::Min);
        let ink = if filled { self.bg } else { self.accent };
        let slot = self.ui.painter().add(Shape::Noop);
        let took = self.text(x + 20.0, y + 10.0, 400.0, words, 16.0, true, ink);
        let size = vec2(took.x + 40.0, 44.0);
        let shape = RectShape::new(self.rect(x, y, size.x, size.y), self.round(self.r * 0.8), if filled { self.accent } else { Color32::TRANSPARENT }, Stroke::new(2.0 * self.k, self.accent), StrokeKind::Inside);
        self.ui.painter().set(slot, shape);
        self.align = back;
        size
    }

    /// Buttons side by side, following the page's alignment. Returns the height.
    fn buttons(&mut self, x: f32, y: f32, w: f32, all: &[(&str, bool)]) -> f32 {
        let widths: Vec<f32> = all.iter().map(|(words, _)| self.button_width(words)).collect();
        let total = widths.iter().sum::<f32>() + 10.0 * all.len().saturating_sub(1) as f32;
        let mut at = if self.align == Align::Center { x + (w - total) / 2.0 } else { x };
        for (words, filled) in all {
            at += self.button(at, y, words, *filled).x + 10.0;
        }
        44.0
    }

    fn picture(&mut self, area: Rect, pic: Pic, cover: bool, r: f32) {
        let tex = match pic {
            Pic::Ready(tex) => tex,
            Pic::Waiting => {
                self.ui.painter().rect_filled(area, self.round(r), self.panel);
                return;
            }
            Pic::Broken => return self.gap(area, t(("This picture cannot be shown here", "Gambar ini tidak dapat dipaparkan di sini"))),
        };
        let (own, room) = (tex.resolution_vec2(), area.size());
        let whole = Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0));
        let (area, uv) = if cover {
            let part = room / own / (room / own).max_elem();
            (area, Rect::from_center_size(whole.center(), part))
        } else {
            (Rect::from_center_size(area.center(), own * (room / own).min_elem()), whole)
        };
        self.ui.painter().add(RectShape::filled(area, self.round(r), Color32::WHITE).with_texture(tex.id(), uv));
    }

    /// Where something is still missing: a dashed box with what to do.
    fn gap(&mut self, area: Rect, words: &str) {
        let line = [area.left_top(), area.right_top(), area.right_bottom(), area.left_bottom(), area.left_top()];
        self.ui.painter().extend(Shape::dashed_line(&line, Stroke::new(2.0 * self.k, self.ink), 6.0, 4.0));
        let galley = self.ui.painter().layout(words.into(), style::regular(15.0 * self.k.max(0.6)), self.ink, area.width() - 8.0);
        self.ui.painter().galley(area.center() - galley.size() / 2.0, galley, self.ink);
    }

    fn uploaded(&mut self, area: Rect, id: &str, r: f32) {
        if id.is_empty() {
            return self.gap(area, t(("Choose a picture", "Pilih gambar")));
        }
        let pic = if self.ui.is_rect_visible(area) { self.pics.get(&self.ui.ctx().clone(), self.client, &picture_path(id)) } else { Pic::Waiting };
        self.picture(area, pic, true, r);
    }

    fn title(&mut self, x: f32, y: f32, w: f32, words: &str, wide: bool) -> f32 {
        if words.is_empty() { 0.0 } else { self.text(x, y, w, words, if wide { 28.0 } else { 21.6 }, true, self.ink).y }
    }

    fn rule(&self, x: f32, y: f32, w: f32) {
        let line = self.rect(x, y, w, 0.0);
        self.ui.painter().hline(line.x_range(), line.top(), Stroke::new(1.0, self.edge));
    }
}

fn s<'a>(v: &'a Value, key: &str) -> &'a str {
    v[key].as_str().unwrap_or("")
}

fn list<'a>(v: &'a Value, key: &str) -> &'a [Value] {
    v[key].as_array().map_or(&[], Vec::as_slice)
}

/// Draws the page. A click gives back the part: `Some(None)` is the top of the page, `Some(Some(i))` a section.
pub fn show(ui: &mut egui::Ui, page: &Page, pics: &mut Pics, client: &Client) -> Option<Option<usize>> {
    let (d, look) = (page.d, &page.d.look);
    let width = if page.wide { COMPUTER } else { PHONE };
    let k = (ui.available_width() / width).min(1.0);
    let left = (ui.available_width() - width * k) / 2.0;
    let origin = ui.cursor().min + vec2(left, 0.0);
    let [bg, text, accent] = d.colors;
    let hue = |[r, g, b]: [u8; 3]| Color32::from_rgb(r, g, b);
    let (bg, ink, accent) = (hue(bg), hue(readable(text, bg)), hue(readable(accent, bg)));
    let ground = ui.painter().add(Shape::Noop);
    let wide = page.wide;
    let (pad, column) = if wide { (48.0, 1024.0) } else { (16.0, 358.0) };
    let ctx = ui.ctx().clone();
    let mut p = Pen {
        origin, k, bg, ink, accent,
        edge: mix(ink, bg, 0.22),
        panel: mix(ink, bg, 0.06),
        r: match s(look, "corners") { "square" => 0.0, "round" => 20.0, _ => 10.0 },
        serif: s(look, "font") == "classic",
        align: Align::Min,
        ui, pics, client,
    };
    let mut hit = None;
    let mut y = 0.0;

    // ---- the top
    if !d.notice.trim().is_empty() {
        let strip = p.ui.painter().add(Shape::Noop);
        p.align = Align::Center;
        let h = p.text(16.0, 10.0, width - 32.0, &d.notice, 16.0, true, bg).y + 20.0;
        p.ui.painter().set(strip, RectShape::filled(p.rect(0.0, 0.0, width, h), 0, accent));
        p.align = Align::Min;
        y = h;
    }
    let mut x = width - 270.0;
    for (i, name) in ["English", "Bahasa Melayu", "中文"].iter().enumerate() {
        x += p.text(x, y + 11.0, 160.0, name, 14.0, i == 0, ink).x + 20.0;
    }
    y += 44.0;
    let cover = d.banner.as_ref().filter(|_| s(look, "header") == "cover");
    if let Some(url) = cover {
        let h = (width * 0.38).clamp(180.0, 420.0);
        let pic = p.pics.data(&ctx, url);
        p.picture(p.rect(0.0, y, width, h), pic, true, 0.0);
        y += h - 40.0;
    }
    let business = page.data["business"].as_str().unwrap_or(t(("[Your business name]", "[Nama perniagaan anda]")));
    let contact = d.blocks.iter().find(|b| b["type"] == "contact");
    let phone = contact.is_some_and(|c| !s(c, "phone").trim().is_empty());
    let form = page.data["web_form"] == true;
    let mut actions = Vec::new();
    if form {
        actions.push((t(("Send an enquiry", "Hantar pertanyaan")), true));
    }
    if phone {
        actions.push(("WhatsApp", !form));
    }
    let centre = s(look, "header") == "centre";
    p.align = if centre { Align::Center } else { Align::Min };
    let (hx, hw): (f32, f32) = (pad, column);
    if cover.is_some() {
        // the name stands on a panel over the lower edge of the picture
        p.ui.painter().rect_filled(p.rect((hx - 24.0).max(0.0), y, (hw + 48.0).min(width), 60.0), p.round(p.r), bg);
    }
    y += if !wide { 20.0 } else if centre { 40.0 } else { 28.0 };
    let beside = wide && !centre;
    let mut name_x = hx;
    let mut logo_h: f32 = 0.0;
    if let Some(url) = page.logo.filter(|_| d.show_logo) {
        let pic = p.pics.data(&ctx, url);
        if let Pic::Ready(tex) = &pic {
            let own = tex.resolution_vec2();
            let size = own * (180.0 / own.x).min(72.0 / own.y).min(1.0);
            let lx = if centre { hx + (hw - size.x) / 2.0 } else { hx };
            p.picture(p.rect(lx, y, size.x, size.y), pic, false, 0.0);
            if beside {
                name_x += size.x + 16.0;
                logo_h = size.y;
            } else {
                y += size.y + 16.0;
            }
        }
    }
    let widths = actions.iter().map(|(words, _)| p.button_width(words) + 10.0).sum::<f32>() - 10.0;
    let actions_w = if beside && !actions.is_empty() { widths + 20.0 } else { 0.0 };
    let name_w = hx + hw - name_x - actions_w;
    let mut h = p.text(name_x, y, name_w, business, if wide { 44.0 } else { 28.0 }, true, ink).y;
    if !d.tagline.trim().is_empty() {
        h += 6.0 + p.text(name_x, y + h + 6.0, name_w, &d.tagline, 18.0, false, ink).y;
    }
    h = h.max(logo_h);
    if beside {
        if !actions.is_empty() {
            p.buttons(hx + hw - widths, y + (h - 44.0).max(0.0) / 2.0, widths, &actions);
        }
        y += h + 28.0;
    } else {
        y += h;
        if !actions.is_empty() {
            y += 16.0 + p.buttons(hx, y + 16.0, hw, &actions);
        }
        y += if wide { 40.0 } else { 20.0 };
    }
    p.align = Align::Min;
    if part(&mut p, "top", 0.0, 0.0, width, y, false, t(("Top of the page", "Bahagian atas"))) {
        hit = Some(None);
    }

    // ---- the sections
    y += 20.0;
    let all = [serde_json::json!({"type": "products", "title": "", "category": null})];
    let blocks: &[Value] = if d.blocks.is_empty() { &all } else { &d.blocks };
    let first_products = blocks.iter().position(|b| b["type"] == "products");
    let has = Has { banner: d.banner.is_some(), form };
    let mut after_heading = false;
    for (i, b) in blocks.iter().enumerate() {
        let top = y;
        let kind = s(b, "type");
        if after_heading {
            y -= 28.0;
        }
        let start = y;
        match kind {
            "heading" | "text" => {
                let words = if s(b, "text").trim().is_empty() { format!("[{}]", t(("Write the text", "Tulis teksnya"))) } else { s(b, "text").to_string() };
                y += if kind == "heading" { p.title(pad, y, column, &words, wide) } else { p.text(pad, y, column.min(704.0), &words, 16.0, false, ink).y };
            }
            "banner" => {
                if let (Some(url), None) = (&d.banner, cover) {
                    let h = if wide { 420.0 } else { 160.0 };
                    let pic = p.pics.data(&ctx, url);
                    p.picture(p.rect(pad, y, column, h), pic, true, p.r);
                    y += h;
                }
            }
            "image" => y += beside_text(&mut p, b, pad, y, column, wide),
            "gallery" => {
                let h = p.title(pad, y, column, s(b, "title"), wide);
                y += if h > 0.0 { h + 16.0 } else { 0.0 };
                let (cols, gap) = if wide { (3.0, 16.0) } else { (2.0, 12.0) };
                let side = (column - gap * (cols - 1.0)) / cols;
                let ids: Vec<&str> = list(b, "pictures").iter().filter_map(Value::as_str).collect();
                let ids = if ids.is_empty() { vec![""] } else { ids };
                for (n, id) in ids.iter().enumerate() {
                    let (row, col) = ((n as f32 / cols).floor(), n as f32 % cols);
                    p.uploaded(p.rect(pad + col * (side + gap), y + row * (side + gap), side, side), id, p.r);
                }
                let rows = (ids.len() as f32 / cols).ceil();
                y += rows * side + (rows - 1.0) * gap;
            }
            "faq" => {
                let h = p.title(pad, y, column, s(b, "title"), wide);
                y += if h > 0.0 { h + 16.0 } else { 0.0 };
                let w = column.min(704.0);
                p.rule(pad, y, w);
                for x in list(b, "items") {
                    let c = p.rect(pad + 4.0, y + 25.0, 0.0, 0.0).min;
                    p.ui.painter().add(Shape::convex_polygon([(-3., -5.), (5., 0.), (-3., 5.)].iter().map(|q| c + vec2(q.0, q.1) * k).collect(), ink, Stroke::NONE));
                    let words = if s(x, "q").trim().is_empty() { format!("[{}]", t(("Question", "Soalan"))) } else { s(x, "q").to_string() };
                    y += p.text(pad + 18.0, y + 13.0, w - 18.0, &words, 16.0, true, ink).y + 28.0;
                    p.rule(pad, y, w);
                }
            }
            "button" => {
                let words = if s(b, "text").trim().is_empty() { format!("[{}]", t(("Words on the button", "Tulisan pada butang"))) } else { s(b, "text").to_string() };
                y += p.button(pad, y, &words, missing(b, &d.blocks, &has).is_none()).y;
            }
            "contact" => {
                y += p.title(pad, y, column, t(("Contact us", "Hubungi kami")), wide) + 16.0;
                let facts: Vec<(&str, &str, &str)> = [
                    ("phone", t(("Phone", "Telefon")), "WhatsApp"),
                    ("email", t(("Email", "E-mel")), ""),
                    ("address", t(("Address", "Alamat")), t(("Open in Google Maps", "Buka di Google Maps"))),
                    ("hours", t(("Opening hours", "Waktu operasi")), ""),
                ]
                .into_iter()
                .filter_map(|(key, name, link)| (!s(b, key).trim().is_empty()).then(|| (name, s(b, key), link)))
                .collect();
                if wide {
                    let w = (column - 20.0 * facts.len().saturating_sub(1) as f32) / facts.len().max(1) as f32;
                    let mut tallest: f32 = 0.0;
                    for (n, f) in facts.iter().enumerate() {
                        tallest = tallest.max(fact(&mut p, f, pad + n as f32 * (w + 20.0), y, w));
                    }
                    y += tallest;
                } else {
                    for f in &facts {
                        y += fact(&mut p, f, pad, y, column) + 20.0;
                    }
                }
            }
            "products" => {
                let tools = d.search && b["category"].is_null() && list(b, "items").is_empty() && first_products == Some(i);
                y += products(&mut p, page, b, pad, y, column, tools);
            }
            _ => {}
        }
        if y > start {
            let on = page.selected == Some(i) && !d.blocks.is_empty();
            if part(&mut p, i, pad - 8.0, start - 8.0, column + 16.0, y - start + 16.0, on, t(words_of(kind))) {
                hit = Some((!d.blocks.is_empty()).then_some(i));
            }
            if on && page.reveal {
                p.ui.scroll_to_rect(p.rect(0.0, start - 60.0, width, (y - start + 80.0).min(300.0)), None);
            }
            y += 40.0;
        } else {
            y = top; // nothing to show: no empty space either
        }
        after_heading = kind == "heading";
    }
    y += 16.0;
    p.rule(0.0, y, width);
    p.align = Align::Center;
    y += p.text(16.0, y + 20.0, width - 32.0, business, 14.4, false, ink).y + 40.0;

    let full = p.rect(0.0, 0.0, width, y).height().max(p.ui.available_height());
    let area = Rect::from_min_size(origin, vec2(width * k, full));
    ui.painter().set(ground, RectShape::new(area, 0, bg, Stroke::new(1.0, ui.visuals().widgets.noninteractive.bg_stroke.color), StrokeKind::Outside));
    ui.allocate_rect(area, Sense::hover());
    hit
}

/// A click on one part of the page, with its outline. True when pressed.
#[allow(clippy::too_many_arguments)]
fn part(p: &mut Pen, id: impl std::hash::Hash + std::fmt::Debug, x: f32, y: f32, w: f32, h: f32, on: bool, name: &str) -> bool {
    let rect = p.rect(x, y, w, h);
    let r = p.ui.interact(rect, p.ui.scope_id().with(("part", id)), Sense::click()).on_hover_cursor(egui::CursorIcon::PointingHand);
    r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, name));
    if on || r.hovered() || r.has_focus() {
        p.ui.painter().rect_stroke(rect, 6, Stroke::new(2.0, if on || r.has_focus() { p.accent } else { p.edge }), StrokeKind::Inside);
    }
    r.clicked()
}

fn fact(p: &mut Pen, (name, words, link): &(&str, &str, &str), x: f32, y: f32, w: f32) -> f32 {
    let mut h = p.text(x, y, w, name, 14.0, false, p.ink).y + 2.0;
    h += p.text(x, y + h, w, words, 16.0, true, p.ink).y + 2.0;
    if !link.is_empty() {
        h += p.text(x, y + h + 4.0, w, link, 16.0, true, p.ink).y + 4.0;
    }
    h
}

/// A picture with words beside it (on a phone: below it).
fn beside_text(p: &mut Pen, b: &Value, x: f32, y: f32, w: f32, wide: bool) -> f32 {
    let (title, words) = (s(b, "title"), s(b, "text"));
    let none = title.is_empty() && words.is_empty();
    let half = wide && s(b, "side") != "full" && !none;
    let pw = if half { (w - 40.0) / 2.0 } else { w };
    let id = s(b, "picture").to_string();
    let shape = match (!id.is_empty()).then(|| p.pics.get(&p.ui.ctx().clone(), p.client, &picture_path(&id))) {
        Some(Pic::Ready(tex)) => tex.resolution_vec2().y / tex.resolution_vec2().x,
        Some(_) => 0.66,
        None => 0.4,
    };
    let ph = (pw * shape).min(520.0);
    let right = half && s(b, "side") == "right";
    let (px, tx) = if right { (x + pw + 40.0, x) } else { (x, if half { x + pw + 40.0 } else { x }) };
    p.uploaded(p.rect(px, y, pw, ph), &id, p.r);
    if none {
        return ph;
    }
    let tw = if half { pw } else { w.min(704.0) };
    // measured first, off the screen, to stand in the middle of the picture
    let mut ty = y;
    if half {
        let size = |words: &str, size: f32, tall: f32| if words.is_empty() { 0.0 } else { p.ui.painter().layout(words.into(), style::regular(size * p.k), p.ink, tw * p.k).rows.len() as f32 * size * tall };
        ty += ((ph - size(title, 28.0, 1.25) - size(words, 16.0, 1.5) - 8.0) / 2.0).max(0.0);
    } else {
        ty += ph + 20.0;
    }
    let mut end = ty + p.title(tx, ty, tw, title, wide);
    if !words.is_empty() {
        end += if title.is_empty() { 0.0 } else { 8.0 };
        end += p.text(tx, end, tw, words, 16.0, false, p.ink).y;
    }
    (end - y).max(ph)
}

fn products(p: &mut Pen, page: &Page, b: &Value, x: f32, top: f32, w: f32, tools: bool) -> f32 {
    let wide = page.wide;
    let mut y = top;
    let h = p.title(x, y, w, s(b, "title"), wide);
    y += if h > 0.0 { h + 16.0 } else { 0.0 };
    let items = block_items(list(page.data, "products"), b);
    let outline = |p: &Pen, area: Rect, fill: Color32, line: Color32| {
        p.ui.painter().rect(area, p.round(p.r * 0.8), fill, Stroke::new(1.0, line), StrokeKind::Inside);
    };
    if tools && items.len() > 6 {
        outline(p, p.rect(x, y, w.min(416.0), 46.0), p.bg, p.ink);
        p.text(x + 16.0, y + 11.0, 300.0, t(("Search products", "Cari produk")), 16.0, false, p.ink);
        y += 60.0;
    }
    let mut cats: Vec<&str> = Vec::new();
    for c in items.iter().filter_map(|i| i["category"].as_str()) {
        if !cats.contains(&c) {
            cats.push(c);
        }
    }
    if tools && cats.len() > 1 {
        cats.insert(0, t(("All", "Semua")));
        let mut cx = x;
        for (n, c) in cats.iter().enumerate() {
            let cw = p.button_width(c) - 8.0;
            if cx > x && cx + cw > x + w {
                (cx, y) = (x, y + 52.0);
            }
            let (fill, ink) = if n == 0 { (p.accent, p.bg) } else { (p.bg, p.ink) };
            outline(p, p.rect(cx, y, cw, 44.0), fill, if n == 0 { p.accent } else { p.ink });
            p.text(cx + 16.0, y + 10.0, cw, c, 16.0, n == 0, ink);
            cx += cw + 8.0;
        }
        y += 62.0;
    }
    if items.is_empty() {
        return y - top + p.text(x, y, w, t(("Nothing is listed yet.", "Belum ada produk disenaraikan.")), 16.0, false, p.ink).y;
    }
    let look = s(&page.d.look, "products");
    let picture = |p: &mut Pen, item: &Value, area: Rect, r: f32| {
        p.ui.painter().rect_filled(area, p.round(r), p.panel);
        match item["image"].as_str() {
            Some(path) => {
                let pic = if p.ui.is_rect_visible(area) { p.pics.get(&p.ui.ctx().clone(), p.client, path) } else { Pic::Waiting };
                p.picture(area, pic, false, 0.0);
            }
            None => {
                let letter: String = s(item, "description").chars().take(1).flat_map(char::to_uppercase).collect();
                p.ui.painter().text(area.center(), egui::Align2::CENTER_CENTER, letter, style::bold(40.0 * p.k), p.ink);
            }
        }
    };
    let about = |item: &Value| {
        let sizes = list(item, "sizes").iter().filter_map(Value::as_str).collect::<Vec<_>>().join(", ");
        [s(item, "category"), sizes.as_str()].into_iter().filter(|v| !v.is_empty()).collect::<Vec<_>>().join(" · ")
    };
    let more = t(("See details", "Lihat butiran"));
    if look == "list" {
        p.rule(x, y, w);
        for item in items {
            picture(p, item, p.rect(x, y + 10.0, 88.0, 88.0), p.r * 0.6);
            let mut ty = y + 14.0;
            ty += p.text(x + 102.0, ty, w - 102.0, s(item, "description"), 16.8, true, p.ink).y;
            ty += p.text(x + 102.0, ty + 2.0, w - 102.0, &about(item), 14.4, false, p.ink).y + 4.0;
            ty += p.text(x + 102.0, ty, w - 102.0, more, 15.2, true, p.accent).y;
            y = (ty + 10.0).max(y + 108.0);
            p.rule(x, y, w);
        }
        return y - top;
    }
    let (cols, gap, name) = match (look, wide) {
        ("large", true) => (2, 24.0, 20.8),
        ("large", false) => (1, 24.0, 20.8),
        (_, true) => (4, 20.0, 16.8),
        (_, false) => (2, 16.0, 16.8),
    };
    let cw = (w - gap * (cols - 1) as f32) / cols as f32;
    for row in items.chunks(cols) {
        let mut tallest: f32 = 0.0;
        for (n, item) in row.iter().enumerate() {
            let cx = x + n as f32 * (cw + gap);
            picture(p, item, p.rect(cx, y, cw, cw * 0.75), 0.0);
            let mut ty = y + cw * 0.75 + 13.0;
            ty += p.text(cx + 14.0, ty, cw - 28.0, s(item, "description"), name, true, p.ink).y + 4.0;
            let facts = about(item);
            if !facts.is_empty() {
                ty += p.text(cx + 14.0, ty, cw - 28.0, &facts, 14.4, false, p.ink).y + 4.0;
            }
            ty += p.text(cx + 14.0, ty, cw - 28.0, more, 15.2, true, p.accent).y + 14.0;
            tallest = tallest.max(ty - y);
        }
        for n in 0..row.len() {
            // the corners of the picture are cut to the card's: the page's own colour outside the outline
            let card = p.rect(x + n as f32 * (cw + gap), y, cw, tallest);
            if p.r > 0.0 {
                let out = p.r * p.k;
                p.ui.painter().rect_stroke(card.expand(out * 0.42), p.round(p.r * 1.42), Stroke::new(out * 0.42, p.bg), StrokeKind::Inside);
            }
            p.ui.painter().rect_stroke(card, p.round(p.r), Stroke::new(1.0, p.edge), StrokeKind::Inside);
        }
        y += tallest + gap;
    }
    y - gap - top
}
