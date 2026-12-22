//! The look: line icons drawn by hand, avatars, menu rows, pills, cards and the one blue button.
use crate::theme;
use eframe::egui::{self, Color32, Pos2, Rect, Sense, Stroke, Vec2};

/// Headings and names. Segoe UI Semibold on Windows, the default font elsewhere.
pub fn bold(size: f32) -> egui::FontId {
    egui::FontId::new(size, egui::FontFamily::Name("bold".into()))
}

pub fn regular(size: f32) -> egui::FontId {
    egui::FontId::proportional(size)
}

/// A soft tint of `c` over the current card colour.
pub fn tint(ui: &egui::Ui, c: Color32) -> Color32 {
    let base = ui.visuals().window_fill;
    let m = |x: u8, y: u8| (f32::from(x) * 0.86 + f32::from(y) * 0.14) as u8;
    Color32::from_rgb(m(base.r(), c.r()), m(base.g(), c.g()), m(base.b(), c.b()))
}

pub const BLUE: Color32 = Color32::from_rgb(0x08, 0x66, 0xff);
pub const GREEN: Color32 = Color32::from_rgb(0x1f, 0xa8, 0x55);
pub const ORANGE: Color32 = Color32::from_rgb(0xe8, 0x7a, 0x10);
pub const RED: Color32 = Color32::from_rgb(0xe5, 0x3e, 0x4f);
pub const PURPLE: Color32 = Color32::from_rgb(0x8b, 0x5c, 0xf6);
pub const TEAL: Color32 = Color32::from_rgb(0x0f, 0x9b, 0xa8);
const HUES: [Color32; 6] = [BLUE, GREEN, ORANGE, PURPLE, TEAL, RED];

/// Line icons on a 24 by 24 grid, so that nothing depends on a symbol font.
#[derive(Clone, Copy, PartialEq)]
pub enum Icon {
    Home,
    Chat,
    File,
    People,
    Money,
    Repeat,
    Check,
    Calendar,
    Truck,
    Box,
    Chart,
    Cart,
    Gear,
    Search,
    Bell,
    Shield,
    Link,
    Store,
}

pub fn icon_for(id: &str) -> Icon {
    match id {
        "home" => Icon::Home,
        "inbox" | "channels" | "telegram" | "bot" | "assistant" | "ask" | "feedback" | "ai-setup" => Icon::Chat,
        "tracker" | "supplier-docs" | "templates" | "quote-rules" | "einvoices" | "einvoice-settings" | "paper" | "field-proposals" => Icon::File,
        "customers" | "contacts" | "team" | "invites" | "roles" | "account" | "staff" | "portal" | "branches" => Icon::People,
        "receivables" | "duitnow" | "stripe" | "costs" | "cashflow" | "profit" | "discounts" | "currency" | "price-rules" | "loyalty" => Icon::Money,
        "recurring" | "reorders" | "followups" | "auto-followups" | "automation" | "outdated" => Icon::Repeat,
        "jobs" | "machines" | "approvals" | "readiness" => Icon::Check,
        "capacity" | "track" | "agenda" | "booking" | "permits" => Icon::Calendar,
        "route" => Icon::Truck,
        "stock" | "forecast" | "catalog" | "categories" | "print3d" | "products" => Icon::Box,
        "suppliers" | "buying" | "purchases" | "contracts" | "nudges" | "shop" | "scorecards" => Icon::Cart,
        "search" => Icon::Search,
        "reminders" | "briefing" | "review" | "alerts" | "breaches" | "anomalies" => Icon::Bell,
        "privacy" | "erasure" | "ip-allowlist" | "activity" | "ai-activity" | "licence" => Icon::Shield,
        "api-keys" | "webhooks" | "web-form" | "buyer-link" | "status" | "usage" => Icon::Link,
        "settings" => Icon::Store,
        _ => Icon::Chart,
    }
}

pub fn draw(p: &egui::Painter, rect: Rect, icon: Icon, color: Color32) {
    let k = rect.width() / 24.0;
    let at = |x: f32, y: f32| Pos2::new(rect.left() + x * k, rect.top() + y * k);
    let s = Stroke::new((1.9 * k).max(1.3), color);
    let line = |pts: &[(f32, f32)]| {
        p.add(egui::Shape::line(pts.iter().map(|q| at(q.0, q.1)).collect(), s));
    };
    let ring = |x: f32, y: f32, r: f32| {
        p.circle_stroke(at(x, y), r * k, s);
    };
    let frame = |x: f32, y: f32, w: f32, h: f32| {
        p.rect_stroke(Rect::from_min_size(at(x, y), Vec2::new(w, h) * k), 2.5 * k, s, egui::StrokeKind::Middle);
    };
    match icon {
        Icon::Home => {
            line(&[(3., 11.), (12., 3.5), (21., 11.)]);
            line(&[(5.5, 9.5), (5.5, 20.), (18.5, 20.), (18.5, 9.5)]);
        }
        Icon::Chat => {
            frame(3., 4., 18., 13.);
            line(&[(8., 17.), (6., 21.), (12., 17.)]);
        }
        Icon::File => {
            line(&[(6., 3.), (14., 3.), (19., 8.), (19., 21.), (6., 21.), (6., 3.)]);
            line(&[(9., 12.), (16., 12.)]);
            line(&[(9., 16.), (16., 16.)]);
        }
        Icon::People => {
            ring(9., 8., 3.5);
            line(&[(2.5, 20.), (4., 15.), (9., 13.5), (14., 15.), (15.5, 20.)]);
            ring(17., 9., 2.5);
            line(&[(18., 14.), (21., 16.), (21.5, 19.)]);
        }
        Icon::Money => {
            frame(2.5, 6., 19., 12.);
            ring(12., 12., 2.8);
        }
        Icon::Repeat => {
            line(&[(4., 11.), (4., 7.), (19., 7.)]);
            line(&[(16., 3.5), (19.5, 7.), (16., 10.5)]);
            line(&[(20., 13.), (20., 17.), (5., 17.)]);
            line(&[(8., 13.5), (4.5, 17.), (8., 20.5)]);
        }
        Icon::Check => {
            frame(4., 4., 16., 16.);
            line(&[(8., 12.), (11., 15.), (16., 9.)]);
        }
        Icon::Calendar => {
            frame(3.5, 5., 17., 16.);
            line(&[(3.5, 10.), (20.5, 10.)]);
            line(&[(8., 3.), (8., 6.)]);
            line(&[(16., 3.), (16., 6.)]);
        }
        Icon::Truck => {
            frame(2., 6., 12., 10.);
            line(&[(14., 9.), (18., 9.), (21.5, 13.), (21.5, 16.), (14., 16.)]);
            ring(7., 18., 2.);
            ring(17., 18., 2.);
        }
        Icon::Box => {
            line(&[(12., 3.), (20., 7.), (20., 17.), (12., 21.), (4., 17.), (4., 7.), (12., 3.)]);
            line(&[(4., 7.), (12., 11.), (20., 7.)]);
            line(&[(12., 11.), (12., 21.)]);
        }
        Icon::Chart => {
            line(&[(3.5, 3.5), (3.5, 20.5), (20.5, 20.5)]);
            line(&[(7.5, 16.), (11.5, 11.), (14.5, 14.), (20., 7.)]);
        }
        Icon::Cart => {
            line(&[(2.5, 4.), (5.5, 4.), (8., 15.5), (19., 15.5), (21., 8.), (6.4, 8.)]);
            ring(9.5, 19.5, 1.4);
            ring(17.5, 19.5, 1.4);
        }
        Icon::Gear => {
            ring(12., 12., 3.);
            ring(12., 12., 6.4);
            for i in 0..8 {
                let (y, x) = (i as f32 * std::f32::consts::FRAC_PI_4).sin_cos();
                line(&[(12. + 6.4 * x, 12. + 6.4 * y), (12. + 9.2 * x, 12. + 9.2 * y)]);
            }
        }
        Icon::Search => {
            ring(10.5, 10.5, 6.5);
            line(&[(15.5, 15.5), (21., 21.)]);
        }
        Icon::Bell => {
            line(&[(4.5, 17.), (6.5, 14.5), (6.5, 9.5), (9., 5.5), (12., 4.5), (15., 5.5), (17.5, 9.5), (17.5, 14.5), (19.5, 17.), (4.5, 17.)]);
            line(&[(10., 20.), (14., 20.)]);
        }
        Icon::Shield => line(&[(12., 3.), (20., 6.), (19., 14.), (12., 21.), (5., 14.), (4., 6.), (12., 3.)]),
        Icon::Link => {
            ring(7.5, 16.5, 4.);
            ring(16.5, 7.5, 4.);
            line(&[(10.5, 13.5), (13.5, 10.5)]);
        }
        Icon::Store => {
            line(&[(3., 9.), (5., 4.), (19., 4.), (21., 9.), (3., 9.)]);
            line(&[(5., 9.), (5., 20.), (19., 20.), (19., 9.)]);
            line(&[(10., 20.), (10., 14.), (14., 14.), (14., 20.)]);
        }
    }
}

/// An icon on a round badge.
fn badge(p: &egui::Painter, center: Pos2, r: f32, icon: Icon, fill: Color32, ink: Color32) {
    p.circle_filled(center, r, fill);
    draw(p, Rect::from_center_size(center, Vec2::splat(r * 1.15)), icon, ink);
}

/// One line of text, vertically centred on `pos`, that stops with an ellipsis at `width`.
pub fn clipped(p: &egui::Painter, pos: Pos2, width: f32, text: &str, font: egui::FontId, color: Color32) {
    let mut job = egui::text::LayoutJob::simple_singleline(text.to_owned(), font, color);
    job.wrap = egui::text::TextWrapping::truncate_at_width(width.max(8.0));
    let g = p.layout_job(job);
    p.galley(Pos2::new(pos.x, pos.y - g.size().y / 2.0), g, color);
}

/// Gives a hand-drawn control its name for screen readers, and the hand cursor.
fn button(r: egui::Response, text: &str) -> egui::Response {
    r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, text));
    r.on_hover_cursor(egui::CursorIcon::PointingHand)
}

/// One line of the left menu: a round icon and a name; the current one is tinted.
pub fn nav(ui: &mut egui::Ui, icon: Icon, text: &str, selected: bool) -> egui::Response {
    let width = ui.available_width();
    let font = if selected { bold(15.0) } else { regular(15.0) };
    let label = ui.painter().layout(text.to_owned(), font, ui.visuals().text_color(), width - 58.0);
    let (rect, r) = ui.allocate_exact_size(Vec2::new(width, (label.size().y + 16.0).max(44.0)), Sense::click());
    let r = button(r, text);
    let accent = theme::accent(theme::current());
    let fill = if selected {
        tint(ui, accent)
    } else if r.hovered() {
        ui.visuals().widgets.inactive.weak_bg_fill
    } else {
        Color32::TRANSPARENT
    };
    ui.painter().rect_filled(rect, 10.0, fill);
    let (circle, ink) = if selected { (accent, Color32::WHITE) } else { (ui.visuals().widgets.inactive.weak_bg_fill, ui.visuals().text_color()) };
    badge(ui.painter(), rect.left_center() + Vec2::new(24.0, 0.0), 16.0, icon, circle, ink);
    ui.painter().galley(rect.left_center() + Vec2::new(50.0, -label.size().y / 2.0), label, ui.visuals().text_color());
    r
}

/// A round icon button, as in the top bar.
pub fn round_button(ui: &mut egui::Ui, icon: Icon, tip: &str) -> bool {
    let (rect, r) = ui.allocate_exact_size(Vec2::splat(38.0), Sense::click());
    let r = button(r, tip);
    let fill = if r.hovered() { ui.visuals().widgets.hovered.weak_bg_fill } else { ui.visuals().widgets.inactive.weak_bg_fill };
    badge(ui.painter(), rect.center(), 19.0, icon, fill, ui.visuals().text_color());
    r.on_hover_text(tip).clicked()
}

/// The search-field look-alike that opens the screen finder.
pub fn search_pill(ui: &mut egui::Ui, text: &str, width: f32) -> bool {
    let (rect, r) = ui.allocate_exact_size(Vec2::new(width, 38.0), Sense::click());
    let r = button(r, text);
    ui.painter().rect_filled(rect, 19.0, ui.visuals().widgets.inactive.weak_bg_fill);
    let ink = ui.visuals().weak_text_color();
    draw(ui.painter(), Rect::from_center_size(rect.left_center() + Vec2::new(22.0, 0.0), Vec2::splat(17.0)), Icon::Search, ink);
    clipped(ui.painter(), rect.left_center() + Vec2::new(40.0, 0.0), width - 52.0, text, regular(14.5), ink);
    r.clicked()
}

/// A clickable card: coloured icon, title, one line about it.
pub fn tile(ui: &mut egui::Ui, icon: Icon, hue: Color32, title: &str, about: &str, size: Vec2) -> bool {
    let room = size.x - 82.0;
    let weak = ui.visuals().weak_text_color();
    let head = ui.painter().layout(title.to_owned(), bold(16.0), ui.visuals().text_color(), room);
    let body = ui.painter().layout(about.to_owned(), regular(12.5), weak, room);
    let text = head.size().y + 2.0 + body.size().y;
    let (rect, r) = ui.allocate_exact_size(Vec2::new(size.x, size.y.max(text + 24.0)), Sense::click());
    let r = button(r, title);
    if ui.is_rect_visible(rect) {
        let v = ui.visuals();
        let line = if r.hovered() { hue } else { v.widgets.noninteractive.bg_stroke.color };
        let lifted = if r.hovered() { rect.translate(Vec2::new(0.0, -2.0)) } else { rect };
        let (blur, alpha) = if r.hovered() { (16, 34) } else { (8, 14) };
        let shadow = egui::Shadow { offset: [0, 3], blur, spread: 0, color: Color32::from_black_alpha(alpha) };
        ui.painter().add(shadow.as_shape(lifted, 14));
        ui.painter().rect(lifted, 14.0, v.window_fill, Stroke::new(1.0, line), egui::StrokeKind::Inside);
        badge(ui.painter(), lifted.left_center() + Vec2::new(36.0, 0.0), 22.0, icon, tint(ui, hue), hue);
        // title and explanation centred together
        let at = Pos2::new(lifted.left() + 70.0, lifted.center().y - text / 2.0);
        let below = at + Vec2::new(0.0, head.size().y + 2.0);
        let ink = ui.visuals().text_color();
        ui.painter().galley(at, head, ink);
        ui.painter().galley(below, body, weak);
    }
    r.on_hover_text(about).clicked()
}

/// A coloured circle with the initials of a name, the same colour every time.
pub fn avatar(p: &egui::Painter, center: Pos2, r: f32, name: &str) {
    let initials = name.split_whitespace().filter_map(|w| w.chars().find(|c| c.is_alphanumeric())).take(2).collect::<String>().to_uppercase();
    let hue = HUES[name.bytes().map(usize::from).sum::<usize>() % HUES.len()];
    p.circle_filled(center, r, hue);
    p.text(center, egui::Align2::CENTER_CENTER, initials, bold(r * 0.85), Color32::WHITE);
}

/// Colour of a status word as the server sends it.
pub fn status_hue(raw: &str) -> Color32 {
    match raw {
        "approved" | "done" | "paid" | "accepted" | "active" | "sent" | "delivered" | "won" | "ok" => GREEN,
        "draft" | "todo" | "parsed" | "new" | "waiting" | "pending" => ORANGE,
        "overdue" | "rejected" | "failed" | "lost" | "cancelled" | "expired" => RED,
        _ => BLUE,
    }
}

/// Rounded box around a block of content.
pub fn card<R>(ui: &mut egui::Ui, add: impl FnOnce(&mut egui::Ui) -> R) -> R {
    egui::Frame::new()
        .fill(ui.visuals().window_fill)
        .stroke(ui.visuals().widgets.noninteractive.bg_stroke)
        .corner_radius(14)
        .inner_margin(egui::Margin::same(14))
        .show(ui, add)
        .inner
}

/// The one blue button of a screen or form.
pub fn primary(text: &str) -> egui::Button<'static> {
    egui::Button::new(egui::RichText::new(text).font(bold(15.5)).color(Color32::WHITE))
        .fill(theme::accent(theme::current()))
        .stroke(Stroke::NONE)
        .min_size(Vec2::new(110.0, 38.0))
}

/// The top of every screen: its picture, name and one line about it.
pub fn header(ui: &mut egui::Ui, icon: Icon, title: &str, about: Option<&str>, id: &str) {
    ui.horizontal(|ui| {
        let (rect, _) = ui.allocate_exact_size(Vec2::splat(48.0), Sense::hover());
        let blue = theme::accent(theme::current());
        badge(ui.painter(), rect.center(), 24.0, icon, tint(ui, blue), blue);
        ui.vertical(|ui| {
            ui.spacing_mut().item_spacing.y = 0.0;
            ui.heading(title);
            if let Some(a) = about {
                ui.weak(a);
            }
        });
        crate::pins::star(ui, id, title);
    });
    ui.add_space(6.0);
}

/// What a list looks like when there is nothing in it.
pub fn empty(ui: &mut egui::Ui, icon: Icon, title: &str, about: &str) {
    card(ui, |ui| {
        ui.set_width(ui.available_width());
        ui.vertical_centered(|ui| {
            ui.add_space(28.0);
            let (rect, _) = ui.allocate_exact_size(Vec2::splat(64.0), Sense::hover());
            badge(ui.painter(), rect.center(), 32.0, icon, ui.visuals().faint_bg_color, ui.visuals().weak_text_color());
            ui.label(egui::RichText::new(title).font(bold(17.0)));
            ui.weak(about);
            ui.add_space(28.0);
        });
    });
}

/// A coloured strip for something the person should know.
pub fn banner(ui: &mut egui::Ui, hue: Color32, text: &str) {
    let fill = tint(ui, hue);
    egui::Frame::new().fill(fill).corner_radius(10).inner_margin(egui::Margin::symmetric(14, 10)).show(ui, |ui| {
        ui.set_width(ui.available_width());
        ui.horizontal(|ui| {
            let (dot, _) = ui.allocate_exact_size(Vec2::splat(10.0), Sense::hover());
            ui.painter().circle_filled(dot.center(), 5.0, hue);
            ui.add(egui::Label::new(text).wrap());
        });
    });
}

/// What to say for each kind of trouble: (heading, what happened and what to do).
pub fn trouble_words(t: crate::api::Trouble) -> (&'static str, &'static str) {
    use crate::api::Trouble::{ServerError, Unavailable, Unreachable};
    use crate::i18n::t as tr;
    match t {
        Unreachable => (
            tr(("Cannot reach LARIS", "Tidak dapat sambung ke LARIS")),
            tr(("Your computer got no answer from the server. Check your internet connection. If other websites work, the LARIS server may be off or restarting: try again in a minute. If you changed the server address, check it under Advanced on the sign-in screen.",
                "Komputer anda tidak mendapat jawapan daripada pelayan. Semak sambungan internet anda. Jika laman lain berfungsi, pelayan LARIS mungkin dimatikan atau sedang dimulakan semula: cuba lagi sebentar lagi. Jika anda menukar alamat pelayan, semaknya di bawah Lanjutan pada skrin log masuk.")),
        ),
        Unavailable => (
            tr(("LARIS is running but cannot do this right now", "LARIS berjalan tetapi tidak dapat melakukannya sekarang")),
            tr(("The server says a part it needs, such as the database, is not available. Your data is not lost. Try again in a minute.",
                "Pelayan memaklumkan satu bahagian yang diperlukan, seperti pangkalan data, tidak tersedia. Data anda tidak hilang. Cuba lagi sebentar lagi.")),
        ),
        ServerError => (
            tr(("Something went wrong on our side", "Berlaku masalah di pihak kami")),
            tr(("The server hit an error. Try again. If it keeps happening, tell us the reference below.", "Pelayan menghadapi ralat. Cuba lagi. Jika berterusan, beritahu kami rujukan di bawah.")),
        ),
    }
}

/// A whole-panel explanation for a screen that could not load. True when "Try again" is pressed.
pub fn trouble_card(ui: &mut egui::Ui, trouble: crate::api::Trouble, reference: &str) -> bool {
    let (head, body) = trouble_words(trouble);
    let mut retry = false;
    card(ui, |ui| {
        ui.set_width(ui.available_width());
        ui.vertical_centered(|ui| {
            ui.add_space(22.0);
            ui.label(egui::RichText::new(head).font(bold(20.0)));
            ui.add_space(6.0);
            ui.add(egui::Label::new(body).wrap());
            if !reference.is_empty() {
                ui.add_space(4.0);
                ui.weak(format!("{} {reference}", crate::i18n::t(("Reference:", "Rujukan:"))));
            }
            ui.add_space(12.0);
            retry = ui.add(primary(crate::i18n::t(("Try again", "Cuba lagi")))).clicked();
            ui.add_space(22.0);
        });
    });
    retry
}

/// One large figure with its name. A sentence is shown as a note across the page instead.
pub fn stat(ui: &mut egui::Ui, name: &str, figure: &str) {
    let note = figure.chars().count() > 18;
    card(ui, |ui| {
        ui.vertical(|ui| {
            ui.set_width(if note { ui.available_width().min(820.0) } else { 180.0 });
            ui.weak(name);
            let text = egui::RichText::new(figure).font(if note { regular(15.0) } else { bold(24.0) });
            ui.add(egui::Label::new(text).wrap());
        });
    });
}

/// A small coloured tag inside a layout.
pub fn chip(ui: &mut egui::Ui, text: &str, hue: Color32) {
    let fill = tint(ui, hue);
    egui::Frame::new().fill(fill).corner_radius(11).inner_margin(egui::Margin::symmetric(9, 2)).show(ui, |ui| {
        ui.label(egui::RichText::new(text).font(bold(12.5)).color(hue));
    });
}

/// Cards of one width side by side, moving to a new row when the window has no room.
pub fn rows<T>(ui: &mut egui::Ui, items: &[T], width: f32, mut each: impl FnMut(&mut egui::Ui, &T)) {
    // the card's own padding and the gap to the next one
    let fit = ((ui.available_width() / (width + 44.0)).floor() as usize).max(1);
    for line in items.chunks(fit) {
        ui.horizontal_top(|ui| {
            ui.spacing_mut().item_spacing.x = 12.0;
            line.iter().for_each(|x| each(ui, x));
        });
    }
}

/// Figures side by side, then any sentences as notes across the page.
pub fn stats(ui: &mut egui::Ui, all: &[(String, String)]) {
    let (notes, figures): (Vec<_>, Vec<_>) = all.iter().partition(|x| x.1.chars().count() > 18);
    rows(ui, &figures, 180.0, |ui, x| stat(ui, &x.0, &x.1));
    notes.iter().for_each(|x| stat(ui, &x.0, &x.1));
}
