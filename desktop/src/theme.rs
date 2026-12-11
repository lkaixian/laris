//! Colour themes in the style of Visual Studio Code (Dark+, Light+, High contrast) and the saved choice.
use eframe::egui::{self, Color32};
use std::sync::atomic::{AtomicU8, Ordering};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Theme {
    Dark,
    Light,
    Contrast,
}

pub const ALL: [Theme; 3] = [Theme::Dark, Theme::Light, Theme::Contrast];
static CURRENT: AtomicU8 = AtomicU8::new(0);
static COMPACT: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
static DEV: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

pub fn compact() -> bool {
    COMPACT.load(Ordering::Relaxed)
}

pub fn set_compact_quiet(on: bool) {
    COMPACT.store(on, Ordering::Relaxed);
}

pub fn set_compact(ctx: &egui::Context, on: bool) {
    COMPACT.store(on, Ordering::Relaxed);
    apply(ctx, current());
}

/// Developer options on: the request log fills and the extra panels show.
pub fn dev() -> bool {
    DEV.load(Ordering::Relaxed)
}

pub fn set_dev(on: bool) {
    DEV.store(on, Ordering::Relaxed);
    crate::api::DEV_LOG.store(on, Ordering::Relaxed);
}

impl Theme {
    pub fn key(self) -> &'static str {
        match self {
            Theme::Dark => "dark",
            Theme::Light => "light",
            Theme::Contrast => "contrast",
        }
    }
    pub fn from_key(s: &str) -> Theme {
        ALL.into_iter().find(|t| t.key() == s).unwrap_or(Theme::Dark)
    }
    pub fn name(self) -> (&'static str, &'static str) {
        match self {
            Theme::Dark => ("Dark", "Gelap"),
            Theme::Light => ("Light", "Cerah"),
            Theme::Contrast => ("High contrast", "Kontras tinggi"),
        }
    }
}

pub fn current() -> Theme {
    ALL[CURRENT.load(Ordering::Relaxed) as usize % ALL.len()]
}

pub fn set(ctx: &egui::Context, theme: Theme) {
    CURRENT.store(ALL.iter().position(|t| *t == theme).unwrap_or(0) as u8, Ordering::Relaxed);
    apply(ctx, theme);
}

/// (page, side bar, text, accent, selection, border) as in VS Code's default themes.
fn palette(t: Theme) -> (Color32, Color32, Color32, Color32, Color32, Color32) {
    let c = |r, g, b| Color32::from_rgb(r, g, b);
    match t {
        Theme::Dark => (c(0x1e, 0x1e, 0x1e), c(0x25, 0x25, 0x26), c(0xcc, 0xcc, 0xcc), c(0x00, 0x7a, 0xcc), c(0x09, 0x47, 0x71), c(0x3c, 0x3c, 0x3c)),
        Theme::Light => (c(0xff, 0xff, 0xff), c(0xf3, 0xf3, 0xf3), c(0x33, 0x33, 0x33), c(0x00, 0x66, 0xb8), c(0xcc, 0xe4, 0xf7), c(0xd4, 0xd4, 0xd4)),
        Theme::Contrast => (c(0, 0, 0), c(0, 0, 0), c(0xff, 0xff, 0xff), c(0x6f, 0xc3, 0xdf), c(0x1b, 0x3a, 0x57), c(0x6f, 0xc3, 0xdf)),
    }
}

/// (page, side bar, text, accent) for a preview swatch.
pub fn swatch(t: Theme) -> (Color32, Color32, Color32, Color32) {
    let p = palette(t);
    (p.0, p.1, p.2, p.3)
}

/// Side bar colour, for the panels that are not the editor area.
pub fn sidebar_fill(t: Theme) -> Color32 {
    palette(t).1
}

pub fn accent(t: Theme) -> Color32 {
    palette(t).3
}

pub fn apply(ctx: &egui::Context, t: Theme) {
    let (page, side, text, accent, select, border) = palette(t);
    let mut v = if t == Theme::Light { egui::Visuals::light() } else { egui::Visuals::dark() };
    v.panel_fill = page;
    v.window_fill = side;
    v.extreme_bg_color = match t { Theme::Light => Color32::WHITE, Theme::Dark => Color32::from_rgb(0x31, 0x31, 0x31), Theme::Contrast => Color32::from_rgb(0x0a, 0x0a, 0x0a) };
    v.widgets.inactive.bg_stroke = egui::Stroke::new(1.0, border);
    v.widgets.hovered.bg_stroke = egui::Stroke::new(1.0, accent);
    v.faint_bg_color = side;
    v.override_text_color = Some(text);
    v.hyperlink_color = accent;
    v.selection.bg_fill = select;
    v.selection.stroke = egui::Stroke::new(1.0, accent);
    v.widgets.noninteractive.bg_stroke = egui::Stroke::new(1.0, border);
    v.widgets.inactive.weak_bg_fill = if t == Theme::Light { Color32::from_rgb(0xe8, 0xe8, 0xe8) } else { side };
    v.widgets.hovered.weak_bg_fill = select;
    v.widgets.active.weak_bg_fill = accent;
    ctx.set_visuals(v);
    ctx.all_styles_mut(|s| {
        let (gap, pad) = if compact() { (egui::vec2(6.0, 3.0), egui::vec2(6.0, 2.0)) } else { (egui::vec2(9.0, 6.0), egui::vec2(10.0, 4.0)) };
        s.spacing.item_spacing = gap;
        s.spacing.button_padding = pad;
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn keys_round_trip_and_unknown_means_dark() {
        for t in ALL {
            assert_eq!(Theme::from_key(t.key()), t);
        }
        assert_eq!(Theme::from_key("nonsense"), Theme::Dark);
    }
}
