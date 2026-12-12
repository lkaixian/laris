//! Colour themes (LARIS green light and dark, High contrast), readable text sizes and the saved choice.
use eframe::egui::{self, Color32};
use std::sync::atomic::{AtomicU8, Ordering};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Theme {
    Dark,
    Light,
    Contrast,
}

pub const ALL: [Theme; 3] = [Theme::Dark, Theme::Light, Theme::Contrast];
static CURRENT: AtomicU8 = AtomicU8::new(1); // Light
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
        ALL.into_iter().find(|t| t.key() == s).unwrap_or(Theme::Light)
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

/// (page, side bar, text, accent, selection, border) in the web app's greens.
fn palette(t: Theme) -> (Color32, Color32, Color32, Color32, Color32, Color32) {
    let c = |r, g, b| Color32::from_rgb(r, g, b);
    match t {
        Theme::Dark => (c(0x10, 0x1c, 0x18), c(0x16, 0x26, 0x20), c(0xe4, 0xee, 0xe9), c(0x6f, 0xd3, 0xae), c(0x1f, 0x4a, 0x3b), c(0x2c, 0x44, 0x3b)),
        Theme::Light => (c(0xf7, 0xfa, 0xf8), c(0xe8, 0xf1, 0xec), c(0x14, 0x22, 0x1d), c(0x0f, 0x5c, 0x47), c(0xbf, 0xe3, 0xd2), c(0xc3, 0xd5, 0xcc)),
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
    v.widgets.inactive.weak_bg_fill = if t == Theme::Light { Color32::WHITE } else { side };
    v.widgets.hovered.weak_bg_fill = select;
    v.widgets.active.weak_bg_fill = select;
    for w in [&mut v.widgets.noninteractive, &mut v.widgets.inactive, &mut v.widgets.hovered, &mut v.widgets.active, &mut v.widgets.open] {
        w.corner_radius = egui::CornerRadius::same(8);
    }
    ctx.set_visuals(v);
    ctx.all_styles_mut(|s| {
        let (gap, pad) = if compact() { (egui::vec2(6.0, 3.0), egui::vec2(6.0, 2.0)) } else { (egui::vec2(10.0, 8.0), egui::vec2(14.0, 7.0)) };
        s.spacing.interact_size.y = if compact() { 22.0 } else { 32.0 };
        // larger than egui's defaults: this is read by people, not programmers
        for (style, size) in [(egui::TextStyle::Small, 12.0), (egui::TextStyle::Body, 15.5), (egui::TextStyle::Button, 15.5), (egui::TextStyle::Monospace, 14.0), (egui::TextStyle::Heading, 25.0)] {
            if let Some(f) = s.text_styles.get_mut(&style) {
                f.size = size;
            }
        }
        s.spacing.item_spacing = gap;
        s.spacing.button_padding = pad;
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn keys_round_trip_and_unknown_means_light() {
        for t in ALL {
            assert_eq!(Theme::from_key(t.key()), t);
        }
        assert_eq!(Theme::from_key("nonsense"), Theme::Light);
    }
}
