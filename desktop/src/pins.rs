//! What the person arranged: the pages at the top of the menu, the parts of Home and the buttons above it. Kept in the preferences.
use crate::hub::EVERYDAY;
use crate::i18n::{t, L};
use crate::{keys, screens, style, toast};
use eframe::egui::{self, Color32, Pos2, Sense, Stroke, Vec2};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Mutex;

/// More than this and the menu no longer fits a small screen.
pub const MAX: usize = 16;
pub const MAX_BUTTONS: usize = 6;

/// The parts of Home: (id, name, shown from the start).
pub const PARTS: &[(&str, L, bool)] = &[
    ("needs", ("Needs you now", "Perlu tindakan anda"), true),
    ("jobs", ("Jobs", "Kerja"), true),
    ("info", ("Waiting for details from customers", "Menunggu butiran daripada pelanggan"), true),
    ("replies", ("Customer replies", "Balasan pelanggan"), true),
    ("recent", ("Recent documents", "Dokumen terkini"), true),
    ("people", ("People you talked to", "Orang yang anda hubungi"), false),
];
const BUTTONS: &[&str] = &["do/inbox/New quote", "do/jobs/New job", "do/customers/Add customer"];

#[derive(Clone, PartialEq, Debug)]
pub struct Mine {
    pub menu: Vec<String>,
    /// (part, shown)
    pub home: Vec<(String, bool)>,
    /// Names from keys.rs. The first is the filled one.
    pub buttons: Vec<String>,
}

/// Held by tests that arrange something: it is shared by the whole process.
#[cfg(test)]
pub static TESTING: Mutex<()> = Mutex::new(());
static MINE: Mutex<Option<Mine>> = Mutex::new(None);
/// Set when something was arranged and the preferences should be written.
static CHANGED: AtomicBool = AtomicBool::new(false);

fn plain() -> Mine {
    let own = |v: &[&str]| v.iter().map(|s| s.to_string()).collect();
    Mine { menu: own(EVERYDAY), home: PARTS.iter().map(|p| (p.0.to_string(), p.2)).collect(), buttons: own(BUTTONS) }
}

pub fn get() -> Mine {
    MINE.lock().unwrap_or_else(std::sync::PoisonError::into_inner).get_or_insert_with(plain).clone()
}

pub fn set(m: Mine) {
    *MINE.lock().unwrap_or_else(std::sync::PoisonError::into_inner) = Some(m);
    CHANGED.store(true, Ordering::Relaxed);
}

pub fn change(f: impl FnOnce(&mut Mine)) {
    let mut m = get();
    f(&mut m);
    set(m);
}

/// Moves one thing to the place of another; the rest closes up.
pub fn shift<T>(v: &mut Vec<T>, from: usize, to: usize) {
    if from < v.len() && to < v.len() {
        let x = v.remove(from);
        v.insert(to, x);
    }
}

pub fn has(id: &str) -> bool {
    get().menu.iter().any(|x| x == id)
}

pub fn is_plain() -> bool {
    get() == plain()
}

pub fn take_changed() -> bool {
    CHANGED.swap(false, Ordering::Relaxed)
}

/// "menu:home|jobs;home:needs|-jobs": only what differs from the start.
pub fn save() -> String {
    let (m, p) = (get(), plain());
    let mut v = Vec::new();
    if m.menu != p.menu {
        v.push(format!("menu:{}", m.menu.join("|")));
    }
    if m.home != p.home {
        v.push(format!("home:{}", m.home.iter().map(|(id, on)| format!("{}{id}", if *on { "" } else { "-" })).collect::<Vec<_>>().join("|")));
    }
    if m.buttons != p.buttons {
        v.push(format!("buttons:{}", m.buttons.join("|")));
    }
    v.join(";")
}

/// Reads a saved line. What this version does not know is left out; a part of Home that is new is added at the end.
pub fn load(line: &str) {
    let mut m = plain();
    let page = |id: &&str| screens::SCREENS.iter().any(|s| s.id == *id);
    let own = |v: Vec<&str>| {
        let mut out: Vec<String> = Vec::new();
        for x in v {
            if !out.iter().any(|o| o == x) {
                out.push(x.to_string());
            }
        }
        out
    };
    if !line.contains(':') {
        // up to 2026.3.3 this was a list of bookmarks under the everyday pages
        m.menu = own(EVERYDAY.iter().copied().chain(line.split(',').filter(page)).collect());
    }
    for (key, rest) in line.split(';').filter_map(|p| p.split_once(':')) {
        let ids = rest.split('|');
        match key {
            "menu" => m.menu = own(ids.filter(page).take(MAX).collect()),
            "buttons" => m.buttons = own(ids.filter(|id| keys::button(id).is_some()).take(MAX_BUTTONS).collect()),
            "home" => {
                let mut v: Vec<(String, bool)> = Vec::new();
                for (id, on) in ids.map(|x| x.strip_prefix('-').map_or((x, true), |x| (x, false))) {
                    if PARTS.iter().any(|p| p.0 == id) && !v.iter().any(|x| x.0 == id) {
                        v.push((id.to_string(), on));
                    }
                }
                for x in plain().home {
                    if !v.iter().any(|y| y.0 == x.0) {
                        v.push(x);
                    }
                }
                m.home = v;
            }
            _ => {}
        }
    }
    *MINE.lock().unwrap_or_else(std::sync::PoisonError::into_inner) = Some(m);
}

/// Puts a page in the menu or takes it out, and says so.
pub fn flip(id: &str, name: &str) {
    if has(id) {
        change(|m| m.menu.retain(|x| x != id));
        toast::push(toast::Kind::Info, format!("{name}: {}", t(("taken out of the menu", "dikeluarkan dari menu"))));
    } else if get().menu.len() < MAX {
        change(|m| m.menu.push(id.to_string()));
        toast::push(toast::Kind::Success, format!("{name}: {}", t(("now in the menu", "kini dalam menu"))));
    } else {
        toast::push(toast::Kind::Warning, t(("Your menu is full. Take a page out first.", "Menu anda sudah penuh. Keluarkan satu halaman dahulu.")));
    }
}

/// The star beside a page title: filled when the page is in the menu.
pub fn star(ui: &mut egui::Ui, id: &str, name: &str) {
    let on = has(id);
    let (rect, r) = ui.allocate_exact_size(Vec2::splat(34.0), Sense::click());
    let tip = if on { t(("Take out of the menu", "Keluarkan dari menu")) } else { t(("Keep in the menu", "Simpan dalam menu")) };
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
    use super::*;

    #[test]
    fn arranged_kept_and_repaired() {
        let _alone = TESTING.lock().unwrap_or_else(std::sync::PoisonError::into_inner);
        load("");
        assert!(is_plain() && save().is_empty());
        assert!(PARTS.iter().all(|p| p.0 != "") && BUTTONS.iter().all(|b| keys::button(b).is_some()));
        load("jobs,shop,nowhere");
        assert_eq!(get().menu.len(), EVERYDAY.len() + 1, "old bookmarks come after the everyday pages, once");
        assert!(has("shop"));
        change(|m| {
            shift(&mut m.menu, 0, 2);
            shift(&mut m.menu, 1, 99);
            m.home[1].1 = false;
            m.buttons.truncate(1);
        });
        assert!(take_changed());
        assert_eq!(get().menu[..3], ["inbox", "tracker", "home"]);
        let (line, was) = (save(), get());
        load("");
        load(&line);
        assert_eq!(get(), was);
        load("menu:shop|shop|gone;home:recent|-needs|what;buttons:do/x/y");
        let m = get();
        assert_eq!((m.menu, m.buttons.len(), m.home.len()), (vec!["shop".to_string()], 0, PARTS.len()));
        assert_eq!(m.home[..2], [("recent".to_string(), true), ("needs".to_string(), false)]);
        load("");
    }
}
