//! The settings page (General to Advanced, then About) and the About window.
use super::*;

#[derive(Clone, Copy, PartialEq)]
pub enum Tab {
    General,
    Appearance,
    Keyboard,
    Notifications,
    Accounts,
    Updates,
    Advanced,
    WhatsNew,
    About,
}

const TABS: [(Tab, (&str, &str)); 9] = [
    (Tab::General, ("General", "Umum")),
    (Tab::Appearance, ("Appearance", "Penampilan")),
    (Tab::Keyboard, ("Keyboard", "Papan kekunci")),
    (Tab::Notifications, ("Notifications", "Pemberitahuan")),
    (Tab::Accounts, ("Accounts", "Akaun")),
    (Tab::Updates, ("Updates", "Kemas kini")),
    (Tab::Advanced, ("Advanced", "Lanjutan")),
    (Tab::WhatsNew, ("What's new", "Apa yang baharu")),
    (Tab::About, ("About", "Perihal")),
];

/// What the support person needs and nothing private: version, system, server address.
pub fn diagnostics(server: &str) -> String {
    format!("LARIS desktop {VERSION}\nOS: {} {}\nServer: {server}\nTheme: {}\nLanguage: {}\n", std::env::consts::OS, std::env::consts::ARCH, theme::current().key(), i18n::code())
}

fn section(ui: &mut egui::Ui, title: &str) {
    ui.add_space(16.0);
    ui.label(egui::RichText::new(title).font(style::bold(16.0)));
    ui.add_space(2.0);
}

impl App {
    pub fn logo_image(&self, size: f32) -> Option<egui::Image<'static>> {
        self.logo.as_ref().map(|t| egui::Image::new(egui::load::SizedTexture::new(t.id(), egui::vec2(size, size))))
    }

    pub fn settings_page(&mut self, ui: &mut egui::Ui) {
        let ctx = ui.ctx().clone();
        let mut tab = self.settings.unwrap_or(Tab::General);
        let mut save = false;
        let th = theme::current();
        egui::Panel::left("settings-tabs")
            .resizable(false)
            .default_size(190.0)
            .frame(egui::Frame::new().fill(theme::sidebar_fill(th)).inner_margin(egui::Margin::same(10)))
            .show(ui, |ui| {
                if ui.button(format!("<  {}", t(("Back", "Kembali")))).clicked() {
                    self.settings = None;
                }
                ui.add_space(8.0);
                ui.strong(t(("SETTINGS", "TETAPAN")));
                for (id, name) in TABS {
                    if ui.add(egui::Button::selectable(tab == id, t(name)).right_text("").min_size(egui::vec2(170.0, 34.0))).clicked() {
                        tab = id;
                    }
                }
            });
        egui::CentralPanel::default().show(ui, |ui| {
            egui::ScrollArea::vertical().auto_shrink(false).show(ui, |ui| {
                ui.set_max_width(640.0);
                ui.heading(t(TABS.iter().find(|x| x.0 == tab).map_or(("", ""), |x| x.1)));
                match tab {
                    Tab::General => {
                        section(ui, t(("Language", "Bahasa")));
                        ui.horizontal(|ui| {
                            for (code, name) in i18n::LANGUAGES {
                                if ui.selectable_label(i18n::code() == code, name).clicked() && i18n::code() != code {
                                    i18n::set_code(code);
                                    save = true;
                                }
                            }
                        });
                        ui.weak(t(("Tamil is on the web app only: this app's text engine cannot shape Tamil yet. Chinese covers most screens; a few texts stay in English.", "Tamil hanya ada di aplikasi web: enjin teks aplikasi ini belum boleh memaparkannya. Cina meliputi kebanyakan skrin; beberapa teks kekal dalam bahasa Inggeris.")));
                        section(ui, t(("Layout", "Susun atur")));
                        if ui.checkbox(&mut self.sidebar, format!("{} ({})", t(("Show the menu", "Tunjuk menu")), keys::text(keys::Act::Menu))).changed() {
                            save = true;
                        }
                        section(ui, t(("Lock the screen", "Kunci skrin")));
                        ui.horizontal(|ui| {
                            for m in lock::CHOICES {
                                let label = if m == 0 { t(("Never", "Tidak pernah")).to_string() } else { format!("{m} {}", t(("minutes", "minit"))) };
                                if ui.selectable_label(lock::minutes() == m, label).clicked() && lock::minutes() != m {
                                    lock::set(m);
                                    save = true;
                                }
                            }
                        });
                        ui.weak(t(("After this long without the mouse or keyboard the screen hides until the password is typed again. You stay signed in.", "Selepas tempoh ini tanpa tetikus atau papan kekunci, skrin disembunyikan sehingga kata laluan ditaip semula. Anda kekal log masuk.")));
                        section(ui, t(("Help", "Bantuan")));
                        ui.horizontal(|ui| {
                            if ui.button(t(("Help and guides", "Bantuan dan panduan"))).clicked() {
                                crate::open(ui.ctx(), crate::GUIDES);
                            }
                            if ui.button(t(("Send feedback", "Hantar maklum balas"))).clicked() {
                                open(&ctx, feedback_url());
                            }
                            if ui.button(t(("About LARIS", "Perihal LARIS"))).clicked() {
                                self.about = true;
                            }
                        });
                        section(ui, t(("Server", "Pelayan")));
                        ui.label(&self.server);
                        ui.weak(t(("Change it on the sign-in screen. https is required except for localhost.", "Tukar di skrin log masuk. https diperlukan kecuali localhost.")));
                    }
                    Tab::Keyboard => {
                        save |= self.keyboard_page(ui);
                    }
                    Tab::Notifications => {
                        section(ui, t(("Where pop-ups appear", "Di mana pemberitahuan muncul")));
                        ui.horizontal_wrapped(|ui| {
                            for (i, (_, name)) in toast::CORNERS.iter().enumerate() {
                                if ui.add(egui::Button::selectable(toast::corner() == i, t(*name)).frame_when_inactive(true)).clicked() {
                                    toast::set_corner(i);
                                    toast::push(toast::Kind::Info, t(("Pop-ups appear here now.", "Pemberitahuan kini muncul di sini.")));
                                    save = true;
                                }
                            }
                        });
                        section(ui, t(("How many at once", "Berapa banyak serentak")));
                        let mut n = toast::max();
                        if ui.add(egui::Slider::new(&mut n, 1..=toast::LIMIT)).changed() {
                            toast::set_max(n);
                            save = true;
                        }
                        ui.weak(t(("More than this wait behind \"Show more\". Warnings and errors stay until you close them.", "Selebihnya menunggu di bawah \"Tunjuk lagi\". Amaran dan ralat kekal sehingga ditutup.")));
                        ui.add_space(8.0);
                        ui.horizontal(|ui| {
                            if ui.button(t(("Try a pop-up", "Cuba pemberitahuan"))).clicked() {
                                let kinds = [toast::Kind::Success, toast::Kind::Info, toast::Kind::Warning, toast::Kind::Error];
                                let k = kinds[(ui.input(|i| i.time) * 10.0) as usize % kinds.len()];
                                toast::push(k, t(("This is a test message.", "Ini mesej percubaan.")));
                            }
                            if ui.button(t(("Clear all", "Kosongkan semua"))).clicked() {
                                toast::clear();
                            }
                        });
                    }
                    Tab::Appearance => {
                        section(ui, t(("Colour theme", "Tema warna")));
                        ui.horizontal(|ui| {
                            for opt in theme::ALL {
                                let on = th == opt;
                                let (page, side, text, accent) = theme::swatch(opt);
                                let frame = egui::Frame::new().fill(page).stroke(egui::Stroke::new(if on { 2.0 } else { 1.0 }, if on { accent } else { side })).corner_radius(6).inner_margin(egui::Margin::same(8));
                                let r = frame
                                    .show(ui, |ui| {
                                        ui.set_width(120.0);
                                        ui.label(egui::RichText::new(t(opt.name())).color(text).strong());
                                        ui.horizontal(|ui| {
                                            for c in [side, accent, text] {
                                                let (rect, _) = ui.allocate_exact_size(egui::vec2(22.0, 12.0), egui::Sense::hover());
                                                ui.painter().rect_filled(rect, 2.0, c);
                                            }
                                        });
                                    })
                                    .response
                                    .interact(egui::Sense::click());
                                if r.clicked() {
                                    theme::set(&ctx, opt);
                                    save = true;
                                }
                            }
                        });
                        section(ui, t(("Size", "Saiz")));
                        let mut z = ctx.zoom_factor() * 100.0;
                        ui.horizontal(|ui| {
                            if ui.add(egui::Slider::new(&mut z, 60.0..=200.0).suffix("%")).drag_stopped() {
                                ctx.set_zoom_factor(z / 100.0);
                                save = true;
                            }
                            if ui.button(t(("Reset", "Set semula"))).clicked() {
                                ctx.set_zoom_factor(1.0);
                                save = true;
                            }
                        });
                        let mut compact = theme::compact();
                        if ui.checkbox(&mut compact, t(("Compact spacing (more rows on screen)", "Jarak padat (lebih banyak baris)"))).changed() {
                            theme::set_compact(&ctx, compact);
                            save = true;
                        }
                    }
                    Tab::Accounts => {
                        section(ui, t(("Signed in on this computer", "Log masuk pada komputer ini")));
                        if self.sessions.is_empty() {
                            ui.weak(t(("Nobody is signed in.", "Tiada yang log masuk.")));
                        }
                        let mut out = None;
                        let mut pick = None;
                        for (i, s) in self.sessions.iter().enumerate() {
                            let role = s.me["role_name"].as_str().or(s.me["role"].as_str()).unwrap_or("");
                            ui.horizontal(|ui| {
                                ui.label(format!("{} - {} ({role})", s.me["org"]["name"].as_str().unwrap_or("LARIS"), s.me["name"].as_str().unwrap_or("")));
                                if i == self.active {
                                    ui.weak(t(("(current)", "(semasa)")));
                                } else if ui.small_button(t(("Switch", "Tukar"))).clicked() {
                                    pick = Some(i);
                                }
                                if ui.small_button(t(("Sign out", "Log keluar"))).clicked() {
                                    out = Some(i);
                                }
                            });
                        }
                        if let Some(i) = pick {
                            self.active = i;
                            self.settings = None;
                        }
                        if let Some(i) = out {
                            self.sign_out_at(i, "");
                        }
                        if ui.button(t(("+ Add another account", "+ Tambah akaun lain"))).clicked() {
                            self.adding = true;
                            self.login = Login::default();
                            self.settings = None;
                        }
                        ui.weak(t(("Passwords are never kept. A kept sign-in ends when you sign out, or when the server ends the session.", "Kata laluan tidak disimpan. Log masuk yang disimpan tamat apabila anda log keluar, atau apabila pelayan menamatkan sesi.")));
                    }
                    Tab::Updates => {
                        section(ui, t(("Version", "Versi")));
                        ui.label(format!("LARIS desktop {VERSION}"));
                        match self.update.ok().and_then(|r| newer_version(r, &self.update_server, VERSION)) {
                            Some((v, url)) => {
                                ui.colored_label(theme::accent(th), format!("{} {v}", t(("A newer version is available:", "Versi lebih baharu tersedia:"))));
                                if ui.button(t(("Open the download page", "Buka halaman muat turun"))).clicked() {
                                    open(&ctx, url);
                                }
                            }
                            None if self.update.busy() => {
                                ui.horizontal(|ui| {
                                    ui.spinner();
                                    ui.label(t(("Checking...", "Menyemak...")));
                                });
                            }
                            None if self.update.ok().is_some() => {
                                ui.label(t(("You have the newest version.", "Anda mempunyai versi terkini.")));
                            }
                            None => {
                                ui.label(t(("Could not check. The server may be unreachable.", "Tidak dapat menyemak. Pelayan mungkin tidak dapat dicapai.")));
                            }
                        }
                        if ui.add_enabled(!self.update.busy(), egui::Button::new(t(("Check now", "Semak sekarang")))).clicked() {
                            self.check_update(&ctx);
                        }
                        ui.weak(t(("The check asks your LARIS server for the newest hosted version. It sends nothing about you.", "Semakan bertanya pelayan LARIS anda tentang versi terkini. Tiada maklumat tentang anda dihantar.")));
                    }
                    Tab::About => self.about_body(ui),
                    Tab::WhatsNew => whats_new(ui),
                    Tab::Advanced => {
                        if cfg!(windows) {
                            section(ui, t(("This program", "Program ini")));
                            let installed = setup::installed();
                            ui.weak(if installed { t(("Installed on this computer.", "Dipasang pada komputer ini.")) } else { t(("Running without being installed.", "Berjalan tanpa dipasang.")) });
                            let (text, arg) = if installed { (t(("Uninstall...", "Nyahpasang...")), "--uninstall") } else { (t(("Install on this computer...", "Pasang pada komputer ini...")), "--install") };
                            if ui.button(text).clicked() {
                                match std::env::current_exe().and_then(|me| std::process::Command::new(me).arg(arg).spawn()) {
                                    // the program file must be free to be removed
                                    Ok(_) if installed => ctx.send_viewport_cmd(egui::ViewportCommand::Close),
                                    Ok(_) => {}
                                    Err(e) => toast::push(toast::Kind::Error, e.to_string()),
                                }
                            }
                        }

                        section(ui, t(("Preferences file", "Fail keutamaan")));
                        let file = prefs_file().map_or_else(|| "-".to_string(), |p| p.display().to_string());
                        ui.horizontal(|ui| {
                            ui.monospace(&file);
                            if ui.small_button(t(("Copy", "Salin"))).clicked() {
                                ctx.copy_text(file.clone());
                            }
                        });
                        ui.weak(t(("Holds language, server, theme, zoom, menu, shortcuts and pop-up choices. No passwords or business data.", "Mengandungi bahasa, pelayan, tema, zum dan bar sisi. Tiada kata laluan atau data perniagaan.")));
                        ui.add_space(6.0);
                        if self.confirm_reset {
                            ui.horizontal(|ui| {
                                ui.label(t(("Reset everything to the defaults?", "Set semula semuanya ke asal?")));
                                if ui.button(t(("Yes, reset", "Ya, set semula"))).clicked() {
                                    if let Some(f) = prefs_file() {
                                        let _ = std::fs::remove_file(f);
                                    }
                                    let p = Prefs::parse("");
                                    i18n::set_code(p.lang);
                                    theme::set(&ctx, p.theme);
                                    theme::set_compact(&ctx, false);
                                    theme::set_dev(false);
                                    ctx.set_zoom_factor(p.zoom);
                                    self.sidebar = true;
                                    keys::reset_all();
                                    toast::load("");
                                    pins::load("");
                                    self.confirm_reset = false;
                                }
                                if ui.button(t(("Cancel", "Batal"))).clicked() {
                                    self.confirm_reset = false;
                                }
                            });
                        } else if ui.button(t(("Reset preferences", "Set semula keutamaan"))).clicked() {
                            self.confirm_reset = true;
                        }

                        section(ui, t(("Developer options", "Pilihan pembangun")));
                        let mut dev = theme::dev();
                        if ui.checkbox(&mut dev, t(("Developer mode", "Mod pembangun"))).changed() {
                            theme::set_dev(dev);
                            save = true;
                        }
                        ui.weak(t(("Records each request this app sends (method, path, result, time; never the content or your sign-in) and shows extra details.", "Merekod setiap permintaan (kaedah, laluan, keputusan, masa; bukan kandungan atau log masuk anda) dan menunjukkan butiran tambahan.")));
                        if dev {
                            ui.add_space(6.0);
                            ui.horizontal(|ui| {
                                if ui.button(t(("Copy diagnostics", "Salin diagnostik"))).clicked() {
                                    ctx.copy_text(diagnostics(&self.server));
                                }
                                if ui.button(t(("Clear log", "Kosongkan log"))).clicked() {
                                    api::clear_log();
                                }
                            });
                            ui.add_space(4.0);
                            let lines = api::log();
                            ui.strong(format!("{} ({})", t(("Requests", "Permintaan")), lines.len()));
                            egui::ScrollArea::vertical().id_salt("devlog").max_height(280.0).show(ui, |ui| {
                                egui::Grid::new("devgrid").striped(true).num_columns(4).spacing([14.0, 2.0]).show(ui, |ui| {
                                    for l in lines.iter().take(100) {
                                        ui.monospace(&l.method);
                                        ui.monospace(&l.path);
                                        let bad = l.status != "ok";
                                        ui.label(egui::RichText::new(&l.status).color(if bad { ui.visuals().warn_fg_color } else { theme::accent(th) }));
                                        ui.monospace(format!("{} ms", l.ms));
                                        ui.end_row();
                                    }
                                });
                            });
                        }
                    }
                }
            });
        });
        if tab != Tab::Keyboard {
            self.capture = None;
        }
        self.settings = if self.settings.is_some() { Some(tab) } else { None };
        if save {
            save_prefs(&ctx, &self.server, self.sidebar);
        }
    }

    /// Every shortcut with its keys. Returns true when something changed and should be saved.
    fn keyboard_page(&mut self, ui: &mut egui::Ui) -> bool {
        let mut save = false;
        // while waiting, the next key press becomes the shortcut; Escape gives up
        if let Some(act) = self.capture {
            let pressed = ui.input_mut(|i| {
                let found = i.events.iter().find_map(|e| match e {
                    egui::Event::Key { key, pressed: true, modifiers, .. } => Some(egui::KeyboardShortcut::new(*modifiers, *key)),
                    // egui reports Ctrl+C, X and V as these instead of as key presses
                    egui::Event::Copy => Some(egui::KeyboardShortcut::new(egui::Modifiers::COMMAND, egui::Key::C)),
                    egui::Event::Cut => Some(egui::KeyboardShortcut::new(egui::Modifiers::COMMAND, egui::Key::X)),
                    egui::Event::Paste(_) => Some(egui::KeyboardShortcut::new(egui::Modifiers::COMMAND, egui::Key::V)),
                    _ => None,
                });
                if found.is_some() {
                    i.events.retain(|e| !matches!(e, egui::Event::Key { .. } | egui::Event::Text(_) | egui::Event::Copy | egui::Event::Cut | egui::Event::Paste(_)));
                }
                found
            });
            match pressed {
                Some(k) if k.logical_key == egui::Key::Escape => {
                    self.capture = None;
                    self.key_note.clear();
                }
                Some(k) => match keys::set(act, k) {
                    Ok(()) => {
                        self.capture = None;
                        self.key_note.clear();
                        save = true;
                    }
                    Err(keys::Refused::NeedsCtrl) => self.key_note = t(("Hold Ctrl or Alt with the key, or use F1 to F12.", "Tekan Ctrl atau Alt bersama kekunci, atau guna F1 hingga F12.")).into(),
                    Err(keys::Refused::Reserved) => self.key_note = t(("Those keys already copy, paste, undo, select all or zoom.", "Kekunci itu sudah digunakan untuk salin, tampal, buat asal, pilih semua atau zum.")).into(),
                    Err(keys::Refused::Taken(other)) => {
                        let name = keys::ACTIONS.iter().find(|a| a.0 == other).map_or("", |a| t(a.2));
                        self.key_note = format!("{} \"{name}\".", t(("Those keys are already used by", "Kekunci itu sudah digunakan oleh")));
                    }
                },
                None => {}
            }
        }
        ui.add_space(8.0);
        ui.weak(t(("Click a shortcut, then press the new keys. Escape cancels.", "Klik pintasan, kemudian tekan kekunci baharu. Escape untuk batal.")));
        ui.add_space(6.0);
        style::card(ui, |ui| {
            egui::Grid::new("keys").num_columns(3).spacing([24.0, 10.0]).show(ui, |ui| {
                for (act, _, what, _) in keys::ACTIONS {
                    ui.label(t(what));
                    let waiting = self.capture == Some(act);
                    let shown = if waiting { t(("Press the new keys...", "Tekan kekunci baharu...")).to_string() } else { keys::text(act) };
                    if ui.add(egui::Button::selectable(waiting, shown).frame_when_inactive(true).min_size(egui::vec2(200.0, 34.0))).clicked() {
                        self.capture = Some(act);
                        self.key_note.clear();
                    }
                    if ui.add_enabled(!keys::is_default(act), egui::Button::new(t(("Reset", "Set semula")))).clicked() {
                        self.capture = None;
                        match keys::reset(act) {
                            Ok(()) => {
                                self.key_note.clear();
                                save = true;
                            }
                            Err(_) => self.key_note = t(("Another action uses the default keys. Change that one first, or reset all.", "Tindakan lain menggunakan kekunci asal. Tukar dahulu, atau set semula semua.")).into(),
                        }
                    }
                    ui.end_row();
                }
            });
        });
        if !self.key_note.is_empty() {
            ui.colored_label(ui.visuals().error_fg_color, &self.key_note);
        }
        ui.add_space(6.0);
        if ui.button(t(("Reset all to default", "Set semula semua ke asal"))).clicked() {
            keys::reset_all();
            self.capture = None;
            self.key_note.clear();
            save = true;
        }
        ui.add_space(8.0);
        ui.weak(t(("Zoom stays on Ctrl with + and -, and Ctrl+0.", "Zum kekal pada Ctrl dengan + dan -, serta Ctrl+0.")));
        save
    }

    pub fn about_window(&mut self, ctx: &egui::Context) {
        let modal = egui::Modal::new(egui::Id::unique("about")).show(ctx, |ui| {
            ui.set_width(440.0);
            self.about_body(ui);
            ui.button(t(("Close", "Tutup"))).clicked()
        });
        if modal.inner || modal.should_close() {
            self.about = false;
        }
    }

    fn about_body(&mut self, ui: &mut egui::Ui) {
        let logo = self.logo_image(72.0);
        let server = self.server.clone();
        {
            ui.horizontal(|ui| {
                if let Some(l) = logo {
                    ui.add(l);
                }
                ui.vertical(|ui| {
                    ui.heading("LARIS desktop");
                    ui.label(format!("{} {VERSION} (Beta)", t(("Version", "Versi"))));
                    ui.label(egui::RichText::new(" BETA ").strong().color(egui::Color32::BLACK).background_color(egui::Color32::from_rgb(255, 196, 0)));
                });
            });
            ui.add_space(6.0);
            ui.label(t((
                "Quotes, jobs, deliveries and invoices for small Malaysian businesses. A native app: it starts fast and works from the keyboard.",
                "Sebut harga, kerja, penghantaran dan invois untuk perniagaan kecil Malaysia. Aplikasi asli: cepat dibuka dan boleh digunakan dengan papan kekunci.",
            )));
            ui.add_space(6.0);
            ui.weak(t((
                "This is a beta. Still on the web: customer pages (quote, delivery signing, tracking, shop, booking), supplier portal, camera features, 3D print quoting, and the document layout and price-rule editors.",
                "Ini versi beta. Masih di web: halaman pelanggan, portal pembekal, ciri kamera, sebut harga cetakan 3D, penyunting susun atur dokumen dan peraturan harga.",
            )));
            ui.add_space(6.0);
            ui.label(format!("{} {} / {}", t(("System:", "Sistem:")), std::env::consts::OS, std::env::consts::ARCH));
            ui.label(format!("{} {server}", t(("Server:", "Pelayan:"))));
            ui.add_space(8.0);
            ui.horizontal_wrapped(|ui| {
                for (name, path) in [
                    (t(("Website", "Laman web")), String::new()),
                    ("Status", "/status".into()),
                    (t(("Privacy", "Privasi")), "/privacy".into()),
                    (t(("Terms", "Terma")), "/terms".into()),
                    (t(("Download", "Muat turun")), "/download".into()),
                ] {
                    if ui.link(name).clicked() {
                        open(ui.ctx(), format!("{}{path}", api::DEFAULT_SERVER));
                    }
                }
                ui.hyperlink_to("GitHub", REPO);
            });
            ui.add_space(8.0);
            ui.horizontal(|ui| {
                if ui.button(t(("Copy details", "Salin butiran"))).clicked() {
                    ui.ctx().copy_text(diagnostics(&server));
                }
                if ui.button(t(("Send feedback", "Hantar maklum balas"))).clicked() {
                    open(ui.ctx(), feedback_url());
                }
            });
            ui.weak(t(("Apache License 2.0. Made by SPARK SURGE.", "Lesen Apache 2.0. Dibuat oleh SPARK SURGE.")));
        }
    }
}

/// The changes in this version, newest work first. Update it with the version number.
fn whats_new(ui: &mut egui::Ui) {
    ui.weak(format!("{} {VERSION} (Beta)", t(("Version", "Versi"))));
    let groups: [(i18n::L, &[i18n::L]); 3] = [
        (("New", "Baharu"), &[
            ("Pop-up messages in the corner you choose, with a close cross and a limit of 1 to 7", "Pemberitahuan di sudut pilihan anda, dengan pangkah tutup dan had 1 hingga 7"),
            ("Install and uninstall from inside the app, with a Start menu shortcut", "Pasang dan nyahpasang dari dalam aplikasi, dengan pintasan menu Mula"),
            ("Keep me signed in (for as long as the server keeps the session)", "Kekalkan log masuk (selagi pelayan mengekalkan sesi)"),
            ("Online shop: your own address, colours, banner and page blocks", "Kedai dalam talian: alamat sendiri, warna, sepanduk dan blok halaman"),
            ("Morning briefing: choose the lines and add your own note", "Taklimat pagi: pilih baris dan tambah nota anda sendiri"),
            ("The Assistant is a chat, with a privacy agreement first", "Pembantu kini berbentuk sembang, dengan persetujuan privasi dahulu"),
            ("Compare prices shows who is cheapest and why, in plain words", "Banding harga menunjukkan siapa termurah dan sebabnya, dalam bahasa mudah"),
            ("Every report can be saved as a spreadsheet", "Setiap laporan boleh disimpan sebagai hamparan"),
            ("Bookmark up to 5 pages: the star beside a title, or right-click in the menu", "Tanda sehingga 5 halaman: bintang di sebelah tajuk, atau klik kanan pada menu"),
            ("A picture for each supplier (needs the updated server)", "Gambar untuk setiap pembekal (perlukan pelayan dikemas kini)"),
            ("About and What's new pages in Settings", "Halaman Perihal dan Apa yang baharu dalam Tetapan"),
        ]),
        (("Better", "Lebih baik"), &[
            ("Cleaner screens, reports, jobs board and quote view", "Skrin, laporan, papan kerja dan paparan sebut harga yang lebih kemas"),
            ("System status in plain words, with what each service means", "Status sistem dalam bahasa mudah, dengan maksud setiap perkhidmatan"),
            ("Find anything is now Ctrl+K, the same as the website", "Carian kini Ctrl+K, sama seperti laman web"),
            ("Pop-ups slide and fade", "Pemberitahuan meluncur dan pudar"),
        ]),
        (("Fixed", "Dibaiki"), &[
            ("Long text is no longer cut off; rows and cards grow to fit", "Teks panjang tidak lagi terpotong; baris dan kad membesar mengikut isi"),
            ("A new pop-up showed only after something else changed", "Pemberitahuan baharu hanya muncul selepas sesuatu lain berubah"),
            ("Cancelling a download showed an empty pop-up", "Membatalkan muat turun memaparkan pemberitahuan kosong"),
            ("A huge Yes tag on the Bot messages page", "Tanda Ya yang sangat besar pada halaman Mesej bot"),
            ("Revoked API keys stayed in the list", "Kunci API yang dibatalkan kekal dalam senarai"),
        ]),
    ];
    for (title, items) in groups {
        section(ui, t(title));
        for item in items {
            ui.horizontal_top(|ui| {
                let (dot, _) = ui.allocate_exact_size(egui::vec2(10.0, 18.0), egui::Sense::hover());
                ui.painter().circle_filled(dot.center(), 3.0, ui.visuals().weak_text_color());
                ui.add(egui::Label::new(t(*item)).wrap());
            });
        }
    }
}
