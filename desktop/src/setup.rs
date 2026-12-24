//! Install and uninstall for the current Windows user, no administrator rights: the program file, Start menu and
//! desktop shortcuts, and the entry in Settings > Apps. A file named like `LARIS-Setup.exe` opens as the installer.
use crate::api::{ApiError, Load};
use crate::i18n::t;
use crate::style;
use eframe::egui;
use std::path::{Path, PathBuf};

const EXE: &str = "laris-desktop.exe";

/// Everything an install writes. Tests point these somewhere harmless.
#[derive(Clone)]
pub struct Places {
    pub dir: PathBuf,
    pub start_menu: PathBuf,
    pub desktop: PathBuf,
    pub key: String,
}

impl Places {
    pub fn real() -> Option<Places> {
        let env = |k: &str| std::env::var_os(k).map(PathBuf::from);
        Some(Places {
            dir: env("LOCALAPPDATA")?.join("Programs").join("LARIS"),
            start_menu: env("APPDATA")?.join(r"Microsoft\Windows\Start Menu\Programs"),
            desktop: env("USERPROFILE")?.join("Desktop"),
            key: r"HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\LARIS".into(),
        })
    }

    pub fn exe(&self) -> PathBuf {
        self.dir.join(EXE)
    }
}

#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Mode {
    Install,
    Uninstall,
}

/// What this start is for: `--install`, `--uninstall`, or a file called "...setup...". None is the normal app.
pub fn mode(exe_name: &str, args: &[String]) -> Option<Mode> {
    if args.iter().any(|a| a == "--uninstall") {
        Some(Mode::Uninstall)
    } else if args.iter().any(|a| a == "--install") || exe_name.to_lowercase().contains("setup") {
        Some(Mode::Install)
    } else {
        None
    }
}

/// True when this program is running from the installed place.
pub fn installed() -> bool {
    match (std::env::current_exe(), Places::real()) {
        (Ok(me), Some(p)) => me == p.exe(),
        _ => false,
    }
}

#[cfg(windows)]
fn quiet(program: &str) -> std::process::Command {
    use std::os::windows::process::CommandExt;
    let mut c = std::process::Command::new(program);
    c.creation_flags(0x0800_0000); // no console window flashes up
    c
}
#[cfg(not(windows))]
fn quiet(program: &str) -> std::process::Command {
    std::process::Command::new(program)
}

fn run(mut c: std::process::Command) -> Result<(), String> {
    let out = c.output().map_err(|e| e.to_string())?;
    if out.status.success() {
        Ok(())
    } else {
        Err(String::from_utf8_lossy(&out.stderr).trim().to_string())
    }
}

fn shortcut(link: &Path, target: &Path) -> Result<(), String> {
    let mut c = quiet("powershell");
    // paths go through the environment so that no quoting can break out of the script
    c.args(["-NoProfile", "-NonInteractive", "-Command", "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LARIS_LINK); $s.TargetPath=$env:LARIS_TARGET; $s.Save()"])
        .env("LARIS_LINK", link)
        .env("LARIS_TARGET", target);
    run(c)
}

fn reg_value(key: &str, name: &str, kind: &str, data: &str) -> Result<(), String> {
    let mut c = quiet("reg");
    c.args(["add", key, "/v", name, "/t", kind, "/d", data, "/f"]);
    run(c)
}

pub fn install(p: &Places, from: &Path, desktop: bool) -> Result<(), String> {
    std::fs::create_dir_all(&p.dir).map_err(|e| e.to_string())?;
    let exe = p.exe();
    if from != exe {
        // a full copy first, then one rename: an update that is cut off leaves the old program working
        let new = p.dir.join("laris-desktop.new");
        let put = std::fs::copy(from, &new).and_then(|_| std::fs::rename(&new, &exe));
        if put.is_err() {
            let _ = std::fs::remove_file(&new);
        }
        put.map_err(|e| format!("{} ({e})", t(("Close LARIS if it is open, then try again.", "Tutup LARIS jika terbuka, kemudian cuba lagi."))))?;
    }
    shortcut(&p.start_menu.join("LARIS.lnk"), &exe)?;
    if desktop {
        shortcut(&p.desktop.join("LARIS.lnk"), &exe)?;
    }
    let path = exe.display().to_string();
    for (name, data) in [
        ("DisplayName", "LARIS desktop".to_string()),
        ("DisplayVersion", crate::VERSION.to_string()),
        ("Publisher", "SPARK SURGE".to_string()),
        ("InstallLocation", p.dir.display().to_string()),
        ("DisplayIcon", path.clone()),
        ("UninstallString", format!("\"{path}\" --uninstall")),
    ] {
        reg_value(&p.key, name, "REG_SZ", &data)?;
    }
    reg_value(&p.key, "NoModify", "REG_DWORD", "1")?;
    reg_value(&p.key, "NoRepair", "REG_DWORD", "1")
}

/// Removes the shortcuts, the Apps entry, optionally the preferences, and the program file.
pub fn uninstall(p: &Places, prefs: Option<&Path>) -> Result<(), String> {
    for link in [p.start_menu.join("LARIS.lnk"), p.desktop.join("LARIS.lnk")] {
        let _ = std::fs::remove_file(link);
    }
    let mut c = quiet("reg");
    c.args(["delete", &p.key, "/f"]);
    let _ = run(c);
    if let Some(f) = prefs {
        let _ = std::fs::remove_file(f);
        let _ = f.parent().map(std::fs::remove_dir);
    }
    let exe = p.exe();
    if std::fs::remove_file(&exe).is_err() && exe.exists() {
        // a running program cannot delete itself: a hidden command does it a moment after we close.
        // Only the program file and then the folder if it is empty; nothing else is touched.
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            let mut c = quiet("cmd");
            c.raw_arg("/c ping -n 3 127.0.0.1 >nul & del /f /q \"%LARIS_EXE%\" & rmdir \"%LARIS_DIR%\"").env("LARIS_EXE", &exe).env("LARIS_DIR", &p.dir).current_dir(std::env::temp_dir());
            c.spawn().map_err(|e| e.to_string())?;
        }
    } else {
        let _ = std::fs::remove_dir(&p.dir);
    }
    Ok(())
}

/// What is on this computer already, compared with this setup.
#[derive(Clone, PartialEq, Debug)]
pub enum Found {
    Nothing,
    /// An older one, by its version: this setup updates it.
    Older(String),
    Same,
    Newer(String),
}

/// "2026.3.BETA" (what Settings > Apps shows) and "2026.3.0-beta" are one version; compare the second form.
fn technical(shown: &str) -> String {
    let (core, beta) = shown.strip_suffix(".BETA").map_or((shown, ""), |c| (c, "-beta"));
    let zeros = 2usize.saturating_sub(core.matches('.').count());
    format!("{core}{}{beta}", ".0".repeat(zeros))
}

fn compare(installed: &str, mine: &str) -> Found {
    let v = |s: &str| crate::parse_version(&technical(s));
    match v(installed).cmp(&v(mine)) {
        std::cmp::Ordering::Less => Found::Older(installed.to_string()),
        std::cmp::Ordering::Equal => Found::Same,
        std::cmp::Ordering::Greater => Found::Newer(installed.to_string()),
    }
}

/// Reads the Apps entry. An entry without the program file counts as nothing: installing again repairs it.
pub fn found(p: &Places) -> Found {
    if !p.exe().is_file() {
        return Found::Nothing;
    }
    let out = quiet("reg").args(["query", &p.key, "/v", "DisplayVersion"]).output().map(|o| String::from_utf8_lossy(&o.stdout).into_owned()).unwrap_or_default();
    // a program file without an Apps entry is of unknown age: offer the update
    compare(out.split("REG_SZ").nth(1).map_or("?", str::trim), crate::VERSION)
}

/// Windows does not let a running program's file be written to.
fn in_use(p: &Places) -> bool {
    let exe = p.exe();
    let me = std::env::current_exe().is_ok_and(|m| m == exe);
    !me && exe.is_file() && std::fs::OpenOptions::new().write(true).open(exe).is_err()
}

#[derive(Clone, Copy, PartialEq, Debug)]
enum Page {
    Check,
    Choices,
    Work,
    Done,
}

/// The installer window: steps at the left, one page at a time, like the LARIS Enterprise setup.
pub struct Wizard {
    mode: Mode,
    places: Option<Places>,
    found: Found,
    page: Page,
    desktop: bool,
    keep_prefs: bool,
    open: bool,
    looked: std::time::Instant,
    work: Load<()>,
}

impl Wizard {
    pub fn new(mode: Mode) -> Wizard {
        let places = Places::real().filter(|_| cfg!(windows));
        let found = places.as_ref().map_or(Found::Nothing, found);
        Wizard::with(mode, places, found)
    }

    pub fn with(mode: Mode, places: Option<Places>, found: Found) -> Wizard {
        let open = places.as_ref().is_some_and(in_use);
        // an update keeps the shortcuts as the person left them
        let desktop = found == Found::Nothing || places.as_ref().is_some_and(|p| p.desktop.join("LARIS.lnk").exists());
        Wizard { mode, places, found, page: Page::Check, desktop, keep_prefs: true, open, looked: std::time::Instant::now(), work: Load::default() }
    }

    fn start(&mut self, ctx: &egui::Context) {
        let Some(p) = self.places.clone() else { return };
        let (mode, desktop, keep) = (self.mode, self.desktop, self.keep_prefs);
        self.page = Page::Work;
        self.work = Load::start(ctx, move || {
            let r = if mode == Mode::Install {
                std::env::current_exe().map_err(|e| e.to_string()).and_then(|me| install(&p, &me, desktop))
            } else {
                // a kept sign-in never outlives the program
                crate::remember::clear();
                let prefs = crate::prefs_file();
                uninstall(&p, prefs.as_deref().filter(|_| !keep))
            };
            r.map_err(|e| ApiError::local(&e))
        });
    }
}

impl eframe::App for Wizard {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        if self.work.poll() && self.work.ok().is_some() {
            self.page = Page::Done;
        }
        // LARIS being closed is noticed without a button
        if self.page != Page::Done && self.looked.elapsed().as_millis() > 900 {
            self.looked = std::time::Instant::now();
            self.open = self.places.as_ref().is_some_and(in_use);
        }
        if self.open {
            ui.ctx().request_repaint_after(std::time::Duration::from_secs(1));
        }
        let rail = egui::Frame::new().fill(RAIL).inner_margin(egui::Margin::same(24));
        egui::Panel::left("steps").resizable(false).exact_size(200.0).frame(rail).show(ui, |ui| self.steps(ui));
        let fill = egui::Frame::new().fill(ui.visuals().window_fill).inner_margin(egui::Margin::symmetric(32, 24));
        egui::Panel::bottom("buttons").resizable(false).show_separator_line(false).frame(fill).show(ui, |ui| self.buttons(ui));
        egui::CentralPanel::default().frame(fill).show(ui, |ui| {
            egui::ScrollArea::vertical().auto_shrink(false).show(ui, |ui| self.body(ui));
        });
    }
}

/// The green of the LARIS Enterprise setup; white text on it is 8.7 to 1.
const RAIL: egui::Color32 = egui::Color32::from_rgb(0x00, 0x56, 0x3f);
const RAIL_TEXT: egui::Color32 = egui::Color32::from_rgb(0xd5, 0xe7, 0xdf);

impl Wizard {
    fn updating(&self) -> bool {
        self.mode == Mode::Install && matches!(self.found, Found::Older(_))
    }

    fn steps(&self, ui: &mut egui::Ui) {
        let line = |ui: &mut egui::Ui, text: &str, font: egui::FontId, color: egui::Color32| ui.label(egui::RichText::new(text).font(font).color(color));
        ui.spacing_mut().item_spacing.y = 2.0;
        line(ui, "LARIS", style::bold(26.0), egui::Color32::WHITE);
        line(ui, crate::VERSION, style::regular(13.0), RAIL_TEXT);
        ui.add_space(24.0);
        let check = t(("Check", "Semak"));
        let done = t(("Finished", "Selesai"));
        let steps: Vec<(Page, &str)> = match self.mode {
            Mode::Uninstall => vec![(Page::Check, t(("Choices", "Pilihan"))), (Page::Work, t(("Remove", "Buang"))), (Page::Done, done)],
            Mode::Install if self.found == Found::Nothing => vec![(Page::Check, check), (Page::Choices, t(("Choices", "Pilihan"))), (Page::Work, t(("Install", "Pasang"))), (Page::Done, done)],
            Mode::Install => vec![(Page::Check, check), (Page::Work, if self.updating() { t(("Update", "Kemas kini")) } else { t(("Install", "Pasang")) }), (Page::Done, done)],
        };
        for (i, (page, name)) in steps.iter().enumerate() {
            let now = *page == self.page;
            let (font, color) = if now { (style::bold(15.0), egui::Color32::WHITE) } else { (style::regular(15.0), RAIL_TEXT) };
            line(ui, &format!("{}. {name}", i + 1), font, color);
            ui.add_space(8.0);
        }
    }

    fn body(&self, ui: &mut egui::Ui) {
        let title = |ui: &mut egui::Ui, text: &str| {
            ui.label(egui::RichText::new(text).font(style::bold(24.0)));
            ui.add_space(8.0);
        };
        let Some(places) = &self.places else {
            title(ui, t(("Install LARIS", "Pasang LARIS")));
            ui.label(t(("The installer is for Windows. On Linux, unpack the archive and run it.", "Pemasang ini untuk Windows. Di Linux, buka arkib dan jalankan.")));
            return;
        };
        let row = |ui: &mut egui::Ui, name: &str, value: &str| {
            ui.horizontal(|ui| {
                let r = ui.weak(name);
                ui.add_space((150.0 - r.rect.width()).max(0.0));
                ui.label(egui::RichText::new(value).strong());
            });
        };
        let installing = self.mode == Mode::Install;
        match self.page {
            Page::Check if !installing => {
                title(ui, t(("Uninstall LARIS", "Nyahpasang LARIS")));
                ui.label(t(("This removes LARIS from this computer. Your business data stays on the server.", "Ini membuang LARIS daripada komputer ini. Data perniagaan kekal di pelayan.")));
            }
            Page::Check => match &self.found {
                Found::Nothing => {
                    title(ui, t(("Install LARIS", "Pasang LARIS")));
                    ui.label(t(("LARIS is not on this computer yet.", "LARIS belum ada pada komputer ini.")));
                    ui.label(t(("LARIS will be installed for you only. No administrator password is needed.", "LARIS akan dipasang untuk anda sahaja. Kata laluan pentadbir tidak diperlukan.")));
                }
                Found::Older(v) => {
                    title(ui, t(("Update LARIS", "Kemas kini LARIS")));
                    ui.label(t(("LARIS is already on this computer. This setup brings the newer version.", "LARIS sudah ada pada komputer ini. Pemasang ini membawa versi lebih baharu.")));
                    ui.add_space(10.0);
                    if v != "?" {
                        row(ui, t(("Installed now", "Dipasang sekarang")), v);
                    }
                    row(ui, t(("After the update", "Selepas kemas kini")), crate::VERSION);
                    ui.add_space(10.0);
                    ui.label(t(("Your preferences and shortcuts stay as they are. Your business data is on the server and is not touched.", "Keutamaan dan pintasan anda kekal. Data perniagaan anda di pelayan dan tidak disentuh.")));
                }
                Found::Same => {
                    title(ui, t(("LARIS is already installed", "LARIS sudah dipasang")));
                    ui.label(t(("This computer already has this version. If LARIS does not start, install it again.", "Komputer ini sudah ada versi ini. Jika LARIS tidak dapat dimulakan, pasang semula.")));
                    ui.add_space(10.0);
                    row(ui, t(("Installed now", "Dipasang sekarang")), crate::VERSION);
                }
                Found::Newer(v) => {
                    title(ui, t(("A newer LARIS is installed", "LARIS lebih baharu sudah dipasang")));
                    ui.label(t(("This setup is older, so there is nothing to do. To go back to the older version, uninstall LARIS first.", "Pemasang ini lebih lama, jadi tiada apa perlu dibuat. Untuk kembali ke versi lama, nyahpasang LARIS dahulu.")));
                    ui.add_space(10.0);
                    row(ui, t(("Installed now", "Dipasang sekarang")), v);
                    row(ui, t(("This setup", "Pemasang ini")), crate::VERSION);
                }
            },
            Page::Choices => {
                title(ui, t(("Choices", "Pilihan")));
                ui.label(t(("LARIS goes into this folder:", "LARIS dipasang dalam folder ini:")));
                ui.weak(places.dir.display().to_string());
            }
            Page::Work => match &self.work.val {
                Some(Err(e)) => {
                    title(ui, t(("That did not work", "Tidak berjaya")));
                    ui.colored_label(ui.visuals().error_fg_color, &e.message);
                }
                _ => {
                    title(ui, if !installing { t(("Removing LARIS", "Membuang LARIS")) } else if self.updating() { t(("Updating LARIS", "Mengemas kini LARIS")) } else { t(("Installing LARIS", "Memasang LARIS")) });
                    ui.horizontal(|ui| {
                        ui.spinner();
                        ui.label(t(("This takes a few seconds.", "Ini mengambil beberapa saat.")));
                    });
                }
            },
            Page::Done => {
                title(ui, if !installing { t(("LARIS has been removed.", "LARIS telah dibuang.")) } else if self.updating() { t(("LARIS is up to date", "LARIS telah dikemas kini")) } else { t(("LARIS is installed.", "LARIS telah dipasang.")) });
                if installing {
                    row(ui, t(("Installed now", "Dipasang sekarang")), crate::VERSION);
                    ui.add_space(10.0);
                    ui.label(t(("Find it in the Start menu. To remove it later: Windows Settings, Apps.", "Cari di menu Mula. Untuk buang kemudian: Tetapan Windows, Apl.")));
                }
            }
        }
        if self.waiting() {
            ui.add_space(14.0);
            ui.colored_label(style::shade(style::ORANGE), t(("LARIS is open. Save your work and close it, then continue here.", "LARIS sedang terbuka. Simpan kerja anda dan tutupnya, kemudian teruskan di sini.")));
        }
    }

    /// The program file is about to be replaced or removed, and LARIS is still running from it.
    fn waiting(&self) -> bool {
        self.open && matches!(self.page, Page::Check | Page::Choices) && !(self.mode == Mode::Install && matches!(self.found, Found::Newer(_)))
    }

    fn buttons(&mut self, ui: &mut egui::Ui) {
        let ctx = ui.ctx().clone();
        let close = || ctx.send_viewport_cmd(egui::ViewportCommand::Close);
        if self.places.is_none() {
            if ui.button(t(("Close", "Tutup"))).clicked() {
                close();
            }
            return;
        }
        let installing = self.mode == Mode::Install;
        match self.page {
            Page::Choices => {
                ui.checkbox(&mut self.desktop, t(("Put a shortcut on the desktop", "Letak pintasan pada desktop")));
                ui.add_space(14.0);
            }
            Page::Check if !installing => {
                ui.checkbox(&mut self.keep_prefs, t(("Keep my preferences (language, look, shortcuts)", "Simpan keutamaan (bahasa, rupa, pintasan)")));
                ui.add_space(14.0);
            }
            _ => {}
        }
        let free = !self.waiting();
        let main = |ui: &mut egui::Ui, on: bool, text: &str| ui.add_enabled(on, style::primary(text)).clicked();
        ui.horizontal(|ui| match self.page {
            Page::Check => {
                let has = installing && matches!(self.found, Found::Same | Found::Newer(_));
                if has {
                    if main(ui, true, t(("Open LARIS", "Buka LARIS"))) {
                        self.launch();
                        close();
                    }
                    if self.found == Found::Same && ui.add_enabled(free, egui::Button::new(t(("Install again", "Pasang semula")))).clicked() {
                        self.start(&ctx);
                    }
                    if ui.button(t(("Uninstall...", "Nyahpasang..."))).clicked() {
                        self.mode = Mode::Uninstall;
                    }
                } else if !installing {
                    if main(ui, free, t(("Uninstall", "Nyahpasang"))) {
                        self.start(&ctx);
                    }
                } else if self.updating() {
                    if main(ui, free, t(("Update", "Kemas kini"))) {
                        self.start(&ctx);
                    }
                } else if main(ui, true, t(("Next", "Seterusnya"))) {
                    self.page = Page::Choices;
                }
                if ui.button(if has { t(("Close", "Tutup")) } else { t(("Cancel", "Batal")) }).clicked() {
                    close();
                }
            }
            Page::Choices => {
                if main(ui, free, t(("Install", "Pasang"))) {
                    self.start(&ctx);
                }
                if ui.button(t(("Back", "Kembali"))).clicked() {
                    self.page = Page::Check;
                }
            }
            Page::Work => {
                if matches!(self.work.val, Some(Err(_))) {
                    if main(ui, true, t(("Try again", "Cuba lagi"))) {
                        self.start(&ctx);
                    }
                    if ui.button(t(("Close", "Tutup"))).clicked() {
                        close();
                    }
                }
            }
            Page::Done => {
                if installing && main(ui, true, t(("Open LARIS", "Buka LARIS"))) {
                    self.launch();
                    close();
                }
                if ui.button(t(("Close", "Tutup"))).clicked() {
                    close();
                }
            }
        });
    }

    fn launch(&self) {
        if let Some(p) = &self.places {
            let _ = std::process::Command::new(p.exe()).spawn();
        }
    }
}

/// Opens the installer window instead of the app.
pub fn open(mode: Mode) -> eframe::Result {
    let mut viewport = egui::ViewportBuilder::default().with_inner_size([720.0, 440.0]).with_resizable(false).with_title("LARIS setup");
    if let Ok(icon) = eframe::icon_data::from_png_bytes(include_bytes!("../icon-setup.png")) {
        viewport = viewport.with_icon(icon); // grey, so it is not taken for LARIS itself
    }
    let options = eframe::NativeOptions { viewport, ..Default::default() };
    eframe::run_native(
        "LARIS setup",
        options,
        Box::new(move |cc| {
            crate::add_system_fonts(&cc.egui_ctx);
            // an update speaks the language and has the look the person chose in LARIS
            let prefs = crate::load_prefs();
            crate::i18n::set_code(prefs.lang);
            crate::theme::set(&cc.egui_ctx, prefs.theme);
            Ok(Box::new(Wizard::new(mode)))
        }),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn what_a_start_is_for() {
        let args = |a: &str| vec![a.to_string()];
        assert_eq!(mode("LARIS-Setup-0.2.0", &[]), Some(Mode::Install));
        assert_eq!(mode("laris-desktop", &args("--uninstall")), Some(Mode::Uninstall));
        assert_eq!(mode("laris-desktop", &args("--install")), Some(Mode::Install));
        assert_eq!(mode("laris-desktop", &[]), None);
    }

    #[test]
    fn setup_knows_older_same_and_newer() {
        let old = |v: &str| Found::Older(v.into());
        assert_eq!(compare("0.2.1", "2026.3.BETA"), old("0.2.1"));
        assert_eq!(compare("2026.3.BETA", "2026.3.1.BETA"), old("2026.3.BETA"));
        assert_eq!(compare("2026.3.BETA", "2026.3"), old("2026.3.BETA"));
        assert_eq!(compare("2026.3.BETA", "2026.3.BETA"), Found::Same);
        assert_eq!(compare("2026.4.BETA", "2026.3.1.BETA"), Found::Newer("2026.4.BETA".into()));
        assert_eq!(compare("?", crate::VERSION), old("?"));
        assert_eq!(crate::parse_version(&technical(crate::VERSION)), crate::parse_version(crate::BUILD)); // our own name is understood
    }

    /// Only something to keep running for install_round_trip.
    #[test]
    #[ignore]
    fn sleeps() {
        std::thread::sleep(std::time::Duration::from_secs(4));
    }

    /// Real install, update and uninstall into a temporary folder and a throwaway registry key, both removed again.
    /// Run by hand: cargo test install_round_trip -- --ignored
    #[test]
    #[ignore]
    #[cfg(windows)]
    fn install_round_trip() {
        let root = std::env::temp_dir().join(format!("laris-setup-test-{}", std::process::id()));
        let p = Places { dir: root.join("Programs"), start_menu: root.join("menu"), desktop: root.join("desk"), key: r"HKCU\Software\LARIS-setup-test".into() };
        std::fs::create_dir_all(&p.start_menu).unwrap();
        std::fs::create_dir_all(&p.desktop).unwrap();
        let from = std::env::current_exe().unwrap();
        assert_eq!(found(&p), Found::Nothing);
        install(&p, &from, true).unwrap();
        assert_eq!(found(&p), Found::Same);
        reg_value(&p.key, "DisplayVersion", "REG_SZ", "0.2.1").unwrap();
        assert_eq!(found(&p), Found::Older("0.2.1".into()));
        std::fs::remove_file(p.desktop.join("LARIS.lnk")).unwrap();
        let w = Wizard::with(Mode::Install, Some(p.clone()), found(&p));
        assert!(w.updating() && !w.desktop && !w.open); // the shortcut the person removed is not put back
        // while the program runs it is seen as open, and the old file stays whole
        let mut running = std::process::Command::new(p.exe()).args(["--ignored", "--exact", "setup::tests::sleeps"]).spawn().unwrap();
        std::thread::sleep(std::time::Duration::from_millis(700));
        assert!(in_use(&p) && install(&p, &from, true).is_err() && p.exe().is_file() && !p.dir.join("laris-desktop.new").exists());
        running.wait().unwrap();
        install(&p, &from, true).unwrap();
        assert_eq!(found(&p), Found::Same);
        assert!(p.exe().is_file() && p.start_menu.join("LARIS.lnk").is_file() && p.desktop.join("LARIS.lnk").is_file());
        let has_key = || quiet("reg").args(["query", &p.key, "/v", "UninstallString"]).output().unwrap().status.success();
        assert!(has_key());
        uninstall(&p, None).unwrap();
        assert!(!p.exe().exists() && !p.dir.exists() && !p.start_menu.join("LARIS.lnk").exists() && !has_key());
        let _ = std::fs::remove_dir_all(root);
    }
}
