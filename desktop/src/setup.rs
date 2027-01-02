//! Install and uninstall for the current Windows user, no administrator rights: the program file, Start menu and
//! desktop shortcuts, and the entry in Settings > Apps. `LARIS-Setup.exe` is this code built with the finished program packed inside
//! (build.rs); a plain copy of the program with "setup" in its name installs itself.
use crate::api::{ApiError, Load};
use crate::i18n::{t, L};
use crate::style;
use eframe::egui;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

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

const RUN: &str = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run";

/// Does Windows open the app when this person signs in? The entry is Windows' own list, so nothing else is kept.
pub fn with_windows(name: &str) -> bool {
    quiet("reg").args(["query", RUN, "/v", name]).output().is_ok_and(|o| o.status.success())
}

pub fn set_with_windows(name: &str, exe: &Path, on: bool) -> Result<(), String> {
    if on {
        return reg_value(RUN, name, "REG_SZ", &format!("\"{}\"", exe.display()));
    }
    let mut c = quiet("reg");
    c.args(["delete", RUN, "/v", name, "/f"]);
    run(c)
}

/// What the installer has done so far, shown while it works: each step with the place it touches.
#[derive(Default)]
pub struct Steps {
    rows: Vec<(L, String)>,
    /// how much of the program is written: (so far, all)
    bytes: Option<(u64, u64)>,
}

/// Where install and uninstall report to; the window is redrawn after every line.
#[derive(Clone, Default)]
pub struct Say(Arc<Mutex<Steps>>, Option<egui::Context>);

impl Say {
    fn change(&self, f: impl FnOnce(&mut Steps)) {
        f(&mut self.0.lock().unwrap_or_else(|e| e.into_inner()));
        if let Some(ctx) = &self.1 {
            ctx.request_repaint();
        }
    }

    fn step(&self, what: L, place: &Path) {
        self.change(|s| {
            s.bytes = None;
            s.rows.push((what, place.display().to_string()));
        });
    }
}

/// The program to put in place: the one packed inside the setup file, or this very file, and its size.
#[cfg(payload)]
fn program(_: &Path) -> std::io::Result<(impl Read, u64)> {
    const APP: &[u8] = include_bytes!(concat!(env!("OUT_DIR"), "/app.gz"));
    let size = u32::from_le_bytes(APP[APP.len() - 4..].try_into().unwrap()); // gzip ends with it
    Ok((flate2::read::GzDecoder::new(APP), size.into())) // it also checks what comes out against the checksum inside
}
#[cfg(not(payload))]
fn program(from: &Path) -> std::io::Result<(impl Read, u64)> {
    let f = std::fs::File::open(from)?;
    let size = f.metadata()?.len();
    Ok((f, size))
}

fn unpack(from: &Path, to: &Path, say: &Say) -> std::io::Result<()> {
    let (mut from, all) = program(from)?;
    let (mut to, mut buf, mut done) = (std::fs::File::create(to)?, vec![0; 256 * 1024], 0);
    loop {
        let n = from.read(&mut buf)?;
        if n == 0 {
            break;
        }
        to.write_all(&buf[..n])?;
        done += n as u64;
        say.change(|s| s.bytes = Some((done, all)));
    }
    if done != all {
        return Err(std::io::ErrorKind::UnexpectedEof.into());
    }
    to.sync_all()
}

pub fn install(p: &Places, from: &Path, desktop: bool, say: &Say) -> Result<(), String> {
    if !p.dir.is_dir() {
        say.step(("Making the folder", "Membuat folder"), &p.dir);
        std::fs::create_dir_all(&p.dir).map_err(|e| e.to_string())?;
    }
    let exe = p.exe();
    if from != exe {
        // a full copy first, then one rename: an update that is cut off leaves the old program working
        let new = p.dir.join("laris-desktop.new");
        let undo = |why: L, e: std::io::Error| {
            let _ = std::fs::remove_file(&new);
            format!("{} ({e})", t(why))
        };
        say.step(if cfg!(payload) { ("Unpacking LARIS", "Membuka fail LARIS") } else { ("Copying LARIS", "Menyalin LARIS") }, &new);
        unpack(from, &new, say).map_err(|e| undo(("The program could not be written. Is the disk full?", "Program tidak dapat ditulis. Adakah cakera penuh?"), e))?;
        say.step(if exe.exists() { ("Replacing the old version", "Menggantikan versi lama") } else { ("Moving it into place", "Memindahkannya ke tempatnya") }, &exe);
        std::fs::rename(&new, &exe).map_err(|e| undo(("Close LARIS if it is open, then try again.", "Tutup LARIS jika terbuka, kemudian cuba lagi."), e))?;
    }
    let links = [(("Adding LARIS to the Start menu", "Menambah LARIS pada menu Mula"), &p.start_menu), (("Adding a shortcut to the desktop", "Menambah pintasan pada desktop"), &p.desktop)];
    for (what, folder) in links.into_iter().take(1 + usize::from(desktop)) {
        let link = folder.join("LARIS.lnk");
        say.step(what, &link);
        shortcut(&link, &exe)?;
    }
    say.step(("Adding LARIS to the list of installed apps", "Menambah LARIS pada senarai apl yang dipasang"), Path::new(t(("Windows Settings, Apps", "Tetapan Windows, Apl"))));
    let path = exe.display().to_string();
    for (name, data) in [
        ("DisplayName", "LARIS desktop".to_string()),
        ("DisplayVersion", crate::VERSION.to_string()),
        ("Publisher", "Solventure Technologies".to_string()),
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
pub fn uninstall(p: &Places, prefs: Option<&Path>, say: &Say) -> Result<(), String> {
    for link in [p.start_menu.join("LARIS.lnk"), p.desktop.join("LARIS.lnk")].iter().filter(|l| l.exists()) {
        say.step(("Deleting the shortcut", "Memadam pintasan"), link);
        let _ = std::fs::remove_file(link);
    }
    say.step(("Taking LARIS off the list of installed apps", "Membuang LARIS daripada senarai apl yang dipasang"), Path::new(t(("Windows Settings, Apps", "Tetapan Windows, Apl"))));
    let mut c = quiet("reg");
    c.args(["delete", &p.key, "/f"]);
    let _ = run(c);
    if Places::real().is_some_and(|r| r.key == p.key) && with_windows("LARIS") {
        let _ = set_with_windows("LARIS", &p.exe(), false);
    }
    if let Some(f) = prefs {
        say.step(("Deleting your preferences", "Memadam keutamaan anda"), f);
        let _ = std::fs::remove_file(f);
        let _ = f.parent().map(std::fs::remove_dir);
    }
    let exe = p.exe();
    if std::fs::remove_file(&exe).is_err() && exe.exists() {
        // a running program cannot delete itself: a hidden command tries every second, for up to an hour, until this window is closed.
        // Only the program file and then the folder if it is empty; nothing else is touched.
        say.step(("The program file is deleted when you close this window", "Fail program dipadam apabila anda menutup tetingkap ini"), &exe);
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            let mut c = quiet("cmd");
            c.raw_arg("/c for /l %i in (1,1,3600) do (del /f /q \"%LARIS_EXE%\" & if exist \"%LARIS_EXE%\" (ping -n 2 127.0.0.1 >nul) else (rmdir \"%LARIS_DIR%\" & exit))").env("LARIS_EXE", &exe).env("LARIS_DIR", &p.dir).current_dir(std::env::temp_dir());
            c.spawn().map_err(|e| e.to_string())?;
        }
    } else {
        say.step(("Deleting the program", "Memadam program"), &exe);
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
    pub say: Say,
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
        Wizard { mode, places, found, page: Page::Check, desktop, keep_prefs: true, open, looked: std::time::Instant::now(), work: Load::default(), say: Say::default() }
    }

    fn start(&mut self, ctx: &egui::Context) {
        let Some(p) = self.places.clone() else { return };
        let (mode, desktop, keep) = (self.mode, self.desktop, self.keep_prefs);
        self.page = Page::Work;
        self.say = Say(Default::default(), Some(ctx.clone()));
        let say = self.say.clone();
        self.work = Load::start(ctx, move || {
            let r = if mode == Mode::Install {
                std::env::current_exe().map_err(|e| e.to_string()).and_then(|me| install(&p, &me, desktop, &say))
            } else {
                // a kept sign-in never outlives the program
                crate::remember::clear();
                let prefs = crate::prefs_file();
                uninstall(&p, prefs.as_deref().filter(|_| !keep), &say)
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
                    ui.add_space(12.0);
                    self.done_so_far(ui, false);
                }
                _ => {
                    title(ui, if !installing { t(("Removing LARIS", "Membuang LARIS")) } else if self.updating() { t(("Updating LARIS", "Mengemas kini LARIS")) } else { t(("Installing LARIS", "Memasang LARIS")) });
                    self.done_so_far(ui, false);
                }
            },
            Page::Done => {
                title(ui, if !installing { t(("LARIS has been removed.", "LARIS telah dibuang.")) } else if self.updating() { t(("LARIS is up to date", "LARIS telah dikemas kini")) } else { t(("LARIS is installed.", "LARIS telah dipasang.")) });
                if installing {
                    ui.label(t(("Find it in the Start menu. To remove it later: Windows Settings, Apps.", "Cari di menu Mula. Untuk buang kemudian: Tetapan Windows, Apl.")));
                }
                ui.add_space(12.0);
                self.done_so_far(ui, true);
            }
        }
        if self.waiting() {
            ui.add_space(14.0);
            ui.colored_label(style::shade(style::ORANGE), t(("LARIS is open. Save your work and close it, then continue here.", "LARIS sedang terbuka. Simpan kerja anda dan tutupnya, kemudian teruskan di sini.")));
        }
    }

    /// Every step with the file it touched. The last one is still going, unless all is finished or it failed.
    fn done_so_far(&self, ui: &mut egui::Ui, all: bool) {
        let steps = self.say.0.lock().unwrap_or_else(|e| e.into_inner());
        let failed = matches!(self.work.val, Some(Err(_)));
        for (i, (what, place)) in steps.rows.iter().enumerate() {
            let last = !all && i + 1 == steps.rows.len();
            ui.horizontal(|ui| {
                let (rect, _) = ui.allocate_exact_size(egui::Vec2::splat(18.0), egui::Sense::hover());
                match (last, failed) {
                    (true, true) => style::draw(ui.painter(), rect, style::Icon::Cross, ui.visuals().error_fg_color),
                    (true, false) => egui::Spinner::new().size(16.0).paint_at(ui, rect),
                    _ => style::draw(ui.painter(), rect, style::Icon::Check, style::accent()),
                }
                ui.vertical(|ui| {
                    ui.spacing_mut().item_spacing.y = 1.0;
                    ui.label(t(*what));
                    if let Some((done, size)) = steps.bytes.filter(|_| last) {
                        let mb = |n: u64| n as f64 / 1_048_576.0;
                        ui.add(egui::ProgressBar::new((done as f64 / size.max(1) as f64) as f32).desired_height(8.0).fill(style::accent()));
                        ui.label(egui::RichText::new(format!("{:.1} / {:.1} MB", mb(done), mb(size))).font(style::regular(12.0)).weak());
                    }
                    ui.add(egui::Label::new(egui::RichText::new(place).font(style::regular(12.0)).weak()).truncate());
                });
            });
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
                style::check(ui, &mut self.desktop, t(("Put a shortcut on the desktop", "Letak pintasan pada desktop")));
                ui.add_space(14.0);
            }
            Page::Check if !installing => {
                style::check(ui, &mut self.keep_prefs, t(("Keep my preferences (language, look, shortcuts)", "Simpan keutamaan (bahasa, rupa, pintasan)")));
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
                    if ui.button(t(("Report a problem", "Lapor masalah"))).clicked() {
                        crate::open(&ctx, crate::feedback_url());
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
    let mut viewport = egui::ViewportBuilder::default().with_inner_size([720.0, 550.0]).with_resizable(false).with_title("LARIS setup");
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
impl Wizard {
    /// The window as it looks part-way through an update, for pictures.
    pub fn midway(mut self, how: &str) -> Wizard {
        let p = self.places.clone().unwrap();
        let exe = p.exe();
        self.say.step(("Unpacking LARIS", "Membuka fail LARIS"), &p.dir.join("laris-desktop.new"));
        self.say.change(|s| s.bytes = Some((9_000_000, 14_389_248)));
        self.page = Page::Work;
        if how != "work" {
            self.say.step(("Replacing the old version", "Menggantikan versi lama"), &exe);
        }
        if how == "failed" {
            self.work = Load::done(Err(ApiError::local("Close LARIS if it is open, then try again. (Access is denied. (os error 5))")));
        } else if how == "done" {
            for (what, folder) in [(("Adding LARIS to the Start menu", "Menambah LARIS pada menu Mula"), &p.start_menu), (("Adding a shortcut to the desktop", "Menambah pintasan pada desktop"), &p.desktop)] {
                self.say.step(what, &folder.join("LARIS.lnk"));
            }
            self.say.step(("Adding LARIS to the list of installed apps", "Menambah LARIS pada senarai apl yang dipasang"), Path::new("Windows Settings, Apps"));
            self.page = Page::Done;
        }
        self
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn unpacking_writes_the_whole_program_and_counts_it() {
        let (from, to, say) = (std::env::current_exe().unwrap(), std::env::temp_dir().join(format!("laris-unpack-{}", std::process::id())), Say::default());
        unpack(&from, &to, &say).unwrap();
        let size = std::fs::metadata(&to).unwrap().len();
        std::fs::remove_file(&to).unwrap();
        assert!(size > 1_000_000 && say.0.lock().unwrap().bytes == Some((size, size)));
        assert_eq!(size, program(&from).unwrap().1);
    }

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

    /// Writes one entry of its own into this person's Windows start list and takes it away again.
    #[test]
    #[ignore]
    #[cfg(windows)]
    fn starts_with_windows() {
        let name = "LARIS-setup-test";
        set_with_windows(name, Path::new(r"C:\a b\laris.exe"), true).unwrap();
        let out = quiet("reg").args(["query", RUN, "/v", name]).output().unwrap();
        assert!(with_windows(name) && String::from_utf8_lossy(&out.stdout).contains("\"C:\\a b\\laris.exe\""));
        set_with_windows(name, Path::new(""), false).unwrap();
        assert!(!with_windows(name));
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
        let say = Say::default();
        let done = |s: &Say| s.0.lock().unwrap().rows.iter().map(|r| r.0 .0).collect::<Vec<_>>();
        install(&p, &from, true, &say).unwrap();
        assert_eq!(done(&say).len(), 6);
        assert_eq!((done(&say)[0], done(&say)[2]), ("Making the folder", "Moving it into place"));
        assert_eq!(found(&p), Found::Same);
        reg_value(&p.key, "DisplayVersion", "REG_SZ", "0.2.1").unwrap();
        assert_eq!(found(&p), Found::Older("0.2.1".into()));
        std::fs::remove_file(p.desktop.join("LARIS.lnk")).unwrap();
        let w = Wizard::with(Mode::Install, Some(p.clone()), found(&p));
        assert!(w.updating() && !w.desktop && !w.open); // the shortcut the person removed is not put back
        // while the program runs it is seen as open, and the old file stays whole
        let mut running = std::process::Command::new(p.exe()).args(["--ignored", "--exact", "setup::tests::sleeps"]).spawn().unwrap();
        std::thread::sleep(std::time::Duration::from_millis(700));
        assert!(in_use(&p) && install(&p, &from, true, &say).is_err() && p.exe().is_file() && !p.dir.join("laris-desktop.new").exists());
        running.wait().unwrap();
        let say = Say::default();
        install(&p, &from, true, &say).unwrap();
        assert_eq!(done(&say)[1], "Replacing the old version");
        assert_eq!(found(&p), Found::Same);
        assert!(p.exe().is_file() && p.start_menu.join("LARIS.lnk").is_file() && p.desktop.join("LARIS.lnk").is_file());
        let has_key = || quiet("reg").args(["query", &p.key, "/v", "UninstallString"]).output().unwrap().status.success();
        assert!(has_key());
        // the uninstaller runs from the installed file: it goes when that program closes, also if that takes longer than a moment
        let mut running = std::process::Command::new(p.exe()).args(["--ignored", "--exact", "setup::tests::sleeps"]).spawn().unwrap();
        std::thread::sleep(std::time::Duration::from_millis(300));
        let say = Say::default();
        uninstall(&p, None, &say).unwrap();
        assert_eq!(done(&say).len(), 4);
        assert!(p.exe().exists());
        running.wait().unwrap();
        for _ in 0..50 {
            if !p.dir.exists() {
                break;
            }
            std::thread::sleep(std::time::Duration::from_millis(100));
        }
        assert!(!p.exe().exists() && !p.dir.exists() && !p.start_menu.join("LARIS.lnk").exists() && !has_key());
        let _ = std::fs::remove_dir_all(root);
    }
}
