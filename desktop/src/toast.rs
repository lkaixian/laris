//! Pop-up notifications in a corner of the person's choice. At most `max` show; the rest wait behind "Show more".
use crate::i18n::{t, L};
use crate::style;
use eframe::egui::{self, Align2, Color32, Rect, Sense, Stroke, Vec2};
use std::sync::atomic::{AtomicU8, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Kind {
    Success,
    Info,
    Warning,
    Error,
}

struct Toast {
    id: u64,
    kind: Kind,
    text: String,
    /// Set when first drawn, so that a waiting message is not timed out unseen.
    shown: Option<Instant>,
}

static QUEUE: Mutex<Vec<Toast>> = Mutex::new(Vec::new());

/// Corners as saved in the preferences; the first is the default.
pub const CORNERS: [(&str, L); 4] = [
    ("br", ("Bottom right", "Bawah kanan")),
    ("bl", ("Bottom left", "Bawah kiri")),
    ("tr", ("Top right", "Atas kanan")),
    ("tl", ("Top left", "Atas kiri")),
];
pub const DEFAULT_MAX: u8 = 3;
pub const LIMIT: u8 = 7;

static CORNER: AtomicU8 = AtomicU8::new(0);
static MAX: AtomicU8 = AtomicU8::new(DEFAULT_MAX);
static OPEN: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

pub fn corner() -> usize {
    usize::from(CORNER.load(Ordering::Relaxed)) % CORNERS.len()
}

pub fn set_corner(i: usize) {
    CORNER.store((i % CORNERS.len()) as u8, Ordering::Relaxed);
}

pub fn max() -> u8 {
    MAX.load(Ordering::Relaxed)
}

pub fn set_max(n: u8) {
    MAX.store(n.clamp(1, LIMIT), Ordering::Relaxed);
}

/// The preferences value, "br:3".
pub fn save() -> String {
    format!("{}:{}", CORNERS[corner()].0, max())
}

pub fn load(s: &str) {
    let (c, n) = s.split_once(':').unwrap_or(("", ""));
    set_corner(CORNERS.iter().position(|x| x.0 == c).unwrap_or(0));
    set_max(n.parse().unwrap_or(DEFAULT_MAX));
}

fn queue() -> std::sync::MutexGuard<'static, Vec<Toast>> {
    QUEUE.lock().unwrap_or_else(std::sync::PoisonError::into_inner)
}

pub fn push(kind: Kind, text: impl Into<String>) {
    static NEXT: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    let mut q = queue();
    q.push(Toast { id: NEXT.fetch_add(1, Ordering::Relaxed), kind, text: text.into(), shown: None });
    // a runaway loop must not grow without end
    if q.len() > 50 {
        q.remove(0);
    }
}

pub fn clear() {
    queue().clear();
}

/// How many of `len` messages are on screen and how many wait.
fn split(len: usize, max: u8, open: bool) -> (usize, usize) {
    let on = if open { len } else { len.min(usize::from(max)) };
    (on, len - on)
}

/// Good news leaves by itself; warnings and errors wait for the cross.
fn expires(kind: Kind) -> Option<Duration> {
    matches!(kind, Kind::Success | Kind::Info).then(|| Duration::from_secs(8))
}

pub fn show(ctx: &egui::Context) {
    let mut q = queue();
    q.retain(|x| !matches!((x.shown, expires(x.kind)), (Some(at), Some(life)) if at.elapsed() > life));
    if q.is_empty() {
        OPEN.store(false, Ordering::Relaxed);
        return;
    }
    let open = OPEN.load(Ordering::Relaxed);
    let (on, waiting) = split(q.len(), max(), open);
    let (anchor, offset) = match CORNERS[corner()].0 {
        "bl" => (Align2::LEFT_BOTTOM, Vec2::new(18.0, -18.0)),
        "tr" => (Align2::RIGHT_TOP, Vec2::new(-18.0, 76.0)),
        "tl" => (Align2::LEFT_TOP, Vec2::new(18.0, 76.0)),
        _ => (Align2::RIGHT_BOTTOM, Vec2::new(-18.0, -18.0)),
    };
    let mut closed = None;
    let mut toggle = false;
    let mut clear_all = false;
    egui::Area::new(egui::Id::unique("toasts")).order(egui::Order::Foreground).anchor(anchor, offset).show(ctx, |ui| {
        ui.set_width(360.0);
        ui.spacing_mut().item_spacing.y = 8.0;
        egui::ScrollArea::vertical().max_height(ctx.content_rect().height() - 140.0).show(ui, |ui| {
            for x in q.iter_mut().take(on) {
                let at = *x.shown.get_or_insert_with(Instant::now);
                let (close, hovered) = card(ui, x.id, x.kind, &x.text);
                if close {
                    closed = Some(x.id);
                }
                // reading it keeps it
                if hovered {
                    x.shown = Some(Instant::now());
                } else if let Some(life) = expires(x.kind) {
                    ui.ctx().request_repaint_after(life.saturating_sub(at.elapsed()));
                }
            }
        });
        if waiting > 0 || (open && q.len() > usize::from(max())) {
            ui.horizontal(|ui| {
                let label = if open { t(("Show less", "Tunjuk kurang")).to_string() } else { format!("{} {waiting} {}", t(("Show", "Tunjuk")), t(("more", "lagi"))) };
                let r = ui.add(egui::Button::new(format!("     {label}")).min_size(Vec2::new(150.0, 32.0)));
                // a drawn chevron, down to open and up to close
                let c = r.rect.left_center() + Vec2::new(18.0, 0.0);
                let dy = if open { -3.0 } else { 3.0 };
                ui.painter().add(egui::Shape::line(vec![c + Vec2::new(-5.0, -dy), c + Vec2::new(0.0, dy), c + Vec2::new(5.0, -dy)], Stroke::new(1.8, ui.visuals().text_color())));
                toggle = r.clicked();
                clear_all = ui.button(t(("Clear all", "Kosongkan semua"))).clicked();
            });
        }
    });
    if let Some(id) = closed {
        q.retain(|x| x.id != id);
    }
    if toggle {
        OPEN.store(!open, Ordering::Relaxed);
    }
    if clear_all {
        q.clear();
    }
}

/// One message with its cross. Returns (cross pressed, pointer over it).
fn card(ui: &mut egui::Ui, id: u64, kind: Kind, text: &str) -> (bool, bool) {
    let (hue, title) = match kind {
        Kind::Success => (style::GREEN, t(("Done", "Selesai"))),
        Kind::Info => (style::BLUE, t(("For your information", "Makluman"))),
        Kind::Warning => (style::ORANGE, t(("Please note", "Sila ambil perhatian"))),
        Kind::Error => (style::RED, t(("Something went wrong", "Ada masalah"))),
    };
    let shadow = egui::Shadow { offset: [0, 4], blur: 18, spread: 0, color: Color32::from_black_alpha(45) };
    let mut close = false;
    let r = egui::Frame::new()
        .fill(ui.visuals().window_fill)
        .stroke(ui.visuals().widgets.noninteractive.bg_stroke)
        .corner_radius(14)
        .shadow(shadow)
        .inner_margin(egui::Margin::same(12))
        .show(ui, |ui| {
            ui.set_width(334.0);
            ui.horizontal_top(|ui| {
                let (mark, _) = ui.allocate_exact_size(Vec2::splat(10.0), Sense::hover());
                ui.painter().circle_filled(mark.center() + Vec2::new(0.0, 6.0), 5.0, hue);
                ui.vertical(|ui| {
                    ui.set_width(270.0);
                    ui.label(egui::RichText::new(title).font(style::bold(14.5)));
                    ui.add(egui::Label::new(text).wrap());
                });
                let (cross, x) = ui.allocate_exact_size(Vec2::splat(26.0), Sense::click());
                x.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, format!("{} {id}", t(("Close", "Tutup")))));
                if x.hovered() {
                    ui.painter().circle_filled(cross.center(), 13.0, ui.visuals().widgets.hovered.weak_bg_fill);
                }
                let inner = Rect::from_center_size(cross.center(), Vec2::splat(9.0));
                let s = Stroke::new(1.6, ui.visuals().text_color());
                ui.painter().line_segment([inner.left_top(), inner.right_bottom()], s);
                ui.painter().line_segment([inner.right_top(), inner.left_bottom()], s);
                close = x.on_hover_cursor(egui::CursorIcon::PointingHand).clicked();
            });
        });
    (close, r.response.contains_pointer())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn limit_and_saved_choice() {
        assert_eq!(split(2, 3, false), (2, 0));
        assert_eq!(split(9, 3, false), (3, 6));
        assert_eq!(split(9, 3, true), (9, 0));
        load("tl:5");
        assert_eq!((save().as_str(), max()), ("tl:5", 5));
        load("tr:99");
        assert_eq!(max(), LIMIT);
        load("nonsense");
        assert_eq!(save(), "br:3");
        assert!(expires(Kind::Error).is_none() && expires(Kind::Success).is_some());
    }
}
