//! Colour themes (light, dark, high contrast), readable text sizes and the saved choice.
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

/// (page, cards and bars, text, accent, selection, border).
fn palette(t: Theme) -> (Color32, Color32, Color32, Color32, Color32, Color32) {
    let c = |r, g, b| Color32::from_rgb(r, g, b);
    match t {
        Theme::Dark => (c(0x18, 0x19, 0x1a), c(0x24, 0x25, 0x26), c(0xe4, 0xe6, 0xeb), c(0x4f, 0xc7, 0x93), c(0x1f, 0x3b, 0x2f), c(0x3a, 0x3b, 0x3c)),
        Theme::Light => (c(0xf5, 0xf6, 0xf8), c(0xff, 0xff, 0xff), c(0x10, 0x11, 0x14), c(0x0b, 0x6b, 0x4a), c(0xda, 0xec, 0xe4), c(0xe4, 0xe6, 0xeb)),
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

/// Text on top of the accent: the accent is dark in the light theme and light in the other two.
pub fn on_accent(t: Theme) -> Color32 {
    if t == Theme::Light { Color32::WHITE } else { Color32::from_rgb(0x08, 0x13, 0x0e) }
}

pub fn apply(ctx: &egui::Context, t: Theme) {
    let (page, side, text, accent, select, border) = palette(t);
    let c = |r, g, b| Color32::from_rgb(r, g, b);
    let (button, hover, field) = match t {
        Theme::Light => (c(0xeb, 0xed, 0xf0), c(0xde, 0xe1, 0xe6), c(0xf0, 0xf2, 0xf5)),
        Theme::Dark => (c(0x3a, 0x3b, 0x3c), c(0x4a, 0x4b, 0x4d), c(0x31, 0x32, 0x33)),
        Theme::Contrast => (c(0x0a, 0x0a, 0x0a), select, c(0x0a, 0x0a, 0x0a)),
    };
    let mut v = if t == Theme::Light { egui::Visuals::light() } else { egui::Visuals::dark() };
    v.panel_fill = page;
    v.window_fill = side;
    v.extreme_bg_color = field;
    v.faint_bg_color = button;
    v.override_text_color = Some(text);
    v.weak_text_color = Some(if t == Theme::Light { c(0x65, 0x67, 0x6b) } else { c(0xb0, 0xb3, 0xb8) });
    v.hyperlink_color = accent;
    v.error_fg_color = crate::style::shade_for(t, crate::style::RED);
    v.warn_fg_color = crate::style::shade_for(t, crate::style::ORANGE);
    v.selection.bg_fill = select;
    v.selection.stroke = egui::Stroke::new(1.0, accent);
    v.window_corner_radius = egui::CornerRadius::same(16);
    v.menu_corner_radius = egui::CornerRadius::same(12);
    v.window_stroke = egui::Stroke::new(1.0, border);
    v.window_shadow = egui::Shadow { offset: [0, 8], blur: 28, spread: 0, color: Color32::from_black_alpha(50) };
    v.popup_shadow = egui::Shadow { offset: [0, 6], blur: 18, spread: 0, color: Color32::from_black_alpha(36) };
    v.widgets.noninteractive.bg_stroke = egui::Stroke::new(1.0, border);
    // flat filled buttons; only the high contrast theme needs outlines
    let line = if t == Theme::Contrast { egui::Stroke::new(1.0, border) } else { egui::Stroke::NONE };
    for (w, fill) in [(&mut v.widgets.inactive, button), (&mut v.widgets.hovered, hover), (&mut v.widgets.active, hover), (&mut v.widgets.open, hover)] {
        w.weak_bg_fill = fill;
        w.bg_fill = fill;
        w.bg_stroke = line;
    }
    for w in [&mut v.widgets.noninteractive, &mut v.widgets.inactive, &mut v.widgets.hovered, &mut v.widgets.active, &mut v.widgets.open] {
        w.corner_radius = egui::CornerRadius::same(10);
    }
    ctx.set_visuals(v);
    ctx.all_styles_mut(|s| {
        let (gap, pad) = if compact() { (egui::vec2(6.0, 4.0), egui::vec2(8.0, 3.0)) } else { (egui::vec2(10.0, 8.0), egui::vec2(16.0, 8.0)) };
        s.spacing.item_spacing = gap;
        s.spacing.button_padding = pad;
        s.spacing.interact_size.y = if compact() { 24.0 } else { 36.0 };
        s.spacing.icon_width = 18.0;
        for (style, size) in [(egui::TextStyle::Small, 12.0), (egui::TextStyle::Body, 15.0), (egui::TextStyle::Button, 15.0), (egui::TextStyle::Monospace, 14.0), (egui::TextStyle::Heading, 26.0)] {
            if let Some(f) = s.text_styles.get_mut(&style) {
                f.size = size;
            }
        }
        if let Some(f) = s.text_styles.get_mut(&egui::TextStyle::Heading) {
            f.family = egui::FontFamily::Name("bold".into());
        }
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
