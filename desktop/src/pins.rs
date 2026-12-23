//! Bookmarks: up to five screens kept at the top of the menu. Saved in the preferences as their ids.
use crate::i18n::t;
use crate::{style, toast};
use eframe::egui::{self, Color32, Pos2, Sense, Stroke, Vec2};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;

pub const MAX: usize = 5;
static PINS: Mutex<Vec<String>> = Mutex::new(Vec::new());
/// Set when the list changed and the preferences should be written.
static CHANGED: AtomicBool = AtomicBool::new(false);

fn list() -> std::sync::MutexGuard<'static, Vec<String>> {
    PINS.lock().unwrap_or_else(std::sync::PoisonError::into_inner)
}

pub fn all() -> Vec<String> {
    list().clone()
}

pub fn has(id: &str) -> bool {
    list().iter().any(|x| x == id)
}

/// Adds or removes. None when five are already kept.
pub fn toggle(id: &str) -> Option<bool> {
    let mut l = list();
    let added = if let Some(i) = l.iter().position(|x| x == id) {
        l.remove(i);
        false
    } else if l.len() < MAX {
        l.push(id.to_string());
        true
    } else {
        return None;
    };
    CHANGED.store(true, Ordering::Relaxed);
    Some(added)
}

pub fn take_changed() -> bool {
    CHANGED.swap(false, Ordering::Relaxed)
}

pub fn save() -> String {
    list().join(",")
}

pub fn load(s: &str) {
    *list() = s.split(',').filter(|x| !x.is_empty()).take(MAX).map(str::to_string).collect();
}

/// Toggles and says what happened.
pub fn flip(id: &str, name: &str) {
    match toggle(id) {
        Some(true) => toast::push(toast::Kind::Success, format!("{name}: {}", t(("bookmarked", "ditanda")))),
        Some(false) => toast::push(toast::Kind::Info, format!("{name}: {}", t(("bookmark removed", "tanda dibuang")))),
        None => toast::push(toast::Kind::Warning, t(("You already have 5 bookmarks. Remove one first.", "Anda sudah ada 5 tanda. Buang satu dahulu."))),
    }
}

/// The star beside a page title: filled when bookmarked.
pub fn star(ui: &mut egui::Ui, id: &str, name: &str) {
    let on = has(id);
    let (rect, r) = ui.allocate_exact_size(Vec2::splat(34.0), Sense::click());
    let tip = if on { t(("Remove bookmark", "Buang tanda")) } else { t(("Bookmark this page", "Tanda halaman ini")) };
    r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, tip));
    if r.hovered() {
        ui.painter().circle_filled(rect.center(), 17.0, ui.visuals().widgets.inactive.weak_bg_fill);
    }
    let c = rect.center();
    let points: Vec<Pos2> = (0..10)
        .map(|i| {
            let angle = std::f32::consts::PI * (i as f32 / 5.0 - 0.5);
            let radius = if i % 2 == 0 { 11.0 } else { 4.8 };
            c + Vec2::new(angle.cos(), angle.sin()) * radius
        })
        .collect();
    let gold: Color32 = style::accent();
    if on {
        // a star is not convex: fill it as triangles around the centre
        for i in 0..10 {
            ui.painter().add(egui::Shape::convex_polygon(vec![c, points[i], points[(i + 1) % 10]], gold, Stroke::NONE));
        }
    } else {
        ui.painter().add(egui::Shape::closed_line(points, Stroke::new(1.6, ui.visuals().weak_text_color())));
    }
    if r.on_hover_cursor(egui::CursorIcon::PointingHand).on_hover_text(tip).clicked() {
        flip(id, name);
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn five_at_most_and_kept() {
        super::load("jobs,customers");
        for id in ["a", "b", "c"] {
            assert_eq!(super::toggle(id), Some(true));
        }
        assert_eq!(super::toggle("d"), None);
        assert_eq!(super::toggle("jobs"), Some(false));
        assert_eq!(super::save(), "customers,a,b,c");
        super::load("");
        assert!(super::all().is_empty());
    }
}
