//! Colour themes (light, dark, high contrast), the person's own colour, corners and spacing, and the saved choice.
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
static DEV: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

/// What the person chose on top of the theme.
#[derive(Clone, Copy, PartialEq, Debug)]
pub struct Look {
    /// Light or dark as the computer is.
    pub auto: bool,
    /// Their own colour as picked; None is LARIS green. `light` and `dark` are that colour made readable.
    pub colour: Option<Color32>,
    light: Color32,
    dark: Color32,
    /// Index in CORNERS and SPACING.
    pub corners: usize,
    pub spacing: usize,
    pub still: bool,
}

const PLAIN: Look = Look { auto: false, colour: None, light: Color32::BLACK, dark: Color32::WHITE, corners: 1, spacing: 1, still: false };
static LOOK: std::sync::Mutex<Look> = std::sync::Mutex::new(PLAIN);

pub const CORNERS: [((&str, &str), f32); 3] = [(("Square", "Bersegi"), 0.25), (("Rounded", "Bulat"), 1.0), (("Very round", "Sangat bulat"), 1.6)];
pub const SPACING: [(&str, &str); 3] = [("Compact", "Padat"), ("Normal", "Biasa"), ("Roomy", "Lapang")];
/// Red is left out on purpose: it means trouble.
pub const COLOURS: [((&str, &str), Option<Color32>); 7] = [
    (("LARIS green", "Hijau LARIS"), None),
    (("Blue", "Biru"), Some(Color32::from_rgb(0x1f, 0x5f, 0xbf))),
    (("Teal", "Firus"), Some(Color32::from_rgb(0x0f, 0x76, 0x6e))),
    (("Purple", "Ungu"), Some(Color32::from_rgb(0x6b, 0x3f, 0xb5))),
    (("Pink", "Merah jambu"), Some(Color32::from_rgb(0xb0, 0x28, 0x6b))),
    (("Brown", "Perang"), Some(Color32::from_rgb(0x7a, 0x4a, 0x1c))),
    (("Grey", "Kelabu"), Some(Color32::from_rgb(0x47, 0x55, 0x69))),
];

pub fn look() -> Look {
    *LOOK.lock().unwrap_or_else(std::sync::PoisonError::into_inner)
}

pub fn set_look_quiet(mut l: Look) {
    if let Some(c) = l.colour {
        (l.light, l.dark) = (readable(c, Theme::Light), readable(c, Theme::Dark));
    }
    *LOOK.lock().unwrap_or_else(std::sync::PoisonError::into_inner) = l;
}

pub fn set_look(ctx: &egui::Context, l: Look) {
    set_look_quiet(l);
    follow(ctx);
    apply(ctx, current());
}

/// The preferences line: "auto:on;colour:1f5fbf;corners:2". Only what differs from the start.
pub fn save_look() -> String {
    let l = look();
    let mut v = Vec::new();
    if l.auto {
        v.push("auto:on".to_string());
    }
    if let Some(c) = l.colour {
        v.push(format!("colour:{}", hex(c)));
    }
    if l.corners != PLAIN.corners {
        v.push(format!("corners:{}", l.corners));
    }
    if l.spacing != PLAIN.spacing {
        v.push(format!("spacing:{}", l.spacing));
    }
    if l.still {
        v.push("still:on".to_string());
    }
    v.join(";")
}

pub fn read_look(line: &str) -> Look {
    let get = |k: &str| line.split(';').filter_map(|p| p.split_once(':')).find(|p| p.0 == k).map(|p| p.1);
    let pick = |k: &str| get(k).and_then(|n| n.parse::<usize>().ok()).filter(|n| *n < 3).unwrap_or(1);
    Look { auto: get("auto") == Some("on"), colour: get("colour").and_then(from_hex), corners: pick("corners"), spacing: pick("spacing"), still: get("still") == Some("on"), ..PLAIN }
}

pub fn hex(c: Color32) -> String {
    format!("{:02x}{:02x}{:02x}", c.r(), c.g(), c.b())
}

/// `#1f5fbf` or `1f5fbf`.
pub fn from_hex(s: &str) -> Option<Color32> {
    let s = s.trim().trim_start_matches('#');
    let n = u32::from_str_radix(s, 16).ok().filter(|_| s.len() == 6)?;
    Some(Color32::from_rgb((n >> 16) as u8, (n >> 8) as u8, n as u8))
}

/// WCAG contrast of two colours, 1 to 21.
pub fn contrast(a: Color32, b: Color32) -> f32 {
    let l = |c: Color32| {
        let f = |v: u8| {
            let v = f32::from(v) / 255.0;
            if v <= 0.04045 { v / 12.92 } else { ((v + 0.055) / 1.055).powf(2.4) }
        };
        0.2126 * f(c.r()) + 0.7152 * f(c.g()) + 0.0722 * f(c.b())
    };
    let (x, y) = (l(a), l(b));
    (x.max(y) + 0.05) / (x.min(y) + 0.05)
}

fn mix(a: Color32, b: Color32, part: f32) -> Color32 {
    let m = |x: u8, y: u8| (f32::from(x) * (1.0 - part) + f32::from(y) * part).round() as u8;
    Color32::from_rgb(m(a.r(), b.r()), m(a.g(), b.g()), m(a.b(), b.b()))
}

/// Behind the chosen line of a menu or table.
fn selection(c: Color32, t: Theme) -> Color32 {
    mix(if t == Theme::Light { Color32::WHITE } else { Color32::from_rgb(0x24, 0x25, 0x26) }, c, 0.14)
}

/// The colour made darker (light theme) or lighter (dark theme) until it reads as text, on its own tint, and under button words.
fn readable(mut c: Color32, t: Theme) -> Color32 {
    let away = if t == Theme::Light { Color32::BLACK } else { Color32::WHITE };
    while contrast(c, selection(c, t)) < 4.6 || contrast(c, on_accent(t)) < 4.6 {
        c = mix(c, away, 0.06);
    }
    c
}

/// A corner radius as the person likes it.
pub fn r(px: f32) -> f32 {
    px * CORNERS[look().corners].1
}

/// Extra height for a line of a menu or table: less when compact, more when roomy.
pub fn air() -> f32 {
    [-6.0, 0.0, 7.0][look().spacing]
}

/// Light or dark as the computer is, when the person asked for that. Called on every frame: it only acts on a change.
pub fn follow(ctx: &egui::Context) {
    if !look().auto {
        return;
    }
    let want = match ctx.system_theme() {
        Some(egui::Theme::Dark) => Theme::Dark,
        Some(egui::Theme::Light) => Theme::Light,
        None => return,
    };
    if current() != want {
        set(ctx, want);
    }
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

/// The person picked this theme: from here on it no longer follows the computer.
pub fn choose(ctx: &egui::Context, theme: Theme) {
    set_look_quiet(Look { auto: false, ..look() });
    set(ctx, theme);
}

pub fn set(ctx: &egui::Context, theme: Theme) {
    CURRENT.store(ALL.iter().position(|t| *t == theme).unwrap_or(0) as u8, Ordering::Relaxed);
    apply(ctx, theme);
}

/// (page, cards and bars, text, accent, selection, border).
fn palette(t: Theme) -> (Color32, Color32, Color32, Color32, Color32, Color32) {
    let c = |r, g, b| Color32::from_rgb(r, g, b);
    let mut p = match t {
        Theme::Dark => (c(0x18, 0x19, 0x1a), c(0x24, 0x25, 0x26), c(0xe4, 0xe6, 0xeb), c(0x4f, 0xc7, 0x93), c(0x1f, 0x3b, 0x2f), c(0x3a, 0x3b, 0x3c)),
        Theme::Light => (c(0xf5, 0xf6, 0xf8), c(0xff, 0xff, 0xff), c(0x10, 0x11, 0x14), c(0x0b, 0x6b, 0x4a), c(0xda, 0xec, 0xe4), c(0xe4, 0xe6, 0xeb)),
        Theme::Contrast => (c(0, 0, 0), c(0, 0, 0), c(0xff, 0xff, 0xff), c(0x6f, 0xc3, 0xdf), c(0x1b, 0x3a, 0x57), c(0x6f, 0xc3, 0xdf)),
    };
    let l = look();
    if l.colour.is_some() && t != Theme::Contrast {
        p.3 = if t == Theme::Light { l.light } else { l.dark };
        p.4 = selection(p.3, t);
    }
    p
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
    v.window_corner_radius = egui::CornerRadius::same(r(16.0) as u8);
    v.menu_corner_radius = egui::CornerRadius::same(r(12.0) as u8);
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
        w.corner_radius = egui::CornerRadius::same(r(10.0) as u8);
    }
    // both of egui's own: it changes between them by itself when the computer turns light or dark
    ctx.set_visuals_of(egui::Theme::Dark, v.clone());
    ctx.set_visuals_of(egui::Theme::Light, v);
    ctx.all_styles_mut(|s| {
        let (gap, pad, height) = match look().spacing {
            0 => (egui::vec2(6.0, 4.0), egui::vec2(8.0, 3.0), 24.0),
            1 => (egui::vec2(10.0, 8.0), egui::vec2(16.0, 8.0), 36.0),
            _ => (egui::vec2(12.0, 12.0), egui::vec2(18.0, 11.0), 44.0),
        };
        s.spacing.item_spacing = gap;
        s.spacing.button_padding = pad;
        s.spacing.interact_size.y = height;
        s.animation_time = if look().still { 0.0 } else { 0.1 };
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

    #[test]
    fn any_colour_stays_readable_and_the_look_is_kept() {
        let odd = ["ffff00", "ffffff", "000000", "ff0000", "00ff00", "0000ff", "808080"].map(from_hex);
        for c in COLOURS.iter().map(|c| c.1).chain(odd).flatten() {
            for t in [Theme::Light, Theme::Dark] {
                let a = readable(c, t);
                assert!(contrast(a, on_accent(t)) >= 4.5 && contrast(a, selection(a, t)) >= 4.5, "{} {t:?} {}", hex(c), hex(a));
            }
        }
        let l = Look { auto: true, colour: from_hex("#1F5FBF"), corners: 2, spacing: 0, still: true, ..PLAIN };
        // read back without touching the look the other tests draw with
        assert_eq!(read_look("auto:on;colour:1f5fbf;corners:2;spacing:0;still:on"), l);
        assert_eq!(read_look("corners:9;colour:zz;spacing:x"), PLAIN);
        assert_eq!(read_look(""), PLAIN);
    }
}
