//! Install and uninstall for the current Windows user, no administrator rights: the program file, Start menu and
//! desktop shortcuts, and the entry in Settings > Apps. A file named like `LARIS-Setup.exe` opens as the installer.
use crate::i18n::t;
use crate::style;
use eframe::egui;
use std::path::{Path, PathBuf};

const EXE: &str = "laris-desktop.exe";

/// Everything an install writes. Tests point these somewhere harmless.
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
        std::fs::copy(from, &exe).map_err(|e| format!("{} ({e})", t(("Close LARIS if it is open, then try again.", "Tutup LARIS jika terbuka, kemudian cuba lagi."))))?;
    }
    shortcut(&p.start_menu.join("LARIS.lnk"), &exe)?;
    if desktop {
        shortcut(&p.desktop.join("LARIS.lnk"), &exe)?;
    }
    let path = exe.display().to_string();
    for (name, data) in [
        ("DisplayName", "LARIS desktop".to_string()),
        ("DisplayVersion", env!("CARGO_PKG_VERSION").to_string()),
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

/// The small installer window.
pub struct Wizard {
    mode: Mode,
    desktop: bool,
    keep_prefs: bool,
    done: Option<Result<(), String>>,
}

impl Wizard {
    pub fn new(mode: Mode) -> Wizard {
        Wizard { mode, desktop: true, keep_prefs: true, done: None }
    }
}

impl eframe::App for Wizard {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        let fill = egui::Frame::new().fill(ui.visuals().window_fill).inner_margin(egui::Margin::same(28));
        egui::CentralPanel::default().frame(fill).show(ui, |ui| self.page(ui));
    }
}

impl Wizard {
    fn page(&mut self, ui: &mut egui::Ui) {
        let installing = self.mode == Mode::Install;
        let title = if installing { t(("Install LARIS", "Pasang LARIS")) } else { t(("Uninstall LARIS", "Nyahpasang LARIS")) };
        ui.label(egui::RichText::new(title).font(style::bold(28.0)));
        ui.weak(format!("{} {} (Beta)", t(("Version", "Versi")), env!("CARGO_PKG_VERSION")));
        ui.add_space(16.0);
        let Some(places) = Places::real().filter(|_| cfg!(windows)) else {
            ui.label(t(("The installer is for Windows. On Linux, unpack the archive and run it.", "Pemasang ini untuk Windows. Di Linux, buka arkib dan jalankan.")));
            return;
        };
        let close = |ui: &mut egui::Ui| ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close);
        match &self.done {
            None => {
                if installing {
                    ui.label(t(("LARIS will be installed for you only. No administrator password is needed.", "LARIS akan dipasang untuk anda sahaja. Kata laluan pentadbir tidak diperlukan.")));
                    ui.weak(places.dir.display().to_string());
                    ui.add_space(10.0);
                    ui.checkbox(&mut self.desktop, t(("Put a shortcut on the desktop", "Letak pintasan pada desktop")));
                } else {
                    ui.label(t(("This removes LARIS from this computer. Your business data stays on the server.", "Ini membuang LARIS daripada komputer ini. Data perniagaan kekal di pelayan.")));
                    ui.add_space(10.0);
                    ui.checkbox(&mut self.keep_prefs, t(("Keep my preferences (language, look, shortcuts)", "Simpan keutamaan (bahasa, rupa, pintasan)")));
                }
                ui.add_space(22.0);
                ui.horizontal(|ui| {
                    let go = if installing { t(("Install", "Pasang")) } else { t(("Uninstall", "Nyahpasang")) };
                    if ui.add(style::primary(go)).clicked() {
                        self.done = Some(if installing {
                            std::env::current_exe().map_err(|e| e.to_string()).and_then(|me| install(&places, &me, self.desktop))
                        } else {
                            // a kept sign-in never outlives the program
                            crate::remember::clear();
                            let prefs = crate::prefs_file();
                            uninstall(&places, prefs.as_deref().filter(|_| !self.keep_prefs))
                        });
                    }
                    if ui.button(t(("Cancel", "Batal"))).clicked() {
                        close(ui);
                    }
                });
            }
            Some(Ok(())) => {
                ui.label(egui::RichText::new(if installing { t(("LARIS is installed.", "LARIS telah dipasang.")) } else { t(("LARIS has been removed.", "LARIS telah dibuang.")) }).font(style::bold(18.0)));
                if installing {
                    ui.label(t(("Find it in the Start menu. To remove it later: Windows Settings, Apps.", "Cari di menu Mula. Untuk buang kemudian: Tetapan Windows, Apl.")));
                }
                ui.add_space(22.0);
                ui.horizontal(|ui| {
                    if installing && ui.add(style::primary(t(("Open LARIS", "Buka LARIS")))).clicked() {
                        let _ = std::process::Command::new(places.exe()).spawn();
                        close(ui);
                    }
                    if ui.button(t(("Close", "Tutup"))).clicked() {
                        close(ui);
                    }
                });
            }
            Some(Err(e)) => {
                ui.colored_label(ui.visuals().error_fg_color, e);
                ui.add_space(16.0);
                if ui.button(t(("Try again", "Cuba lagi"))).clicked() {
                    self.done = None;
                }
            }
        }
    }
}

/// Opens the installer window instead of the app.
pub fn open(mode: Mode) -> eframe::Result {
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default().with_inner_size([520.0, 380.0]).with_resizable(false).with_title("LARIS setup"),
        ..Default::default()
    };
    eframe::run_native(
        "LARIS setup",
        options,
        Box::new(move |cc| {
            crate::add_system_fonts(&cc.egui_ctx);
            crate::theme::set(&cc.egui_ctx, crate::theme::Theme::Light);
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

    /// Real install and uninstall into a temporary folder and a throwaway registry key, both removed again.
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
        install(&p, &from, true).unwrap();
        assert!(p.exe().is_file() && p.start_menu.join("LARIS.lnk").is_file() && p.desktop.join("LARIS.lnk").is_file());
        let has_key = || quiet("reg").args(["query", &p.key, "/v", "UninstallString"]).output().unwrap().status.success();
        assert!(has_key());
        uninstall(&p, None).unwrap();
        assert!(!p.exe().exists() && !p.dir.exists() && !p.start_menu.join("LARIS.lnk").exists() && !has_key());
        let _ = std::fs::remove_dir_all(root);
    }
}
