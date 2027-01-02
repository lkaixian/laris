//! The look: line icons drawn by hand, avatars, menu rows, pills, cards and the one filled button.
use crate::theme;
use eframe::egui::{self, Color32, Pos2, Rect, Sense, Stroke, Vec2};

/// Headings and names. Segoe UI Semibold on Windows, the default font elsewhere.
pub fn bold(size: f32) -> egui::FontId {
    egui::FontId::new(size, egui::FontFamily::Name("bold".into()))
}

pub fn regular(size: f32) -> egui::FontId {
    egui::FontId::proportional(size)
}

// What a colour means, never decoration. These are the light theme's values; `shade` gives the one for the current theme.
// Each is readable (4.5 to 1 or better) as small text on the page, on a card and on its own tint.
pub const GREEN: Color32 = Color32::from_rgb(0x14, 0x71, 0x3f);
pub const ORANGE: Color32 = Color32::from_rgb(0x8f, 0x4a, 0x00);
pub const RED: Color32 = Color32::from_rgb(0xb4, 0x23, 0x2f);
pub const SLATE: Color32 = Color32::from_rgb(0x3d, 0x4a, 0x57);
/// The edge of a box to type in (3 to 1 against the card, so the box can be seen).
pub const LINE: Color32 = Color32::from_rgb(0x85, 0x8b, 0x94);

pub fn shade_for(t: theme::Theme, c: Color32) -> Color32 {
    match c {
        _ if t == theme::Theme::Light => c,
        GREEN => Color32::from_rgb(0x5f, 0xcf, 0x8e),
        ORANGE => Color32::from_rgb(0xf0, 0xa4, 0x4b),
        RED => Color32::from_rgb(0xff, 0x8a, 0x8f),
        SLATE => Color32::from_rgb(0xb9, 0xc4, 0xcf),
        c => c,
    }
}

pub fn shade(c: Color32) -> Color32 {
    shade_for(theme::current(), c)
}

/// The one brand colour.
pub fn accent() -> Color32 {
    theme::accent(theme::current())
}

/// A soft tint of `c` over the current card colour.
pub fn tint(c: Color32) -> Color32 {
    let (base, c) = (theme::sidebar_fill(theme::current()), shade(c));
    let m = |x: u8, y: u8| (f32::from(x) * 0.86 + f32::from(y) * 0.14) as u8;
    Color32::from_rgb(m(base.r(), c.r()), m(base.g(), c.g()), m(base.b(), c.b()))
}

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
    Plus,
    Cross,
    Refresh,
}

pub fn icon_for(id: &str) -> Icon {
    match id {
        "home" => Icon::Home,
        "inbox" | "channels" | "telegram" | "bot" | "assistant" | "ask" | "feedback" | "ai-setup" => Icon::Chat,
        "tracker" | "supplier-docs" | "templates" | "quote-rules" | "numbers" | "einvoices" | "einvoice-settings" | "paper" | "field-proposals" => Icon::File,
        "customers" | "contacts" | "team" | "invites" | "roles" | "account" | "staff" | "portal" | "branches" => Icon::People,
        "receivables" | "payables" | "bukku" | "claims" | "duitnow" | "billplz" | "costs" | "cashflow" | "profit" | "discounts" | "currency" | "plans" | "bills" | "price-rules" | "loyalty" => Icon::Money,
        "recurring" | "reorders" | "followups" | "auto-followups" | "automation" | "outdated" => Icon::Repeat,
        "jobs" | "machines" | "approvals" | "readiness" | "sectors" | "target-sectors" => Icon::Check,
        "capacity" | "track" | "agenda" | "booking" | "permits" => Icon::Calendar,
        "route" => Icon::Truck,
        "stock" | "forecast" | "catalog" | "catalog-products" | "categories" | "print3d" | "products" => Icon::Box,
        "suppliers" | "buying" | "purchases" | "contracts" | "nudges" | "shop" | "scorecards" => Icon::Cart,
        "search" => Icon::Search,
        "reminders" | "briefing" | "review" | "alerts" | "breaches" | "anomalies" => Icon::Bell,
        "privacy" | "erasure" | "ip-allowlist" | "two-step" | "known-devices" | "activity" | "ai-activity" | "licence" => Icon::Shield,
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
        Icon::Refresh => {
            let arc = |from: f32| (0..=10).map(|i| (from + i as f32 * 0.26).sin_cos()).map(|(y, x)| (12. + 7.5 * x, 12. + 7.5 * y)).collect::<Vec<_>>();
            line(&arc(0.35));
            line(&arc(3.49));
            line(&[(20., 4.5), (19., 9.4), (14.4, 8.4)]);
            line(&[(4., 19.5), (5., 14.6), (9.6, 15.6)]);
        }
        Icon::Cross => {
            line(&[(6., 6.), (18., 18.)]);
            line(&[(18., 6.), (6., 18.)]);
        }
        Icon::Plus => {
            line(&[(12., 5.), (12., 19.)]);
            line(&[(5., 12.), (19., 12.)]);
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

/// One line of the left menu: an icon and a name; the current one is tinted. `open` draws the arrow of a group.
pub fn nav(ui: &mut egui::Ui, icon: Icon, text: &str, selected: bool, open: Option<bool>) -> egui::Response {
    let width = ui.available_width();
    let font = if selected { bold(14.5) } else { regular(14.5) };
    let label = ui.painter().layout(text.to_owned(), font, ui.visuals().text_color(), width - if open.is_some() { 66.0 } else { 46.0 });
    let (rect, r) = ui.allocate_exact_size(Vec2::new(width, (label.size().y + 12.0 + theme::air()).max(33.0 + theme::air())), Sense::click());
    let r = button(r, text);
    let fill = if selected {
        tint(accent())
    } else if r.hovered() {
        ui.visuals().widgets.inactive.weak_bg_fill
    } else {
        Color32::TRANSPARENT
    };
    ui.painter().rect_filled(rect, theme::r(8.0), fill);
    focus_ring(ui, &r, theme::r(8.0));
    let ink = if selected { accent() } else { ui.visuals().weak_text_color() };
    draw(ui.painter(), Rect::from_center_size(rect.left_center() + Vec2::new(20.0, 0.0), Vec2::splat(18.0)), icon, ink);
    ui.painter().galley(rect.left_center() + Vec2::new(40.0, -label.size().y / 2.0), label, ui.visuals().text_color());
    if let Some(open) = open {
        let c = rect.right_center() - Vec2::new(16.0, 0.0);
        let p = if open { [(-4., -2.), (0., 2.), (4., -2.)] } else { [(-2., -4.), (2., 0.), (-2., 4.)] };
        ui.painter().add(egui::Shape::line(p.iter().map(|q| c + Vec2::new(q.0, q.1)).collect(), Stroke::new(1.6, ui.visuals().weak_text_color())));
    }
    r
}

/// The outline of a hand-drawn control reached with Tab.
fn focus_ring(ui: &egui::Ui, r: &egui::Response, radius: f32) {
    if r.has_focus() {
        ui.painter().rect_stroke(r.rect, radius, Stroke::new(2.0, accent()), egui::StrokeKind::Inside);
    }
}

/// A round icon button, as in the top bar.
pub fn round_button(ui: &mut egui::Ui, icon: Icon, tip: &str) -> bool {
    let (rect, r) = ui.allocate_exact_size(Vec2::splat(38.0), Sense::click());
    let r = button(r, tip);
    let fill = if r.hovered() { ui.visuals().widgets.hovered.weak_bg_fill } else { ui.visuals().widgets.inactive.weak_bg_fill };
    badge(ui.painter(), rect.center(), 19.0, icon, fill, ui.visuals().text_color());
    r.on_hover_text(tip).clicked()
}

/// A small square button with only a picture; `tip` is its name.
pub fn icon_button(ui: &mut egui::Ui, icon: Icon, tip: &str) -> egui::Response {
    let (rect, r) = ui.allocate_exact_size(Vec2::splat(36.0), Sense::click());
    let r = button(r, tip);
    if r.hovered() {
        ui.painter().rect_filled(rect, theme::r(8.0), ui.visuals().widgets.hovered.weak_bg_fill);
    }
    focus_ring(ui, &r, theme::r(8.0));
    draw(ui.painter(), Rect::from_center_size(rect.center(), Vec2::splat(18.0)), icon, ui.visuals().weak_text_color());
    r.on_hover_text(tip)
}

/// The search-field look-alike that opens the screen finder.
pub fn search_pill(ui: &mut egui::Ui, text: &str, width: f32) -> bool {
    let (rect, r) = ui.allocate_exact_size(Vec2::new(width, 38.0), Sense::click());
    let r = button(r, text);
    ui.painter().rect_filled(rect, theme::r(19.0).min(19.0), ui.visuals().widgets.inactive.weak_bg_fill);
    let ink = ui.visuals().weak_text_color();
    draw(ui.painter(), Rect::from_center_size(rect.left_center() + Vec2::new(22.0, 0.0), Vec2::splat(17.0)), Icon::Search, ink);
    clipped(ui.painter(), rect.left_center() + Vec2::new(40.0, 0.0), width - 52.0, text, regular(14.5), ink);
    r.clicked()
}

/// A clickable card: icon, title, one line about it. Flat, with one colour: a page of them must stay quiet.
pub fn tile(ui: &mut egui::Ui, icon: Icon, title: &str, about: &str, size: Vec2) -> bool {
    let room = size.x - 68.0;
    let weak = ui.visuals().weak_text_color();
    let ink = ui.visuals().text_color();
    let head = ui.painter().layout(title.to_owned(), bold(15.0), ink, room);
    let body = ui.painter().layout(about.to_owned(), regular(13.0), weak, room);
    let text = head.size().y + 2.0 + body.size().y;
    let (rect, r) = ui.allocate_exact_size(Vec2::new(size.x, size.y.max(text + 24.0)), Sense::click());
    let r = button(r, title);
    if ui.is_rect_visible(rect) {
        let v = ui.visuals();
        let line = if r.hovered() { accent() } else { v.widgets.noninteractive.bg_stroke.color };
        ui.painter().rect(rect, 10.0, v.window_fill, Stroke::new(1.0, line), egui::StrokeKind::Inside);
        focus_ring(ui, &r, theme::r(10.0));
        let at = Pos2::new(rect.left() + 54.0, rect.center().y - text / 2.0);
        draw(ui.painter(), Rect::from_center_size(Pos2::new(rect.left() + 28.0, rect.center().y), Vec2::splat(22.0)), icon, accent());
        let below = at + Vec2::new(0.0, head.size().y + 2.0);
        ui.painter().galley(at, head, ink);
        ui.painter().galley(below, body, weak);
    }
    r.clicked()
}

/// A quiet circle with the initials of a name.
pub fn avatar(p: &egui::Painter, center: Pos2, r: f32, name: &str) {
    let initials = name.split_whitespace().filter_map(|w| w.chars().find(|c| c.is_alphanumeric())).take(2).collect::<String>().to_uppercase();
    p.circle_filled(center, r, tint(accent()));
    p.text(center, egui::Align2::CENTER_CENTER, initials, bold(r * 0.8), accent());
}

/// Colour of a status word as the server sends it.
pub fn status_hue(raw: &str) -> Color32 {
    shade(match raw {
        "approved" | "done" | "paid" | "accepted" | "active" | "delivered" | "won" | "ok" => GREEN,
        "waiting" | "pending" | "due" | "reviewed" => ORANGE,
        "overdue" | "rejected" | "failed" | "lost" | "cancelled" | "expired" => RED,
        _ => SLATE,
    })
}

/// Rounded box around a block of content.
pub fn card<R>(ui: &mut egui::Ui, add: impl FnOnce(&mut egui::Ui) -> R) -> R {
    egui::Frame::new()
        .fill(ui.visuals().window_fill)
        .stroke(ui.visuals().widgets.noninteractive.bg_stroke)
        .corner_radius(theme::r(14.0))
        .inner_margin(egui::Margin::same(14))
        .show(ui, add)
        .inner
}

/// Text boxes with a white inside and a line around them, from here on in this `ui`.
pub fn outlined(ui: &mut egui::Ui) {
    let v = ui.visuals_mut();
    v.extreme_bg_color = v.window_fill;
    v.widgets.inactive.bg_stroke = Stroke::new(1.0, shade(LINE));
}

/// A tick box whose empty box can be seen on every background.
pub fn check(ui: &mut egui::Ui, on: &mut bool, text: impl Into<egui::WidgetText>) -> egui::Response {
    let text = text.into();
    ui.scope(|ui| {
        outlined(ui);
        ui.visuals_mut().widgets.inactive.bg_fill = ui.visuals().window_fill;
        ui.checkbox(on, text)
    })
    .inner
}

/// The one filled button of a screen or form.
pub fn primary(text: &str) -> egui::Button<'static> {
    egui::Button::new(egui::RichText::new(text).font(bold(15.0)).color(theme::on_accent(theme::current())))
        .fill(accent())
        .stroke(Stroke::NONE)
        .min_size(Vec2::new(84.0, 36.0))
}

/// The top of every screen: its name with how many there are, one line about it, and Refresh at the right. True when that is pressed.
pub fn header(ui: &mut egui::Ui, title: &str, count: Option<usize>, about: Option<&str>, id: &str) -> bool {
    let mut refresh = false;
    ui.horizontal(|ui| {
        ui.vertical(|ui| {
            ui.set_width((ui.available_width() - 46.0).max(80.0));
            ui.spacing_mut().item_spacing.y = 0.0;
            ui.horizontal(|ui| {
                ui.label(egui::RichText::new(title).font(bold(24.0)));
                if let Some(n) = count {
                    ui.label(egui::RichText::new(n.to_string()).font(regular(18.0)).color(ui.visuals().weak_text_color()));
                }
                crate::pins::star(ui, id, title);
            });
            if let Some(a) = about {
                ui.add(egui::Label::new(egui::RichText::new(a).color(ui.visuals().weak_text_color())).wrap());
            }
        });
        refresh = icon_button(ui, Icon::Refresh, crate::i18n::t(("Refresh", "Muat semula"))).clicked();
    });
    ui.add_space(4.0);
    refresh
}

/// A button that opens a list of choices, with a small arrow.
pub fn menu(ui: &mut egui::Ui, text: &str, add: impl FnOnce(&mut egui::Ui)) {
    menu_for(ui, text, egui::PopupCloseBehavior::CloseOnClick, add);
}

/// The same, but it stays open while boxes in it are ticked.
pub fn menu_of_ticks(ui: &mut egui::Ui, text: &str, add: impl FnOnce(&mut egui::Ui)) {
    menu_for(ui, text, egui::PopupCloseBehavior::CloseOnClickOutside, add);
}

fn menu_for(ui: &mut egui::Ui, text: &str, close: egui::PopupCloseBehavior, add: impl FnOnce(&mut egui::Ui)) {
    let config = egui::containers::menu::MenuConfig::new().close_behavior(close);
    let (r, _) = egui::containers::menu::MenuButton::new(format!("{text}     ")).config(config).ui(ui, |ui| {
        ui.set_min_width(210.0);
        ui.spacing_mut().item_spacing.y = 2.0;
        egui::ScrollArea::vertical().max_height(ui.ctx().content_rect().height() * 0.7).show(ui, add);
    });
    let c = r.rect.right_center() - Vec2::new(18.0, 0.0);
    ui.painter().add(egui::Shape::line([(-4., -2.), (0., 2.), (4., -2.)].iter().map(|q| c + Vec2::new(q.0, q.1)).collect(), Stroke::new(1.6, ui.visuals().weak_text_color())));
}

/// The name of a block of content.
pub fn section(ui: &mut egui::Ui, text: &str) {
    ui.label(egui::RichText::new(text).font(bold(16.0)));
}

/// "3  Jobs due today  >": a number, what it counts, and the whole line opens the list. Late ones are red.
pub fn count_row(ui: &mut egui::Ui, n: u64, late: bool, text: &str, line: bool) -> bool {
    let (rect, r) = ui.allocate_exact_size(Vec2::new(ui.available_width(), 42.0), Sense::click());
    let r = button(r, &format!("{n} {text}"));
    if line {
        ui.painter().hline(rect.x_range(), rect.top(), ui.visuals().widgets.noninteractive.bg_stroke);
    }
    if r.hovered() {
        ui.painter().rect_filled(rect, theme::r(8.0), ui.visuals().faint_bg_color);
    }
    focus_ring(ui, &r, theme::r(8.0));
    let (ink, weak) = (ui.visuals().text_color(), ui.visuals().weak_text_color());
    let number = if late { shade(RED) } else if n == 0 { weak } else { ink };
    ui.painter().text(rect.left_center() + Vec2::new(44.0, 0.0), egui::Align2::RIGHT_CENTER, n.to_string(), bold(18.0), number);
    clipped(ui.painter(), rect.left_center() + Vec2::new(60.0, 0.0), rect.width() - 96.0, text, regular(15.0), ink);
    let c = rect.right_center() - Vec2::new(16.0, 0.0);
    ui.painter().add(egui::Shape::line([(-2., -4.), (2., 0.), (-2., 4.)].iter().map(|q| c + Vec2::new(q.0, q.1)).collect(), Stroke::new(1.6, weak)));
    r.clicked()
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
    let (fill, hue) = (tint(hue), shade(hue));
    egui::Frame::new().fill(fill).corner_radius(theme::r(10.0)).inner_margin(egui::Margin::symmetric(14, 10)).show(ui, |ui| {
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
    // a short column reads better than one long line
    let side = ((ui.available_width() - 560.0) / 2.0).max(0.0);
    egui::Frame::new().outer_margin(egui::Margin::symmetric(side.min(120.0) as i8, 0)).show(ui, |ui| card(ui, |ui| {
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
    }));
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
pub fn chip(ui: &mut egui::Ui, text: &str, hue: Color32) -> egui::Response {
    let pad = Vec2::new(9.0, 3.0);
    // measured first, so that in a wrapped row it moves to the next line whole instead of breaking letter by letter
    let room = if ui.layout().main_wrap() { ui.max_rect().width() } else { ui.available_width() };
    let words = ui.painter().layout(text.to_string(), bold(12.5), shade(hue), (room - pad.x * 2.0).max(40.0));
    let (rect, r) = ui.allocate_exact_size(words.size() + pad * 2.0, Sense::hover());
    ui.painter().rect_filled(rect, theme::r(11.0).min(11.0), tint(hue));
    ui.painter().galley(rect.min + pad, words, shade(hue));
    r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Label, true, text));
    r
}

/// The badge colours of web/src/PlanBadge.tsx. None: a newer server knows more of them.
fn badge_color(color: &str) -> Option<Color32> {
    let [r, g, b] = match color {
        "gray" => [0x5f, 0x67, 0x73],
        "yellow" => [0xfa, 0xcc, 0x15],
        "red" => [0xb9, 0x1c, 0x1c],
        "purple" => [0x6d, 0x28, 0xd9],
        "blue" => [0x1d, 0x4e, 0xd8],
        "green" => [0x16, 0x65, 0x34],
        "orange" => [0xb2, 0x3a, 0x0a],
        "pink" => [0xbe, 0x18, 0x5d],
        "teal" => [0x0f, 0x6b, 0x64],
        "amber" => [0xf5, 0x9e, 0x0b],
        _ => return None,
    };
    Some(Color32::from_rgb(r, g, b))
}

/// The plan badge beside the account name, one colour or a gradient towards `to`. An unknown colour shows nothing.
pub fn plan_badge(ui: &mut egui::Ui, name: &str, color: &str, to: Option<&str>) {
    let Some(from) = badge_color(color) else { return };
    let ink = if matches!(color, "yellow" | "amber") { Color32::from_rgb(0x3b, 0x2a, 0) } else { Color32::WHITE };
    let text = ui.painter().layout_no_wrap(name.to_string(), bold(12.5), ink);
    let (rect, r) = ui.allocate_exact_size(text.size() + Vec2::new(14.0, 4.0), egui::Sense::hover());
    r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Label, true, name));
    let shape = egui::epaint::RectShape::filled(rect, 5, from);
    ui.painter().add(match to.and_then(badge_color) {
        None => shape,
        Some(end) => {
            // a two-dot picture stretched over the badge: from the middle of the first dot to the middle of the second, so it keeps its round corners
            let id = egui::Id::unique(("badge", from, end));
            let dots: egui::TextureHandle = ui.data(|d| d.get_temp(id)).unwrap_or_else(|| {
                let t = ui.ctx().load_texture("badge", egui::ColorImage::new([2, 1], vec![from, end]), egui::TextureOptions::LINEAR);
                ui.data_mut(|d| d.insert_temp(id, t.clone()));
                t
            });
            egui::epaint::RectShape { fill: Color32::WHITE, ..shape }.with_texture(dots.id(), egui::Rect::from_min_max(egui::pos2(0.25, 0.0), egui::pos2(0.75, 1.0)))
        }
    });
    ui.painter().galley(rect.min + Vec2::new(7.0, 2.0), text, ink);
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

/// Figures side by side in one card, then any sentences as notes across the page.
pub fn stats(ui: &mut egui::Ui, all: &[(String, String)]) {
    let (notes, figures): (Vec<_>, Vec<_>) = all.iter().partition(|x| x.1.chars().count() > 18);
    if !figures.is_empty() {
        card(ui, |ui| {
            ui.set_width(ui.available_width());
            let fit = ((ui.available_width() / 170.0) as usize).clamp(1, 5).min(figures.len());
            let w = ui.available_width() / fit as f32;
            ui.spacing_mut().item_spacing = Vec2::new(0.0, 12.0);
            for line in figures.chunks(fit) {
                ui.horizontal_top(|ui| {
                    for x in line {
                        ui.allocate_ui_with_layout(Vec2::new(w, 0.0), egui::Layout::top_down(egui::Align::Min), |ui| {
                            ui.set_width(w - 12.0);
                            ui.spacing_mut().item_spacing.y = 2.0;
                            ui.add(egui::Label::new(egui::RichText::new(&x.0).font(regular(13.5)).color(ui.visuals().weak_text_color())).wrap());
                            ui.label(egui::RichText::new(&x.1).font(bold(22.0)));
                        });
                    }
                });
            }
        });
    }
    notes.iter().for_each(|x| stat(ui, &x.0, &x.1));
}

#[cfg(test)]
mod tests {
    use super::*;

    fn contrast(a: Color32, b: Color32) -> f32 {
        let l = |c: Color32| {
            let f = |v: u8| {
                let v = f32::from(v) / 255.0;
                if v <= 0.04045 { v / 12.92 } else { ((v + 0.055) / 1.055).powf(2.4) }
            };
            0.2126 * f(c.r()) + 0.7152 * f(c.g()) + 0.0722 * f(c.b())
        };
        let (a, b) = (l(a), l(b));
        (a.max(b) + 0.05) / (a.min(b) + 0.05)
    }

    /// WCAG AA for small text: tags on their tint, coloured words on a card, and the words on the filled button.
    #[test]
    fn coloured_text_is_readable_in_every_theme() {
        for t in theme::ALL {
            let card = theme::sidebar_fill(t);
            assert!(contrast(theme::on_accent(t), theme::accent(t)) >= 4.5, "{t:?} button");
            for c in [GREEN, ORANGE, RED, SLATE, theme::accent(t)] {
                let c = shade_for(t, c);
                let m = |x: u8, y: u8| (f32::from(x) * 0.86 + f32::from(y) * 0.14) as u8;
                let soft = Color32::from_rgb(m(card.r(), c.r()), m(card.g(), c.g()), m(card.b(), c.b()));
                assert!(contrast(c, card) >= 4.5 && contrast(c, soft) >= 4.5, "{t:?} {c:?}");
            }
        }
    }
}
