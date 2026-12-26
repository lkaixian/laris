//! Supplier pictures: chosen from this computer, shrunk to a small square, drawn as a circle.
use crate::style;
use eframe::egui::{self, Color32, Pos2};
use eframe::epaint::RectShape;

const SIDE: u32 = 160;
const MAX_FILE: u64 = 15 * 1024 * 1024;

/// Any PNG or JPEG, cut to a square and shrunk, as the data address the server keeps.
pub fn shrink(bytes: &[u8]) -> Option<String> {
    let img = image::load_from_memory(bytes).ok()?.resize_to_fill(SIDE, SIDE, image::imageops::FilterType::Lanczos3);
    let mut out = std::io::Cursor::new(Vec::new());
    img.write_to(&mut out, image::ImageFormat::Png).ok()?;
    Some(crate::form::data_url(out.get_ref()))
}

/// Asks for a file. None when the person closes the window.
pub fn pick() -> Option<Result<String, ()>> {
    let path = rfd::FileDialog::new().add_filter("JPEG, PNG", &["png", "jpg", "jpeg"]).pick_file()?;
    let small_enough = std::fs::metadata(&path).is_ok_and(|m| m.len() <= MAX_FILE);
    Some(small_enough.then(|| std::fs::read(&path).ok()).flatten().and_then(|b| shrink(&b)).ok_or(()))
}

pub fn bytes_of(data_url: &str) -> Option<Vec<u8>> {
    let text = data_url.split_once(";base64,")?.1.trim_end_matches('=');
    let (mut out, mut bits, mut n) = (Vec::with_capacity(text.len() * 3 / 4), 0u32, 0);
    for c in text.bytes() {
        let v = match c {
            b'A'..=b'Z' => c - b'A',
            b'a'..=b'z' => c - b'a' + 26,
            b'0'..=b'9' => c - b'0' + 52,
            b'+' => 62,
            b'/' => 63,
            _ => return None,
        };
        (bits, n) = (bits << 6 | u32::from(v), n + 6);
        if n >= 8 {
            n -= 8;
            out.push((bits >> n) as u8);
        }
    }
    Some(out)
}

/// Most pictures kept as textures at once; the one used longest ago is let go first and decoded again if it is needed.
const KEEP: usize = 64;

/// Which pictures are kept, oldest first. Returns the ones to let go of after `id` was used.
fn touch(order: &mut Vec<egui::Id>, id: egui::Id, keep: usize) -> Vec<egui::Id> {
    order.retain(|x| *x != id);
    order.push(id);
    let extra = order.len().saturating_sub(keep);
    order.drain(..extra).collect()
}

/// The texture for a picture, decoded once and kept (up to `KEEP` pictures).
fn texture(ctx: &egui::Context, data_url: &str, side: u32) -> Option<egui::TextureHandle> {
    static ORDER: std::sync::Mutex<Vec<egui::Id>> = std::sync::Mutex::new(Vec::new());
    let id = egui::Id::unique(("photo", side, data_url));
    let found = ctx.data(|d| d.get_temp::<Option<egui::TextureHandle>>(id));
    let made = match found {
        Some(t) => t,
        None => bytes_of(data_url).and_then(|b| image::load_from_memory(&b).ok()).map(|img| {
            let rgba = img.thumbnail(side, side).to_rgba8();
            let pixels = egui::ColorImage::from_rgba_unmultiplied([rgba.width() as usize, rgba.height() as usize], rgba.as_raw());
            ctx.load_texture("photo", pixels, egui::TextureOptions::LINEAR)
        }),
    };
    let dropped = touch(&mut ORDER.lock().unwrap_or_else(|p| p.into_inner()), id, KEEP);
    ctx.data_mut(|d| {
        d.insert_temp(id, made.clone());
        for old in dropped {
            d.remove::<Option<egui::TextureHandle>>(old);
        }
    });
    made
}

/// A whole picture (a payment slip, a delivery photo), as wide as there is room.
pub fn large(ui: &mut egui::Ui, data_url: &str) {
    match texture(ui.ctx(), data_url, 1600) {
        Some(t) => ui.add(egui::Image::new(&t).max_width(ui.available_width()).shrink_to_fit()),
        None => ui.weak(crate::i18n::t(("This picture cannot be shown.", "Gambar ini tidak dapat dipaparkan."))),
    };
}

pub fn is(bytes: &[u8]) -> bool {
    image::guess_format(bytes).is_ok()
}

/// Whether this app can show these bytes as a picture.
pub fn shows(bytes: &[u8]) -> bool {
    matches!(image::guess_format(bytes), Ok(image::ImageFormat::Png | image::ImageFormat::Jpeg))
}

/// Buttons to add, change or remove a picture. Some(null) = take it away.
pub fn choose(ui: &mut egui::Ui, has: bool) -> Option<serde_json::Value> {
    use crate::i18n::t;
    let mut new = None;
    if ui.button(if has { t(("Change picture", "Tukar gambar")) } else { t(("Add picture", "Tambah gambar")) }).clicked() {
        match pick() {
            Some(Ok(url)) => new = Some(url.into()),
            Some(Err(())) => crate::toast::push(crate::toast::Kind::Error, t(("That file is not a JPEG or PNG picture, or it is over 15 MB.", "Fail itu bukan gambar JPEG atau PNG, atau melebihi 15 MB."))),
            None => {}
        }
    }
    if has && ui.button(t(("Remove picture", "Buang gambar"))).clicked() {
        new = Some(serde_json::Value::Null);
    }
    new
}

/// The picture if there is one, else the initials.
pub fn avatar(p: &egui::Painter, center: Pos2, r: f32, name: &str, photo: Option<&str>) {
    match photo.and_then(|u| texture(p.ctx(), u, SIDE)) {
        Some(t) => {
            let rect = egui::Rect::from_center_size(center, egui::Vec2::splat(r * 2.0));
            let uv = egui::Rect::from_min_max(egui::pos2(0.0, 0.0), egui::pos2(1.0, 1.0));
            p.add(RectShape::filled(rect, egui::CornerRadius::same(r as u8), Color32::WHITE).with_texture(t.id(), uv));
        }
        None => style::avatar(p, center, r, name),
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn the_least_recently_used_picture_is_let_go() {
        let id = |n: u32| eframe::egui::Id::unique(n);
        let mut order = Vec::new();
        for n in 1..=3 {
            assert!(super::touch(&mut order, id(n), 3).is_empty());
        }
        assert!(super::touch(&mut order, id(1), 3).is_empty(), "using one again keeps it");
        assert_eq!(super::touch(&mut order, id(4), 3), vec![id(2)]);
    }

    #[test]
    fn a_picture_is_shrunk_to_a_small_square_and_read_back() {
        let mut big = std::io::Cursor::new(Vec::new());
        image::DynamicImage::new_rgb8(900, 400).write_to(&mut big, image::ImageFormat::Jpeg).unwrap();
        let url = super::shrink(big.get_ref()).unwrap();
        assert!(url.starts_with("data:image/png;base64,") && url.len() < 200_000);
        let back = image::load_from_memory(&super::bytes_of(&url).unwrap()).unwrap();
        assert_eq!((back.width(), back.height()), (160, 160));
        assert!(super::shrink(b"not a picture").is_none());
        for n in 0..5 {
            let data: Vec<u8> = (0..n).collect();
            assert_eq!(super::bytes_of(&crate::form::data_url(&data)).unwrap(), data);
        }
    }
}
