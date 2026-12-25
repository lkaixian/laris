//! Pop-up notifications in a corner of the person's choice. At most `max` show; the rest wait behind "Show more".
use crate::i18n::{t, L};
use crate::style;
use eframe::egui::{self, Align2, Color32, Rect, Sense, Stroke, Vec2};
use std::sync::atomic::{AtomicU8, Ordering};
use std::sync::Mutex;
use std::time::Duration;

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
    /// Frame time when first drawn, so that a waiting message is not timed out unseen.
    born: Option<f64>,
    /// When it was last being read; the countdown to leaving starts here.
    seen: f64,
    /// Set while it fades out.
    leaving: Option<f64>,
}

/// Seconds to slide in and to fade out.
const IN: f64 = 0.28;
const OUT: f64 = 0.2;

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
    let text = text.into();
    // nothing to say, for example the person closed the save window
    if text.trim().is_empty() {
        return;
    }
    static NEXT: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    let mut q = queue();
    q.push(Toast { id: NEXT.fetch_add(1, Ordering::Relaxed), kind, text, born: None, seen: 0.0, leaving: None });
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

/// 0 to 1, quick at first and gentle at the end.
fn ease(t: f64) -> f32 {
    let t = t.clamp(0.0, 1.0);
    (1.0 - (1.0 - t).powi(3)) as f32
}

pub fn show(ctx: &egui::Context) {
    let now = ctx.input(|i| i.time);
    let mut q = queue();
    q.retain(|x| x.leaving.is_none_or(|at| now - at < OUT));
    for x in q.iter_mut() {
        if let (None, Some(_), Some(life)) = (x.leaving, x.born, expires(x.kind)) {
            if now - x.seen > life.as_secs_f64() {
                x.leaving = Some(now);
            }
        }
    }
    if q.is_empty() {
        OPEN.store(false, Ordering::Relaxed);
        return;
    }
    let open = OPEN.load(Ordering::Relaxed);
    let staying = q.iter().filter(|x| x.leaving.is_none()).count();
    let (_, waiting) = split(staying, max(), open);
    // the side the messages slide in from
    let (anchor, offset, side) = match CORNERS[corner()].0 {
        "bl" => (Align2::LEFT_BOTTOM, Vec2::new(18.0, -18.0), -1.0),
        "tr" => (Align2::RIGHT_TOP, Vec2::new(-18.0, 76.0), 1.0),
        "tl" => (Align2::LEFT_TOP, Vec2::new(18.0, 76.0), -1.0),
        _ => (Align2::RIGHT_BOTTOM, Vec2::new(-18.0, -18.0), 1.0),
    };
    let mut closed = None;
    let mut toggle = false;
    let mut clear_all = false;
    let mut moving = false;
    let area = egui::Area::new(egui::Id::unique("toasts")).order(egui::Order::Foreground).anchor(anchor, offset).show(ctx, |ui| {
        ui.set_width(360.0);
        ui.spacing_mut().item_spacing.y = 8.0;
        let mut cards = |ui: &mut egui::Ui| {
            let mut count = 0;
            for x in q.iter_mut() {
                // one that is fading out keeps its place without counting towards the limit
                if x.leaving.is_none() {
                    count += 1;
                    if !open && count > usize::from(max()) {
                        continue;
                    }
                }
                let born = *x.born.get_or_insert_with(|| {
                    x.seen = now;
                    now
                });
                let coming = ease((now - born) / IN);
                let going = x.leaving.map_or(0.0, |at| ease((now - at) / OUT));
                moving |= coming < 1.0 || x.leaving.is_some();
                // when a neighbour comes or goes, glide to the new place instead of jumping
                let y = ui.next_widget_position().y;
                let at = ui.ctx().animate_value_with_time(egui::Id::unique(("toast-y", x.id)), y, 0.18);
                moving |= (at - y).abs() > 0.5;
                let shift = Vec2::new(side * ((1.0 - coming) + going) * 90.0, at - y);
                let (close, hovered) = ui
                    .with_visual_transform(egui::emath::TSTransform::from_translation(shift), |ui| {
                        ui.set_opacity(coming * (1.0 - going));
                        card(ui, x.id, x.kind, &x.text)
                    })
                    .inner;
                if close {
                    closed = Some(x.id);
                }
                // reading it keeps it
                if hovered {
                    x.seen = now;
                } else if let Some(life) = expires(x.kind) {
                    ui.ctx().request_repaint_after(life.saturating_sub(Duration::from_secs_f64((now - x.seen).max(0.0))));
                }
            }
        };
        if open {
            egui::ScrollArea::vertical().max_height(ctx.content_rect().height() - 140.0).show(ui, cards);
        } else {
            cards(ui);
        }
        if waiting > 0 || (open && staying > usize::from(max())) {
            ui.horizontal(|ui| {
                let label = if open { t(("Show less", "Tunjuk kurang")).to_string() } else { format!("{} {waiting} {}", t(("Show", "Tunjuk")), t(("more", "lagi"))) };
                let r = ui.add(egui::Button::new(format!("     {label}")).min_size(Vec2::new(150.0, 32.0)));
                // a drawn chevron that turns over when the list is open
                let c = r.rect.left_center() + Vec2::new(18.0, 0.0);
                let turn = ui.ctx().animate_bool_with_time(egui::Id::unique("toast-chevron"), open, 0.2);
                let dy = 3.0 - 6.0 * turn;
                ui.painter().add(egui::Shape::line(vec![c + Vec2::new(-5.0, -dy), c + Vec2::new(0.0, dy), c + Vec2::new(5.0, -dy)], Stroke::new(1.8, ui.visuals().text_color())));
                toggle = r.clicked();
                clear_all = ui.button(t(("Clear all", "Kosongkan semua"))).clicked();
            });
        }
    });
    // The corner is worked out from last frame's size: after a change, draw once more or the newest part
    // stays off the screen until something else causes a redraw.
    let size = area.response.rect.size();
    let key = egui::Id::unique("toast-size");
    if ctx.data_mut(|d| d.get_temp::<Vec2>(key)) != Some(size) {
        ctx.data_mut(|d| d.insert_temp(key, size));
        ctx.request_repaint();
    }
    if let Some(x) = q.iter_mut().find(|x| Some(x.id) == closed) {
        x.leaving = Some(now);
        moving = true;
    }
    if toggle {
        OPEN.store(!open, Ordering::Relaxed);
        moving = true;
    }
    if clear_all {
        q.iter_mut().for_each(|x| x.leaving = Some(now));
        moving = true;
    }
    if moving {
        ctx.request_repaint();
    }
}

/// One message with its cross. Returns (cross pressed, pointer over it).
fn card(ui: &mut egui::Ui, id: u64, kind: Kind, text: &str) -> (bool, bool) {
    let (hue, title) = match kind {
        Kind::Success => (style::GREEN, t(("Done", "Selesai"))),
        Kind::Info => (style::SLATE, t(("For your information", "Makluman"))),
        Kind::Warning => (style::ORANGE, t(("Please note", "Sila ambil perhatian"))),
        Kind::Error => (style::RED, t(("Something went wrong", "Ada masalah"))),
    };
    let shadow = egui::Shadow { offset: [0, 4], blur: 18, spread: 0, color: Color32::from_black_alpha(45) };
    let mut close = false;
    let r = egui::Frame::new()
        .fill(ui.visuals().window_fill)
        .stroke(ui.visuals().widgets.noninteractive.bg_stroke)
        .corner_radius(crate::theme::r(14.0))
        .shadow(shadow)
        .inner_margin(egui::Margin::same(12))
        .show(ui, |ui| {
            ui.set_width(334.0);
            ui.horizontal_top(|ui| {
                let (mark, _) = ui.allocate_exact_size(Vec2::splat(10.0), Sense::hover());
                ui.painter().circle_filled(mark.center() + Vec2::new(0.0, 6.0), 5.0, style::shade(hue));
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
        a_new_message_is_on_screen_without_anything_else_redrawing();
        clear();
        push(Kind::Info, "");
        assert!(queue().is_empty(), "a cancelled save must not pop up");
    }

    /// Drives the pop-ups the way the window does: a frame only when one was asked for, then checks where they are.
    fn a_new_message_is_on_screen_without_anything_else_redrawing() {
        clear();
        load("br:2");
        let screen = egui::vec2(900.0, 600.0);
        let ctx = egui::Context::default();
        crate::add_system_fonts(&ctx);
        let mut time = 0.0;
        let mut frame = |ctx: &egui::Context| {
            time += 1.0 / 60.0;
            let input = egui::RawInput { screen_rect: Some(Rect::from_min_size(egui::Pos2::ZERO, screen)), time: Some(time), ..Default::default() };
            let mut out = ctx.run_ui(input, |ui| show(ui.ctx()));
            out.textures_delta.clear();
            out.viewport_output.values().any(|v| v.repaint_delay < Duration::from_millis(100))
        };
        let settle = |ctx: &egui::Context, frame: &mut dyn FnMut(&egui::Context) -> bool| {
            let mut n = 0;
            while frame(ctx) && n < 200 {
                n += 1;
            }
            assert!(n < 200, "keeps redrawing for ever");
        };
        for i in 0..4 {
            push(Kind::Error, format!("message {i}"));
            settle(&ctx, &mut frame);
            let area = ctx.memory(|m| m.area_rect(egui::Id::unique("toasts"))).expect("drawn");
            assert!(area.max.y <= screen.y && area.max.x <= screen.x, "message {i} left part of the stack off screen: {area:?}");
        }
        clear();
        load("");
    }
}
