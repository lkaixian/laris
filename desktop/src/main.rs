//! LARIS desktop (beta): a native client for the LARIS REST API.
//! Besides exports it writes the preferences and, when "Keep me signed in" is ticked, the session token (encrypted).

#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod api;
mod chat;
mod compare;
mod export;
mod facts;
mod form;
mod i18n;
mod remember;
mod review;
mod setup;
mod toast;
mod keys;
mod layout;
mod lock;
mod order;
mod pages;
mod photo;
mod pins;
mod screens;
mod settings;
mod shop;
mod shopview;
mod status;
mod status_words;
mod theme;
mod view;
mod style;
mod hub;

use api::{ApiError, Body, Client, Load, Reply};
use eframe::egui;
use i18n::t;
use screens::{Screen, DOC_ACTIONS, DOC_SUBS, LINE_ACTIONS, SCREENS};
use serde_json::{json, Value};
use std::sync::atomic::Ordering;
use form::{Form, FormResult};
use view::{Click, Subs};

const VERSION: &str = "2026.3.5.BETA";
/// The same version for programs: the 0.2 app can only tell this form is newer, so tags and /download/latest.json use it.
const BUILD: &str = env!("CARGO_PKG_VERSION");

fn main() -> eframe::Result {
    let name = std::env::current_exe().ok().and_then(|p| p.file_stem().map(|s| s.to_string_lossy().into_owned())).unwrap_or_default();
    if let Some(mode) = setup::mode(&name, &std::env::args().skip(1).collect::<Vec<_>>()) {
        return setup::open(mode);
    }
    if cfg!(payload) {
        return setup::open(setup::Mode::Install); // the setup file, whatever somebody renamed it to
    }
    let mut viewport = egui::ViewportBuilder::default().with_inner_size([1100.0, 700.0]).with_min_inner_size([900.0, 560.0]);
    if let Ok(icon) = eframe::icon_data::from_png_bytes(include_bytes!("../icon.png")) {
        viewport = viewport.with_icon(icon);
    }
    eframe::run_native(
        &format!("LARIS {VERSION}"),
        eframe::NativeOptions { viewport, ..Default::default() },
        Box::new(|cc| {
            add_system_fonts(&cc.egui_ctx);
            let mut app = App::new(&cc.egui_ctx);
            app.restore(&cc.egui_ctx);
            Ok(Box::new(app))
        }),
    )
}

/// Segoe UI where Windows has it, a "bold" family for headings everywhere, and fallbacks for Chinese and Tamil names.
fn add_system_fonts(ctx: &egui::Context) {
    use egui::FontFamily::{Monospace, Name, Proportional};
    let win = std::env::var_os("WINDIR").map_or_else(|| "C:\\Windows".into(), std::path::PathBuf::from).join("Fonts");
    let mut fonts = egui::FontDefinitions::default();
    let load = |fonts: &mut egui::FontDefinitions, path: std::path::PathBuf| {
        let name = path.file_name()?.to_str()?.to_string();
        let bytes = std::fs::read(&path).ok()?;
        fonts.font_data.insert(name.clone(), std::sync::Arc::new(egui::FontData::from_owned(bytes)));
        Some(name)
    };
    if let Some(n) = load(&mut fonts, win.join("segoeui.ttf")) {
        fonts.families.entry(Proportional).or_default().insert(0, n);
    }
    let mut heavy = fonts.families.get(&Proportional).cloned().unwrap_or_default();
    if let Some(n) = load(&mut fonts, win.join("seguisb.ttf")) {
        heavy.insert(0, n);
    }
    fonts.families.insert(Name("bold".into()), heavy);
    // The Chinese letters this app uses ship inside it (Noto Sans SC, SIL Open Font License), so Chinese looks the same on every computer.
    fonts.font_data.insert("noto-sc".into(), std::sync::Arc::new(egui::FontData::from_static(include_bytes!("../assets/NotoSansSC-subset.ttf"))));
    for family in [Proportional, Monospace, Name("bold".into())] {
        fonts.families.entry(family).or_default().push("noto-sc".into());
    }
    for path in [
        win.join("msyh.ttc"),
        win.join("Nirmala.ttc"),
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc".into(),
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc".into(),
        "/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf".into(),
    ] {
        if let Some(n) = load(&mut fonts, path) {
            for family in [Proportional, Monospace, Name("bold".into())] {
                fonts.families.entry(family).or_default().push(n.clone());
            }
        }
    }
    // the "Classic" lettering of the shop page's preview; without Georgia it looks like the rest
    for (family, file, base) in [("serif", "georgia.ttf", Proportional), ("serif-bold", "georgiab.ttf", Name("bold".into()))] {
        let mut names = fonts.families.get(&base).cloned().unwrap_or_default();
        if let Some(n) = load(&mut fonts, win.join(file)) {
            names.insert(0, n);
        }
        fonts.families.insert(Name(family.into()), names);
    }
    ctx.set_fonts(fonts);
}

// ------------------------------------------------------------------ preferences (no secrets)

fn prefs_file() -> Option<std::path::PathBuf> {
    let var = |k| std::env::var_os(k).filter(|v| !v.is_empty()).map(std::path::PathBuf::from);
    // Windows: %APPDATA%; Linux: $XDG_CONFIG_HOME or ~/.config; macOS-style fallbacks are not supported in this beta
    let base = var("APPDATA").or_else(|| var("XDG_CONFIG_HOME")).or_else(|| var("HOME").map(|h| h.join(".config")))?;
    Some(base.join("laris-desktop").join("prefs.txt"))
}

/// What is kept between runs: no secrets, nothing about the business.
#[derive(Clone, Debug, PartialEq)]
struct Prefs {
    server: String,
    lang: &'static str,
    theme: theme::Theme,
    zoom: f32,
    sidebar: bool,
    dev: bool,
    /// Own colour, corners, spacing and the like, as theme::save_look writes them.
    look: String,
    /// Changed keyboard shortcuts, as keys::save writes them.
    keys: String,
    /// Corner and limit of the pop-ups, as toast::save writes them.
    toasts: String,
    /// The person's own menu and Home, as pins::save writes them.
    pins: String,
    /// Minutes of quiet before the screen locks, as lock::save writes it.
    lock: String,
}

impl Prefs {
    fn parse(text: &str) -> Prefs {
        let get = |k: &str| text.lines().find_map(|l| l.strip_prefix(k));
        Prefs {
            server: get("server=").and_then(|s| api::base_url(s).ok()).unwrap_or_else(|| api::DEFAULT_SERVER.into()),
            lang: match get("lang=") {
                Some("ms") => "ms",
                Some("zh") => "zh",
                _ => "en",
            },
            theme: theme::Theme::from_key(get("theme=").unwrap_or("")),
            zoom: get("zoom=").and_then(|z| z.parse::<f32>().ok()).filter(|z| (0.5..=3.0).contains(z)).unwrap_or(1.0),
            sidebar: get("sidebar=") != Some("off"),
            dev: get("dev=") == Some("on"),
            // before 2026.3.4 there was only compact or not
            look: get("look=").or_else(|| (get("compact=") == Some("on")).then_some("spacing:0")).unwrap_or("").to_string(),
            keys: get("keys=").unwrap_or("").to_string(),
            toasts: get("toasts=").unwrap_or("").to_string(),
            pins: get("pins=").unwrap_or("").to_string(),
            lock: get("lock=").unwrap_or("").to_string(),
        }
    }

    fn text(&self) -> String {
        let server = api::base_url(&self.server).unwrap_or_else(|_| api::DEFAULT_SERVER.into());
        format!(
            "lang={}\nserver={server}\ntheme={}\nzoom={:.2}\nsidebar={}\ndev={}\nlook={}\nkeys={}\ntoasts={}\npins={}\nlock={}\n",
            self.lang,
            self.theme.key(),
            self.zoom,
            if self.sidebar { "on" } else { "off" },
            if self.dev { "on" } else { "off" },
            self.look,
            self.keys,
            self.toasts,
            self.pins,
            self.lock
        )
    }
}

fn load_prefs() -> Prefs {
    Prefs::parse(&prefs_file().and_then(|p| std::fs::read_to_string(p).ok()).unwrap_or_default())
}

fn save_prefs(ctx: &egui::Context, server: &str, sidebar: bool) {
    let Some(path) = prefs_file() else { return };
    let p = Prefs { server: server.into(), lang: i18n::code(), theme: theme::current(), zoom: ctx.zoom_factor(), sidebar, dev: theme::dev(), look: theme::save_look(), keys: keys::save(), toasts: toast::save(), pins: pins::save(), lock: lock::save() };
    // losing a preference is harmless, so errors are ignored
    let _ = path.parent().map(std::fs::create_dir_all);
    let _ = std::fs::write(path, p.text());
}

// ------------------------------------------------------------------ updates and feedback

/// The name people see: 2026.3.0-beta is 2026.3.BETA. Versions from before 2026 keep theirs.
fn named(v: &str) -> String {
    if !v.starts_with("20") {
        return v.to_string();
    }
    let (core, pre) = v.split_once('-').map_or((v, String::new()), |(c, p)| (c, format!(".{}", p.to_uppercase())));
    format!("{}{pre}", core.strip_suffix(".0").unwrap_or(core))
}

/// (major, minor, patch, beta); a final release sorts after its betas.
fn parse_version(s: &str) -> Option<(u32, u32, u32, u32)> {
    let s = s.strip_prefix("desktop-v").unwrap_or(s);
    let (core, pre) = s.split_once('-').map_or((s, None), |(c, p)| (c, Some(p)));
    let mut n = core.split('.').map(|x| x.parse::<u32>().ok());
    let (a, b, c) = (n.next()??, n.next()??, n.next()??);
    let beta = match pre {
        None => u32::MAX,
        Some(p) => p.strip_prefix("beta.").and_then(|x| x.parse().ok()).unwrap_or(0),
    };
    Some((a, b, c, beta))
}

/// The newest desktop version the server hosts (`/download/latest.json`), if it is above `current`: (version, download page).
fn newer_version(latest: &Value, server: &str, current: &str) -> Option<(String, String)> {
    let version = latest["version"].as_str()?;
    (parse_version(version)? > parse_version(current)?).then(|| (named(version), format!("{server}/download")))
}

/// The help desk on our website, not on the chosen server. Carries the app version and operating system, nothing about the person or their data.
fn save_photo(ctx: &egui::Context, client: &Client, path: String, photo: Value) -> Load<Value> {
    let client = client.clone();
    Load::start(ctx, move || client.call("PUT", &path, api::Body::Json(json!({ "photo": photo }))).map(|r| r.json()))
}

fn feedback_url() -> String {
    let version = format!("{VERSION}, {} {}", std::env::consts::OS, std::env::consts::ARCH);
    format!("{}/#/report?app=desktop&v={}", api::DEFAULT_SERVER, api::encode(&version))
}

/// The Support centre on our website, not on the chosen server: it must open when that one is down, or too old to have the page.
const GUIDES: &str = "https://larisniaga.com/#/support/desktop";

fn open(ctx: &egui::Context, url: impl Into<String>) {
    ctx.open_url(egui::OpenUrl::new_tab(url.into()));
}

// ------------------------------------------------------------------ sign in

#[derive(Default)]
struct Login {
    username: String,
    password: String,
    code: String,
    need_code: bool,
    /// Where the server e-mailed a sign-in code (masked), when that is the kind of code it wants.
    email_to: String,
    /// The ways of two-step sign-in this person has on (app, totp, email). Empty until asked, and always with an older server.
    ways: Vec<String>,
    businesses: Vec<(String, String)>,
    business: String,
    notice: String,
    pending: Load<(Client, Value)>,
    /// "Keep me signed in" unticked.
    forget_me: bool,
    /// The password was right and the sign-in waits for a tap on the paired phone.
    approval: Option<Approval>,
    qr_start: Load<Approval>,
    /// "Sign in with Google": the code is being asked for, or the browser has it and we wait for the answer.
    google_start: Load<(String, String)>,
    google: Option<GoogleFlow>,
    /// Does the server have Google sign-in on? (server asked, answer)
    google_on: Option<(String, Load<bool>)>,
}

/// A Google sign-in made in the browser. The browser ties `device` to the Google account; this app, holding `secret`, collects the session.
struct GoogleFlow {
    device: String,
    secret: String,
    next: std::time::Instant,
    check: Load<Option<(Client, Value)>>,
    /// Two-step sign-in: the server wants a code; polling stops until it is typed.
    need_code: bool,
    email_to: String,
    code: String,
    /// The code was just typed: send it with the next check.
    send_code: bool,
    /// Ask another way of two-step sign-in with the next check.
    use_way: String,
}

impl GoogleFlow {
    fn new(device: String, secret: String) -> Self {
        GoogleFlow { device, secret, next: std::time::Instant::now() + std::time::Duration::from_secs(2), check: Load::default(), need_code: false, email_to: String::new(), code: String::new(), send_code: false, use_way: String::new() }
    }
}

/// A button for each other way of two-step sign-in this person has on; the one pressed.
fn other_ways(ui: &mut egui::Ui, ways: &[String], now: &str) -> Option<String> {
    let mut chosen = None;
    for w in ways.iter().filter(|w| *w != now) {
        let text = match w.as_str() {
            "app" => t(("Approve on my phone instead", "Luluskan pada telefon saya")),
            "totp" => t(("Use my authenticator app instead", "Guna aplikasi pengesah saya")),
            "email" => t(("E-mail me a code instead", "E-melkan kod kepada saya")),
            _ => continue,
        };
        if ui.button(text).clicked() {
            chosen = Some(w.clone());
        }
    }
    chosen
}

struct Approval {
    challenge: String,
    secret: String,
    /// The Google sign-in this approval belongs to (device, secret), to go back to for another way.
    google: Option<(String, String)>,
    number: u64,
    /// A QR code to scan, when nobody has said who they are yet; then there is no number.
    qr: Option<String>,
    next: std::time::Instant,
    check: Load<Option<(Client, Value)>>,
}

fn sign_in(server: &str, mut body: Value, business: &str, code: &str) -> Result<(Client, Value), ApiError> {
    let base = api::base_url(server).map_err(|e| {
        ApiError::local(match e {
            "https" => t(("Use https:// (http is only allowed for localhost).", "Guna https:// (http hanya untuk localhost).")),
            _ => t(("That server address is not valid.", "Alamat pelayan itu tidak sah.")),
        })
    })?;
    if !business.is_empty() {
        body["business_id"] = business.into();
    }
    if !code.trim().is_empty() {
        body["code"] = code.trim().into();
    }
    let mut client = Client::new(base);
    client.user = body["username"].as_str().unwrap_or("").to_string();
    let reply = client.call("POST", "/api/login", Body::Json(body))?.json();
    let token = reply["token"]
        .as_str()
        .ok_or_else(|| ApiError::local("The server did not return a session. Check the server address."))?;
    client.set_token(token);
    let me = client.call("GET", "/api/me", Body::None)?.json();
    Ok((client, me))
}

/// Asks the server for a QR code to sign in with.
fn qr_start(server: &str) -> Result<Approval, ApiError> {
    let base = api::base_url(server).map_err(|_| ApiError::local(t(("That server address is not valid.", "Alamat pelayan itu tidak sah."))))?;
    let reply = Client::new(base).call("POST", "/api/login/qr", Body::Json(json!({})))?.json();
    match (reply["challenge"].as_str(), reply["secret"].as_str(), reply["qr"].as_str()) {
        (Some(c), Some(s), Some(q)) => Ok(Approval { challenge: c.into(), secret: s.into(), google: None, number: 0, qr: Some(q.into()), next: std::time::Instant::now() + std::time::Duration::from_secs(2), check: Load::default() }),
        _ => Err(ApiError::local(t(("The server did not answer as expected. Check the server address.", "Pelayan tidak menjawab seperti dijangka. Semak alamat pelayan.")))),
    }
}

/// Has the phone answered? None while it has not; a refusal or a timeout is an error.
fn approval_check(server: &str, user: &str, challenge: &str, secret: &str) -> Result<Option<(Client, Value)>, ApiError> {
    let base = api::base_url(server).map_err(|_| ApiError::local(t(("That server address is not valid.", "Alamat pelayan itu tidak sah."))))?;
    let mut client = Client::new(base);
    let reply = client.call("POST", "/api/login/approval", Body::Json(json!({ "challenge": challenge, "secret": secret })))?.json();
    let Some(token) = reply["token"].as_str().filter(|_| reply["status"] == "approved") else { return Ok(None) };
    // after a QR code only the server knows whose phone it was
    client.user = if user.is_empty() { reply["username"].as_str().unwrap_or("").to_string() } else { user.to_string() };
    client.set_token(token);
    let me = client.call("GET", "/api/me", Body::None)?.json();
    Ok(Some((client, me)))
}

/// Whether the server has Google sign-in switched on (`/api/auth/google`). Any failure counts as off.
fn google_enabled(server: &str) -> Result<bool, ApiError> {
    let base = api::base_url(server).map_err(|_| ApiError::local(t(("That server address is not valid.", "Alamat pelayan itu tidak sah."))))?;
    Ok(Client::new(base).call("GET", "/api/auth/google", Body::None)?.json()["enabled"] == true)
}

/// Asks the server for a code to show in the browser: (code, secret).
fn google_start(server: &str) -> Result<(String, String), ApiError> {
    let base = api::base_url(server).map_err(|_| ApiError::local(t(("That server address is not valid.", "Alamat pelayan itu tidak sah."))))?;
    let reply = Client::new(base).call("POST", "/api/login/google/device", Body::Json(json!({})))?.json();
    match (reply["code"].as_str(), reply["secret"].as_str()) {
        (Some(c), Some(s)) => Ok((c.to_string(), s.to_string())),
        _ => Err(ApiError::local(t(("Google sign-in is not available on this server.", "Log masuk Google tidak tersedia pada pelayan ini.")))),
    }
}

/// The ways of two-step sign-in the server says this person has on.
fn ways_in(e: &ApiError) -> Option<Vec<String>> {
    Some(e.extra["methods"].as_array()?.iter().filter_map(|w| w.as_str().map(String::from)).collect())
}

/// Has the browser finished the Google sign-in? None while it has not.
fn google_check(server: &str, device: &str, secret: &str, code: &str, way: &str) -> Result<Option<(Client, Value)>, ApiError> {
    let base = api::base_url(server).map_err(|_| ApiError::local(t(("That server address is not valid.", "Alamat pelayan itu tidak sah."))))?;
    let mut client = Client::new(base);
    let mut body = json!({ "device": device, "secret": secret });
    if !code.trim().is_empty() {
        body["code"] = code.trim().into();
    }
    if !way.is_empty() {
        body["use"] = way.into();
    }
    let reply = client.call("POST", "/api/login/google", Body::Json(body))?.json();
    let Some(token) = reply["token"].as_str().filter(|_| reply["status"] == "approved") else { return Ok(None) };
    client.user = reply["username"].as_str().unwrap_or("").to_string();
    client.set_token(token);
    let me = client.call("GET", "/api/me", Body::None)?.json();
    Ok(Some((client, me)))
}

/// A kept session is good if the server still says who it belongs to.
fn resume(server: &str, user: &str, token: &str) -> Result<(Client, Value), ApiError> {
    let base = api::base_url(server).map_err(|_| ApiError::local(t(("That server address is not valid.", "Alamat pelayan itu tidak sah."))))?;
    let mut client = Client::new(base);
    client.user = user.to_string();
    client.set_token(token);
    let me = client.call("GET", "/api/me", Body::None)?.json();
    Ok((client, me))
}

/// Asks the server whether this is the password. A session made only for the check is ended at once.
fn unlock_check(server: &str, user: &str, password: &str) -> Result<(), ApiError> {
    let base = api::base_url(server).map_err(|_| ApiError::local(t(("That server address is not valid.", "Alamat pelayan itu tidak sah."))))?;
    let client = Client::new(base);
    match client.call("POST", "/api/login", Body::Json(json!({ "username": user, "password": password }))) {
        Ok(r) => {
            if let Some(token) = r.json()["token"].as_str() {
                let mut c = client.clone();
                c.set_token(token);
                let _ = c.call("POST", "/api/logout", Body::Json(json!({})));
            }
            Ok(())
        }
        Err(e) if lock::password_ok(&e) => Ok(()),
        Err(e) => Err(e),
    }
}

// ------------------------------------------------------------------ signed in

/// A list answer has arrived. A good one replaces what was there. If the server cannot be reached, the answer before it
/// (for the same request) goes back on screen, marked with when it came; any other error is shown as it is.
fn settle(val: &mut Option<Result<Value, ApiError>>, prev: &mut Option<(String, Value, std::time::Instant)>, path: &str, loaded_at: &mut std::time::Instant, offline: &mut Option<std::time::Instant>) {
    match val {
        Some(Ok(_)) => (*loaded_at, *offline, *prev) = (std::time::Instant::now(), None, None),
        Some(Err(e)) if e.code == "network" && prev.as_ref().is_some_and(|p| p.0 == path) => {
            if let Some((_, v, at)) = prev.take() {
                (*val, *loaded_at, *offline) = (Some(Ok(v)), at, Some(at));
            }
        }
        _ => *prev = None,
    }
}

struct Record {
    row: Value,
    detail: Load<Value>,
    subs: Subs,
}

impl Record {
    /// The row plus whatever the detail answered.
    fn merged(&self) -> Value {
        let mut out = self.row.clone();
        if let (Some(o), Some(Value::Object(d))) = (out.as_object_mut(), self.detail.ok()) {
            o.extend(d.clone());
        }
        out
    }
}

struct Page {
    screen: &'static Screen,
    list: Load<Value>,
    filters: Vec<view::Field>,
    values: Vec<String>,
    search: String,
    selected: Option<Record>,
    subs: Option<Subs>,
    /// What the list asked for last, and when its answer arrived.
    path: String,
    loaded_at: std::time::Instant,
    /// The answer before the one being fetched (moved, not copied): shown again, marked, if the server cannot be reached.
    prev: Option<(String, Value, std::time::Instant)>,
    /// Set while the list on screen is an older answer, with when it came.
    offline: Option<std::time::Instant>,
}

impl Page {
    fn open(ctx: &egui::Context, client: &Client, screen: &'static Screen) -> Self {
        let filters = view::parse_fields(screen.filters);
        let values = filters.iter().map(view::default_value).collect();
        let mut p = Page {
            screen,
            list: Load::default(),
            filters,
            values,
            search: String::new(),
            selected: None,
            subs: None,
            path: String::new(),
            loaded_at: std::time::Instant::now(),
            prev: None,
            offline: None,
        };
        p.reload(ctx, client);
        p
    }

    fn reload(&mut self, ctx: &egui::Context, client: &Client) {
        let mut path = self.screen.get.to_string();
        for (f, v) in self.filters.iter().zip(&self.values) {
            let v = v.trim();
            if v.is_empty() || v == "all" {
                if f.required {
                    return; // nothing to ask for yet
                }
                continue;
            }
            path.push(if path.contains('?') { '&' } else { '?' });
            path.push_str(&format!("{}={}", f.key, api::encode(v)));
        }
        self.prev = std::mem::take(&mut self.list.val).and_then(Result::ok).map(|v| (self.path.clone(), v, self.loaded_at)).or(self.prev.take());
        self.list = api::get(ctx, client, path.clone());
        self.path = path;
        self.subs = None;
    }

    fn select(&mut self, ctx: &egui::Context, client: &Client, me: &Value, row: Value) {
        let detail = match view::fill(self.screen.detail, &row, &Value::Null) {
            Some(p) if !p.is_empty() => api::get(ctx, client, p),
            _ => Load::default(),
        };
        let subs = Subs::load(ctx, client, me, self.screen.subs, &row);
        self.selected = Some(Record { row, detail, subs });
    }

    fn rows(&self) -> &[Value] {
        let Some(v) = self.list.ok() else { return &[] };
        let v = if self.screen.rows.is_empty() { v } else { &v[self.screen.rows] };
        v.as_array().map_or(&[], Vec::as_slice)
    }

    fn poll(&mut self, ctx: &egui::Context, client: &Client, me: &Value) {
        if self.list.poll() {
            settle(&mut self.list.val, &mut self.prev, &self.path, &mut self.loaded_at, &mut self.offline);
            if self.screen.rows == "." {
                if let Some(v) = self.list.ok() {
                    self.subs = Some(Subs::load(ctx, client, me, self.screen.subs, v));
                }
            } else if let Some(old) = self.selected.take() {
                // keep the same record open, with fresh numbers
                if let Some(row) = self.rows().iter().find(|r| view::same(r, &old.row)).cloned() {
                    self.select(ctx, client, me, row);
                }
            }
        }
        if let Some(r) = &mut self.selected {
            r.detail.poll();
            r.subs.poll();
        }
        if let Some(s) = &mut self.subs {
            s.poll();
        }
    }
}

struct Doc {
    id: String,
    detail: Load<Value>,
    preview: Load<Value>,
    subs: Subs,
}

impl Doc {
    fn open(ctx: &egui::Context, client: &Client, me: &Value, id: String) -> Self {
        let row = json!({ "id": id });
        let base = format!("/api/documents/{}", api::encode(&id));
        Doc {
            detail: api::get(ctx, client, base.clone()),
            preview: api::get(ctx, client, format!("{base}/preview")),
            subs: Subs::load(ctx, client, me, DOC_SUBS, &row),
            id,
        }
    }
}

struct Session {
    client: Client,
    me: Value,
    page: Page,
    doc: Option<Doc>,
    form: Option<Form>,
    result: Option<Value>,
    /// What was read from a file, to check before it is saved.
    review: Option<review::Review>,
    /// The Settings home is showing.
    hub: bool,
    hub_search: String,
    /// The group of the menu that is unfolded.
    open_group: Option<usize>,
    /// It was just unfolded: bring its last line into sight.
    show_group: bool,
    chat: chat::Chat,
    /// The shop page being edited.
    shop: shop::Editor,
    layout: layout::Editor,
    palette: Option<Palette>,
    /// The list of all shortcuts is showing.
    sheet: bool,
    /// Pages opened before this one, and those left by going back.
    /// With what was typed in the filter there.
    past: Vec<(&'static str, String)>,
    ahead: Vec<(&'static str, String)>,
    /// Asked for by a shortcut, done when the list is drawn.
    focus_filter: bool,
    want_csv: bool,
    saving_photo: Load<Value>,
    /// A fresh answer to who this is, and when it was last asked.
    me_new: Load<Value>,
    me_at: std::time::Instant,
}

/// The quick-open box (Ctrl+P). `commands` starts it in command mode (Ctrl+Shift+P).
struct Palette {
    query: String,
    sel: usize,
    commands: bool,
}

/// What the palette or a shortcut asks the app itself to do.
#[derive(Clone, Copy, PartialEq, Debug)]
enum Cmd {
    ToggleSidebar,
    Theme(theme::Theme),
    Zoom(i8),
    Language,
    SignOut,
    About,
    /// Language, look, accounts and updates of this computer.
    Device,
    /// The page where shortcuts are changed.
    Keyboard,
    /// The page where the menu and Home are arranged.
    Arrange,
    Lock,
    NextAccount,
    Feedback,
    Guides,
}

enum Entry {
    Go(&'static str),
    /// Start something at once: the screen it belongs to and its button.
    Act(&'static str, &'static screens::Action),
    /// Look for the typed words in the records.
    Search(String),
    Do(Cmd),
    /// Anything that has a name in keys.rs.
    Key(&'static str),
}

impl Entry {
    /// Its name in keys.rs, to show the shortcut beside it.
    fn key(&self) -> String {
        match self {
            Entry::Go(id) => format!("go/{id}"),
            Entry::Act(id, a) => format!("do/{id}/{}", a.label.0),
            Entry::Key(id) => id.to_string(),
            _ => String::new(),
        }
    }
}

/// Case-blind "letters in order" match. Lower is better: a match that starts early and stays together wins.
fn fuzzy(query: &str, text: &str) -> Option<usize> {
    let (q, t): (Vec<char>, Vec<char>) = (query.to_lowercase().chars().filter(|c| !c.is_whitespace()).collect(), text.to_lowercase().chars().collect());
    // the words as typed beat scattered letters, and the start of a word beats its middle
    let words = query.trim().to_lowercase();
    if let Some(i) = text.to_lowercase().find(&words).filter(|_| !words.is_empty()) {
        let starts = i == 0 || text.to_lowercase()[..i].ends_with([' ', '(']);
        return Some(if starts { usize::from(i > 0) } else { 2 });
    }
    let (mut at, mut score, mut last) = (0, 10, None::<usize>);
    for c in q {
        let i = t[at..].iter().position(|x| *x == c)? + at;
        score += last.map_or(i, |l| i - l - 1);
        last = Some(i);
        at = i + 1;
    }
    Some(score)
}

enum Ev {
    Go(&'static str),
    OpenDoc(String),
    /// The order a quote became.
    Order(String),
    Do(Click),
    Arrange,
}

fn screen(id: &str) -> &'static Screen {
    SCREENS.iter().find(|s| s.id == id).unwrap_or(&SCREENS[0])
}

fn visible(me: &Value) -> impl Iterator<Item = &'static Screen> + '_ {
    SCREENS.iter().filter(|s| view::allowed(me, s.perm) && view::switched_on(me, s.id))
}

/// Answers worth showing: links, one-time secrets, messages. A plain saved record is not.
fn worth_showing(v: &Value) -> bool {
    const KEYS: &[&str] = &[
        "url",
        "link",
        "path",
        "key",
        "secret",
        "recovery_codes",
        "payload",
        "reply",
        "delivery",
        "reminders",
        "enabled_at",
        "enabled",
        "sent",
        "code",
        "message",
        "preview",
    ];
    match v {
        Value::Object(o) => KEYS.iter().any(|k| o.contains_key(*k)),
        _ => false,
    }
}

/// A photo or file that was read opens the form it belongs in, filled with what was found. Nothing is saved until the person presses the button there.
fn filled(ctx: &egui::Context, client: &Client, me: &Value, path: &str, read: &Value) -> Option<Form> {
    let (label, row) = match path.rsplit('/').next()? {
        "propose-from-receipt" => ("Add running cost", Value::Null),
        "read" => ("New quote", Value::Null),
        // only when the amount fits exactly one order
        "propose-from-slip" => ("Record payment", json!({ "id": read["matched_job_id"].as_str()? })),
        _ => return None,
    };
    let action = SCREENS.iter().flat_map(|s| s.top.iter().chain(s.row)).find(|a| a.label.0 == label && view::allowed(me, a.perm))?;
    let mut form = Form::open(ctx, client, Click::new(action, row));
    form.fill(read);
    Some(form)
}

/// LHDN's answer about a tax number, in words.
fn tax_number(v: &Value) -> Option<(toast::Kind, &'static str)> {
    Some(match v["check"]["state"].as_str()? {
        "valid" => (toast::Kind::Success, t(("LHDN confirms this tax number belongs to this registration number.", "LHDN mengesahkan nombor cukai ini milik nombor pendaftaran ini."))),
        "not_found" => (toast::Kind::Warning, t(("LHDN has nobody with this tax number and registration number together. Check both.", "LHDN tiada rekod dengan nombor cukai dan nombor pendaftaran ini bersama. Semak kedua-duanya."))),
        _ => (toast::Kind::Warning, t(("LHDN could not read one of the numbers. Check the spelling.", "LHDN tidak dapat membaca salah satu nombor. Semak ejaannya."))),
    })
}

/// Why a paper did not reach the customer, when the server says so: the request itself went well.
fn not_sent(v: &Value) -> Option<String> {
    (v["channel"].is_string() && (v["status"] == "skipped" || v["status"] == "failed")).then(|| format!("{}: {}", t(("Not sent", "Tidak dihantar")), v["detail"].as_str().unwrap_or("-")))
}

/// The chat to open when the server answers with a message for the shop's own WhatsApp: {phone, text}. Same number rule as web/src/shopLogic.ts.
fn whatsapp(v: &Value) -> Option<String> {
    let digits: String = v["phone"].as_str()?.chars().filter(char::is_ascii_digit).collect();
    let digits = digits.strip_prefix("00").unwrap_or(&digits);
    let number = digits.strip_prefix("600").or(digits.strip_prefix('0')).map_or(digits.to_string(), |rest| format!("60{rest}"));
    Some(format!("https://wa.me/{number}?text={}", api::encode(v["text"].as_str()?)))
}

fn save_file(action_path: &str, reply: Reply) -> String {
    let name = reply.filename.clone().unwrap_or_else(|| {
        let last = action_path.rsplit('/').next().unwrap_or("export");
        if last.contains('.') {
            last.to_string()
        } else if reply.bytes.starts_with(b"%PDF") {
            "laris.pdf".into()
        } else if reply.bytes.starts_with(b"{") {
            "laris.json".into()
        } else {
            "laris-export".into()
        }
    });
    let Some(path) = rfd::FileDialog::new().set_file_name(&name).save_file() else {
        return String::new();
    };
    match std::fs::write(&path, &reply.bytes) {
        Ok(()) => format!("{} {}", t(("Saved to", "Disimpan ke")), path.display()),
        Err(e) => format!("{}: {e}", t(("Could not save the file", "Fail tidak dapat disimpan"))),
    }
}

impl Session {
    fn new(ctx: &egui::Context, client: Client, me: Value) -> Self {
        i18n::from_account(me["language"].as_str());
        // the owner asks everybody for two-step sign-in and this person has none: only Account opens until it is on
        let page = Page::open(ctx, &client, screen(if me["two_step_needed"] == true { "account" } else { "home" }));
        Session {
            saving_photo: Load::default(),
            me_new: Load::default(),
            me_at: std::time::Instant::now(),
            client,
            me,
            page,
            doc: None,
            form: None,
            result: None,
            review: None,
            hub: false,
            hub_search: String::new(),
            open_group: None,
            show_group: false,
            chat: Default::default(),
            shop: Default::default(),
            layout: Default::default(),
            palette: None,
            sheet: false,
            past: Vec::new(),
            ahead: Vec::new(),
            focus_filter: false,
            want_csv: false,
        }
    }

    /// Every screen this person may open, then the commands, as (label, what it does).
    fn entries(&self) -> Vec<(String, Entry)> {
        let mut v: Vec<(String, Entry)> = visible(&self.me).map(|s| (hub::place(s.id).map_or_else(|| t(s.title).to_string(), |p| format!("{} ({p})", t(s.title))), Entry::Go(s.id))).collect();
        for s in visible(&self.me) {
            for a in s.top.iter().filter(|a| a.method == "POST" && !a.edit && view::offered(a, &self.me, &Value::Null, &Value::Null)) {
                v.push((format!("{} ({})", t(a.label), t(s.title)), Entry::Act(s.id, a)));
            }
        }
        let c = |label: (&'static str, &'static str)| t(label).to_string();
        v.extend(keys::ACTIONS.iter().filter(|a| a.0 != "find" && a.0 != "commands").map(|a| (c(a.1), Entry::Key(a.0))));
        for th in theme::ALL {
            v.push((format!("{}: {}", t(("Colour theme", "Tema warna")), t(th.name())), Entry::Do(Cmd::Theme(th))));
        }
        v.push((c(("View: zoom in", "Lihat: zum masuk")), Entry::Do(Cmd::Zoom(1))));
        v.push((c(("View: zoom out", "Lihat: zum keluar")), Entry::Do(Cmd::Zoom(-1))));
        v.push((c(("View: reset zoom", "Lihat: set semula zum")), Entry::Do(Cmd::Zoom(0))));
        v.push((c(("Language: English / Bahasa Melayu", "Bahasa: English / Bahasa Melayu")), Entry::Do(Cmd::Language)));
        v.push((c(("Help and guides", "Bantuan dan panduan")), Entry::Do(Cmd::Guides)));
        v.push((c(("Report a problem", "Lapor masalah")), Entry::Do(Cmd::Feedback)));
        v.push((c(("About LARIS Desktop", "Perihal LARIS Desktop")), Entry::Do(Cmd::About)));
        v.push((c(("Sign out", "Log keluar")), Entry::Do(Cmd::SignOut)));
        v
    }

    fn open_hub(&mut self) {
        self.hub = true;
        self.doc = None;
    }

    fn go(&mut self, ctx: &egui::Context, id: &'static str) {
        self.doc = None;
        self.hub = false;
        if self.page.screen.id != id {
            self.past.push((self.page.screen.id, std::mem::take(&mut self.page.search)));
            self.ahead.clear();
            self.page = Page::open(ctx, &self.client, screen(id));
        }
        let group = hub::group_of(id).or(self.open_group);
        self.show_group |= group != self.open_group;
        self.open_group = group;
    }

    /// Out of what is open first, then to the page before.
    fn back(&mut self, ctx: &egui::Context) {
        if self.doc.take().is_some() || std::mem::take(&mut self.hub) || self.page.selected.take().is_some() {
            return;
        }
        if let Some((id, search)) = self.past.pop() {
            let (mut ahead, past, now) = (std::mem::take(&mut self.ahead), std::mem::take(&mut self.past), (self.page.screen.id, self.page.search.clone()));
            self.go(ctx, id);
            self.page.search = search;
            ahead.push(now);
            (self.past, self.ahead) = (past, ahead);
        }
    }

    fn forward(&mut self, ctx: &egui::Context) {
        if let Some((id, search)) = self.ahead.pop() {
            let ahead = std::mem::take(&mut self.ahead);
            self.go(ctx, id);
            self.page.search = search;
            self.ahead = ahead;
        }
    }

    /// What this page is mostly for: its first button that starts something.
    fn main_action(&self) -> Option<&'static screens::Action> {
        self.page.screen.top.iter().find(|a| a.method == "POST" && !a.edit && view::offered(a, &self.me, &Value::Null, &Value::Null))
    }

    /// Does what a shortcut or the finder names (keys.rs). What this person may not open does nothing.
    fn fire(&mut self, ctx: &egui::Context, id: &str) -> Option<Cmd> {
        if let Some(page) = id.strip_prefix("go/") {
            let found = visible(&self.me).find(|s| s.id == page).map(|s| s.id);
            if let Some(id) = found {
                self.go(ctx, id);
            }
            return None;
        }
        if let Some((s, a)) = keys::button(id) {
            if visible(&self.me).any(|x| x.id == s.id) && view::offered(a, &self.me, &Value::Null, &Value::Null) {
                self.go(ctx, s.id);
                self.form = Some(Form::open(ctx, &self.client, Click::new(a, Value::Null)));
            }
            return None;
        }
        let list = !self.hub && self.doc.is_none();
        match id {
            "find" | "commands" => self.palette = Some(Palette { query: String::new(), sel: 0, commands: id == "commands" }),
            "new" if list => {
                if let Some(a) = self.main_action() {
                    self.form = Some(Form::open(ctx, &self.client, Click::new(a, Value::Null)));
                }
            }
            "filter" if list => self.focus_filter = true,
            "csv" if list => self.want_csv = true,
            "refresh" => self.reload(ctx),
            "back" => self.back(ctx),
            "forward" => self.forward(ctx),
            "settings" => self.open_hub(),
            "keys" => self.sheet = !self.sheet,
            "menu" => return Some(Cmd::ToggleSidebar),
            "theme" => return Some(Cmd::Theme(if theme::current() == theme::Theme::Light { theme::Theme::Dark } else { theme::Theme::Light })),
            "account" => return Some(Cmd::NextAccount),
            "lock" => return Some(Cmd::Lock),
            _ => {}
        }
        None
    }

    /// Every shortcut on one page. True when the person wants to change them.
    fn sheet_ui(&mut self, ctx: &egui::Context) -> bool {
        let mut change = false;
        let frame = egui::Frame::popup(&ctx.global_style()).inner_margin(egui::Margin::same(20));
        let modal = egui::Modal::new(egui::Id::unique("shortcuts")).frame(frame).show(ctx, |ui| {
            ui.set_width(720.0);
            ui.label(egui::RichText::new(t(("Shortcuts", "Pintasan"))).font(style::bold(22.0)));
            let line = |ui: &mut egui::Ui, what: &str, k: &str| {
                ui.horizontal(|ui| {
                    ui.vertical(|ui| {
                        ui.set_width(210.0);
                        ui.add(egui::Label::new(what).truncate());
                    });
                    ui.label(egui::RichText::new(k).font(style::bold(14.0)));
                });
            };
            egui::ScrollArea::vertical().max_height(ctx.content_rect().height() - 190.0).show(ui, |ui| {
                ui.spacing_mut().interact_size.y = 20.0;
                ui.spacing_mut().item_spacing.y = 6.0;
                ui.columns(2, |c| {
                    style::section(&mut c[0], t(("This app", "Aplikasi ini")));
                    for a in keys::ACTIONS.iter().filter(|a| keys::get(a.0).is_some()) {
                        line(&mut c[0], t(a.1), &keys::text(a.0));
                    }
                    style::section(&mut c[1], t(("Pages and buttons", "Halaman dan butang")));
                    for id in keys::places().iter().filter(|id| keys::get(id).is_some()) {
                        line(&mut c[1], &keys::name(id).unwrap_or_default(), &keys::text(id));
                    }
                    c[1].add_space(10.0);
                    style::section(&mut c[1], t(("Always the same", "Sentiasa sama")));
                    for (what, k) in FIXED_KEYS {
                        line(&mut c[1], t(*what), k);
                    }
                });
            });
            ui.add_space(8.0);
            ui.horizontal(|ui| {
                change = ui.add(style::primary(t(("Change shortcuts", "Tukar pintasan")))).clicked();
                ui.button(t(("Close", "Tutup"))).clicked() || change
            })
            .inner
        });
        if modal.inner || modal.should_close() {
            self.sheet = false;
        }
        change
    }

    fn palette_ui(&mut self, ctx: &egui::Context) -> Option<Entry> {
        let mut chosen = None;
        let mut all = self.entries();
        let searchable = visible(&self.me).any(|s| s.id == "search");
        let Some(p) = &mut self.palette else { return None };
        let want: Vec<usize> = {
            let q = p.query.trim_start_matches('>').trim();
            let mut hits: Vec<(usize, usize)> = all
                .iter()
                .enumerate()
                .filter(|(_, (_, e))| p.commands || p.query.starts_with('>') || !matches!(e, Entry::Do(_) | Entry::Key(_)))
                .filter_map(|(i, (label, _))| fuzzy(q, label).map(|sc| (sc, i)))
                .collect();
            hits.sort();
            let mut want: Vec<usize> = hits.into_iter().take(9).map(|(_, i)| i).collect();
            if searchable && q.chars().count() >= 2 && !p.query.starts_with('>') {
                want.push(all.len());
                all.push((format!("{} \"{q}\"", t(("Search your records for", "Cari dalam rekod anda:"))), Entry::Search(q.to_string())));
            }
            want
        };
        p.sel = p.sel.min(want.len().saturating_sub(1));
        let (down, up, enter, esc) = ctx.input(|i| {
            (i.key_pressed(egui::Key::ArrowDown), i.key_pressed(egui::Key::ArrowUp), i.key_pressed(egui::Key::Enter), i.key_pressed(egui::Key::Escape))
        });
        if down && p.sel + 1 < want.len() {
            p.sel += 1;
        }
        if up {
            p.sel = p.sel.saturating_sub(1);
        }
        let mut close = esc;
        #[allow(deprecated)]
        egui::Area::new(egui::Id::new("palette")).anchor(egui::Align2::CENTER_TOP, [0.0, 56.0]).order(egui::Order::Foreground).show(ctx, |ui| {
            egui::Frame::popup(ui.style()).show(ui, |ui| {
                ui.set_width(560.0);
                let hint = if p.commands { t(("Type a command", "Taip arahan")) } else { t(("Open a screen, start something new or search your records", "Buka skrin, mula sesuatu atau cari rekod anda")) };
                let r = ui.add(egui::TextEdit::singleline(&mut p.query).align(egui::Align2::LEFT_CENTER).hint_text(hint).margin(egui::Margin::symmetric(14, 10)).desired_width(f32::INFINITY));
                r.request_focus();
                for (n, i) in want.iter().enumerate() {
                    let (label, entry) = &all[*i];
                    let icon = match entry {
                        Entry::Go(id) => style::icon_for(id),
                        Entry::Act(..) => style::Icon::Plus,
                        Entry::Search(_) => style::Icon::Search,
                        _ => style::Icon::Gear,
                    };
                    let r = style::nav(ui, icon, label, n == p.sel, None);
                    ui.painter().text(r.rect.right_center() - egui::vec2(12.0, 0.0), egui::Align2::RIGHT_CENTER, keys::text(&entry.key()), style::regular(13.0), ui.visuals().weak_text_color());
                    if r.clicked() {
                        p.sel = n;
                        chosen = Some(*i);
                    }
                }
                if want.is_empty() {
                    ui.weak(t(("Nothing matches", "Tiada padanan")));
                }
            });
        });
        if enter {
            chosen = want.get(p.sel).copied();
        }
        if chosen.is_some() || close {
            close = true;
        }
        if close {
            self.palette = None;
        }
        chosen.map(|i| all.into_iter().nth(i).unwrap().1)
    }

    fn photo_saved(&mut self, ctx: &egui::Context) {
        if !self.saving_photo.poll() {
            return;
        }
        match self.saving_photo.val.take() {
            Some(Ok(saved)) => {
                toast::push(toast::Kind::Success, t(("Picture saved", "Gambar disimpan")));
                if self.page.screen.id == "account" {
                    self.me["photo"] = saved["photo"].clone();
                }
                self.reload(ctx);
            }
            Some(Err(e)) => toast::push(toast::Kind::Error, e.text()),
            None => {}
        }
    }

    /// Asks again who this is: the plan badge, the permissions and the hidden screens may have changed since the sign-in.
    fn ask_me(&mut self, ctx: &egui::Context) {
        self.me_new = api::get(ctx, &self.client, "/api/me".to_string());
        self.me_at = std::time::Instant::now();
    }

    fn reload(&mut self, ctx: &egui::Context) {
        self.ask_me(ctx);
        self.page.reload(ctx, &self.client);
        if self.page.screen.id == "layout" {
            self.layout = Default::default();
        }
        if let Some(d) = &self.doc {
            self.doc = Some(Doc::open(ctx, &self.client, &self.me, d.id.clone()));
        }
    }

    fn ui(&mut self, ui: &mut egui::Ui, sidebar: bool) -> Option<Cmd> {
        let ctx = ui.ctx().clone();
        let mut cmd = None;
        view::set_clock(&self.me); // several businesses can be open, each on its own clock
        // the person's shortcuts; not while a form or a question is open, or half-typed work would be lost
        let busy = self.form.is_some() || self.review.is_some() || self.result.is_some() || self.palette.is_some();
        let mut hit: Vec<String> = Vec::new();
        if !busy {
            let all = keys::all();
            ctx.input_mut(|i| {
                hit.extend(all.into_iter().filter(|(_, k)| i.consume_shortcut(k)).map(|(id, _)| id));
                if !hit.is_empty() {
                    i.events.retain(|e| !matches!(e, egui::Event::Text(_))); // Alt+1 must not type a 1 as well
                }
                // the side buttons of a mouse, as in a browser
                hit.extend([(egui::PointerButton::Extra1, "back"), (egui::PointerButton::Extra2, "forward")].into_iter().filter(|(b, _)| i.pointer.button_pressed(*b)).map(|(_, id)| id.to_string()));
            });
        }
        for id in hit {
            cmd = self.fire(&ctx, &id).or(cmd);
        }
        if api::take_retry() {
            self.reload(&ctx);
        }
        if self.me_new.poll() {
            if let Some(Ok(me)) = self.me_new.val.take() {
                self.me = me;
            }
        } else if self.me_at.elapsed().as_secs() >= 60 && !self.me_new.busy() && ctx.input(|i| i.focused) {
            self.ask_me(&ctx);
        }
        self.photo_saved(&ctx);
        self.page.poll(&ctx, &self.client, &self.me);
        if let Some(d) = &mut self.doc {
            d.detail.poll();
            d.preview.poll();
            d.subs.poll();
        }
        let mut events = Vec::new();

        let th = theme::current();
        if sidebar {
            egui::Panel::left("nav").resizable(true).default_size(256.0).frame(egui::Frame::new().fill(theme::sidebar_fill(th)).inner_margin(egui::Margin::same(8))).show(ui, |ui| self.menu(ui, &mut events));
        }
        if !self.hub && self.doc.is_none() && self.page.selected.is_some() {
            let side = egui::Frame::new().fill(ui.visuals().panel_fill).inner_margin(egui::Margin::same(18));
            egui::Panel::right("record").resizable(true).default_size(470.0).frame(side).show(ui, |ui| {
                egui::ScrollArea::both().id_salt("record").auto_shrink(false).show(ui, |ui| self.record(ui, &mut events));
            });
        }
        let page = egui::Frame::new().fill(ui.visuals().panel_fill).inner_margin(egui::Margin::symmetric(24, 18));
        egui::CentralPanel::default().frame(page).show(ui, |ui| {
            if self.hub {
                let (go, c) = hub::show(ui, &self.me, &mut self.hub_search);
                events.extend(go.map(Ev::Go));
                cmd = c.or(cmd);
            } else if self.doc.is_some() {
                egui::ScrollArea::vertical().id_salt("doc").auto_shrink(false).show(ui, |ui| self.document(ui, &mut events));
            } else {
                self.main(ui, &mut events);
            }
        });

        for ev in events {
            match ev {
                Ev::Go(id) => self.go(&ctx, id),
                Ev::OpenDoc(id) => self.doc = Some(Doc::open(&ctx, &self.client, &self.me, id)),
                Ev::Arrange => cmd = Some(Cmd::Arrange),
                Ev::Order(id) => {
                    self.go(&ctx, "jobs");
                    // while the board is still loading the id is enough: the row takes its place when it arrives
                    let row = self.page.rows().iter().find(|r| r["id"] == *id).cloned().unwrap_or_else(|| json!({ "id": id }));
                    self.page.select(&ctx, &self.client, &self.me, row);
                }
                Ev::Do(click) => self.form = Some(Form::open(&ctx, &self.client, click)),
            }
        }

        if let Some(form) = &mut self.form {
            match form.show(&ctx, &self.client) {
                FormResult::Open => {}
                FormResult::Closed => self.form = None,
                FormResult::Done(reply) => {
                    let action = form.action;
                    self.form = None;
                    if action.path == "/api/settings/features" {
                        self.ask_me(&ctx); // the menu follows at once
                    }
                    // a photo this app cannot draw (WebP) is saved instead
                    if action.method == "FILE" || (photo::is(&reply.bytes) && !photo::shows(&reply.bytes)) {
                        let said = save_file(action.path, reply);
                        toast::push(toast::Kind::Info, said);
                    } else if photo::shows(&reply.bytes) {
                        self.result = Some(json!({ "picture": form::data_url(&reply.bytes) }));
                    } else if let Some(why) = not_sent(&reply.json()) {
                        toast::push(toast::Kind::Warning, why);
                        self.reload(&ctx);
                    } else if let Some(chat) = whatsapp(&reply.json()).filter(|_| action.method == "POST") {
                        open(&ctx, &chat);
                        toast::push(toast::Kind::Info, t(("Your message is ready in WhatsApp. Press send there.", "Mesej anda sudah sedia dalam WhatsApp. Tekan hantar di sana.")));
                        self.reload(&ctx);
                    } else if let Some(form) = filled(&ctx, &self.client, &self.me, action.path, &reply.json()) {
                        toast::push(toast::Kind::Info, t(("Check what was read, then save it.", "Semak apa yang dibaca, kemudian simpan.")));
                        self.form = Some(form);
                    } else if action.path.ends_with("/doc-layout/{kind}/match") {
                        toast::push(toast::Kind::Info, t(("Filled in from your photo. Check it, then save.", "Diisi daripada foto anda. Semak, kemudian simpan.")));
                        self.layout.take(reply.json());
                    } else if let Some(r) = review::Review::of(action.path, reply.json()) {
                        self.review = Some(r);
                    } else if let Some((kind, words)) = tax_number(&reply.json()) {
                        toast::push(kind, words);
                    } else if let (true, Some(id)) = (["/revise", "/simulate", "/documents/quote"].iter().any(|p| action.path.ends_with(p)), reply.json()["id"].as_str()) {
                        // straight to the quote that was just made
                        toast::push(toast::Kind::Success, format!("{}: {}", t(action.label), t(("done", "selesai"))));
                        self.reload(&ctx);
                        self.doc = Some(Doc::open(&ctx, &self.client, &self.me, id.to_string()));
                    } else if let (true, Some(url)) = (action.path.ends_with("/license/checkout"), reply.json()["url"].as_str()) {
                        open(&ctx, url);
                        toast::push(toast::Kind::Info, t(("The payment page is open in your browser. Your plan changes once it is paid.", "Halaman bayaran dibuka dalam pelayar anda. Pelan bertukar selepas dibayar.")));
                    } else {
                        let mut v = reply.json();
                        if let Some(o) = v.as_object_mut().filter(|o| o.contains_key("ready")) {
                            o.remove("document"); // the e-invoice as LHDN reads it: what is missing and the totals say enough
                        }
                        // these only ask: the answer is the whole point
                        let asked = ["/preview", "/margin", "/compare", "/license/quote", "/quote-currency/read", "/estimate", "/propose-from-slip"].iter().any(|p| action.path.ends_with(p));
                        if asked || action.method == "GET" || worth_showing(&v) {
                            self.result = Some(if v.is_array() { json!({ "rows": v }) } else { v });
                        }
                        toast::push(toast::Kind::Success, format!("{}: {}", t(action.label), t(("done", "selesai"))));
                        if action.method != "GET" {
                            self.reload(&ctx);
                        }
                    }
                }
            }
        }
        if let Some(r) = &mut self.review {
            match r.show(&ctx, &self.client) {
                review::Next::Stay => {}
                review::Next::Close(saved) => {
                    self.review = None;
                    if saved {
                        self.reload(&ctx);
                    }
                }
                review::Next::Say(words) => {
                    self.review = None;
                    toast::push(toast::Kind::Success, words);
                    self.reload(&ctx);
                }
                review::Next::OpenDoc(id) => {
                    self.review = None;
                    toast::push(toast::Kind::Success, t(("Imported. Check the lines, then approve them.", "Diimport. Semak baris, kemudian luluskan.")).to_string());
                    self.reload(&ctx);
                    self.doc = Some(Doc::open(&ctx, &self.client, &self.me, id));
                }
            }
        }
        if let Some(v) = &self.result {
            let mut close = false;
            egui::Modal::new(egui::Id::unique("result")).show(&ctx, |ui| {
                ui.set_width(520.0);
                let picture = v["picture"].as_str();
                let sst = !v["totals"]["tax_payable"].is_null();
                let compared = !v["fastest"].is_null();
                ui.heading(t(if picture.is_some() { ("Picture", "Gambar") } else if sst { ("SST worksheet", "Lembaran kerja SST") } else if compared { ("Supplier quotes compared", "Perbandingan sebut harga pembekal") } else { ("Result", "Keputusan") }));
                egui::ScrollArea::vertical().max_height(460.0).show(ui, |ui| match picture {
                    Some(p) => photo::large(ui, p),
                    None if sst => pages::sst_sheet(ui, v),
                    None if compared => pages::compared(ui, v),
                    None => {
                        if let Some(svg) = ["qr", "svg"].iter().find_map(|k| v[k].as_str()) {
                            shop::qr(ui, svg, 220.0, t(("QR code", "Kod QR")));
                            ui.add_space(6.0);
                        }
                        view::value(ui, "result", v)
                    }
                });
                // a secret shown once (2FA, API key) can be copied
                ui.horizontal(|ui| {
                    for k in ["url", "link", "path", "key", "secret", "payload"] {
                        if let Some(s) = v[k].as_str() {
                            if ui.button(format!("{} {}", t(("Copy", "Salin")), i18n::label(k))).clicked() {
                                ui.ctx().copy_text(if k == "path" { format!("{}{s}", self.client.base) } else { s.to_string() });
                            }
                        }
                    }
                    close = ui.button(t(("Close", "Tutup"))).clicked();
                });
            });
            if close {
                self.result = None;
            }
        }
        match self.palette_ui(&ctx) {
            Some(Entry::Go(id)) => self.go(&ctx, id),
            Some(Entry::Act(id, action)) => {
                self.go(&ctx, id);
                self.form = Some(Form::open(&ctx, &self.client, Click::new(action, Value::Null)));
            }
            Some(Entry::Search(q)) => {
                self.go(&ctx, "search");
                if let Some(i) = self.page.filters.iter().position(|f| f.key == "q") {
                    self.page.values[i] = q;
                    self.page.reload(&ctx, &self.client);
                }
            }
            Some(Entry::Do(c)) => cmd = Some(c),
            Some(Entry::Key(id)) => cmd = self.fire(&ctx, id).or(cmd),
            None => {}
        }
        if self.sheet && self.sheet_ui(&ctx) {
            cmd = Some(Cmd::Keyboard);
        }
        cmd
    }

    /// The one menu on the left: every screen in plain words with a picture.
    fn menu(&mut self, ui: &mut egui::Ui, events: &mut Vec<Ev>) {
        let current = self.page.screen;
        let on_screen = !self.hub && self.doc.is_none();
        let mut hub = false;
        egui::Panel::bottom("menu-foot").frame(egui::Frame::NONE).show(ui, |ui| {
            ui.spacing_mut().item_spacing.y = 2.0;
            if style::nav(ui, style::Icon::Chat, t(("Report a problem", "Lapor masalah")), false, None).clicked() {
                open(ui.ctx(), feedback_url());
            }
            hub = style::nav(ui, style::Icon::Gear, t(("Settings", "Tetapan")), self.hub || hub::listed(current.id), None).clicked();
        });
        egui::ScrollArea::vertical().id_salt("nav-scroll").auto_shrink(false).show(ui, |ui| {
            ui.spacing_mut().item_spacing.y = 2.0;
            let menu = pins::get().menu;
            let item = |ui: &mut egui::Ui, s: &'static Screen, events: &mut Vec<Ev>| {
                let r = style::nav(ui, style::icon_for(s.id), t(s.title), on_screen && current.id == s.id, None);
                if r.clicked() {
                    events.push(Ev::Go(s.id));
                }
                r.context_menu(|ui| {
                    if let Some(at) = menu.iter().position(|id| id == s.id) {
                        for (text, to) in [(("Move up", "Alih ke atas"), at.wrapping_sub(1)), (("Move down", "Alih ke bawah"), at + 1)] {
                            if ui.add_enabled(to < menu.len(), egui::Button::new(t(text))).clicked() {
                                pins::change(|m| pins::shift(&mut m.menu, at, to));
                                ui.close();
                            }
                        }
                    }
                    let label = if menu.iter().any(|id| id == s.id) { t(("Take out of the menu", "Keluarkan dari menu")) } else { t(("Keep in the menu", "Simpan dalam menu")) };
                    if ui.button(label).clicked() {
                        pins::flip(s.id, t(s.title));
                        ui.close();
                    }
                    if ui.button(t(("Arrange menu and Home", "Susun menu dan Utama"))).clicked() {
                        events.push(Ev::Arrange);
                        ui.close();
                    }
                });
                r
            };
            let mine: Vec<&'static Screen> = visible(&self.me).collect();
            let find = |id: &str| mine.iter().copied().find(|s| s.id == id);
            for (at, s) in menu.iter().enumerate().filter_map(|(i, id)| Some((i, find(id)?))) {
                // its own ids: the same screen may also be listed further down
                let r = ui.push_id("mine", |ui| item(ui, s, events)).inner;
                // drag a page to where it should be
                let d = ui.interact(r.rect, r.id.with("drag"), egui::Sense::drag());
                d.dnd_set_drag_payload(at);
                if let Some(from) = d.dnd_hover_payload::<usize>().filter(|from| **from != at) {
                    let y = if *from < at { r.rect.bottom() } else { r.rect.top() };
                    ui.painter().hline(r.rect.x_range(), y, egui::Stroke::new(3.0, style::accent()));
                    ui.set_cursor_icon(egui::CursorIcon::Grabbing);
                }
                if let Some(from) = d.dnd_release_payload::<usize>() {
                    pins::change(|m| pins::shift(&mut m.menu, *from, at));
                }
            }
            let heading = |ui: &mut egui::Ui, text: &str| {
                ui.add_space(2.0);
                ui.horizontal(|ui| {
                    ui.add_space(10.0);
                    ui.label(egui::RichText::new(text).font(style::bold(12.5)).color(ui.visuals().weak_text_color()));
                });
            };
            // settings, team and connections live on the Settings home, not in this list
            heading(ui, t(("More", "Lagi")));
            let out: Vec<&str> = hub::EVERYDAY.iter().copied().filter(|id| !menu.iter().any(|m| m == id)).collect();
            let rest = (("Other pages", "Halaman lain"), style::Icon::File, &out[..]);
            for (g, (title, icon, ids)) in hub::GROUPS.iter().chain([&rest]).enumerate() {
                let items: Vec<_> = ids.iter().filter_map(|id| find(id)).collect();
                if items.is_empty() {
                    continue;
                }
                let open = self.open_group == Some(g);
                let here = !open && on_screen && ids.contains(&current.id);
                if style::nav(ui, *icon, t(*title), here, Some(open)).clicked() {
                    self.open_group = (!open).then_some(g);
                    self.show_group = !open;
                }
                if open {
                    let inside = ui.indent(("group", g), |ui| {
                        for s in items {
                            item(ui, s, events);
                        }
                    });
                    if std::mem::take(&mut self.show_group) {
                        inside.response.scroll_to_me(None);
                    }
                }
            }
        });
        if hub {
            self.open_hub();
        }
    }

    fn main(&mut self, ui: &mut egui::Ui, events: &mut Vec<Ev>) {
        let s = self.page.screen;
        let mut reload = false;
        if hub::listed(s.id) && ui.button(t(("< All settings", "< Semua tetapan"))).clicked() {
            self.hub = true;
            return;
        }
        let is_list = s.rows != "." && s.id != "home";
        if s.id != "home" {
            let count = Some(view::shown(self.page.rows(), &self.page.search).len()).filter(|n| is_list && *n > 0);
            reload |= style::header(ui, t(s.title), count, i18n::hint(s.id), s.id);
        }
        let mut save_csv = std::mem::take(&mut self.want_csv) && (is_list || s.group == 2);
        let object = if s.rows == "." { self.page.list.ok().map_or(Value::Null, |v| facts::for_buttons(s.id, v)) } else { Value::Null };
        // not an error: this shop has never connected its Bukku account
        let unconnected = matches!(&self.page.list.val, Some(Err(e)) if e.code == "bukku_off");
        let offered: Vec<&'static screens::Action> = s.top.iter().filter(|a| !unconnected && view::offered(a, &self.me, &object, &Value::Null)).collect();
        // every report can be taken away as a spreadsheet
        let report = s.group == 2 && s.id != "sst-return" && self.page.list.ok().is_some();
        if s.id != "home" && s.id != "assistant" && (is_list || report || !offered.is_empty()) {
            ui.horizontal_wrapped(|ui| {
                if is_list {
                    let hint = t(("Filter this list", "Tapis senarai ini"));
                    ui.scope(|ui| {
                        style::outlined(ui);
                        let r = ui.add(egui::TextEdit::singleline(&mut self.page.search).align(egui::Align2::LEFT_CENTER).hint_text(hint).margin(egui::Margin::symmetric(12, 8)).desired_width(220.0));
                        if std::mem::take(&mut self.focus_filter) {
                            r.request_focus();
                        }
                        r.on_hover_text(keys::tip(hint, "filter"));
                    });
                }
                // an edit needs the current values first
                if let Some(a) = view::action_buttons(ui, offered, true, |a| !a.edit || !object.is_null()) {
                    events.push(Ev::Do(Click::new(a, object.clone())));
                }
                if is_list && !s.board && !self.page.rows().is_empty() {
                    style::menu_of_ticks(ui, t(("Columns", "Lajur")), |ui| {
                        let rows = self.page.rows();
                        let standard = view::columns(rows, s.cols);
                        let mut on = pins::cols(s.id).unwrap_or_else(|| standard.clone());
                        for c in view::choices(rows, s.cols) {
                            let mut tick = on.contains(&c);
                            // the last one stays: a list without columns shows nothing
                            if ui.add_enabled_ui(!tick || on.len() > 1, |ui| style::check(ui, &mut tick, i18n::label(&c))).inner.changed() {
                                on.retain(|x| *x != c);
                                if tick {
                                    on.push(c);
                                }
                                pins::set_cols(s.id, (on != standard).then(|| on.clone()));
                            }
                        }
                        ui.separator();
                        if ui.add_enabled(pins::cols(s.id).is_some(), egui::Button::new(t(("Standard columns", "Lajur asal")))).clicked() {
                            pins::set_cols(s.id, None);
                        }
                    });
                }
                if report {
                    save_csv |= ui.button(t(("Save as spreadsheet", "Simpan sebagai hamparan"))).on_hover_text(keys::text("csv")).clicked();
                }
            });
        }
        if let Some(v) = self.page.list.ok().filter(|_| save_csv) {
            let name = format!("laris-{}.csv", s.id);
            if let Some(path) = rfd::FileDialog::new().set_file_name(&name).add_filter("CSV (Excel)", &["csv"]).save_file() {
                match std::fs::write(&path, export::csv(t(s.title), v)) {
                    Ok(()) => toast::push(toast::Kind::Success, format!("{} {}", t(("Saved to", "Disimpan ke")), path.display())),
                    Err(e) => toast::push(toast::Kind::Error, format!("{}: {e}", t(("Could not save the file", "Fail tidak dapat disimpan")))),
                }
            }
        }
        if !self.page.filters.is_empty() {
            ui.add_space(6.0);
            ui.horizontal_wrapped(|ui| {
                for (f, v) in self.page.filters.iter().zip(&mut self.page.values) {
                    if f.kind == "bool" {
                        let mut on = v == "true";
                        if style::check(ui, &mut on, i18n::label(f.key)).changed() {
                            *v = if on { "true".into() } else { String::new() };
                            reload = true;
                        }
                        continue;
                    }
                    ui.label(i18n::label(f.key));
                    if f.options.is_empty() {
                        let r = ui.add(egui::TextEdit::singleline(v).align(egui::Align2::LEFT_CENTER).desired_width(120.0));
                        reload |= r.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter));
                    } else {
                        let shown = |o: &str| i18n::choice(f.key, o).map_or_else(|| o.replace('_', " "), str::to_string);
                        egui::ComboBox::from_id_salt(f.key).selected_text(shown(v)).show_ui(ui, |ui| {
                            for o in &f.options {
                                reload |= ui.selectable_value(v, o.to_string(), shown(o)).changed();
                            }
                        });
                    }
                }
                reload |= ui.button(t(("Show", "Papar"))).clicked();
            });
        }
        ui.add_space(8.0);
        if reload {
            self.page.reload(&ui.ctx().clone(), &self.client);
        }
        if let Some(at) = self.page.offline {
            let mins = at.elapsed().as_secs() / 60;
            let ago = if mins == 0 { t(("just now", "sebentar tadi")).to_string() } else { format!("{mins} {}", t(("min ago", "min lalu"))) };
            style::banner(ui, style::ORANGE, &format!("{} {ago}.", t(("Cannot reach the server. This is what was shown", "Tidak dapat sambung ke pelayan. Ini yang dipaparkan"))));
        }
        if !self.page.list.busy() && self.page.list.val.is_none() {
            style::empty(ui, style::Icon::Search, t(("Nothing to show yet", "Belum ada apa-apa")), t(("Fill in the boxes above, then press Show.", "Isi kotak di atas, kemudian tekan Papar.")));
            return;
        }
        if unconnected {
            style::empty(ui, style::Icon::Money, t(("Not connected yet", "Belum disambung")), t(("Connect your Bukku company once in the browser, under Money owed. Then come back here.", "Sambungkan syarikat Bukku anda sekali dalam pelayar, di bawah Wang tertunggak. Kemudian kembali ke sini.")));
            ui.add_space(12.0);
            ui.vertical_centered(|ui| {
                if ui.add(style::primary(t(("Open it in the browser", "Buka dalam pelayar")))).clicked() {
                    open(ui.ctx(), format!("{}/#/receivables", self.client.base));
                }
            });
            return;
        }
        if s.id == "assistant" {
            let suggestions = self.page.list.ok().cloned().unwrap_or(Value::Null);
            match self.chat.show(ui, &self.client, &suggestions) {
                Some(chat::Open::Screen(id)) => events.push(Ev::Go(id)),
                Some(chat::Open::Doc(id)) => events.push(Ev::OpenDoc(id)),
                None => {}
            }
            return;
        }
        if s.id == "account" && self.me.get("photo").is_some() {
            let new_photo = ui
                .horizontal(|ui| {
                    let (rect, _) = ui.allocate_exact_size(egui::Vec2::splat(56.0), egui::Sense::hover());
                    photo::avatar(ui.painter(), rect.center(), 28.0, self.me["name"].as_str().unwrap_or("?"), self.me["photo"].as_str());
                    ui.vertical(|ui| {
                        let new = ui.horizontal(|ui| photo::choose(ui, self.me["photo"].is_string())).inner;
                        ui.weak(t(("Your picture. The people of your business see it, customers do not.", "Gambar anda. Orang dalam perniagaan anda melihatnya, pelanggan tidak.")));
                        new
                    })
                    .inner
                })
                .inner;
            if let Some(photo) = new_photo {
                self.saving_photo = save_photo(ui.ctx(), &self.client, "/api/me/photo".into(), photo);
            }
            ui.add_space(10.0);
        }
        if s.id == "shop" {
            // two panes that scroll on their own
            view::loaded(ui, &self.page.list, |ui, v| self.shop.show(ui, &self.client, v));
            return;
        }
        // no box is being typed in and nothing lies over the page
        let hands_free = ui.memory(|m| m.focused()).is_none() && self.form.is_none() && self.review.is_none() && self.result.is_none() && self.palette.is_none() && !self.sheet;
        let begin = self.main_action();
        let mut picked = None;
        let mut check_now = false;
        let mut hide_gone = false;
        egui::ScrollArea::vertical().id_salt(s.id).auto_shrink(false).show(ui, |ui| {
            view::loaded(ui, &self.page.list, |ui, v| {
                if s.id == "status" {
                    check_now = status::page(ui, v);
                } else if s.id == "storage" {
                    pages::storage(ui, v);
                } else if s.id == "closing" {
                    pages::closing(ui, v);
                } else if s.id == "mail-words" {
                    events.extend(pages::words(ui, s, v).map(Ev::Do));
                } else if s.id == "layout" {
                    events.extend(self.layout.show(ui, &self.client, s).map(Ev::Do));
                } else if s.id == "features" {
                    events.extend(pages::features(ui, s, v).map(Ev::Do));
                } else if s.id == "sst-return" {
                    events.extend(pages::sst(ui, s, v).map(Ev::Do));
                } else if s.id == "home" {
                    home(ui, v, &self.me, events);
                } else if s.rows == "." {
                    // lists shown below as their own tables are not repeated here
                    let mut v = facts::tidy(s.id, v);
                    if let Some(o) = v.as_object_mut() {
                        s.subs.iter().for_each(|x| {
                            o.remove(x.rows);
                        });
                    }
                    // settings: the facts in the order of their form, and a click on one opens it there
                    match s.top.iter().find(|a| a.edit && view::offered(a, &self.me, &v, &Value::Null)) {
                        Some(action) => {
                            let fields: Vec<&str> = view::parse_fields(action.fields).iter().map(|f| f.key).collect();
                            if let Some(key) = view::facts(ui, &v, &fields, &fields, &[]) {
                                events.push(Ev::Do(Click { focus: Some(key), ..Click::new(action, object.clone()) }));
                            }
                            view::nested_parts(ui, s.id, &v);
                        }
                        None if facts::show(ui, s.id, &v) => {}
                        None => view::value(ui, s.id, &v),
                    }
                    if let Some(subs) = &self.page.subs {
                        let mut clicks = Vec::new();
                        subs.show(ui, &self.me, self.page.list.ok().unwrap_or(&Value::Null), &mut clicks);
                        events.extend(clicks.into_iter().map(Ev::Do));
                    }
                } else {
                    // totals that came with the list (money owed)
                    if let Some(o) = v.as_object() {
                        let totals: Vec<_> = o.iter().filter(|(k, x)| k.as_str() != s.rows && x.is_string() && !view::hidden(k)).map(|(k, x)| (i18n::label(k), view::show(k, x))).collect();
                        style::stats(ui, &totals);
                    }
                    // revoked entries leave the list; a tick box brings them back
                    let all = self.page.rows();
                    let gone = all.iter().filter(|r| r["revoked"] == true).count();
                    let key = egui::Id::unique(("show-revoked", s.id));
                    let mut show_gone = ui.data_mut(|d| d.get_temp::<bool>(key).unwrap_or(false));
                    if gone > 0 && style::check(ui, &mut show_gone, format!("{} ({gone})", t(("Show revoked", "Tunjuk yang dibatalkan")))).changed() {
                        ui.data_mut(|d| d.insert_temp(key, show_gone));
                    }
                    hide_gone = !show_gone;
                    let mut rows: Vec<Value> = self.page.rows().iter().filter(|r| show_gone || r["revoked"] != true).cloned().collect();
                    view::sort(s.id, &mut rows);
                    let rows = rows.as_slice();
                    let index = if s.board {
                        board(ui, rows, &self.page.search)
                    } else {
                        let selected = self.page.selected.as_ref().map(|r| &r.row);
                        let cols = pins::cols(s.id).map_or_else(|| s.cols.to_string(), |c| c.join(" "));
                        let mut clicks = Vec::new();
                        let index = view::table(ui, s.id, rows, &cols, &self.page.search, selected, &[], &self.me, &Value::Null, &mut clicks);
                        events.extend(clicks.into_iter().map(Ev::Do));
                        index
                    };
                    // nothing here yet: the way to begin is right there
                    if let Some(a) = begin.filter(|_| rows.is_empty()) {
                        ui.add_space(12.0);
                        ui.vertical_centered(|ui| {
                            if ui.add(style::primary(t(a.label))).clicked() {
                                events.push(Ev::Do(Click::new(a, Value::Null)));
                            }
                        });
                    }
                    picked = index.and_then(|i| rows.get(i).cloned());
                    // J / Down and K / Up move through the list when no box is being typed in
                    if !s.board && picked.is_none() && hands_free {
                        let step = ui.input(|i| i32::from(i.key_pressed(egui::Key::J) || i.key_pressed(egui::Key::ArrowDown)) - i32::from(i.key_pressed(egui::Key::K) || i.key_pressed(egui::Key::ArrowUp)));
                        if step != 0 {
                            picked = view::step_row(rows, &self.page.search, self.page.selected.as_ref().map(|r| &r.row), step).and_then(|i| rows.get(i).cloned());
                        }
                    }
                }
            });
        });
        if hide_gone && self.page.selected.as_ref().is_some_and(|r| r.row["revoked"] == true) {
            self.page.selected = None;
        }
        if check_now {
            // only on request: this is when the server calls the outside services
            let client = self.client.clone();
            self.page.list = Load::start(ui.ctx(), move || client.call("GET", "/api/system/health?live=1&force=1", Body::None).map(|r| r.json()));
        }
        // Enter or a double click opens what the row stands for, F2 changes it, Escape closes it
        let (mut enter, change, esc) = if hands_free { ui.input(|i| (i.key_pressed(egui::Key::Enter), i.key_pressed(egui::Key::F2), i.key_pressed(egui::Key::Escape))) } else { (false, false, false) };
        enter |= picked.is_some() && ui.input(|i| i.pointer.button_double_clicked(egui::PointerButton::Primary));
        if let Some(row) = picked {
            self.page.select(&ui.ctx().clone(), &self.client, &self.me, row);
        }
        let Some(r) = self.page.selected.as_ref().filter(|_| enter || change || esc) else { return };
        let merged = r.merged();
        if esc {
            self.page.selected = None;
        } else if let Some(id) = merged.get(s.doc).and_then(Value::as_str).filter(|_| enter) {
            events.push(Ev::OpenDoc(id.to_string()));
        } else if s.detail.is_empty() || r.detail.ok().is_some() {
            if let Some(a) = s.row.iter().find(|a| a.edit && view::offered(a, &self.me, &merged, &Value::Null)) {
                events.push(Ev::Do(Click::new(a, merged)));
            }
        }
    }

    /// The side panel for the selected row.
    fn record(&mut self, ui: &mut egui::Ui, events: &mut Vec<Ev>) {
        let Some(r) = &self.page.selected else { return };
        let s = self.page.screen;
        let merged = r.merged();
        let mut close = false;
        let title = ["name", "label", "doc_no", "bill_no", "title", "customer", "email", "product_name"].into_iter().find(|k| merged[*k].is_string() || merged[*k].as_object().is_some_and(view::two));
        let name = title.map_or_else(|| t(s.title).to_string(), |k| view::plain(&merged[k]));
        let name = name.as_str();
        ui.horizontal(|ui| {
            let (rect, _) = ui.allocate_exact_size(egui::vec2(40.0, 40.0), egui::Sense::hover());
            photo::avatar(ui.painter(), rect.center(), 20.0, name, merged["photo"].as_str());
            ui.vertical(|ui| {
                ui.set_width((ui.available_width() - 50.0).max(80.0));
                ui.spacing_mut().item_spacing.y = 0.0;
                ui.add(egui::Label::new(egui::RichText::new(name).font(style::bold(19.0))).wrap());
                match merged["status"].as_str() {
                    Some(raw) => {
                        style::chip(ui, &view::show("status", &merged["status"]), style::status_hue(raw));
                    }
                    None => {
                        ui.weak(t(s.title));
                    }
                }
            });
            close = style::round_button(ui, style::Icon::Cross, t(("Close", "Tutup")));
        });
        ui.add_space(4.0);
        let doc_id = merged.get(s.doc).and_then(Value::as_str);
        if let Some(id) = doc_id {
            // an order's own next step is the main button there
            let words = t(("Open document", "Buka dokumen"));
            if ui.add(if s.id == "jobs" { egui::Button::new(words) } else { style::primary(words) }).clicked() {
                events.push(Ev::OpenDoc(id.to_string()));
            }
        }
        let offered: Vec<&'static screens::Action> = s.row.iter().filter(|a| view::offered(a, &self.me, &merged, &Value::Null)).collect();
        if let (true, Some(c)) = (s.id == "jobs", r.subs.order()) {
            let claims: Vec<&'static screens::Action> = screen("claims").row.iter().filter(|a| view::allowed(&self.me, a.perm)).collect();
            if let Some((a, row)) = order::show(ui, c, &merged, &offered, &claims) {
                events.push(Ev::Do(Click::new(a, row)));
            }
            ui.add_space(6.0);
        }
        // editing waits for the detail so that no field is saved from half the data
        let loaded = s.detail.is_empty() || r.detail.ok().is_some();
        let edit = offered.iter().copied().find(|a| a.edit && ["Edit", "Change"].contains(&a.label.0));
        if let Some(a) = view::action_bar(ui, offered, doc_id.is_none(), |a| !a.edit || loaded) {
            events.push(Ev::Do(Click::new(a, merged.clone())));
        }
        // a server that keeps pictures sends the field, even when it is empty
        if s.id == "suppliers" && merged.get("photo").is_some() && s.row.iter().any(|a| a.path.ends_with("/profile") && view::offered(a, &self.me, &merged, &Value::Null)) {
            let new_photo = ui.horizontal_wrapped(|ui| photo::choose(ui, merged["photo"].is_string())).inner;
            if let (Some(photo), Some(id)) = (new_photo, merged["id"].as_str()) {
                self.saving_photo = save_photo(ui.ctx(), &self.client, format!("/api/suppliers/{id}/profile"), photo);
            }
        }
        ui.add_space(8.0);
        let mut shown = merged.clone();
        if let Some(o) = shown.as_object_mut() {
            s.subs.iter().filter(|x| x.get.is_empty()).for_each(|x| {
                o.remove(x.rows);
            });
            o.remove("status");
        }
        if r.detail.busy() {
            ui.spinner();
        }
        if let Some(Err(e)) = &r.detail.val {
            view::error_line(ui, e);
        }
        // the facts in the order of the edit form; a click on one opens the form there
        let fields: Vec<&str> = edit.filter(|_| loaded).map(|a| view::parse_fields(a.fields).iter().map(|f| f.key).collect()).unwrap_or_default();
        let order: Vec<&str> = fields.iter().copied().chain(s.cols.split_whitespace()).collect();
        if let (Some(key), Some(action)) = (view::facts(ui, &shown, &order, &fields, title.as_slice()), edit) {
            events.push(Ev::Do(Click { focus: Some(key), ..Click::new(action, merged.clone()) }));
        }
        view::nested_parts(ui, "record", &shown);
        let mut clicks = Vec::new();
        r.subs.show(ui, &self.me, &merged, &mut clicks);
        events.extend(clicks.into_iter().map(Ev::Do));
        if close {
            self.page.selected = None;
        }
    }

    /// A quote or supplier document.
    fn document(&mut self, ui: &mut egui::Ui, events: &mut Vec<Ev>) {
        let Some(d) = &self.doc else { return };
        let mut back = false;
        ui.horizontal(|ui| back = ui.button(format!("< {}", t(self.page.screen.title))).clicked());
        ui.add_space(4.0);
        view::loaded(ui, &d.detail, |ui, v| {
            let doc = &v["doc"];
            let money = |ui: &mut egui::Ui, key: &str, v: &Value, big: bool| {
                let text = egui::RichText::new(format!("{} {}", doc["currency"].as_str().unwrap_or(""), view::show(key, v))).font(if big { style::bold(18.0) } else { style::regular(14.5) });
                ui.label(text);
            };
            ui.horizontal(|ui| {
                ui.vertical(|ui| {
                    ui.spacing_mut().item_spacing.y = 2.0;
                    ui.horizontal(|ui| {
                        ui.label(egui::RichText::new(doc["doc_no"].as_str().unwrap_or("-")).font(style::bold(24.0)));
                        style::chip(ui, &view::show("status", &doc["status"]), style::status_hue(doc["status"].as_str().unwrap_or("")));
                    });
                    let mut line = doc["party"]["name"].as_str().unwrap_or("-").to_string();
                    if doc["valid_until"].is_string() {
                        line += &format!("  \u{b7}  {} {}", i18n::label("valid_until"), view::show("valid_until", &doc["valid_until"]));
                    }
                    ui.weak(line);
                });
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    ui.label(egui::RichText::new(format!("{} {}", doc["currency"].as_str().unwrap_or(""), view::show("total", &doc["total"]))).font(style::bold(24.0)));
                });
            });
            ui.add_space(6.0);
            if let Some(id) = v["job_id"].as_str().filter(|_| view::switched_on(&self.me, "jobs")) {
                if ui.add(style::primary(t(("Open the order", "Buka pesanan")))).clicked() {
                    events.push(Ev::Order(id.to_string()));
                }
                ui.add_space(6.0);
            }
            let offered = DOC_ACTIONS.iter().filter(|a| view::offered(a, &self.me, doc, &Value::Null)).collect();
            if let Some(a) = view::action_bar(ui, offered, true, |_| true) {
                let mut row = doc.clone();
                // headings between the lines are not lines of their own
                row["lines"] = v["lines"].as_array().into_iter().flatten().filter(|l| l["is_header"] != true).cloned().collect();
                events.push(Ev::Do(Click::new(a, row)));
            }
            ui.add_space(4.0);
            // src/api/mail_events.py writes this in place of the message when the address refused it
            if v["messages"].as_array().and_then(|m| m.iter().rfind(|m| m["direction"] == "out")).is_some_and(|m| m["body"] == view::LOST) {
                style::banner(ui, style::ORANGE, t(("The email did not arrive. Check the customer's email address, then send the quote again.", "E-mel tidak sampai. Semak alamat e-mel pelanggan, kemudian hantar sebut harga sekali lagi.")));
            }
            if doc["flags"]["needs_review"] == true {
                style::banner(ui, style::ORANGE, t(("Some lines still need a review.", "Ada baris yang masih perlu disemak.")));
            }
            if doc["flags"]["cost_is_stale"] == true {
                style::banner(ui, style::ORANGE, t(("A supplier cost has changed since pricing.", "Kos pembekal telah berubah sejak penetapan harga.")));
            }
            let mut clicks = Vec::new();
            if let Some(lines) = v["lines"].as_array() {
                view::table(ui, "lines", lines, "line_no description qty uom unit_price discount_pct tax_rate needs_review review_reason", "", None, LINE_ACTIONS, &self.me, doc, &mut clicks);
            }
            if let Some(p) = d.preview.ok() {
                // the sums under the lines, at the right, the way they stand on paper
                for (k, big) in [("subtotal", false), ("tax_total", false), ("total", true)] {
                    if p[k].is_null() {
                        continue;
                    }
                    let line = egui::vec2(ui.available_width(), if big { 28.0 } else { 20.0 });
                    ui.allocate_ui_with_layout(line, egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        ui.add_space(14.0);
                        money(ui, k, &p[k], big);
                        ui.weak(i18n::label(k));
                    });
                }
                if let Some(ch) = p["channels"].as_array() {
                    ui.add_space(8.0);
                    style::section(ui, t(("Send channels", "Saluran penghantaran")));
                    ui.horizontal_wrapped(|ui| {
                        for c in ch {
                            let ready = c["available"] == true;
                            let to = if ready { c["to_hint"].as_str().unwrap_or("") } else { t(("not on file", "tiada dalam rekod")) };
                            style::chip(ui, &format!("{}: {to}", c["channel"].as_str().unwrap_or("")), if ready { style::GREEN } else { style::SLATE });
                        }
                    });
                }
            }
            // everything else the server chose to send (absent fields stay absent), folded away
            let mut more = v.clone();
            if let Some(o) = more.as_object_mut() {
                o.remove("lines");
                o.remove("doc");
                o.retain(|_, x| x.as_array().is_none_or(|a| !a.is_empty()));
            }
            ui.add_space(6.0);
            view::nested_parts(ui, "doc-more", &more);
            ui.add_space(6.0);
            egui::CollapsingHeader::new(t(("All details", "Semua butiran"))).show(ui, |ui| view::value(ui, "doc-all", doc));
            d.subs.show(ui, &self.me, doc, &mut clicks);
            events.extend(clicks.into_iter().map(Ev::Do));
        });
        if back {
            self.doc = None;
        }
    }
}

/// Jobs as To do / Doing / Done. Returns the picked row.
fn board(ui: &mut egui::Ui, rows: &[Value], search: &str) -> Option<usize> {
    let needle = search.to_lowercase();
    let mut picked = None;
    ui.columns(3, |cols| {
        for (col, status) in cols.iter_mut().zip(["todo", "doing", "done"]) {
            let mine: Vec<(usize, &Value)> = rows
                .iter()
                .enumerate()
                .filter(|(_, r)| r["status"] == status && (needle.is_empty() || r.to_string().to_lowercase().contains(&needle)))
                .collect();
            let hue = style::status_hue(status);
            col.horizontal(|ui| {
                let (dot, _) = ui.allocate_exact_size(egui::vec2(12.0, 12.0), egui::Sense::hover());
                ui.painter().circle_filled(dot.center(), 6.0, hue);
                // a long name is cut short: it may not push the next column aside
                ui.scope(|ui| {
                    ui.set_max_width((ui.available_width() - 28.0).max(20.0));
                    ui.add(egui::Label::new(egui::RichText::new(i18n::status(status).unwrap_or(status)).font(style::bold(16.0))).truncate());
                });
                ui.weak(mine.len().to_string());
            });
            if mine.is_empty() {
                style::card(col, |ui| {
                    ui.set_width(ui.available_width());
                    ui.weak(t(("No jobs here.", "Tiada kerja di sini.")));
                });
            }
            for (i, r) in mine.into_iter().take(100) {
                let name = r["label"].as_str().unwrap_or("-");
                let inner = egui::Frame::new()
                    .fill(col.visuals().window_fill)
                    .stroke(col.visuals().widgets.noninteractive.bg_stroke)
                    .corner_radius(theme::r(12.0))
                    .inner_margin(egui::Margin::same(12))
                    .show(col, |ui| {
                        ui.set_width(ui.available_width());
                        ui.style_mut().interaction.selectable_labels = false;
                        ui.label(egui::RichText::new(name).font(style::bold(15.0)));
                        ui.label(r["customer"].as_str().unwrap_or("-"));
                        if !r["total"].is_null() {
                            ui.label(format!("RM {}", view::show("total", &r["total"])));
                        }
                        ui.horizontal_wrapped(|ui| {
                            let late = r["overdue"] == true;
                            let due = format!("{}: {}", i18n::label("due_on"), view::show("due_on", &r["due_on"]));
                            if let Some(stage) = r["stage"].as_str() {
                                style::chip(ui, &view::show("stage", &r["stage"]), if stage == "paid" { style::GREEN } else { style::ORANGE });
                            }
                            style::chip(ui, &due, if late { style::RED } else { style::SLATE });
                            if r["priority"] == "high" {
                                style::chip(ui, i18n::status("high").unwrap_or("High"), style::ORANGE);
                            }
                            if let Some(who) = r["assignee"]["name"].as_str() {
                                style::chip(ui, who, style::SLATE);
                            }
                        });
                    });
                let card = inner.response.interact(egui::Sense::click()).on_hover_cursor(egui::CursorIcon::PointingHand);
                card.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, name));
                if card.hovered() {
                    col.painter().rect_stroke(card.rect, theme::r(12.0), egui::Stroke::new(1.5, hue), egui::StrokeKind::Inside);
                }
                if card.clicked() {
                    picked = Some(i);
                }
            }
        }
    });
    picked
}

/// Keys that cannot be changed, for the list of shortcuts.
const FIXED_KEYS: &[(i18n::L, &str)] = &[
    (("Save the form", "Simpan borang"), "Ctrl+S"),
    (("Close the form", "Tutup borang"), "Esc"),
    (("Next row, row before", "Baris seterusnya, sebelumnya"), "J, K"),
    (("Open the chosen row", "Buka baris yang dipilih"), "Enter"),
    (("Edit the chosen row", "Sunting baris yang dipilih"), "F2"),
    (("Bigger, smaller, normal", "Besar, kecil, biasa"), "Ctrl + - 0"),
];

/// What can be waiting: (name, where its number is in the answer, the screen that lists it, late or not).
const WAITING: &[(i18n::L, &str, &str, bool)] = &[
    (("Jobs late", "Kerja lewat"), "/jobs_overdue", "jobs", true),
    (("Jobs due today", "Kerja perlu siap hari ini"), "/jobs_due_today", "jobs", false),
    (("Customers waiting for an answer", "Pelanggan menunggu jawapan"), "/enquiries_waiting", "inbox", false),
    (("Quotes to approve", "Sebut harga untuk diluluskan"), "/drafts_waiting", "tracker", false),
    (("Payments to check", "Bayaran untuk disemak"), "/payments_to_check", "claims", false),
    (("Bills to pay in 7 days", "Bil perlu dibayar dalam 7 hari"), "/bills_due", "payables", false),
    (("Documents to check", "Dokumen perlu disemak"), "/needs_review", "supplier-docs", false),
    (("Quotes not finished", "Sebut harga belum selesai"), "/open_quotes", "tracker", false),
    (("Customers to follow up", "Pelanggan perlu disusuli"), "/followups_pending", "followups", false),
    (("Prices out of date", "Harga sudah lapuk"), "/stale_quotes", "alerts", false),
];

fn home(ui: &mut egui::Ui, v: &Value, me: &Value, events: &mut Vec<Ev>) {
    let can = |id: &str| visible(me).find(|s| s.id == id);
    let mine = pins::get();
    ui.horizontal_wrapped(|ui| {
        ui.label(egui::RichText::new(format!("{}, {}", t(("Hello", "Hai")), me["name"].as_str().unwrap_or(""))).font(style::bold(26.0)));
        ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
            let starts: Vec<_> = mine.buttons.iter().filter_map(|id| keys::button(id)).filter(|(s, a)| can(s.id).is_some() && view::offered(a, me, &Value::Null, &Value::Null)).map(|x| x.1).collect();
            // drawn from the right edge, so the main one comes last
            for (i, a) in starts.iter().enumerate().rev() {
                let button = if i == 0 { style::primary(t(a.label)) } else { egui::Button::new(t(a.label)) };
                if ui.add(button).clicked() {
                    events.push(Ev::Do(Click::new(a, Value::Null)));
                }
            }
        });
    });
    ui.add_space(12.0);
    // a shop with no customer or no quote yet: the first steps, one press each
    let customers = v.pointer("/contacts/customers").and_then(Value::as_u64);
    let quoted = v["recent_documents"].as_array().is_some_and(|d| !d.is_empty());
    if me["role"] == "owner" && customers.is_some() && (customers == Some(0) || !quoted) {
        let steps: [(i18n::L, &'static str, bool); 3] = [
            (("Write your business details", "Tulis butiran perniagaan anda"), "settings", false),
            (("Add your first customer", "Tambah pelanggan pertama anda"), "customers", customers != Some(0)),
            (("Make your first quote", "Buat sebut harga pertama anda"), "tracker", quoted),
        ];
        style::section(ui, t(("Start here", "Mula di sini")));
        style::card(ui, |ui| {
            ui.set_width(ui.available_width());
            ui.spacing_mut().item_spacing.y = 0.0;
            for (i, (title, go, _)) in steps.iter().filter(|s| !s.2 && can(s.1).is_some()).enumerate() {
                if style::count_row(ui, i as u64 + 1, false, t(*title), i > 0) {
                    events.push(Ev::Go(go));
                }
            }
        });
        ui.add_space(16.0);
    }
    // only what has something in it, and only what this person may open (a count the server left out is not drawn)
    let due: Vec<_> = WAITING.iter().filter_map(|w| Some((v.pointer(w.1)?.as_u64().filter(|n| *n > 0)?, w))).filter(|(_, w)| can(w.2).is_some()).collect();
    let today = |ui: &mut egui::Ui, events: &mut Vec<Ev>| {
        style::section(ui, t(("Needs you now", "Perlu tindakan anda")));
        style::card(ui, |ui| {
            ui.set_width(ui.available_width());
            ui.spacing_mut().item_spacing.y = 0.0;
            if due.is_empty() {
                ui.add_space(8.0);
                ui.label(t(("Nothing is waiting for you.", "Tiada yang menunggu anda.")));
                ui.add_space(8.0);
            }
            for (i, (n, (title, _, go, late))) in due.iter().enumerate() {
                if style::count_row(ui, *n, *late, t(*title), i > 0) {
                    events.push(Ev::Go(go));
                }
            }
        });
    };
    let jobs = v["jobs"].as_object().filter(|_| can("jobs").is_some());
    let board = |ui: &mut egui::Ui, events: &mut Vec<Ev>| {
        let Some(j) = jobs else { return };
        style::section(ui, t(("Jobs", "Kerja")));
        style::card(ui, |ui| {
            ui.set_width(ui.available_width());
            ui.spacing_mut().item_spacing.y = 0.0;
            for (i, k) in ["todo", "doing", "done"].iter().enumerate() {
                if style::count_row(ui, j.get(*k).and_then(Value::as_u64).unwrap_or(0), false, i18n::status(k).unwrap_or(k), i > 0) {
                    events.push(Ev::Go("jobs"));
                }
            }
        });
    };
    let table = |ui: &mut egui::Ui, events: &mut Vec<Ev>, title: i18n::L, key: &str, cols: &str| {
        let rows = v[key].as_array().map_or(&[][..], Vec::as_slice);
        style::section(ui, t(title));
        if let Some(i) = view::table(ui, key, rows, cols, "", None, &[], me, &Value::Null, &mut Vec::new()) {
            match rows[i]["document_id"].as_str().or_else(|| rows[i]["id"].as_str().filter(|_| key == "recent_documents")) {
                Some(id) => events.push(Ev::OpenDoc(id.to_string())),
                None => events.push(Ev::Go(if key == "recent_contacts" { "contacts" } else { "inbox" })),
            }
        }
    };
    let filled = |key: &str| v[key].as_array().is_some_and(|r| !r.is_empty());
    let shown: Vec<&str> = mine
        .home
        .iter()
        .filter(|p| p.1)
        .map(|p| p.0.as_str())
        .filter(|id| match *id {
            "jobs" => jobs.is_some(),
            "info" => filled("waiting_for_info") && can("inbox").is_some(),
            "replies" => filled("customer_replies"),
            "recent" => filled("recent_documents"),
            "people" => filled("recent_contacts") && can("contacts").is_some(),
            _ => true,
        })
        .collect();
    let part = |ui: &mut egui::Ui, id: &str, events: &mut Vec<Ev>| match id {
        "needs" => today(ui, events),
        "jobs" => board(ui, events),
        "info" => table(ui, events, ("Waiting for details from customers", "Menunggu butiran daripada pelanggan"), "waiting_for_info", "customer text at"),
        "replies" => table(ui, events, ("Customer replies", "Balasan pelanggan"), "customer_replies", "customer doc_no kind text at"),
        "recent" => table(ui, events, ("Recent documents", "Dokumen terkini"), "recent_documents", "doc_no party status total updated_at"),
        _ => table(ui, events, ("People you talked to", "Orang yang anda hubungi"), "recent_contacts", "name role last_activity"),
    };
    // the two short ones share a line when they are next to each other; a table needs the whole width
    let (width, gap, side) = (ui.available_width(), 20.0, 280.0);
    let mut i = 0;
    while i < shown.len() {
        let next = shown.get(i + 1).copied().filter(|b| width > 720.0 && matches!((shown[i], *b), ("needs", "jobs") | ("jobs", "needs")));
        if let Some(b) = next {
            ui.horizontal_top(|ui| {
                ui.spacing_mut().item_spacing.x = gap;
                for id in [shown[i], b] {
                    let w = if id == "jobs" { side } else { width - side - gap };
                    ui.allocate_ui_with_layout(egui::vec2(w, 0.0), egui::Layout::top_down(egui::Align::Min), |ui| part(ui, id, events));
                }
            });
            i += 1;
        } else {
            part(ui, shown[i], events);
        }
        i += 1;
        ui.add_space(16.0);
    }
    if ui.button(t(("Arrange this page", "Susun halaman ini"))).clicked() {
        events.push(Ev::Arrange);
    }
}

// ------------------------------------------------------------------ the app

struct App {
    server: String,
    login: Login,
    /// Every signed-in account; `active` is the one on screen. Switching needs no password.
    /// Kept sign-ins still waiting for the server.
    restoring: Vec<(remember::Saved, Load<(Client, Value)>)>,
    /// When closing the window was held back because of unsaved work.
    close_asked: Option<std::time::Instant>,
    sessions: Vec<Box<Session>>,
    active: usize,
    /// Signing in to another account or business while the others stay open.
    adding: bool,
    /// Businesses seen for an email at sign-in, so they can be offered in the switcher: (user name, business id, business name).
    known: Vec<(String, String, String)>,
    update: Load<Value>,
    update_server: String,
    about: bool,
    sidebar: bool,
    logo: Option<egui::TextureHandle>,
    settings: Option<settings::Tab>,
    confirm_reset: bool,
    /// The shortcut waiting for a new key combination, and why the last one was refused.
    capture: Option<String>,
    key_note: String,
    /// Keys that were refused because something else has them: (for this, these keys, taken by).
    key_move: Option<(String, egui::KeyboardShortcut, String)>,
    /// Adding a shortcut: what is typed to find the page or button.
    key_find: Option<String>,
    /// The same for the menu (false) or the buttons of Home (true).
    mine_find: Option<(bool, String)>,
    /// Last mouse or keyboard use, and whether the screen is hidden behind the password.
    last_active: std::time::Instant,
    locked: bool,
    unlock_pw: String,
    unlock: Load<()>,
    unlock_note: String,
}

impl App {
    fn new(ctx: &egui::Context) -> Self {
        let prefs = load_prefs();
        i18n::set_code(prefs.lang);
        theme::set_dev(prefs.dev);
        theme::set_look_quiet(theme::read_look(&prefs.look));
        keys::load(&prefs.keys);
        toast::load(&prefs.toasts);
        pins::load(&prefs.pins);
        lock::load(&prefs.lock);
        theme::set(ctx, prefs.theme);
        let logo = eframe::icon_data::from_png_bytes(include_bytes!("../icon.png")).ok().map(|i| ctx.load_texture("logo", egui::ColorImage::from_rgba_unmultiplied([i.width as usize, i.height as usize], &i.rgba), Default::default()));
        ctx.set_zoom_factor(prefs.zoom);
        let server_for_update = api::base_url(&prefs.server).unwrap_or_else(|_| api::DEFAULT_SERVER.into());
        let update = Self::start_update_check(ctx, &server_for_update);
        App {
            server: prefs.server,
            sidebar: prefs.sidebar,
            logo,
            settings: None,
            confirm_reset: false,
            capture: None,
            key_note: String::new(),
            key_move: None,
            key_find: None,
            mine_find: None,
            login: Login::default(),
            restoring: Vec::new(),
            close_asked: None,
            sessions: Vec::new(),
            active: 0,
            adding: false,
            known: Vec::new(),
            update,
            update_server: server_for_update,
            about: false,
            last_active: std::time::Instant::now(),
            locked: false,
            unlock_pw: String::new(),
            unlock: Load::default(),
            unlock_note: String::new(),
        }
    }

    /// Signs out the account on screen (or `which`); the others stay open.
    /// Tries every kept session; the sign-in screen waits until they have answered.
    fn restore(&mut self, ctx: &egui::Context) {
        for saved in remember::load() {
            if saved.token.is_empty() {
                self.login.username = saved.user;
                continue;
            }
            let (server, token) = (saved.server.clone(), saved.token.clone());
            let user = saved.user.clone();
            let load = Load::start(ctx, move || resume(&server, &user, &token));
            self.restoring.push((saved, load));
        }
    }

    fn poll_restore(&mut self, ctx: &egui::Context) {
        let mut i = 0;
        while i < self.restoring.len() {
            if !self.restoring[i].1.poll() {
                i += 1;
                continue;
            }
            let (saved, mut load) = self.restoring.remove(i);
            match load.val.take() {
                Some(Ok((client, me))) => self.sessions.push(Box::new(Session::new(ctx, client, me))),
                Some(Err(e)) => {
                    self.login.username = saved.user;
                    if e.status == 401 {
                        remember::ended(&saved.token);
                        self.login.notice = t(("Your session ended, please sign in again.", "Sesi anda telah tamat, sila log masuk semula.")).into();
                    } else {
                        // no network or the server is down: keep it for next time
                        toast::push(toast::Kind::Error, e.text());
                    }
                }
                None => {}
            }
        }
    }

    fn start_update_check(ctx: &egui::Context, server: &str) -> Load<Value> {
        let server = server.to_string();
        Load::start(ctx, move || Client::new(server).call("GET", "/download/latest.json", Body::None).map(|r| r.json()))
    }

    pub fn check_update(&mut self, ctx: &egui::Context) {
        self.update = Self::start_update_check(ctx, &self.update_server);
    }

    fn sign_out_at(&mut self, which: usize, notice: &str) {
        if which < self.sessions.len() {
            let c = self.sessions.remove(which).client;
            if let Some(token) = c.token() {
                if c.expired.load(Ordering::Relaxed) {
                    remember::ended(token);
                } else {
                    remember::forget(token);
                }
            }
            // best effort: the token is gone from this app either way
            if !c.expired.load(Ordering::Relaxed) {
                std::thread::spawn(move || {
                    let _ = c.call("POST", "/api/logout", Body::Json(json!({})));
                });
            }
            self.active = if self.active > which || self.active >= self.sessions.len() { self.active.saturating_sub(1) } else { self.active };
        }
        self.adding = false;
        self.login = Login {
            username: std::mem::take(&mut self.login.username),
            notice: notice.into(),
            ..Default::default()
        };
    }

    fn sign_out(&mut self, notice: &str) {
        self.sign_out_at(self.active, notice);
    }

    /// Account and business switcher for the top bar. Returns true when a different session was picked or "add" was chosen.
    fn switcher(&mut self, ui: &mut egui::Ui) {
        let label = |s: &Session| format!("{} - {}", s.me["org"]["name"].as_str().unwrap_or("LARIS"), s.me["name"].as_str().unwrap_or(""));
        let shown = if self.adding { t(("Signing in...", "Log masuk...")).to_string() } else { label(&self.sessions[self.active]) };
        let mut pick = None;
        let mut add = None;
        egui::ComboBox::from_id_salt("accounts").selected_text(shown).width(260.0).show_ui(ui, |ui| {
            ui.weak(t(("Signed in", "Telah log masuk")));
            for (i, s) in self.sessions.iter().enumerate() {
                if ui.selectable_label(i == self.active && !self.adding, label(s)).clicked() {
                    pick = Some(i);
                }
            }
            // other businesses of an email that is already signed in: one click to the sign-in with that business chosen
            let open: Vec<&str> = self.sessions.iter().filter_map(|s| s.me["org"]["name"].as_str()).collect();
            let others: Vec<_> = self.known.iter().filter(|k| !open.contains(&k.2.as_str())).collect();
            if !others.is_empty() {
                ui.separator();
                ui.weak(t(("Other businesses for your email", "Perniagaan lain untuk e-mel anda")));
                for k in others {
                    if ui.selectable_label(false, format!("{} ({})", k.2, k.0)).clicked() {
                        add = Some((k.0.clone(), k.1.clone(), k.2.clone()));
                    }
                }
            }
            ui.separator();
            if ui.selectable_label(false, t(("+ Add another account", "+ Tambah akaun lain"))).clicked() {
                add = Some((String::new(), String::new(), String::new()));
            }
            if ui.selectable_label(false, t(("Sign out of this account", "Log keluar akaun ini"))).clicked() {
                pick = Some(usize::MAX);
            }
        });
        if let Some(i) = pick {
            if i == usize::MAX {
                self.sign_out("");
            } else {
                self.active = i;
                self.adding = false;
            }
        }
        if let Some((user, id, name)) = add {
            self.adding = true;
            self.login = Login { username: user, business: id.clone(), businesses: if id.is_empty() { Vec::new() } else { vec![(id, name)] }, ..Default::default() };
        }
    }

    fn run(&mut self, ctx: &egui::Context, c: Cmd) {
        match c {
            Cmd::ToggleSidebar => self.sidebar = !self.sidebar,
            Cmd::Theme(th) => theme::choose(ctx, th),
            Cmd::Zoom(0) => ctx.set_zoom_factor(1.0),
            Cmd::Zoom(d) => ctx.set_zoom_factor((ctx.zoom_factor() + 0.1 * f32::from(d)).clamp(0.6, 2.0)),
            Cmd::Language => i18n::choose(i18n::next_code()),
            Cmd::SignOut => {
                self.sign_out("");
                return;
            }
            Cmd::About => {
                self.about = true;
                return;
            }
            Cmd::Device | Cmd::Keyboard | Cmd::Arrange => {
                self.settings = Some(match c {
                    Cmd::Keyboard => settings::Tab::Keyboard,
                    Cmd::Arrange => settings::Tab::Arrange,
                    _ => settings::Tab::General,
                });
                return;
            }
            Cmd::Lock => {
                (self.locked, self.unlock_note) = (true, String::new());
                self.unlock_pw.clear();
                return;
            }
            Cmd::NextAccount => {
                self.active = (self.active + 1) % self.sessions.len().max(1);
                return;
            }
            Cmd::Guides => {
                open(ctx, GUIDES);
                return;
            }
            Cmd::Feedback => {
                open(ctx, feedback_url());
                return;
            }
        }
        save_prefs(ctx, &self.server, self.sidebar);
    }

    /// The server is not answering and the screen has nothing of its own to show: the whole window says so instead.
    fn nothing_to_show(&self) -> bool {
        matches!(api::down(), Some((_, api::Trouble::Unreachable | api::Trouble::Unavailable))) && self.sessions.get(self.active).is_some_and(|s| s.page.list.ok().is_none())
    }

    /// Full-page "cannot reach LARIS": retries by itself after 5 s, 15 s, then every 30 s; the button tries now.
    fn down_page(&mut self, ui: &mut egui::Ui) {
        let Some((since, trouble)) = api::down() else { return };
        let id = egui::Id::NULL.with("down_retry");
        let (key, mut attempt, mut next): (std::time::Instant, u32, std::time::Instant) = ui.data(|d| d.get_temp(id)).filter(|x: &(std::time::Instant, u32, std::time::Instant)| x.0 == since).unwrap_or((since, 0, std::time::Instant::now() + std::time::Duration::from_secs(5)));
        let now = std::time::Instant::now();
        let mut go = now >= next;
        ui.vertical_centered(|ui| {
            ui.add_space(70.0);
            if let Some(l) = self.logo_image(64.0) {
                ui.add(l);
            }
            ui.add_space(10.0);
            ui.set_max_width(560.0);
            if style::trouble_card(ui, trouble, "") {
                go = true;
            }
            ui.add_space(6.0);
            let secs = next.saturating_duration_since(now).as_secs();
            ui.weak(format!("{} {secs} s", t(("Trying again in", "Mencuba semula dalam"))));
            ui.weak(t(("Nothing you saved is lost.", "Tiada apa yang anda simpan hilang.")));
        });
        if go {
            attempt += 1;
            next = now + std::time::Duration::from_secs([5, 15, 30][(attempt as usize).min(2)]);
            api::ask_retry();
        }
        ui.data_mut(|d| d.insert_temp(id, (key, attempt, next)));
        ui.ctx().request_repaint_after(std::time::Duration::from_secs(1));
    }

    /// While the server is not answering: one slim line under the top bar on every screen, until a request gets through again.
    fn outage_bar(&mut self, ui: &mut egui::Ui) {
        let Some((since, trouble)) = api::down() else { return };
        ui.ctx().request_repaint_after(std::time::Duration::from_secs(5)); // the elapsed time moves on by itself
        let (head, _) = style::trouble_words(trouble);
        let mins = since.elapsed().as_secs() / 60;
        let ago = if mins == 0 { t(("just now", "sebentar tadi")).to_string() } else { format!("{mins} {}", t(("min ago", "min lalu"))) };
        egui::Panel::top("outage").frame(egui::Frame::new().inner_margin(egui::Margin::symmetric(14, 6))).show(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(egui::RichText::new(format!("{head} ({} {ago})", t(("since", "sejak")))).color(style::shade(style::ORANGE)).strong());
                if ui.button(t(("Try again", "Cuba lagi"))).clicked() {
                    api::ask_retry();
                }
                if ui.button(t(("Dismiss", "Tutup"))).clicked() {
                    api::mark_up();
                }
            });
        });
    }

    fn top_bar(&mut self, ui: &mut egui::Ui) {
        let signed_in = !self.sessions.is_empty();
        ui.horizontal(|ui| {
            ui.set_min_height(42.0);
            if let Some(l) = self.logo_image(30.0) {
                ui.add(l);
            }
            ui.label(egui::RichText::new("LARIS").font(style::bold(21.0)));
            if signed_in && !self.adding {
                ui.add_space(24.0);
                if style::search_pill(ui, &keys::tip(t(("Find anything", "Cari apa sahaja")), "find"), 280.0) {
                    self.settings = None;
                    if let Some(s) = self.sessions.get_mut(self.active) {
                        s.palette = Some(Palette { query: String::new(), sel: 0, commands: false });
                    }
                }
            }
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                if style::round_button(ui, style::Icon::Gear, &keys::tip(t(("Settings", "Tetapan")), "settings")) {
                    // signed in: the Settings home; before that only this computer has any
                    match self.sessions.get_mut(self.active) {
                        Some(s) if !self.adding && self.settings.is_none() => s.open_hub(),
                        _ => self.settings = Some(self.settings.unwrap_or(settings::Tab::General)),
                    }
                }
                if signed_in {
                    self.switcher(ui);
                    if let Some(s) = self.sessions.get(self.active) {
                        if let (Some(name), Some(color)) = (s.me["plan_badge"]["name"].as_str(), s.me["plan_badge"]["color"].as_str()) {
                            style::plan_badge(ui, name, color, s.me["plan_badge"]["to"].as_str());
                        }
                        let (rect, _) = ui.allocate_exact_size(egui::vec2(34.0, 34.0), egui::Sense::hover());
                        photo::avatar(ui.painter(), rect.center(), 17.0, s.me["name"].as_str().unwrap_or("?"), s.me["photo"].as_str());
                    }
                }
                if let Some((tag, url)) = self.update.ok().and_then(|r| newer_version(r, &self.update_server, BUILD)) {
                    if ui.link(format!("{} {tag}", t(("Update available:", "Kemas kini:")))).clicked() {
                        open(ui.ctx(), url);
                    }
                }
            });
        });
    }

    /// The screen is hidden until the password is typed again. Signing out is the other way out.
    fn lock_screen(&mut self, ui: &mut egui::Ui) {
        let ctx = ui.ctx().clone();
        if self.unlock.poll() {
            match self.unlock.val.take() {
                Some(Ok(())) => {
                    self.locked = false;
                    self.last_active = std::time::Instant::now();
                    self.unlock_pw.clear();
                    return;
                }
                Some(Err(e)) => self.unlock_note = e.text(),
                None => {}
            }
        }
        let (name, org, user, server) = {
            let s = &self.sessions[self.active.min(self.sessions.len() - 1)];
            (s.me["name"].as_str().unwrap_or("").to_string(), s.me["org"]["name"].as_str().unwrap_or("LARIS").to_string(), s.client.user.clone(), s.client.base.clone())
        };
        let mut sign_out = false;
        egui::CentralPanel::default().show(ui, |ui| {
            ui.vertical_centered(|ui| {
                ui.set_max_width(380.0);
                ui.add_space(110.0);
                if let Some(l) = self.logo_image(64.0) {
                    ui.add(l);
                }
                ui.label(egui::RichText::new(t(("Locked", "Dikunci"))).font(style::bold(28.0)));
                ui.weak(format!("{org} - {name}"));
                ui.add_space(14.0);
                let busy = self.unlock.busy();
                let mut enter = false;
                ui.add_enabled_ui(!busy, |ui| {
                    let id = ui.label(t(("Password", "Kata laluan"))).id;
                    let r = ui.add(egui::TextEdit::singleline(&mut self.unlock_pw).align(egui::Align2::LEFT_CENTER).password(true).margin(egui::Margin::symmetric(14, 10)).desired_width(f32::INFINITY)).labelled_by(id);
                    r.request_focus();
                    enter = r.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter));
                });
                ui.add_space(8.0);
                let ready = !busy && !self.unlock_pw.is_empty() && !user.is_empty();
                if (ui.add_enabled(ready, style::primary(t(("Unlock", "Buka kunci"))).min_size(egui::vec2(380.0, 46.0))).clicked() || enter) && ready {
                    self.unlock_note.clear();
                    let pw = self.unlock_pw.clone();
                    self.unlock = Load::start(&ctx, move || unlock_check(&server, &user, &pw));
                }
                if busy {
                    ui.spinner();
                }
                if !self.unlock_note.is_empty() {
                    ui.colored_label(ui.visuals().warn_fg_color, &self.unlock_note);
                }
                ui.add_space(10.0);
                if ui.button(t(("Sign out instead", "Log keluar sebaliknya"))).clicked() {
                    sign_out = true;
                }
            });
        });
        if sign_out {
            self.locked = false;
            self.sign_out(t(("You signed out.", "Anda telah log keluar.")));
        }
    }

    /// The server accepted the sign-in: keep it if asked, open the session.
    fn finish_login(&mut self, ctx: &egui::Context, client: Client, me: Value) {
        save_prefs(ctx, &self.server, self.sidebar);
        if let (false, Some(token)) = (self.login.forget_me, client.token()) {
            remember::add(remember::Saved { server: self.server.clone(), user: self.login.username.trim().into(), token: token.into() });
        }
        self.login.password.clear();
        self.login.code.clear();
        self.login.approval = None;
        self.login.ways.clear();
        if me["two_step_needed"] == true {
            toast::push(toast::Kind::Warning, t(("Your business asks everybody for two-step sign-in. Set it up here, under Account, to open the rest.", "Perniagaan anda meminta log masuk dua langkah daripada semua orang. Sediakannya di sini, di bawah Akaun, untuk membuka yang lain.")));
        }
        self.sessions.push(Box::new(Session::new(ctx, client, me)));
        self.active = self.sessions.len() - 1;
        self.adding = false;
    }

    /// While the sign-in waits for the phone: ask every two seconds, show the number to type. True when this drew the screen.
    fn approval_screen(&mut self, ui: &mut egui::Ui) -> bool {
        let ctx = ui.ctx().clone();
        if self.login.qr_start.poll() {
            match self.login.qr_start.val.take() {
                Some(Ok(ap)) => self.login.approval = Some(ap),
                Some(Err(e)) => self.login.notice = e.text(),
                None => {}
            }
        }
        let Some(ap) = &mut self.login.approval else { return false };
        let (server, user) = (self.server.clone(), if ap.qr.is_some() { String::new() } else { self.login.username.trim().to_string() });
        if ap.check.poll() {
            match ap.check.val.take() {
                Some(Ok(Some((client, me)))) => {
                    self.login.username = client.user.clone();
                    self.finish_login(&ctx, client, me);
                    return true;
                }
                Some(Ok(None)) => ap.next = std::time::Instant::now() + std::time::Duration::from_secs(2),
                Some(Err(e)) => {
                    self.login.notice = e.text();
                    self.login.approval = None;
                    self.login.password.clear();
                    return false;
                }
                None => {}
            }
        }
        if !ap.check.busy() && std::time::Instant::now() >= ap.next {
            let (c, s) = (ap.challenge.clone(), ap.secret.clone());
            ap.check = Load::start(&ctx, move || approval_check(&server, &user, &c, &s));
        }
        ctx.request_repaint_after(std::time::Duration::from_millis(500));
        let (number, qr) = (ap.number, ap.qr.clone());
        let (mut cancel, mut recover) = (false, false);
        let mut other = None;
        let ways = self.login.ways.clone();
        ui.vertical_centered(|ui| {
            ui.set_max_width(380.0);
            if let Some(svg) = &qr {
                ui.add_space(60.0);
                ui.label(egui::RichText::new(t(("Scan with your phone", "Imbas dengan telefon anda"))).font(style::bold(24.0)));
                ui.add_space(8.0);
                ui.label(t(("Open the LARIS app on your phone, press Scan QR code and point it at this code. Then confirm with your fingerprint or screen lock.", "Buka aplikasi LARIS pada telefon anda, tekan Imbas kod QR dan halakannya pada kod ini. Kemudian sahkan dengan cap jari atau kunci skrin.")));
                ui.add_space(12.0);
                shop::qr(ui, svg, 260.0, t(("QR code to sign in", "Kod QR untuk log masuk")));
                ui.add_space(12.0);
                ui.weak(t(("The code works for two minutes.", "Kod sah selama dua minit.")));
                ui.add_space(10.0);
                cancel = ui.button(t(("Cancel", "Batal"))).clicked();
                return;
            }
            ui.add_space(110.0);
            ui.label(egui::RichText::new(t(("Approve this sign-in on your phone", "Luluskan log masuk ini pada telefon anda"))).font(style::bold(24.0)));
            ui.add_space(8.0);
            ui.label(t(("Open the LARIS app and type this number:", "Buka aplikasi LARIS dan taip nombor ini:")));
            ui.label(egui::RichText::new(number.to_string()).font(style::bold(64.0)));
            ui.weak(t(("If you did not just try to sign in, choose No in the app.", "Jika bukan anda yang cuba log masuk, pilih Tidak dalam aplikasi.")));
            ui.add_space(10.0);
            ui.spinner();
            ui.add_space(10.0);
            other = other_ways(ui, &ways, "app");
            recover = ui.button(t(("No phone? Use a recovery code", "Tiada telefon? Guna kod pemulihan"))).clicked();
            ui.add_space(6.0);
            cancel = ui.button(t(("Cancel", "Batal"))).clicked();
        });
        if recover || other.is_some() {
            self.login.code.clear();
            match self.login.approval.take().and_then(|a| a.google) {
                Some((device, secret)) => {
                    let next = std::time::Instant::now();
                    self.login.google = Some(GoogleFlow { need_code: recover, next, use_way: other.unwrap_or_default(), ..GoogleFlow::new(device, secret) });
                }
                None if recover => (self.login.need_code, self.login.email_to) = (true, String::new()),
                None => self.ask_way(&ctx, other.unwrap_or_default()),
            }
        }
        if cancel {
            self.login.approval = None;
            self.login.password.clear();
        }
        true
    }

    /// The same password again, asking the server for another way of two-step sign-in.
    fn ask_way(&mut self, ctx: &egui::Context, way: String) {
        let l = &mut self.login;
        l.notice.clear();
        l.code.clear();
        let server = self.server.clone();
        let body = json!({ "username": l.username.trim(), "password": l.password, "use": way });
        let business = l.business.clone();
        l.pending = Load::start(ctx, move || sign_in(&server, body, &business, ""));
    }

    /// The Google sign-in waiting for the browser. True while it takes the whole screen.
    fn google_screen(&mut self, ui: &mut egui::Ui) -> bool {
        let ctx = ui.ctx().clone();
        let server = self.server.clone();
        if self.login.google_start.poll() {
            match self.login.google_start.val.take() {
                Some(Ok((device, secret))) => {
                    if let Ok(base) = api::base_url(&server) {
                        open(&ctx, format!("{base}/google.html?mode=device&code={device}"));
                    }
                    self.login.google = Some(GoogleFlow::new(device, secret));
                }
                Some(Err(e)) => self.login.notice = e.text(),
                None => {}
            }
        }
        let Some(g) = &mut self.login.google else { return false };
        if g.check.poll() {
            match g.check.val.take() {
                Some(Ok(Some((client, me)))) => {
                    self.login.google = None;
                    self.finish_login(&ctx, client, me);
                    return true;
                }
                Some(Ok(None)) => g.next = std::time::Instant::now() + std::time::Duration::from_secs(2),
                Some(Err(e)) => { self.login.ways = ways_in(&e).unwrap_or(std::mem::take(&mut self.login.ways)); match e.code.as_str() {
                    "totp_required" | "email_code_required" | "bad_code" => {
                        g.need_code = true;
                        if e.code != "bad_code" {
                            g.email_to = e.extra["to"].as_str().unwrap_or("").to_string();
                        }
                        g.code.clear();
                        self.login.notice = if e.code == "bad_code" { e.text() } else { String::new() };
                    }
                    "app_approval_required" => {
                        self.login.approval = Some(Approval {
                            challenge: e.extra["challenge"].as_str().unwrap_or("").into(),
                            secret: e.extra["secret"].as_str().unwrap_or("").into(),
                            google: Some((g.device.clone(), g.secret.clone())),
                            number: e.extra["number"].as_u64().unwrap_or(0),
                            qr: None,
                            next: std::time::Instant::now() + std::time::Duration::from_secs(1),
                            check: Load::default(),
                        });
                        self.login.google = None;
                        return false;
                    }
                    _ => {
                        self.login.notice = e.text();
                        self.login.google = None;
                        return false;
                    }
                } }
                None => {}
            }
        }
        let Some(g) = &mut self.login.google else { return false };
        if !g.check.busy() && !g.need_code && std::time::Instant::now() >= g.next || g.send_code && !g.check.busy() {
            let (d, s, c, w) = (g.device.clone(), g.secret.clone(), if g.send_code { g.code.clone() } else { String::new() }, std::mem::take(&mut g.use_way));
            g.send_code = false;
            g.check = Load::start(&ctx, move || google_check(&server, &d, &s, &c, &w));
        }
        ctx.request_repaint_after(std::time::Duration::from_millis(500));
        let (mut cancel, mut again, mut go) = (false, false, false);
        let device = g.device.clone();
        let mut other = None;
        ui.vertical_centered(|ui| {
            ui.set_max_width(380.0);
            ui.add_space(110.0);
            ui.label(egui::RichText::new(t(("Finish signing in in your browser", "Lengkapkan log masuk dalam pelayar anda"))).font(style::bold(24.0)));
            ui.add_space(8.0);
            ui.label(t(("Your browser should have opened. Check that it shows this code, then continue with Google.", "Pelayar anda sepatutnya terbuka. Semak ia menunjukkan kod ini, kemudian teruskan dengan Google.")));
            ui.label(egui::RichText::new(format!("{} {}", &device[..device.len().min(4)], device.get(4..).unwrap_or(""))).font(style::bold(40.0)));
            ui.add_space(8.0);
            if g.need_code {
                let label = if g.email_to.is_empty() {
                    t(("Authenticator or recovery code", "Kod pengesah atau kod pemulihan")).to_string()
                } else {
                    format!("{} {}", t(("Code we e-mailed to", "Kod yang kami e-melkan kepada")), g.email_to)
                };
                ui.label(label);
                let r = ui.add(egui::TextEdit::singleline(&mut g.code).align(egui::Align2::LEFT_CENTER).margin(egui::Margin::symmetric(14, 10)).desired_width(f32::INFINITY));
                go = (r.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter))) | ui.add_enabled(!g.code.trim().is_empty(), style::primary(t(("Continue", "Teruskan"))).min_size(egui::vec2(380.0, 46.0))).clicked();
                ui.add_space(6.0);
                other = other_ways(ui, &self.login.ways, if g.email_to.is_empty() { "totp" } else { "email" });
            } else {
                ui.spinner();
            }
            ui.add_space(10.0);
            ui.horizontal(|ui| {
                again = ui.button(t(("Open the page again", "Buka halaman semula"))).clicked();
                cancel = ui.button(t(("Cancel", "Batal"))).clicked();
            });
            if !self.login.notice.is_empty() {
                ui.colored_label(ui.visuals().warn_fg_color, &self.login.notice);
            }
        });
        if go {
            g.send_code = true;
            g.need_code = false;
        }
        if let Some(w) = other {
            (g.use_way, g.need_code, g.next) = (w, false, std::time::Instant::now());
            self.login.notice.clear();
        }
        if again {
            if let Ok(base) = api::base_url(&self.server) {
                open(&ctx, format!("{base}/google.html?mode=device&code={}", g.device));
            }
        }
        if cancel {
            self.login.google = None;
        }
        true
    }

    fn login_screen(&mut self, ui: &mut egui::Ui) {
        let ctx = ui.ctx().clone();
        if self.login.pending.poll() {
            match self.login.pending.val.take() {
                Some(Ok((client, me))) => {
                    self.finish_login(&ctx, client, me);
                    return;
                }
                Some(Err(e)) => {
                    if let Some(w) = ways_in(&e) {
                        self.login.ways = w;
                    }
                    match e.code.as_str() {
                        "app_approval_required" => {
                            self.login.approval = Some(Approval {
                                challenge: e.extra["challenge"].as_str().unwrap_or("").into(),
                                secret: e.extra["secret"].as_str().unwrap_or("").into(),
                                google: None,
                                number: e.extra["number"].as_u64().unwrap_or(0),
                                qr: None,
                                next: std::time::Instant::now() + std::time::Duration::from_secs(1),
                                check: Load::default(),
                            });
                        }
                        "totp_required" => (self.login.need_code, self.login.email_to) = (true, String::new()),
                        "email_code_required" => (self.login.need_code, self.login.email_to) = (true, e.extra["to"].as_str().unwrap_or("").to_string()),
                        "choose_business" => {
                            self.login.businesses = e.extra["businesses"]
                                .as_array()
                                .map(|a| a.iter().map(|b| (view::plain(&b["id"]), view::plain(&b["name"]))).collect())
                                .unwrap_or_default();
                            for (id, name) in &self.login.businesses {
                                let k = (self.login.username.trim().to_string(), id.clone(), name.clone());
                                if !self.known.contains(&k) {
                                    self.known.push(k);
                                }
                            }
                        }
                        _ => {}
                    }
                    self.login.notice = e.text();
                }
                None => {}
            }
        }
        if self.approval_screen(ui) || self.google_screen(ui) {
            return;
        }
        egui::ScrollArea::vertical().show(ui, |ui| {
            ui.vertical_centered(|ui| {
                ui.set_max_width(380.0);
                ui.add_space(36.0);
                if let Some(l) = self.logo_image(76.0) {
                    ui.add(l);
                }
                ui.label(egui::RichText::new(t(("Welcome back", "Selamat kembali"))).font(style::bold(30.0)));
                ui.weak(t(("Sign in to your business", "Log masuk ke perniagaan anda")));
                ui.add_space(18.0);
                let l = &mut self.login;
                let busy = l.pending.busy();
                let mut enter = false;
                let mut resend = false;
                let mut other = None;
                ui.add_enabled_ui(!busy, |ui| {
                    let mut field = |ui: &mut egui::Ui, name: &str, value: &mut String, secret: bool| {
                        let id = ui.with_layout(egui::Layout::top_down(egui::Align::Min), |ui| ui.label(name)).inner.id;
                        let r = ui
                            .scope(|ui| {
                                style::outlined(ui);
                                ui.add(egui::TextEdit::singleline(value).align(egui::Align2::LEFT_CENTER).password(secret).margin(egui::Margin::symmetric(14, 10)).desired_width(f32::INFINITY))
                            })
                            .inner
                            .labelled_by(id);
                        enter |= r.lost_focus() && ui.input(|i| i.key_pressed(egui::Key::Enter));
                    };
                    field(ui, t(("User name or email", "Nama pengguna atau e-mel")), &mut l.username, false);
                    field(ui, t(("Password", "Kata laluan")), &mut l.password, true);
                    // the page of the chosen server: accounts live there
                    if let Ok(server) = api::base_url(&self.server) {
                        ui.with_layout(egui::Layout::top_down(egui::Align::Max), |ui| {
                            if ui.link(t(("Forgot your password?", "Lupa kata laluan?"))).clicked() {
                                open(&ctx, format!("{server}/#/forgot"));
                            }
                        });
                    }
                    if l.need_code {
                        let label = if l.email_to.is_empty() {
                            t(("Authenticator or recovery code", "Kod pengesah atau kod pemulihan")).to_string()
                        } else {
                            format!("{} {}", t(("Code we e-mailed to", "Kod yang kami e-melkan kepada")), l.email_to)
                        };
                        field(ui, &label, &mut l.code, false);
                        if !l.email_to.is_empty() {
                            resend = ui.button(t(("E-mail me a new code", "E-melkan kod baharu kepada saya"))).clicked();
                        }
                        other = other_ways(ui, &l.ways, if l.email_to.is_empty() { "totp" } else { "email" });
                    }
                    if !l.businesses.is_empty() {
                        ui.label(t(("Business", "Perniagaan")));
                        let chosen = l.businesses.iter().find(|b| b.0 == l.business).map_or("-", |b| b.1.as_str()).to_string();
                        egui::ComboBox::from_id_salt("business").selected_text(chosen).show_ui(ui, |ui| {
                            for (id, name) in &l.businesses {
                                ui.selectable_value(&mut l.business, id.clone(), name);
                            }
                        });
                    }
                    egui::CollapsingHeader::new(t(("Advanced: server address", "Lanjutan: alamat pelayan"))).id_salt("server").show(ui, |ui| {
                        field(ui, t(("Server", "Pelayan")), &mut self.server, false);
                    });
                    ui.horizontal(|ui| {
                        if ui.link(t(("Help and guides", "Bantuan dan panduan"))).clicked() {
                            open(&ctx, GUIDES);
                        }
                        ui.add_space(12.0);
                        if ui.link(t(("Report a problem", "Lapor masalah"))).clicked() {
                            open(&ctx, feedback_url());
                        }
                    });
                });
                let mut keep = !l.forget_me;
                ui.with_layout(egui::Layout::top_down(egui::Align::Min), |ui| {
                    if style::check(ui, &mut keep, t(("Keep me signed in on this computer", "Kekalkan log masuk pada komputer ini"))).changed() {
                        l.forget_me = !keep;
                    }
                });
                ui.add_space(8.0);
                let ready = !busy && !l.username.trim().is_empty() && !l.password.is_empty();
                if (ui.add_enabled(ready, style::primary(t(("Sign in", "Log masuk"))).min_size(egui::vec2(380.0, 46.0))).clicked() || enter || resend) && ready {
                    l.notice.clear();
                    if resend {
                        l.code.clear(); // no code asks the server for a new one
                    }
                    let server = self.server.clone();
                    let mut body = json!({ "username": l.username.trim(), "password": l.password });
                    if resend && !l.ways.is_empty() {
                        body["use"] = "email".into(); // an older server does not know the word
                    }
                    let (business, code) = (l.business.clone(), l.code.clone());
                    l.pending = Load::start(&ctx, move || sign_in(&server, body, &business, &code));
                }
                if let (Some(w), true) = (other, ready) {
                    return self.ask_way(&ctx, w);
                }
                if busy {
                    ui.spinner();
                }
                ui.add_space(6.0);
                ui.weak(t(("or", "atau")));
                // ask the server once per address (and again when the address is changed); until it says yes the button stays grey
                if l.google_on.as_ref().is_none_or(|(s, load)| *s != self.server && !load.busy()) && api::base_url(&self.server).is_ok() {
                    let server = self.server.clone();
                    let s2 = server.clone();
                    l.google_on = Some((server, Load::start(&ctx, move || google_enabled(&s2))));
                }
                let on = match &mut l.google_on {
                    Some((s, load)) => {
                        load.poll();
                        *s == self.server && load.ok().is_some_and(|v| *v)
                    }
                    None => false,
                };
                let waiting = l.google_start.busy() || l.qr_start.busy();
                if ui.add_enabled(!busy && !waiting, egui::Button::new(t(("Scan with the LARIS app", "Imbas dengan aplikasi LARIS"))).min_size(egui::vec2(380.0, 42.0))).clicked() {
                    l.notice.clear();
                    let server = self.server.clone();
                    l.qr_start = Load::start(&ctx, move || qr_start(&server));
                }
                let r = ui.add_enabled(on && !busy && !waiting, egui::Button::new(t(("Sign in with Google", "Log masuk dengan Google"))).min_size(egui::vec2(380.0, 42.0)));
                let r = if on { r } else { r.on_disabled_hover_text(t(("This server has Google sign-in switched off.", "Pelayan ini tidak menghidupkan log masuk Google."))) };
                if r.clicked() {
                    l.notice.clear();
                    let server = self.server.clone();
                    l.google_start = Load::start(&ctx, move || google_start(&server));
                }
                ui.weak(t(("Opens your browser. Only for an account you linked to Google under Account on the website.", "Membuka pelayar anda. Hanya untuk akaun yang anda pautkan dengan Google di bawah Akaun pada laman web.")));
                if !self.sessions.is_empty() && ui.button(t(("Cancel", "Batal"))).clicked() {
                    self.adding = false;
                }
                if !l.notice.is_empty() {
                    ui.colored_label(ui.visuals().warn_fg_color, &l.notice);
                }
                ui.add_space(14.0);
                ui.horizontal(|ui| {
                    ui.add_space(95.0);
                    for (code, name) in i18n::LANGUAGES {
                        if ui.selectable_label(i18n::code() == code, name).clicked() {
                            i18n::choose(code);
                        }
                    }
                });
            });
        });
    }
}

impl eframe::App for App {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        self.update.poll(); // a failed check shows nothing
        theme::follow(ui.ctx());
        let asked = |at: std::time::Instant| at.elapsed().as_secs() < 30;
        if ui.input(|i| i.viewport().close_requested()) && !self.close_asked.is_some_and(asked) && self.sessions.iter().any(|s| s.shop.unsaved()) {
            self.close_asked = Some(std::time::Instant::now());
            ui.ctx().send_viewport_cmd(egui::ViewportCommand::CancelClose);
            toast::push(toast::Kind::Warning, t(("Your online shop has changes that are not saved. Save them, or close the window again to leave without them.", "Kedai dalam talian anda ada perubahan yang belum disimpan. Simpan dahulu, atau tutup tetingkap sekali lagi untuk keluar tanpanya.")));
        }
        if pins::take_changed() {
            save_prefs(ui.ctx(), &self.server, self.sidebar);
        }
        self.poll_restore(ui.ctx());
        if !self.sessions.is_empty() && i18n::take_chosen() {
            for c in self.sessions.iter().map(|s| s.client.clone()) {
                std::thread::spawn(move || {
                    let _ = c.call("PUT", "/api/me/language", Body::Json(json!({ "language": i18n::code() }))); // an older server has no place for it
                });
            }
        }
        if let Some(i) = self.sessions.iter().position(|s| s.client.expired.load(Ordering::Relaxed)) {
            let ended = t(("Your session ended, please sign in again.", "Sesi anda telah tamat, sila log masuk semula."));
            self.sign_out_at(i, ended);
            toast::push(toast::Kind::Warning, ended);
        }
        if ui.input(|i| i.pointer.is_moving() || i.pointer.any_down() || !i.events.is_empty()) {
            self.last_active = std::time::Instant::now();
        }
        if !self.locked && !self.sessions.is_empty() {
            if lock::due(self.last_active.elapsed()) {
                (self.locked, self.unlock_note) = (true, String::new());
                self.unlock_pw.clear();
            } else if lock::minutes() > 0 {
                ui.ctx().request_repaint_after(std::time::Duration::from_secs(20));
            }
        }
        if self.locked && !self.sessions.is_empty() {
            self.lock_screen(ui);
            toast::show(ui.ctx());
            return;
        }
        self.locked = false;
        let bar = egui::Frame::new().fill(ui.visuals().window_fill).inner_margin(egui::Margin::symmetric(14, 8));
        egui::Panel::top("top").frame(bar).show(ui, |ui| self.top_bar(ui));
        self.outage_bar(ui);
        if self.settings.is_some() {
            self.settings_page(ui);
        } else if self.sessions.is_empty() && !self.restoring.is_empty() {
            egui::CentralPanel::default().show(ui, |ui| {
                ui.vertical_centered(|ui| {
                    ui.add_space(120.0);
                    if let Some(l) = self.logo_image(76.0) {
                        ui.add(l);
                    }
                    ui.add_space(14.0);
                    ui.add(egui::Spinner::new().size(32.0).color(style::accent()));
                    ui.label(t(("Signing you in...", "Sedang log masuk...")));
                });
            });
        } else if self.sessions.is_empty() || self.adding {
            egui::CentralPanel::default().show(ui, |ui| self.login_screen(ui));
        } else if self.nothing_to_show() {
            egui::CentralPanel::default().show(ui, |ui| self.down_page(ui));
        } else {
            let (sidebar, i) = (self.sidebar, self.active);
            if let Some(c) = self.sessions[i].ui(ui, sidebar) {
                self.run(ui.ctx(), c);
            }
        }
        if self.about {
            let ctx = ui.ctx().clone();
            self.about_window(&ctx);
        }
        toast::show(ui.ctx());
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_answer_that_was_not_sent_never_reads_as_done() {
        assert!(not_sent(&json!({"status": "skipped", "detail": "this customer has no email address", "channel": "email"})).unwrap().contains("no email address"));
        assert!(not_sent(&json!({"status": "sent", "detail": null, "channel": "email"})).is_none());
        assert!(not_sent(&json!({"id": "1", "status": "failed"})).is_none(), "a record with a status is not a sending");
        assert_eq!(whatsapp(&json!({"phone": "012-345 6789", "text": "Hi & bye"})).unwrap(), "https://wa.me/60123456789?text=Hi%20%26%20bye");
        for n in ["+60 12-345 6789", "+60 (0)12-345 6789", "0060 12-345 6789"] { assert!(whatsapp(&json!({"phone": n, "text": "x"})).unwrap().contains("/60123456789?")) }
        assert!(whatsapp(&json!({"phone": "012"})).is_none());
    }

    #[test]
    fn shortcuts_open_pages_go_back_and_wait_while_a_form_is_open() {
        let mut client = Client::new("http://127.0.0.1:9".into());
        client.set_token("test");
        let perms: Vec<&str> = SCREENS.iter().flat_map(|s| s.perm.split(['+', '|'])).collect();
        let me = json!({"role": "owner", "permissions": perms, "name": "Aminah", "org": {"name": "Kedai"}});
        let mut h = egui_kittest::Harness::new_ui_state(
            |ui, s: &mut Option<Session>| {
                let ctx = ui.ctx().clone();
                let s = s.get_or_insert_with(|| {
                    add_system_fonts(&ctx);
                    Session::new(&ctx, client.clone(), me.clone())
                });
                s.ui(ui, true);
            },
            None,
        );
        let at = |h: &egui_kittest::Harness<Option<Session>>| h.state().as_ref().unwrap().page.screen.id;
        h.step();
        for (m, k, page) in [
            (egui::Modifiers::ALT, egui::Key::Num4, "jobs"),
            (egui::Modifiers::ALT, egui::Key::Num7, "stock"),
            (egui::Modifiers::ALT, egui::Key::ArrowLeft, "jobs"),
            (egui::Modifiers::ALT, egui::Key::ArrowLeft, "home"),
            (egui::Modifiers::ALT, egui::Key::ArrowRight, "jobs"),
        ] {
            h.key_press_modifiers(m, k);
            h.step();
            h.step();
            assert_eq!(at(&h), page);
        }
        h.key_press_modifiers(egui::Modifiers::COMMAND | egui::Modifiers::SHIFT, egui::Key::N);
        h.step();
        h.step();
        assert_eq!(h.state().as_ref().unwrap().form.as_ref().map(|f| f.action.label.0), Some("New quote"));
        h.key_press_modifiers(egui::Modifiers::ALT, egui::Key::Num7);
        h.step();
        h.step();
        assert_eq!(at(&h), "inbox", "a form being filled in is not left by a shortcut");
    }

    #[test]
    fn a_page_is_dragged_to_its_place_in_the_menu() {
        let _alone = pins::TESTING.lock().unwrap_or_else(std::sync::PoisonError::into_inner);
        pins::load("");
        let mut client = Client::new("http://127.0.0.1:9".into());
        client.set_token("test");
        let perms: Vec<&str> = SCREENS.iter().flat_map(|s| s.perm.split(['+', '|'])).collect();
        let me = json!({"role": "owner", "permissions": perms, "name": "Aminah", "org": {"name": "Kedai"}});
        let mut h = egui_kittest::Harness::new_ui_state(
            |ui, s: &mut Option<Session>| {
                let ctx = ui.ctx().clone();
                let s = s.get_or_insert_with(|| {
                    add_system_fonts(&ctx);
                    i18n::set_code("en");
                    Session::new(&ctx, client.clone(), me.clone())
                });
                s.ui(ui, true);
            },
            None,
        );
        h.run_steps(3);
        use egui_kittest::kittest::Queryable;
        let (from, to) = (h.get_by_label("Stock").rect().center(), h.get_by_label("Enquiries").rect().center());
        h.drag_at(from);
        h.run_steps(2);
        for k in [0.3, 0.7, 1.0] {
            h.hover_at(from + (to - from) * k);
            h.run_steps(2);
        }
        h.drop_at(to);
        h.run_steps(2);
        assert_eq!(pins::get().menu[..4], ["home", "stock", "inbox", "tracker"]);
        assert_eq!(h.state().as_ref().unwrap().page.screen.id, "home", "dragging does not open the page");
        pins::load("");
    }

    #[test]
    fn a_list_shows_the_chosen_columns_and_offers_its_actions() {
        use egui_kittest::kittest::Queryable;
        let _alone = pins::TESTING.lock().unwrap_or_else(std::sync::PoisonError::into_inner);
        pins::load("sort/customers:name|down");
        let client = Client::new("http://127.0.0.1:9".into());
        let me = json!({"role": "owner", "permissions": SCREENS.iter().flat_map(|s| s.perm.split(['+', '|'])).collect::<Vec<_>>(), "name": "Aminah", "org": {"name": "Kedai"}});
        let rows = json!([{"id": "1", "name": "Bina Jaya", "email": "bina@example.test"}, {"id": "2", "name": "Kafe Seri", "email": "seri@example.test"}]);
        let mut h = egui_kittest::Harness::builder().with_size(egui::vec2(1200.0, 760.0)).build_ui_state(
            |ui, s: &mut Option<Session>| {
                let ctx = ui.ctx().clone();
                let s = s.get_or_insert_with(|| {
                    add_system_fonts(&ctx);
                    i18n::set_code("en");
                    let mut s = Session::new(&ctx, client.clone(), me.clone());
                    s.go(&ctx, "customers");
                    let key = s.page.screen.rows;
                    s.page.list = Load::default();
                    s.page.list.val = Some(Ok(if key.is_empty() { rows.clone() } else { json!({ key: rows.clone() }) }));
                    s
                });
                s.ui(ui, true);
            },
            None,
        );
        h.run_steps(3);
        assert!(h.get_by_label("Kafe Seri").rect().top() < h.get_by_label("Bina Jaya").rect().top(), "the kept order");
        h.get_by_label("Kafe Seri").click_secondary();
        h.run_steps(3);
        h.get_by_label_contains("Copy");
        h.key_press(egui::Key::Escape);
        h.run_steps(3);
        h.get_by_label("Sort by Email");
        pins::set_cols("customers", Some(vec!["name".into()]));
        h.run_steps(3);
        assert!(h.query_by_label("Sort by Email").is_none());
        h.key_press(egui::Key::J);
        h.run_steps(3);
        assert_eq!(h.state().as_ref().unwrap().page.selected.as_ref().map(|r| r.row["id"].clone()), Some(json!("2")));
        h.key_press(egui::Key::Escape);
        h.run_steps(3);
        assert!(h.state().as_ref().unwrap().page.selected.is_none());
        pins::load("");
    }

    #[test]
    fn quick_open_matching_and_saved_preferences() {
        assert!(fuzzy("qte", "Quotes and documents").is_some());
        assert!(fuzzy("xyz", "Quotes").is_none());
        assert!(fuzzy("quo", "Quotes").unwrap() < fuzzy("qts", "Quotes").unwrap());
        let p = Prefs { server: "https://larisniaga.com".into(), lang: "zh", theme: theme::Theme::Light, zoom: 1.2, sidebar: false, dev: true, look: "corners:2;spacing:0".into(), keys: "find:Ctrl+J".into(), toasts: "tl:5".into(), pins: "jobs,value".into(), lock: "30".into() };
        assert_eq!(Prefs::parse(&p.text()), p);
        assert_eq!(Prefs::parse("zoom=99\ntheme=x"), Prefs { server: api::DEFAULT_SERVER.into(), lang: "en", theme: theme::Theme::Light, zoom: 1.0, sidebar: true, dev: false, look: String::new(), keys: String::new(), toasts: String::new(), pins: String::new(), lock: String::new() });
    }

    #[test]
    fn an_unreachable_server_brings_back_the_last_answer() {
        let (now, mut loaded, mut offline) = (std::time::Instant::now(), std::time::Instant::now(), None);
        let mut prev = Some(("/api/x?a=1".to_string(), json!({"rows": [1]}), now));
        let mut val = Some(Err(ApiError::local("down")));
        settle(&mut val, &mut prev, "/api/x?a=1", &mut loaded, &mut offline);
        assert_eq!((val.unwrap().unwrap()["rows"][0].clone(), offline.is_some(), prev.is_none()), (json!(1), true, true));
        // another request (a changed filter) does not borrow the old answer
        let mut prev = Some(("/api/x?a=1".to_string(), json!({}), now));
        let mut val = Some(Err(ApiError::local("down")));
        settle(&mut val, &mut prev, "/api/x?a=2", &mut loaded, &mut offline);
        assert!(val.unwrap().is_err() && prev.is_none());
        // a real server error is shown, not hidden
        let mut prev = Some(("p".to_string(), json!({}), now));
        let mut val = Some(Err(ApiError { code: "forbidden".into(), ..ApiError::local("no") }));
        settle(&mut val, &mut prev, "p", &mut loaded, &mut offline);
        assert!(val.unwrap().is_err());
        // a good answer clears the mark
        let mut val = Some(Ok(json!({})));
        settle(&mut val, &mut Some(("p".into(), json!({}), now)), "p", &mut loaded, &mut offline);
        assert!(offline.is_none());
    }

    #[test]
    fn updates_and_feedback() {
        let at = |v: &str| newer_version(&json!({ "version": v }), "https://larisniaga.com", "0.1.0-beta.1");
        assert_eq!(at("0.1.0-beta.10").unwrap().1, "https://larisniaga.com/download");
        assert!(at("0.1.0-beta.1").is_none() && at("0.0.9").is_none());
        assert!(newer_version(&json!({ "version": null, "files": [] }), "x", BUILD).is_none());
        assert!(newer_version(&json!({}), "x", BUILD).is_none());
        assert_eq!(named(BUILD), VERSION); // Cargo.toml and the name people see go together
        assert_eq!((named("0.2.1"), named("2026.3.0"), named("2026.3.1-beta")), ("0.2.1".into(), "2026.3".into(), "2026.3.1.BETA".into()));
        let from = |old: &str, new: &str| newer_version(&json!({ "version": new }), "x", old).map(|x| x.0);
        assert_eq!(from("0.2.1", BUILD).as_deref(), Some(VERSION));
        assert_eq!(from("2026.3.0-beta", BUILD).as_deref(), Some(VERSION));
        assert_eq!(from("2026.3.1-beta", BUILD).as_deref(), Some(VERSION));
        assert_eq!(from("2026.3.0-beta", "2026.3.0").as_deref(), Some("2026.3"));
        assert!(from(BUILD, BUILD).is_none() && from("2026.3.0", "2026.3.0-beta").is_none());
        assert!(feedback_url().starts_with("https://larisniaga.com/#/report?app=desktop&v=2026."));
    }

    #[test]
    fn sign_in_refuses_plain_http_before_sending() {
        let e = sign_in("http://example.com", json!({"password": "x"}), "", "").err().unwrap();
        assert_eq!(e.status, 0);
    }

    fn ready(v: Value) -> Load<Value> {
        let mut l = Load::default();
        l.val = Some(Ok(v));
        l
    }

    fn frame(ctx: &egui::Context, s: &mut Session) {
        let input = egui::RawInput {
            screen_rect: Some(egui::Rect::from_min_size(egui::Pos2::ZERO, egui::vec2(1280.0, 800.0))),
            ..Default::default()
        };
        let mut out = ctx.run_ui(input, |ui| { s.ui(ui, true); });
        out.textures_delta.clear();
    }

    /// Headless: draws every screen, a document and every form with made-up data. Port 9 is closed, so nothing leaves.
    #[test]
    fn every_screen_and_form_draws() {
        let ctx = egui::Context::default();
        add_system_fonts(&ctx);
        let mut client = Client::new(std::env::var("LARIS_SHOT_SERVER").unwrap_or_else(|_| "http://127.0.0.1:9".into()));
        client.set_token("test");
        let perms: Vec<&str> = SCREENS
            .iter()
            .flat_map(|s| s.perm.split(['+', '|']))
            .chain(["record_payments", "issue_delivery", "export_documents"])
            .collect();
        let me = json!({"role": "owner", "permissions": perms, "name": "A", "org": {"name": "B"}});
        let mut s = Session::new(&ctx, client.clone(), me);
        let row = json!({"id": "1", "job_id": "2", "quote_id": "3", "doc_id": "3", "document_id": "3", "stage": "invoice", "name": "Name", "label": "QT-1",
            "status": "todo", "direction": "out", "kind": "quote", "total": "10.5", "overdue": true, "priority": "high", "assignee": {"id": "4", "name": "C"},
            "reply_id": "5", "created_at": "2026-01-01T00:00:00+00:00", "tags": ["a"], "nested": {"deep": [{"x": 1}]}});
        for lang in ["en", "ms", "zh"] {
            i18n::set_code(lang);
            for sc in SCREENS {
                s.page = Page::open(&ctx, &client, sc);
                let mut object = row.clone();
                let list = match sc.rows {
                    "." => {
                        object["contacts"] = json!({"customers": 3});
                        object["recent_documents"] = json!([row]);
                        object["expense_rows"] = json!([row]);
                        object
                    }
                    "" => json!([row]),
                    key => json!({ key: [row], "as_of": "2026-01-01" }),
                };
                s.page.list = ready(list);
                if sc.rows != "." {
                    s.page.select(&ctx, &client, &s.me.clone(), row.clone());
                    if let Some(r) = &mut s.page.selected {
                        r.detail = ready(json!({"offers": [row], "items": [row], "replies": [row], "recent_documents": [row]}));
                    }
                }
                frame(&ctx, &mut s);
            }
            s.doc = Some(Doc::open(&ctx, &client, &s.me.clone(), "3".into()));
            if let Some(d) = &mut s.doc {
                d.detail = ready(json!({"doc": {"id": "3", "status": "approved", "direction": "out", "party": {"name": "P"}, "total": "1"}, "lines": [row], "messages": []}));
                d.preview = ready(json!({"subtotal": "1", "total": "1", "currency": "RM", "channels": [{"channel": "email", "available": false}]}));
            }
            frame(&ctx, &mut s);
            s.doc = None;
            for a in screens::all_actions() {
                s.form = Some(Form::open(
                    &ctx,
                    &client,
                    Click {
                        action: a,
                        row: row.clone(),
                        parent: row.clone(),
                        focus: None,
                    },
                ));
                frame(&ctx, &mut s);
                s.form = None;
            }
            s.result = Some(json!({"url": "https://example.test", "recovery_codes": ["a", "b"]}));
            frame(&ctx, &mut s);
            s.result = None;
            s.open_hub();
            frame(&ctx, &mut s);
            s.hub = false;
        }
        i18n::set_malay(false);
    }

    /// A one-shot HTTP server on localhost: answers each connection in turn and returns what was asked.
    fn mock(answers: Vec<(u16, &'static str)>) -> (String, std::thread::JoinHandle<Vec<String>>) {
        use std::io::{Read, Write};
        let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
        let url = format!("http://{}", listener.local_addr().unwrap());
        let handle = std::thread::spawn(move || {
            answers
                .into_iter()
                .map(|(status, body)| {
                    let mut stream = listener.accept().unwrap().0;
                    let (mut got, mut buf) = (Vec::new(), [0u8; 4096]);
                    loop {
                        let n = stream.read(&mut buf).unwrap();
                        got.extend_from_slice(&buf[..n]);
                        let text = String::from_utf8_lossy(&got).to_ascii_lowercase();
                        let Some(head) = text.find("\r\n\r\n") else { continue };
                        let length = text
                            .split("content-length:")
                            .nth(1)
                            .and_then(|x| x.split("\r\n").next())
                            .and_then(|x| x.trim().parse().ok())
                            .unwrap_or(0usize);
                        if n == 0 || got.len() >= head + 4 + length {
                            break;
                        }
                    }
                    write!(
                        stream,
                        "HTTP/1.1 {status} X\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                        body.len()
                    )
                    .unwrap();
                    String::from_utf8_lossy(&got).into_owned()
                })
                .collect()
        });
        (url, handle)
    }

    #[test]
    fn sign_in_upload_and_expiry_over_http() {
        let (url, seen) = mock(vec![
            (200, r#"{"token":"tok-1"}"#),
            (200, r#"{"role":"owner","permissions":[]}"#),
            (201, "{}"),
            (401, r#"{"error":{"code":"bad_token","message":"gone","request_id":"r1"}}"#),
        ]);
        let (client, me) = sign_in(&url, json!({"username": "u", "password": "p"}), "", "123456").unwrap();
        assert_eq!(me["role"], "owner");
        client
            .call("POST", "/api/documents/ingest", Body::Multipart(vec![("text".into(), None, b"hello".to_vec())]))
            .unwrap();
        let e = client.call("GET", "/api/me", Body::None).err().unwrap();
        assert_eq!(e.text(), "gone (request_id: r1)");
        assert!(client.expired.load(Ordering::Relaxed));
        let seen = seen.join().unwrap();
        assert!(seen[0].starts_with("POST /api/login ") && seen[0].contains(r#""code":"123456""#));
        assert!(!seen[0].to_ascii_lowercase().contains("authorization"));
        assert!(seen[1].to_ascii_lowercase().contains("authorization: bearer tok-1"));
        assert!(seen.iter().all(|r| r.to_ascii_lowercase().contains("accept-language: ")), "the server is told the app's language");
        assert!(seen[2].contains("name=\"text\"") && seen[2].contains("hello"));
    }

    #[test]
    fn what_was_read_lands_in_the_right_form() {
        let (ctx, client, me) = (egui::Context::default(), Client::new("http://127.0.0.1:9".into()), json!({"role": "owner", "permissions": ["record_expenses", "record_payments"]}));
        let value = |f: &Form, key: &str| f.value(key).to_string();
        let f = filled(&ctx, &client, &me, "/api/expenses/propose-from-receipt", &json!({"amount": "42.50", "spent_on": null, "note": "Petronas", "category": "transport"})).unwrap();
        assert_eq!((value(&f, "amount"), value(&f, "category"), value(&f, "note")), ("42.50".into(), "transport".into(), "Petronas".into()));
        assert!(!value(&f, "spent_on").is_empty(), "a date that was not read stays today");
        let slip = json!({"amount": "150.00", "reference": "MBB 1", "paid_on": "2026-12-20", "payer": "Ali", "matched_job_id": "j9"});
        let f = filled(&ctx, &client, &me, "/api/payments/propose-from-slip", &slip).unwrap();
        assert_eq!((value(&f, "amount"), value(&f, "reference"), value(&f, "paid_on")), ("150.00".into(), "MBB 1".into(), "2026-12-20".into()));
        assert!(filled(&ctx, &client, &me, "/api/payments/propose-from-slip", &json!({"amount": "1", "matched_job_id": null})).is_none(), "no order fits: only shown");
        assert!(filled(&ctx, &client, &json!({"role": "staff", "permissions": []}), "/api/expenses/propose-from-receipt", &slip).is_none());
        assert!(view::matches("file_name!=", &json!({"file_name": "a.pdf"})) && !view::matches("file_name!=", &json!({"file_name": null})));
    }

    #[test]
    fn a_sign_in_waits_for_the_phone_then_gets_in() {
        let (url, seen) = mock(vec![
            (200, r#"{"status":"pending"}"#),
            (200, r#"{"status":"approved","token":"tok-phone"}"#),
            (200, r#"{"role":"owner","permissions":[]}"#),
            (403, r#"{"error":{"code":"denied","message":"The sign-in was refused on the phone."}}"#),
        ]);
        assert!(approval_check(&url, "aminah", "c1", "s1").unwrap().is_none(), "pending is not an error");
        let (client, me) = approval_check(&url, "aminah", "c1", "s1").unwrap().unwrap();
        assert_eq!((me["role"].as_str(), client.token(), client.user.as_str()), (Some("owner"), Some("tok-phone"), "aminah"));
        assert_eq!(approval_check(&url, "aminah", "c1", "s1").err().unwrap().code, "denied");
        let seen = seen.join().unwrap();
        assert!(seen[0].starts_with("POST /api/login/approval ") && seen[0].contains(r#""challenge":"c1""#) && seen[0].contains(r#""secret":"s1""#));
        assert!(seen[2].to_ascii_lowercase().contains("authorization: bearer tok-phone"));
    }

    #[test]
    fn a_new_device_asks_with_its_header_and_says_what_the_server_says() {
        let (url, seen) = mock(vec![
            (403, r#"{"error":{"code":"device_waiting","message":"The owner approves it.","device_key":"k"}}"#),
            (200, r#"{"on":false,"devices":[]}"#),
        ]);
        let client = Client::new(url);
        let e = client.call("POST", "/api/login", Body::Json(json!({"username": "a", "password": "b"}))).err().unwrap();
        assert_eq!((e.code.as_str(), e.message.as_str()), ("device_waiting", "The owner approves it."));
        client.call("GET", "/api/settings/devices", Body::None).ok().unwrap();
        let seen: Vec<String> = seen.join().unwrap().iter().map(|s| s.to_ascii_lowercase()).collect();
        assert!(seen[0].contains("x-laris-device: new") && !seen[1].contains("x-laris-device"), "the key goes along only where it is asked for");
        assert_eq!(view::show("device", &json!("Mozilla/5.0 (Windows NT 10.0) Chrome/140.0 Safari/537.36 Edg/140.0")), "Edge, Windows");
        assert_eq!(view::show("device", &json!("OPPO A5")), "OPPO A5");
    }

    #[test]
    fn a_scanned_code_signs_in_whoever_scanned_it() {
        let (url, seen) = mock(vec![
            (200, r#"{"challenge":"c9","secret":"s9","seconds":120,"qr":"<svg/>"}"#),
            (200, r#"{"status":"approved","token":"tok-qr","username":"siti"}"#),
            (200, r#"{"role":"staff","permissions":[]}"#),
            (409, r#"{"error":{"code":"no_https","message":"The phone app needs this LARIS to have an https address."}}"#),
        ]);
        let ap = qr_start(&url).ok().unwrap();
        assert_eq!((ap.challenge.as_str(), ap.qr.as_deref()), ("c9", Some("<svg/>")));
        let (client, _) = approval_check(&url, "", &ap.challenge, &ap.secret).unwrap().unwrap();
        assert_eq!((client.user.as_str(), client.token()), ("siti", Some("tok-qr")));
        assert_eq!(qr_start(&url).err().unwrap().code, "no_https");
        assert!(seen.join().unwrap()[0].starts_with("POST /api/login/qr "));
    }

    #[test]
    fn a_google_sign_in_is_started_in_the_browser_and_collected_here() {
        let (url, seen) = mock(vec![
            (200, r#"{"code":"ABCD2345","secret":"s-secret-1","minutes":5}"#),
            (200, r#"{"status":"pending"}"#),
            (401, r#"{"error":{"code":"email_code_required","message":"We e-mailed a code","to":"a***@example.test","methods":["totp","email"]}}"#),
            (200, r#"{"status":"approved","token":"tok-g","username":"aminah"}"#),
            (200, r#"{"role":"owner","permissions":[]}"#),
            (404, r#"{"error":{"code":"not_found","message":"That sign-in request is gone. Start again."}}"#),
        ]);
        assert_eq!(google_start(&url).unwrap(), ("ABCD2345".to_string(), "s-secret-1".to_string()));
        assert!(google_check(&url, "ABCD2345", "s-secret-1", "", "").unwrap().is_none(), "pending is not an error");
        let e = google_check(&url, "ABCD2345", "s-secret-1", "", "email").err().unwrap();
        assert_eq!((e.code.as_str(), ways_in(&e).unwrap()), ("email_code_required", vec!["totp".to_string(), "email".to_string()]));
        let (client, me) = google_check(&url, "ABCD2345", "s-secret-1", "123456", "").unwrap().unwrap();
        assert_eq!((me["role"].as_str(), client.token(), client.user.as_str()), (Some("owner"), Some("tok-g"), "aminah"));
        assert_eq!(google_check(&url, "ABCD2345", "s-secret-1", "", "").err().unwrap().code, "not_found");
        let seen = seen.join().unwrap();
        assert!(seen[0].starts_with("POST /api/login/google/device "));
        assert!(seen[1].starts_with("POST /api/login/google ") && seen[1].contains(r#""device":"ABCD2345""#) && !seen[1].contains(r#""code""#));
        assert!(seen[3].contains(r#""code":"123456""#));
    }

    #[test]
    fn the_google_button_follows_what_the_server_says() {
        let (url, seen) = mock(vec![(200, r#"{"enabled":true,"web":{}}"#), (200, r#"{"enabled":false,"web":{}}"#), (500, r#"{"error":{"code":"x","message":"down"}}"#)]);
        assert!(google_enabled(&url).unwrap());
        assert!(!google_enabled(&url).unwrap());
        assert!(google_enabled(&url).is_err(), "an error is shown as off");
        assert!(seen.join().unwrap()[0].starts_with("GET /api/auth/google "));
    }

    #[test]
    fn a_kept_session_signs_in_by_itself() {
        let (url, seen) = mock(vec![(200, r#"{"role":"owner","permissions":[]}"#), (401, r#"{"error":{"code":"bad_token","message":"gone"}}"#)]);
        let (client, me) = resume(&url, "aminah", "tok-kept").unwrap();
        assert_eq!((me["role"].as_str(), client.token()), (Some("owner"), Some("tok-kept")));
        assert_eq!(resume(&url, "aminah", "tok-old").err().unwrap().status, 401);
        assert!(seen.join().unwrap()[0].to_ascii_lowercase().contains("authorization: bearer tok-kept"));
    }

    #[test]
    fn every_work_screen_is_in_the_menu_once() {
        for s in SCREENS.iter().filter(|s| s.group < 3) {
            let n = hub::EVERYDAY.iter().chain(hub::GROUPS.iter().flat_map(|g| g.2)).filter(|id| **id == s.id).count();
            assert_eq!(n, 1, "{}", s.id);
        }
        // the closed menu fits a 760 pixel window without scrolling
        assert!(hub::EVERYDAY.len() + hub::GROUPS.len() <= 16);
    }

    #[test]
    fn every_settings_screen_has_a_card() {
        for s in SCREENS.iter().filter(|s| s.group >= 3) {
            assert_eq!(hub::SECTIONS.iter().flat_map(|x| x.1).chain(hub::GROUPS.iter().flat_map(|g| g.2)).filter(|id| **id == s.id).count(), 1, "{}", s.id);
            assert!(i18n::hint(s.id).is_some(), "{}", s.id);
        }
    }

    /// Every screen against a real test server, as whoever holds LARIS_WALK_TOKEN: a picture of each, and what the server refused.
    /// LARIS_WALK_PART=0/4 does a quarter of the screens, so four can run side by side.
    #[test]
    #[ignore]
    fn walk() {
        use std::{cell::RefCell, rc::Rc, time::Duration};
        let dir = std::path::PathBuf::from(std::env::var("LARIS_SHOTS").unwrap_or_else(|_| "target/walk".into()));
        std::fs::create_dir_all(&dir).unwrap();
        let mut client = Client::new(std::env::var("LARIS_SHOT_SERVER").unwrap());
        client.set_token(&std::env::var("LARIS_WALK_TOKEN").unwrap());
        let me = client.call("GET", "/api/me", api::Body::None).unwrap().json();
        let part = std::env::var("LARIS_WALK_PART").unwrap_or_else(|_| "0/1".into());
        let (part, of) = part.split_once('/').map(|(a, b)| (a.parse::<usize>().unwrap(), b.parse::<usize>().unwrap())).unwrap();
        let only = std::env::var("LARIS_SHOT_ONLY").ok();
        for sc in visible(&me).enumerate().filter(|(i, s)| i % of == part && only.as_ref().is_none_or(|o| o.split(',').any(|x| x == s.id))).map(|(_, s)| s) {
            let app: Rc<RefCell<Option<App>>> = Rc::default();
            let (held, me, asked, owner) = (app.clone(), me.clone(), client.clone(), me.clone());
            let mut h = egui_kittest::Harness::builder().with_size(egui::vec2(1200.0, 760.0)).with_accessibility_check(false).wgpu().build_ui(move |ui| {
                let ctx = ui.ctx().clone();
                let mut held = held.borrow_mut();
                let a = held.get_or_insert_with(|| {
                    add_system_fonts(&ctx);
                    let mut a = App::new(&ctx);
                    i18n::set_code(&std::env::var("LARIS_SHOT_LANG").unwrap_or_else(|_| "en".into()));
                    theme::set(&ctx, theme::Theme::from_key(&std::env::var("LARIS_SHOT_THEME").unwrap_or_default()));
                    ctx.set_zoom_factor(1.0);
                    let mut s = Session::new(&ctx, asked.clone(), me.clone());
                    s.go(&ctx, sc.id);
                    a.sessions.push(Box::new(s));
                    toast::clear();
                    pins::load("");
                    a
                });
                eframe::App::ui(a, ui, &mut eframe::Frame::_new_kittest());
            });
            let mut settle = || {
                for i in 0..60 {
                    h.run_steps(1);
                    if i > 5 && !app.borrow().as_ref().unwrap().sessions[0].page.list.busy() {
                        break;
                    }
                    std::thread::sleep(Duration::from_millis(50));
                }
                for _ in 0..12 {
                    std::thread::sleep(Duration::from_millis(50)); // the lists under a row, and pictures
                    h.run_steps(1);
                }
                h.render().unwrap()
            };
            settle().save(dir.join(format!("{}.png", sc.id))).unwrap();
            let first = {
                let held = app.borrow();
                let p = &held.as_ref().unwrap().sessions[0].page;
                match &p.list.val {
                    Some(Err(e)) => println!("REFUSED {} {}: {}", sc.id, p.path, e.text()),
                    None if !p.path.is_empty() => println!("NO ANSWER {} {}", sc.id, p.path),
                    _ => {}
                }
                p.rows().first().cloned()
            };
            if let Some(row) = first {
                {
                    let mut held = app.borrow_mut();
                    let s = &mut held.as_mut().unwrap().sessions[0];
                    s.page.select(&egui::Context::default(), &client, &owner, row);
                }
                settle().save(dir.join(format!("{}-row.png", sc.id))).unwrap();
                let held = app.borrow();
                if let Some(Some(Err(e))) = held.as_ref().unwrap().sessions[0].page.selected.as_ref().map(|r| &r.detail.val) {
                    println!("REFUSED {} row: {}", sc.id, e.text());
                }
            }
        }
        for line in api::log().iter().filter(|l| l.status != "ok") {
            println!("LOG {} {} {}", line.status, line.method, line.path);
        }
    }

    /// Pictures of the main screens with made-up data, written to $LARIS_SHOTS. Nothing is sent: port 9 is closed.
    #[test]
    #[ignore]
    fn shots() {
        let dir = std::path::PathBuf::from(std::env::var("LARIS_SHOTS").unwrap_or_else(|_| "target/shots".into()));
        std::fs::create_dir_all(&dir).unwrap();
        let mut client = Client::new(std::env::var("LARIS_SHOT_SERVER").unwrap_or_else(|_| "http://127.0.0.1:9".into()));
        client.set_token("test");
        let perms: Vec<&str> = SCREENS.iter().flat_map(|s| s.perm.split(['+', '|'])).chain(["record_payments", "issue_delivery", "export_documents"]).collect();
        let me = json!({"role": "owner", "permissions": perms, "name": "Aminah", "org": {"name": "Kedai Cetak Maju"}, "plan_badge": {"name": "Standard", "color": "yellow"}});
        let docs = json!([{"id": "1", "doc_no": "QT-2026-0041", "party": "Syarikat Bina Jaya", "status": "approved", "total": "1250.00", "updated_at": "2026-12-11T09:00:00+08:00"},
            {"id": "2", "doc_no": "QT-2026-0040", "party": "Kafe Seri", "status": "draft", "total": "320.50", "updated_at": "2026-12-10T15:30:00+08:00"}]);
        let customers = json!([{"id": "1", "name": "Syarikat Bina Jaya", "contact": "012-345 6789", "email": "bina@example.test", "attention": "En. Ali"},
            {"id": "2", "name": "Kafe Seri", "contact": "017-222 1111", "email": "seri@example.test", "attention": "Cik Mei"}]);
        for name in ["scan", "form-edit", "form-lines", "form-bad", "confirm", "home", "claims", "order", "revise", "options", "storage", "words", "bank", "import", "prices", "sst", "sst-sheet", "features", "layout", "shortcuts", "keyboard-add", "appearance", "arrange", "closing", "closing-set", "customers", "tracker", "hub", "settings", "form", "device", "keyboard", "login", "report", "jobs", "record", "document", "empty", "finder", "toasts", "notify", "status", "breaches", "keys", "bot", "briefing", "shop", "whatsnew", "aboutpage", "chat", "talk", "compare", "quotes-compared", "catalog-products", "sectors", "target-sectors", "plans", "bills", "currency", "lock", "approval", "login-email", "google"] {
            if std::env::var("LARIS_SHOT_ONLY").is_ok_and(|only| !only.split(',').any(|x| x == name)) {
                continue;
            }
            let ctx_me = me.clone();
            let client = client.clone();
            let mut app: Option<(App, bool)> = None;
            let (docs, customers) = (docs.clone(), customers.clone());
            let mut h = egui_kittest::Harness::builder().with_size(egui::vec2(1200.0, std::env::var("LARIS_SHOT_HEIGHT").ok().and_then(|h| h.parse().ok()).unwrap_or(760.0))).with_accessibility_check(false).wgpu().build_ui(move |ui| {
                let ctx = ui.ctx().clone();
                let (a, _) = app.get_or_insert_with(|| {
                    add_system_fonts(&ctx);
                    let mut a = App::new(&ctx);
                    i18n::set_code(&std::env::var("LARIS_SHOT_LANG").unwrap_or_else(|_| "en".into()));
                    theme::set_look_quiet(theme::read_look(&std::env::var("LARIS_SHOT_LOOK").unwrap_or_default()));
                    theme::set(&ctx, theme::Theme::from_key(&std::env::var("LARIS_SHOT_THEME").unwrap_or_default()));
                    ctx.set_zoom_factor(1.0);
                    if name == "approval" || name == "scan" {
                        let qr = (name == "scan").then(|| std::fs::read_to_string(std::env::var("LARIS_SHOT_QR").unwrap_or_default()).unwrap_or_default()); // a drawing the server made
                        a.login.approval = Some(Approval { challenge: "c".into(), secret: "s".into(), google: None, number: 47, qr, next: std::time::Instant::now() + std::time::Duration::from_secs(3600), check: Load::default() });
                    }
                    if name == "google" {
                        a.login.google = Some(GoogleFlow { next: std::time::Instant::now() + std::time::Duration::from_secs(3600), ..GoogleFlow::new("ABCD2345".into(), "s".into()) });
                    }
                    if name == "login-email" {
                        a.login.need_code = true;
                        a.login.email_to = "a***@example.test".into();
                        a.login.ways = vec!["app".into(), "totp".into(), "email".into()];
                    }
                    if !name.starts_with("login") && name != "approval" && name != "scan" && name != "google" {
                        let mut s = Session::new(&ctx, client.clone(), ctx_me.clone());
                        match name {
                            "home" => s.page.list = ready(json!({"payments_to_check": 2, "needs_review": 2, "open_quotes": 5, "jobs_overdue": 1, "jobs_due_today": 3, "followups_pending": 4, "stale_quotes": 0, "jobs": {"todo": 6, "doing": 3, "done": 41}, "recent_documents": docs.clone(), "customer_replies": [], "waiting_for_info": [{"party_id": "2", "customer": "Kafe Seri", "text": "What size is the banner?", "at": "2026-12-11T10:00:00+08:00"}],
                                "recent_contacts": [{"id": "1", "name": "Syarikat Bina Jaya", "role": "customer", "last_activity": "2026-12-11T09:00:00+08:00"}, {"id": "2", "name": "Kafe Seri", "role": "customer", "last_activity": "2026-12-10T15:30:00+08:00"}]})),
                            "customers" | "claims" | "tracker" | "settings" | "form" => {
                                let id = if name == "claims" { "claims" } else if name == "tracker" { "tracker" } else if name == "settings" { "settings" } else { "customers" };
                                s.go(&ctx, screen(id).id);
                                let claims = json!([{"id": "k1", "job_id": "j1", "customer": "Kafe Seri", "label": "QT-2026-0042", "what": "deposit", "amount": "90.00", "method": "duitnow", "paid_on": "2026-12-24", "reference": "MBB 88121", "has_slip": true},
                                    {"id": "k2", "job_id": "j2", "customer": "Syarikat Bina Jaya", "label": "QT-2026-0039", "what": "balance", "amount": "1250.00", "method": "cheque", "paid_on": "2026-12-23", "reference": null, "has_slip": false}]);
                                let rows = if id == "claims" { claims } else if id == "tracker" { docs.clone() } else { customers.clone() };
                                let key = s.page.screen.rows;
                                s.page.list = ready(match key { "." => json!({"name": "Kedai Cetak Maju", "address": "12 Jalan Industri, Johor Bahru", "ssm_no": "202601000001", "quote_valid_days": 14, "sst_rate": "0"}), "" => rows, k => json!({ k: rows }) });
                                if name == "form" {
                                    if let Some(action) = s.page.screen.top.first() {
                                        s.form = Some(Form::open(&ctx, &client, Click::new(action, Value::Null)));
                                    }
                                }
                            }
                            "form-edit" | "form-lines" | "form-bad" | "confirm" => {
                                let (id, label) = match name {
                                    "form-edit" => ("customers", "Edit"),
                                    "form-lines" => ("supplier-docs", "Key in by hand"),
                                    "form-bad" => ("jobs", "New job"),
                                    _ => ("customers", "Erase personal data"),
                                };
                                s.go(&ctx, screen(id).id);
                                s.page.list = ready(customers.clone());
                                let action = s.page.screen.row.iter().chain(s.page.screen.top).find(|a| a.label.0 == label).unwrap();
                                s.form = Some(Form::open(&ctx, &client, Click::new(action, if id == "customers" { customers[0].clone() } else { Value::Null })));
                                if let Some(f) = &mut s.form {
                                    f.demo(name, &ctx, &client);
                                }
                            }
                            "revise" | "options" => {
                                let row = json!({"id": "1", "lines": [{"id": "l1", "description": "Vinyl banner 3x6 ft", "qty": "5.000", "uom": "pcs", "unit_price": "180.0000", "discount_pct": null}, {"id": "l2", "description": "Installation", "qty": "1.000", "uom": "job", "unit_price": "350.0000", "discount_pct": "5.00"}],
                                    "options": [{"kind": "tier", "name": "Thicker vinyl", "details": "Lasts 5 years outdoors", "price": "120.00"}, {"kind": "addon", "name": "Same-day delivery", "details": "", "price": "40.00"}]});
                                let label = if name == "revise" { "Make a new version" } else { "Upgrades and add-ons" };
                                s.go(&ctx, "tracker");
                                s.page.list = ready(docs.clone());
                                s.form = Some(Form::open(&ctx, &client, Click::new(DOC_ACTIONS.iter().find(|a| a.label.0 == label).unwrap(), row)));
                            }
                            "storage" => {
                                s.go(&ctx, "storage");
                                s.page.list = ready(json!({"rows": 1840, "parts": {"files": 61200000, "records": 9400000, "chats": 2100000, "history": 5200000}, "used": 77900000, "limit": 104857600}));
                            }
                            "words" => {
                                s.go(&ctx, "mail-words");
                                s.page.list = ready(json!({"words": {"quote": "Thank you for asking us. Any question, call Aminah.", "invoice": "Please pay within 14 days."}, "language": "en"}));
                            }
                            "shortcuts" => {
                                s.page.list = ready(json!({}));
                                s.sheet = true;
                            }
                            "closing" | "closing-set" => {
                                s.go(&ctx, "closing");
                                let on = (name == "closing-set").then_some("2027-01-01T10:00:00+08:00");
                                s.page.list = ready(json!({"name": "Kedai Cetak Maju", "delete_after": on, "method": "email", "wait_days": 7}));
                            }
                            "layout" => {
                                s.go(&ctx, "layout");
                                s.page.list = ready(json!({}));
                                s.layout.demo();
                            }
                            "features" => {
                                s.go(&ctx, "features");
                                s.page.list = ready(json!({"all": ["enquiries", "jobs", "bookings", "readiness", "finance", "suppliers", "stock", "print3d", "assistant"], "off": ["readiness", "print3d"], "locked": ["assistant"]}));
                            }
                            "sst" | "sst-sheet" => {
                                s.go(&ctx, "sst-return");
                                s.page.list = ready(json!({"registered": true, "parity": 1, "next_deadline": {"deadline": "2027-01-31"}, "last_prepared": "2026-10-28T03:00:00Z", "periods": [
                                    {"start": "2026-11-01", "end": "2026-12-31", "deadline": "2027-01-31", "ended": false}, {"start": "2026-09-01", "end": "2026-10-31", "deadline": "2026-11-30", "ended": true}]}));
                                if name == "sst-sheet" {
                                    s.result = Some(json!({"period": {"from": "2026-09-01", "to": "2026-10-31"}, "sections": [{"rate": "8", "net": "12500.00", "tax": "1000.00", "documents": [{"doc_no": "INV-0012", "issued_on": "2026-09-14", "customer": "Kedai Ali", "net": "12500.00", "tax": "1000.00"}]}],
                                        "not_taxed": {"net": "300.00", "documents": [{"doc_no": "INV-0013"}]}, "credit_notes": {"documents": [{"doc_no": "CN-0001"}]}, "totals": {"credit_notes_taxed": "500.00", "credit_notes_tax": "40.00", "tax_payable": "960.00"}}));
                                }
                            }
                            "bank" => {
                                s.review = review::Review::of("/api/bank/preview", json!([
                                    {"key": "bank:1", "date": "2026-12-20", "amount": "1250.00", "text": "DUITNOW KEDAI ALI INV-0012", "recorded": false, "maybe_recorded": false, "matches": [{"job_id": "1", "customer": "Kedai Ali", "ref": "INV-0012", "balance": "1250.00", "purpose": "balance"}, {"job_id": "2", "customer": "Kafe Seri", "ref": "QT-0031", "balance": "1250.00", "purpose": "balance"}]},
                                    {"key": "bank:2", "date": "2026-12-21", "amount": "300.00", "text": "TRANSFER 7781", "recorded": false, "maybe_recorded": true, "matches": []},
                                    {"key": "bank:3", "date": "2026-12-22", "amount": "80.00", "text": "CASH DEPOSIT", "recorded": true, "maybe_recorded": false, "matches": []}]));
                            }
                            "import" => {
                                s.review = review::Review::of("/api/import/contacts/preview", json!({"truncated": false, "max_rows": 1000, "counts": {"total": 3, "errors": 1, "duplicates": 1}, "rows": [
                                    {"n": 1, "name": "Kedai Ali", "phone": "+60123456789", "email": "ali@example.test", "errors": [], "warnings": [], "dup": {"kind": "phone", "with": "Kedai Ali Enterprise"}},
                                    {"n": 2, "name": "Kafe Seri", "phone": "+60172221111", "email": "", "errors": [], "warnings": [], "dup": null},
                                    {"n": 3, "name": "", "phone": "", "email": "", "errors": ["no name"], "warnings": [], "dup": null}]}));
                            }
                            "prices" => {
                                s.review = review::Review::of("/api/import/price-list/preview", json!({"more": false, "rows": [["Product", "UOM", "Price"], ["Steel plate 3 mm", "sheet", "RM 1,250.50"], ["Bolt M8", "", "0.40"], ["Washer", "", "ask"]]}));
                            }
                            "quotes-compared" => {
                                s.go(&ctx, "buying");
                                s.page.list = ready(json!([]));
                                s.result = Some(json!({"quotes": [{"supplier": "Acrylic World", "total": "480.00", "lead_days": 5, "on_time_pct": 92, "rank": 1, "best": true, "why": "Lowest price, and 92% on time", "vs_last_paid": null},
                                    {"supplier": "Sign Supply", "total": "510.00", "lead_days": 2, "on_time_pct": 97, "rank": 2, "best": false, "why": "RM 30.00 dearer, 3 days faster", "vs_last_paid": null}], "best": "Acrylic World", "fastest": "Sign Supply",
                                    "note": "Ranked by price, then speed. You choose; nothing is ordered until the owner approves the purchase order."}));
                            }
                            "catalog-products" => {
                                s.go(&ctx, "catalog-products");
                                s.page.list = ready(json!([{"id": "1", "listing_id": "9", "description": "Acrylic sheet 3 mm", "category": null, "category_suggestion": "Sheets", "price": "88.00", "currency": "MYR", "sku": "AC-3", "stock_qty": 12, "status": "draft"},
                                    {"id": "2", "listing_id": "9", "description": "Vinyl roll, white", "category": "Vinyl", "category_suggestion": null, "price": "120.50", "currency": "MYR", "sku": "VN-W", "stock_qty": 4, "status": "confirmed"}]));
                            }
                            "sectors" => {
                                s.go(&ctx, "sectors");
                                let pack = json!({"id": "semi", "name": {"en": "Electronics and semiconductor", "ms": "Elektronik dan semikonduktor"}, "sector": {"en": "Data-centre builders in the JS-SEZ", "ms": "Pembina pusat data di JS-SEZ"}, "done": 1, "total": 3, "checks": [
                                    {"key": "sgd", "label": {"en": "Quotes in SGD", "ms": "Sebut harga dalam SGD"}, "state": "ok", "kind": "readiness", "why": {"en": "A Singapore buyer compares prices in SGD.", "ms": "Pembeli Singapura membandingkan harga dalam SGD."}},
                                    {"key": "sst", "label": {"en": "SST details correct", "ms": "Butiran SST betul"}, "state": "todo", "kind": "declared", "why": {"en": "The buyer expects correct SST documents.", "ms": "Pembeli mahu dokumen SST yang betul."}}]});
                                s.page.list = ready(json!([pack]));
                                s.page.select(&ctx, &client, &ctx_me, pack);
                            }
                            "target-sectors" => {
                                s.go(&ctx, "target-sectors");
                                s.page.list = ready(json!({"targets": ["semi"], "max": 3, "packs": [{"id": "semi", "name": {"en": "Electronics and semiconductor", "ms": "Elektronik dan semikonduktor"}, "sector": "semi", "checks": 6}, {"id": "food", "name": {"en": "Food processing", "ms": "Pemprosesan makanan"}, "sector": "food", "checks": 7}]}));
                            }
                            "plans" => {
                                s.go(&ctx, "plans");
                                s.page.list = ready(json!({"plans": [{"key": "free", "name": "Free", "seats": 1, "quotes_month": 20, "price": "Free"}, {"key": "starter", "name": "Lite", "seats": 3, "quotes_month": null, "price": "RM 29 / month"}]}));
                            }
                            "bills" => {
                                s.go(&ctx, "bills");
                                s.page.list = ready(json!({"bills": [{"no": "LP-0002", "status": "open", "plan": "starter", "period": "month", "amount_sen": 2900, "due_at": "2027-01-10T00:00:00Z", "paid_at": null}]}));
                            }
                            "currency" => {
                                s.go(&ctx, "currency");
                                s.page.list = ready(json!({"business": "MYR", "currency": "SGD", "rate": "3.4125", "source": "bnm", "link_host": null, "field": null, "flip": false, "on": "2026-12-24", "checked_at": "2026-12-24T01:00:00Z", "error": null, "bnm": true}));
                            }
                            "hub" => s.open_hub(),
                            "report" => {
                                s.go(&ctx, "health");
                                s.page.list = ready(json!({"score": 78, "cash_on_hand": "15230.50", "open_quotes": 5, "overdue": "2400.00", "status": "good",
                                    "checks": [{"name": "Cash flow", "status": "ok", "value": "1.4"}, {"name": "Overdue bills", "status": "overdue", "value": "3"}]}));
                            }
                            "jobs" => {
                                s.go(&ctx, "jobs");
                                s.page.list = ready(json!([{"id": "1", "label": "QT-2026-0041", "customer": "Syarikat Bina Jaya", "status": "todo", "total": "1250.00", "due_on": "2026-12-14", "priority": "high"},
                                    {"id": "2", "label": "Banner 3x6", "customer": "Kafe Seri", "status": "doing", "total": "320.50", "due_on": "2026-12-10", "overdue": true, "assignee": {"name": "Ali"}}]));
                            }
                            "record" => {
                                s.go(&ctx, "customers");
                                s.page.list = ready(customers.clone());
                                s.page.select(&ctx, &client, &ctx_me, customers[0].clone());
                                if let Some(r) = &mut s.page.selected {
                                    r.detail = ready(json!({"recent_documents": docs.clone()}));
                                }
                            }
                            "order" => {
                                s.go(&ctx, "jobs");
                                let job = json!({"id": "j1", "label": "QT-2026-0042", "customer": "Kafe Seri", "total": "300.00", "due_on": "2026-12-30", "assignee": null, "priority": "normal", "status": "doing", "stage": "awaiting_payment", "quote_id": "q1"});
                                s.page.list = ready(json!([job]));
                                s.page.select(&ctx, &client, &ctx_me, job);
                                if let Some(r) = &mut s.page.selected {
                                    r.subs.demo(ready(json!({"stage": "awaiting_payment", "job": {"id": "j1", "status": "doing", "quote_deposit_pct": "50.00"}, "total": "300.00", "paid": "150.00", "balance": "150.00",
                                        "deposit": {"amount": "150.00", "paid": "150.00"}, "delivery": {"lines": [{"ordered": "5", "issued": "5"}], "complete": true}, "invoice": {"id": "i1"}, "sent": {"d1": {"status": "sent"}, "d2": {"status": "failed", "detail": "[not delivered]"}},
                                        "documents": [{"id": "d1", "kind": "proforma", "doc_no": "PF-2026-0007", "status": "issued", "total": "300.00", "issued_at": "2026-12-20T10:00:00+08:00"}, {"id": "d2", "kind": "invoice", "doc_no": "INV-2026-0003", "status": "issued", "total": "300.00", "issued_at": "2026-12-24T10:00:00+08:00"}]})));
                                }
                            }
                            "document" => {
                                let mut d = Doc::open(&ctx, &client, &ctx_me, "1".into());
                                d.detail = ready(json!({"job_id": "j1", "doc": {"id": "1", "doc_no": "QT-2026-0041", "status": "draft", "direction": "out", "party": {"name": "Syarikat Bina Jaya"}, "total": "1250.00", "currency": "RM", "valid_until": "2026-12-26", "flags": {"needs_review": true}},
                                    "lines": [{"line_no": 1, "description": "Vinyl banner 3x6 ft", "qty": "5", "uom": "pcs", "unit_price": "180.00"}, {"line_no": 2, "description": "Installation", "qty": "1", "uom": "job", "unit_price": "350.00"}]}));
                                d.preview = ready(json!({"subtotal": "1250.00", "total": "1250.00", "currency": "RM", "channels": [{"channel": "Email", "available": true, "to_hint": "b***@example.test"}, {"channel": "WhatsApp", "available": false}]}));
                                s.doc = Some(d);
                            }
                            "status" => {
                                s.go(&ctx, "status");
                                s.page.list = ready(json!({"level": "warn", "checked_at": "2026-12-12T10:00:00+08:00",
                                    "items": [{"code": "email_off", "level": "warn", "message": "Email is off, so sign-up codes, password resets and quotes cannot be emailed.", "fix": "Set MAILTRAP_API_TOKEN in Secrets and restart."},
                                        {"code": "telegram_not_set", "level": "info", "message": "Telegram is not connected.", "fix": "Connect your Telegram bot under Channels."}],
                                    "services": [{"key": "database", "state": "ok", "ms": 12}, {"key": "email", "state": "off"}, {"key": "ilmu", "state": "set"}, {"key": "vision", "state": "down", "why": "timeout"}]}));
                            }
                            "breaches" => {
                                s.go(&ctx, "breaches");
                                s.page.list = ready(json!({"rule_note": "Deadlines are 72 hours to the Commissioner and 7 days after that to the people affected (Commissioner's Circular 2/2025 and Breach Guideline). The 72 hours are counted from the earlier of when the breach happened and when you detected it. A lawyer has not yet confirmed when the clock starts.",
                                    "breaches": [{"id": "1", "what_happened": "A staff laptop with the customer list was left in a taxi and has not been returned to the office yet.", "status": "new", "detected_at": "2026-12-10T09:00:00+08:00"}]}));
                            }
                            "keys" => {
                                s.go(&ctx, "api-keys");
                                s.page.list = ready(json!([{"id": "1", "name": "Accounting program", "key_prefix": "lar_ab12", "created_at": "2026-12-01T09:00:00+08:00", "revoked": false},
                                    {"id": "2", "name": "Old test", "key_prefix": "lar_zz99", "created_at": "2026-11-01T09:00:00+08:00", "revoked": true}]));
                            }
                            "bot" => {
                                s.go(&ctx, "bot");
                                s.page.list = ready(json!({"welcome": "Hello! Send us your list.", "help": "Ask us anything.", "language": "auto", "quick_replies": [], "reactions": true,
                                    "after_hours": {"enabled": false, "message": "We are closed.", "open": "09:00", "close": "18:00", "days": [1, 2, 3, 4, 5]}}));
                            }
                            "briefing" => {
                                s.go(&ctx, "briefing");
                                s.page.list = ready(json!({"enabled": true, "linked": false, "lines": ["due_today", "late"], "note": "", "preview": "LARIS briefing 12/12/2026\nJobs due today: 0\nJobs overdue: 0"}));
                            }
                            "shop" => {
                                s.go(&ctx, "shop");
                                // the live answer of a test server when there is one: LARIS_SHOT_SHOP=file
                                let v = match std::env::var("LARIS_SHOT_SHOP") {
                                    Ok(file) => serde_json::from_slice(&std::fs::read(file).unwrap()).unwrap(),
                                    Err(_) => json!({"enabled": true, "path": "/#/shop/kedai-maju", "slug": "kedai-maju", "items": 3, "banner": null, "categories": ["Signs"],
                                        "page": {"show_logo": true, "colors": null, "blocks": [{"type": "heading", "text": "Signs made in Johor"}, {"type": "products", "title": "Our work", "category": null}]}}),
                                };
                                s.page.list = ready(v);
                                if let Ok(how) = std::env::var("LARIS_SHOT_SHOP_VIEW") {
                                    let mut how = how.split(',');
                                    s.shop.demo(how.next().unwrap(), how.next().and_then(|n| n.parse().ok()), how.next().is_some());
                                }
                            }
                            "chat" => {
                                s.go(&ctx, "assistant");
                                s.page.list = ready(json!(["What needs my attention?", "Which quotes are waiting for a reply?"]));
                            }
                            "talk" => {
                                s.go(&ctx, "assistant");
                                s.page.list = ready(json!([]));
                                s.chat.demo(vec![chat::Turn::Me("What is the status of the jobs?".into()), chat::Turn::Bot(json!({"reply": "Jobs: 2 to do, 1 in progress, 5 done.", "items": [{"label": "Open the job board", "href": "#/jobs"}], "hidden": {"PHONE": 1}}))]);
                            }
                            "compare" => {
                                s.go(&ctx, "products");
                                let product = json!({"id": "1", "name": "A4 paper 80gsm (ream)", "base_uom": "pc", "category": "office", "item_key": "a4_paper_ream", "coverage": "in_contract", "aliases": ["a4 paper", "kertas a4"], "offers": 3});
                                s.page.list = ready(json!([product.clone()]));
                                s.page.select(&ctx, &client, &ctx_me, product);
                                if let Some(subs) = s.page.selected.as_mut().map(|r| &mut r.subs) {
                                    let offer = |id: &str, name: &str, lead: u64, total: &str, fee: &str, more: &str| json!({"offer": {"id": id, "supplier": name, "lead_days": lead}, "landed": {"total": total, "per_base_unit": total, "base_qty": "1", "delivery": fee, "missing": []}, "delta_vs_lowest": more, "why_not": []});
                                    let best = offer("a", "Kertas Jaya Trading", 2, "12.90", "0.00", "0.00");
                                    subs.demo(ready(json!({"product": {"base_uom": "pc"}, "recommended": best.clone(), "qualified": [best, offer("b", "Office Hub Sdn Bhd", 1, "18.40", "6.00", "5.50")],
                                        "disqualified": [{"offer": {"supplier": "Murah Supplies"}, "why_not": ["expired", "over_stock"]}], "savings": {"vs_last_paid": "-1.40", "vs_market_avg": "2.75"},
                                        "contract": {"name": "A4 paper 2026", "supplier_name": "Office Hub Sdn Bhd", "price_per_base": "11.5000", "insight": {"market_cheaper": false}}})));
                                }
                            }
                            "empty" => {
                                s.go(&ctx, "recurring");
                                s.page.list = ready(json!([]));
                            }
                            "finder" => s.palette = Some(Palette { query: "cu".into(), sel: 0, commands: false }),
                            _ => {}
                        }
                        a.sessions.push(Box::new(s));
                    }
                    if name == "lock" {
                        a.locked = true;
                    }
                    if name == "keyboard-add" {
                        keys::set("go/shop", egui::KeyboardShortcut::new(egui::Modifiers::ALT, egui::Key::Num9)).unwrap();
                        a.key_find = Some("job".into());
                    }
                    if name == "appearance" {
                        a.settings = Some(settings::Tab::Appearance);
                    }
                    if name == "device" || name.starts_with("keyboard") {
                        a.settings = Some(if name == "device" { settings::Tab::General } else { settings::Tab::Keyboard });
                    }
                    toast::clear();
                    pins::load(if name == "record" || name == "home" || name == "arrange" { "menu:home|shop|jobs|customers|stock|profit;home:needs|jobs|recent|people|info|-replies;buttons:do/jobs/New job|do/customers/Add customer" } else { "" });
                    if name == "arrange" {
                        a.settings = Some(settings::Tab::Arrange);
                    }
                    if name == "toasts" {
                        toast::load("br:3");
                        toast::push(toast::Kind::Success, "Add customer: done");
                        toast::push(toast::Kind::Warning, "Some lines still need a review.");
                        toast::push(toast::Kind::Error, "Could not reach the server. Check your internet connection.");
                        toast::push(toast::Kind::Info, "Saved to Downloads.");
                        toast::push(toast::Kind::Info, "A fifth message.");
                    }
                    if name == "whatsnew" {
                        a.settings = Some(settings::Tab::WhatsNew);
                    }
                    if name == "aboutpage" {
                        a.settings = Some(settings::Tab::About);
                    }
                    if name == "notify" {
                        a.settings = Some(settings::Tab::Notifications);
                    }
                    (a, true)
                });
                api::mark_up();
                eframe::App::ui(a, ui, &mut eframe::Frame::_new_kittest());
            });
            h.run_steps(4);
            for _ in 0..if std::env::var_os("LARIS_SHOT_SERVER").is_some() { 25 } else { 0 } {
                std::thread::sleep(std::time::Duration::from_millis(80)); // pictures come from the test server
                h.run_steps(1);
            }
            h.render().unwrap().save(dir.join(format!("{name}.png"))).unwrap();
        }
        // the installer window has its own size
        use setup::{Found, Mode, Places, Wizard};
        for (name, mode, found) in [
            ("installer", Mode::Install, Found::Nothing),
            ("installer-update", Mode::Install, Found::Older("0.2.1".into())),
            ("installer-same", Mode::Install, Found::Same),
            ("installer-newer", Mode::Install, Found::Newer("2027.1".into())),
            ("installer-remove", Mode::Uninstall, Found::Same),
            ("installer-work", Mode::Install, Found::Older("0.2.1".into())),
            ("installer-failed", Mode::Install, Found::Older("0.2.1".into())),
            ("installer-done", Mode::Install, Found::Older("0.2.1".into())),
        ] {
            let mut start = Some(found);
            let mut wizard: Option<Wizard> = None;
            let mut h = egui_kittest::Harness::builder().with_size(egui::vec2(720.0, 550.0)).with_accessibility_check(false).wgpu().build_ui(move |ui| {
                let ctx = ui.ctx().clone();
                let w = wizard.get_or_insert_with(|| {
                    add_system_fonts(&ctx);
                    theme::set(&ctx, theme::Theme::Light);
                    let w = Wizard::with(mode, Places::real(), start.take().unwrap());
                    match name.split_once('-').map(|n| n.1) {
                        Some(how @ ("work" | "failed" | "done")) => w.midway(how),
                        _ => w,
                    }
                });
                eframe::App::ui(w, ui, &mut eframe::Frame::_new_kittest());
            });
            h.run_steps(4);
            h.render().unwrap().save(dir.join(format!("{name}.png"))).unwrap();
        }
    }

    #[test]
    fn what_waits_leads_somewhere() {
        assert!(WAITING.iter().all(|w| screen(w.2).id == w.2));
    }

    #[test]
    fn home_and_nav_follow_permissions() {
        let staff = json!({"role": "staff", "permissions": []});
        let ids: Vec<_> = visible(&staff).map(|s| s.id).collect();
        assert!(ids.contains(&"home") && ids.contains(&"jobs"));
        assert!(!ids.contains(&"team") && !ids.contains(&"revenue") && !ids.contains(&"suppliers"));
    }
}
