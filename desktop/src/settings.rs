//! The settings page (General to Advanced, then About) and the About window.
use super::*;

#[derive(Clone, Copy, PartialEq)]
pub enum Tab {
    General,
    Appearance,
    Arrange,
    Keyboard,
    Notifications,
    Accounts,
    Updates,
    Advanced,
    WhatsNew,
    About,
}

const TABS: [(Tab, (&str, &str)); 10] = [
    (Tab::General, ("General", "Umum")),
    (Tab::Appearance, ("Appearance", "Penampilan")),
    (Tab::Arrange, ("Menu and Home", "Menu dan Utama")),
    (Tab::Keyboard, ("Keyboard", "Papan kekunci")),
    (Tab::Notifications, ("Notifications", "Pemberitahuan")),
    (Tab::Accounts, ("Accounts", "Akaun")),
    (Tab::Updates, ("Updates", "Kemas kini")),
    (Tab::Advanced, ("Advanced", "Lanjutan")),
    (Tab::WhatsNew, ("What's new", "Apa yang baharu")),
    (Tab::About, ("About", "Perihal")),
];

enum Step {
    Move(usize, usize),
    /// Show or hide, or take out.
    Flip(usize),
}

/// A list to put in order. With Some(shown) a line has a tick box, else a Remove button.
fn rows(ui: &mut egui::Ui, salt: &str, list: &[(String, Option<bool>)]) -> Option<Step> {
    let mut step = None;
    style::card(ui, |ui| {
        if list.is_empty() {
            ui.weak(t(("Nothing here yet.", "Belum ada apa-apa.")));
        }
        egui::Grid::new(("arrange", salt)).num_columns(4).spacing([10.0, 8.0]).show(ui, |ui| {
            for (i, (name, shown)) in list.iter().enumerate() {
                ui.vertical(|ui| {
                    ui.set_width(300.0);
                    ui.add_space(4.0);
                    match shown {
                        Some(on) => {
                            let mut on = *on;
                            if style::check(ui, &mut on, name.as_str()).changed() {
                                step = Some(Step::Flip(i));
                            }
                        }
                        None => {
                            ui.label(name);
                        }
                    }
                });
                for (text, to) in [(("Move up", "Alih ke atas"), i.wrapping_sub(1)), (("Move down", "Alih ke bawah"), i + 1)] {
                    if ui.add_enabled(to < list.len(), egui::Button::new(t(text))).clicked() {
                        step = Some(Step::Move(i, to));
                    }
                }
                if shown.is_none() && ui.button(t(("Remove", "Buang"))).clicked() {
                    step = Some(Step::Flip(i));
                }
                ui.end_row();
            }
        });
    });
    step
}

/// A search box over the pages this person may open and the buttons that start something, as named in keys.rs. The one that was picked.
fn pick(ui: &mut egui::Ui, q: &mut String, me: Option<&Value>, wanted: &dyn Fn(&str) -> bool) -> Option<String> {
    let mut all: Vec<(String, String)> = Vec::new();
    for s in screens::SCREENS.iter().filter(|s| me.is_none_or(|me| view::allowed(me, s.perm) && view::switched_on(me, s.id))) {
        let page = format!("go/{}", s.id);
        all.push((keys::name(&page).unwrap_or_default(), page));
        for a in s.top.iter().filter(|a| a.method == "POST" && !a.edit && me.is_none_or(|me| view::allowed(me, a.perm))) {
            let id = format!("do/{}/{}", s.id, a.label.0);
            all.push((keys::name(&id).unwrap_or_default(), id));
        }
    }
    let mut hits: Vec<(usize, &(String, String))> = all.iter().filter(|x| wanted(&x.1)).filter_map(|x| fuzzy(q, &x.0).map(|n| (n, x))).collect();
    hits.sort_by_key(|h| h.0);
    ui.scope(|ui| {
        style::outlined(ui);
        ui.add(egui::TextEdit::singleline(q).align(egui::Align2::LEFT_CENTER).hint_text(t(("Type a page or button, for example: stock, new job", "Taip halaman atau butang, contohnya: stok, kerja baharu"))).margin(egui::Margin::symmetric(12, 8)).desired_width(f32::INFINITY)).request_focus();
    });
    let mut picked = None;
    for (_, (name, id)) in hits.iter().take(7) {
        let icon = if id.starts_with("do/") { style::Icon::Plus } else { style::icon_for(id.trim_start_matches("go/")) };
        if style::nav(ui, icon, name, false, None).clicked() {
            picked = Some(id.clone());
        }
    }
    if hits.is_empty() {
        ui.weak(t(("Nothing matches", "Tiada padanan")));
    }
    picked
}

/// Colour, corners, spacing and movement. Every choice shows at once on the page itself. True when something was chosen.
fn look_page(ui: &mut egui::Ui) -> bool {
    let ctx = ui.ctx().clone();
    let was = theme::look();
    let mut l = was;
    style::check(ui, &mut l.auto, t(("Light or dark as Windows is", "Cerah atau gelap mengikut Windows")));
    section(ui, t(("Your colour", "Warna anda")));
    if theme::current() == theme::Theme::Contrast {
        ui.weak(t(("The high contrast theme keeps its own colours.", "Tema kontras tinggi kekal dengan warnanya sendiri.")));
    }
    ui.horizontal_wrapped(|ui| {
        for (name, c) in theme::COLOURS {
            let on = l.colour == c;
            let r = ui.add(egui::Button::selectable(on, format!("      {}", t(name))).frame_when_inactive(true));
            ui.painter().circle_filled(r.rect.left_center() + egui::vec2(20.0, 0.0), 7.0, c.unwrap_or(egui::Color32::from_rgb(0x0b, 0x6b, 0x4a)));
            if r.clicked() {
                l.colour = c;
            }
        }
    });
    ui.horizontal(|ui| {
        let label = ui.label(t(("Or your own, for example your shop's colour:", "Atau warna sendiri, contohnya warna kedai anda:")));
        let id = egui::Id::unique("own-colour");
        let mut typed = ui.data(|d| d.get_temp::<String>(id)).unwrap_or_else(|| l.colour.map(theme::hex).unwrap_or_default());
        ui.scope(|ui| {
            style::outlined(ui);
            let r = ui.add(egui::TextEdit::singleline(&mut typed).align(egui::Align2::LEFT_CENTER).hint_text("#1f5fbf").char_limit(7).margin(egui::Margin::symmetric(12, 8)).desired_width(90.0)).labelled_by(label.id);
            if r.changed() {
                l.colour = theme::from_hex(&typed).or(l.colour);
                ui.data_mut(|d| d.insert_temp(id, typed.clone()));
            } else if !r.has_focus() {
                ui.data_mut(|d| d.remove_temp::<String>(id));
            }
        });
        let c = l.colour.unwrap_or(egui::Color32::from_rgb(0x0b, 0x6b, 0x4a));
        let mut rgb = [c.r(), c.g(), c.b()];
        if ui.color_edit_button_srgb(&mut rgb).on_hover_text(t(("Pick a colour", "Pilih warna"))).changed() {
            l.colour = Some(egui::Color32::from_rgb(rgb[0], rgb[1], rgb[2]));
        }
    });
    ui.weak(t(("A colour that would be hard to read is made darker or lighter.", "Warna yang sukar dibaca akan digelapkan atau dicerahkan.")));
    section(ui, t(("Corners", "Bucu")));
    ui.horizontal(|ui| {
        for (i, (name, _)) in theme::CORNERS.iter().enumerate() {
            if ui.add(egui::Button::selectable(l.corners == i, t(*name)).frame_when_inactive(true)).clicked() {
                l.corners = i;
            }
        }
    });
    section(ui, t(("Spacing", "Jarak")));
    ui.horizontal(|ui| {
        for (i, name) in theme::SPACING.iter().enumerate() {
            if ui.add(egui::Button::selectable(l.spacing == i, t(*name)).frame_when_inactive(true)).clicked() {
                l.spacing = i;
            }
        }
    });
    ui.weak(t(("Compact shows more rows. Roomy is easier to hit on a touch screen.", "Padat menunjukkan lebih banyak baris. Lapang lebih mudah ditekan pada skrin sentuh.")));
    ui.add_space(6.0);
    style::check(ui, &mut l.still, t(("No animations", "Tanpa animasi")));
    ui.add_space(8.0);
    if ui.add_enabled(l != theme::read_look(""), egui::Button::new(t(("Back to the LARIS look", "Kembali ke rupa LARIS")))).clicked() {
        l = theme::read_look("");
    }
    if l == was {
        return false;
    }
    theme::set_look(&ctx, l);
    true
}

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
                                    i18n::choose(code);
                                    save = true;
                                }
                            }
                        });
                        ui.weak(t(("Tamil is on the web app only: this app's text engine cannot shape Tamil yet. Chinese covers most screens; a few texts stay in English.", "Tamil hanya ada di aplikasi web: enjin teks aplikasi ini belum boleh memaparkannya. Cina meliputi kebanyakan skrin; beberapa teks kekal dalam bahasa Inggeris.")));
                        section(ui, t(("Layout", "Susun atur")));
                        if style::check(ui, &mut self.sidebar, keys::tip(t(("Show the menu", "Tunjuk menu")), "menu")).changed() {
                            save = true;
                        }
                        if cfg!(windows) && crate::setup::installed() {
                            let id = ui.make_persistent_id("with-windows");
                            let known: Option<bool> = ui.data(|d| d.get_temp(id));
                            let mut on = known.unwrap_or_else(|| crate::setup::with_windows("LARIS"));
                            section(ui, t(("When you sign in to Windows", "Apabila anda log masuk ke Windows")));
                            if style::check(ui, &mut on, t(("Open LARIS by itself", "Buka LARIS dengan sendirinya"))).changed() {
                                if let Err(e) = std::env::current_exe().map_err(|e| e.to_string()).and_then(|p| crate::setup::set_with_windows("LARIS", &p, on)) {
                                    toast::push(toast::Kind::Error, &e);
                                    on = !on;
                                }
                            }
                            ui.data_mut(|d| d.insert_temp(id, on));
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
                            if ui.button(t(("Report a problem", "Lapor masalah"))).clicked() {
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
                    Tab::Arrange => self.arrange_page(ui),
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
                                        ui.vertical(|ui| {
                                            ui.set_width(120.0);
                                            ui.label(egui::RichText::new(t(opt.name())).color(text).strong());
                                            ui.horizontal(|ui| {
                                                for c in [side, accent, text] {
                                                    let (rect, _) = ui.allocate_exact_size(egui::vec2(22.0, 12.0), egui::Sense::hover());
                                                    ui.painter().rect_filled(rect, 2.0, c);
                                                }
                                            });
                                        });
                                    })
                                    .response
                                    .interact(egui::Sense::click());
                                if r.clicked() {
                                    theme::choose(&ctx, opt);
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
                        save |= look_page(ui);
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
                        match self.update.ok().and_then(|r| newer_version(r, &self.update_server, BUILD)) {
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
                                    theme::set_look(&ctx, theme::read_look(""));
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
                        if style::check(ui, &mut dev, t(("Developer mode", "Mod pembangun"))).changed() {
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
    /// Waits for the new keys of `self.capture`; Escape gives up. True when they were kept.
    fn capture_keys(&mut self, ui: &mut egui::Ui) -> bool {
        let Some(id) = self.capture.clone() else { return false };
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
        let Some(k) = pressed else { return false };
        self.key_note.clear();
        self.key_move = None;
        if k.logical_key == egui::Key::Escape {
            self.capture = None;
            return false;
        }
        match keys::set(&id, k) {
            Ok(()) => {
                self.capture = None;
                return true;
            }
            Err(keys::Refused::NeedsCtrl) => self.key_note = t(("Hold Ctrl or Alt with the key, or use F1 to F12.", "Tekan Ctrl atau Alt bersama kekunci, atau guna F1 hingga F12.")).into(),
            Err(keys::Refused::Reserved) => self.key_note = t(("Those keys already copy, paste, undo, select all, zoom or belong to Windows.", "Kekunci itu sudah digunakan untuk salin, tampal, buat asal, pilih semua, zum atau oleh Windows.")).into(),
            Err(keys::Refused::Taken(other)) => {
                self.key_note = format!("{} {} \"{}\".", keys::shown(k), t(("is already used by", "sudah digunakan oleh")), keys::name(&other).unwrap_or_default());
                self.key_move = Some((id, k, other));
            }
        }
        false
    }

    /// What was refused and the way out: give the keys to this one instead.
    fn key_trouble(&mut self, ui: &mut egui::Ui) -> bool {
        if self.key_note.is_empty() {
            return false;
        }
        let mut save = false;
        ui.horizontal_wrapped(|ui| {
            ui.colored_label(ui.visuals().error_fg_color, &self.key_note);
            if self.key_move.is_some() && ui.button(t(("Use them here instead", "Guna di sini sebaliknya"))).clicked() {
                if let Some((id, k, other)) = self.key_move.take() {
                    keys::off(&other);
                    save = keys::set(&id, k).is_ok();
                    self.capture = None;
                    self.key_note.clear();
                }
            }
        });
        save
    }

    /// One line: what it does, its keys (press to change), and the way back.
    fn key_row(&mut self, ui: &mut egui::Ui, id: &str) -> bool {
        let mut save = false;
        let Some(name) = keys::name(id) else { return false };
        ui.vertical(|ui| {
            ui.set_width(230.0);
            ui.add_space(6.0);
            ui.add(egui::Label::new(&name).wrap());
        });
        let waiting = self.capture.as_deref() == Some(id);
        let now = keys::text(id);
        let shown = if waiting { t(("Press the new keys...", "Tekan kekunci baharu...")) } else if now.is_empty() { t(("None", "Tiada")) } else { &now };
        let r = ui.add(egui::Button::selectable(waiting, shown).frame_when_inactive(true).min_size(egui::vec2(190.0, 34.0)));
        r.widget_info(|| egui::WidgetInfo::labeled(egui::Role::Button, true, format!("{name}: {shown}")));
        if r.clicked() {
            self.capture = Some(id.to_string());
            self.key_note.clear();
            self.key_move = None;
        }
        ui.horizontal(|ui| {
            if ui.add_enabled(!now.is_empty(), egui::Button::new(t(("Remove", "Buang")))).clicked() {
                keys::off(id);
                (self.capture, save) = (None, true);
            }
            if keys::has_default(id) && !keys::is_default(id) && ui.button(t(("Reset", "Set semula"))).clicked() {
                self.capture = None;
                match keys::reset(id) {
                    Ok(()) => {
                        self.key_note.clear();
                        save = true;
                    }
                    Err(_) => self.key_note = t(("Another action uses the default keys. Change that one first, or reset all.", "Tindakan lain menggunakan kekunci asal. Tukar dahulu, atau set semula semua.")).into(),
                }
            }
        });
        ui.end_row();
        save
    }

    fn keyboard_page(&mut self, ui: &mut egui::Ui) -> bool {
        let mut save = self.capture_keys(ui);
        ui.add_space(8.0);
        ui.weak(t(("Click a shortcut, then press the new keys. Escape cancels.", "Klik pintasan, kemudian tekan kekunci baharu. Escape untuk batal.")));
        ui.add_space(4.0);
        save |= self.key_trouble(ui);
        self.add_key(ui);
        section(ui, t(("Pages and buttons", "Halaman dan butang")));
        // a page or button that is picked but has no keys yet is shown while it waits for them
        let mut places = keys::places();
        if let Some(id) = self.capture.clone().filter(|id| id.contains('/') && !places.contains(id)) {
            places.push(id);
        }
        style::card(ui, |ui| {
            egui::Grid::new("keys-places").num_columns(3).spacing([24.0, 8.0]).show(ui, |ui| {
                for id in places {
                    save |= self.key_row(ui, &id);
                }
            });
        });
        section(ui, t(("This app", "Aplikasi ini")));
        style::card(ui, |ui| {
            egui::Grid::new("keys").num_columns(3).spacing([24.0, 8.0]).show(ui, |ui| {
                for a in keys::ACTIONS {
                    save |= self.key_row(ui, a.0);
                }
            });
        });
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

    /// The menu, the parts of Home and the buttons above it. Every change shows at once and is kept.
    fn arrange_page(&mut self, ui: &mut egui::Ui) {
        let mine = pins::get();
        ui.add_space(8.0);
        ui.weak(t(("You can also drag pages in the menu itself, or right-click one.", "Anda juga boleh seret halaman dalam menu, atau klik kanan.")));
        let page = |id: &String| keys::name(&format!("go/{id}")).unwrap_or_default();
        section(ui, t(("Pages in your menu", "Halaman dalam menu anda")));
        match rows(ui, "menu", &mine.menu.iter().map(|id| (page(id), None)).collect::<Vec<_>>()) {
            Some(Step::Move(a, b)) => pins::change(|m| pins::shift(&mut m.menu, a, b)),
            Some(Step::Flip(i)) => pins::change(|m| drop(m.menu.remove(i))),
            None => {}
        }
        self.add_mine(ui, false, mine.menu.len() < pins::MAX);
        section(ui, t(("What Home shows", "Apa yang Utama tunjukkan")));
        let part = |id: &str| pins::PARTS.iter().find(|p| p.0 == id).map_or(String::new(), |p| t(p.1).to_string());
        match rows(ui, "home", &mine.home.iter().map(|(id, on)| (part(id), Some(*on))).collect::<Vec<_>>()) {
            Some(Step::Move(a, b)) => pins::change(|m| pins::shift(&mut m.home, a, b)),
            Some(Step::Flip(i)) => pins::change(|m| m.home[i].1 ^= true),
            None => {}
        }
        ui.weak(t(("A part with nothing in it stays away until there is something.", "Bahagian yang kosong tidak dipaparkan sehingga ada isinya.")));
        section(ui, t(("Buttons at the top of Home", "Butang di atas Utama")));
        match rows(ui, "buttons", &mine.buttons.iter().map(|id| (keys::name(id).unwrap_or_default(), None)).collect::<Vec<_>>()) {
            Some(Step::Move(a, b)) => pins::change(|m| pins::shift(&mut m.buttons, a, b)),
            Some(Step::Flip(i)) => pins::change(|m| drop(m.buttons.remove(i))),
            None => {}
        }
        self.add_mine(ui, true, mine.buttons.len() < pins::MAX_BUTTONS);
        ui.add_space(12.0);
        if ui.add_enabled(!pins::is_plain(), egui::Button::new(t(("Back to the LARIS arrangement", "Kembali ke susunan LARIS")))).clicked() {
            pins::to_plain();
        }
    }

    /// Adds a page to the menu, or a button to Home.
    fn add_mine(&mut self, ui: &mut egui::Ui, buttons: bool, room: bool) {
        if !self.mine_find.as_ref().is_some_and(|f| f.0 == buttons) {
            let text = if buttons { t(("Add a button", "Tambah butang")) } else { t(("Add a page", "Tambah halaman")) };
            if ui.add_enabled(room, egui::Button::new(text)).clicked() {
                self.mine_find = Some((buttons, String::new()));
            }
            return;
        }
        let me = self.sessions.get(self.active).map(|s| &s.me);
        let Some((_, q)) = &mut self.mine_find else { return };
        let mine = pins::get();
        let picked = pick(ui, q, me, &|id| match id.strip_prefix("go/") {
            Some(page) => !buttons && !mine.menu.iter().any(|x| x == page),
            None => buttons && !mine.buttons.iter().any(|x| x == id),
        });
        if ui.button(t(("Cancel", "Batal"))).clicked() || picked.is_some() {
            self.mine_find = None;
        }
        if let Some(id) = picked {
            pins::change(|m| match id.strip_prefix("go/") {
                Some(page) => m.menu.push(page.to_string()),
                None => m.buttons.push(id),
            });
        }
    }

    /// The button that adds one, and the finder behind it.
    fn add_key(&mut self, ui: &mut egui::Ui) {
            match &mut self.key_find {
                None => {
                    if ui.add(style::primary(t(("Add a shortcut", "Tambah pintasan")))).clicked() {
                        self.key_find = Some(String::new());
                    }
                }
                Some(q) => {
                    let me = self.sessions.get(self.active).map(|s| &s.me);
                    let picked = pick(ui, q, me, &|id| keys::get(id).is_none());
                    if ui.button(t(("Cancel", "Batal"))).clicked() || picked.is_some() {
                        self.key_find = None;
                        self.key_note.clear();
                        self.capture = picked;
                    }
                }
            }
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
                    ui.label(format!("{} {VERSION}", t(("Version", "Versi"))));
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
                    (t(("Licence", "Lesen")), "/terms/desktop".into()),
                    (t(("Download", "Muat turun")), "/download".into()),
                ] {
                    if ui.link(name).clicked() {
                        open(ui.ctx(), format!("{}{path}", api::DEFAULT_SERVER));
                    }
                }
            });
            ui.add_space(8.0);
            ui.horizontal(|ui| {
                if ui.button(t(("Copy details", "Salin butiran"))).clicked() {
                    ui.ctx().copy_text(diagnostics(&server));
                }
                if ui.button(t(("Report a problem", "Lapor masalah"))).clicked() {
                    open(ui.ctx(), feedback_url());
                }
            });
            ui.weak(t(("Apache License 2.0. Made by Solventure Technologies.", "Lesen Apache 2.0. Dibuat oleh Solventure Technologies.")));
        }
    }
}

/// The changes in this version. Update it with the version number, together with CHANGELOG.md (a test compares them).
const WHATS_NEW: &[(i18n::L, &[i18n::L])] = &[
    (("Every day", "Setiap hari"), &[
        ("Home shows customers waiting for an answer, and quotes waiting for your approval", "Utama menunjukkan pelanggan yang menunggu jawapan, dan sebut harga yang menunggu kelulusan anda"),
    ]),
    (("Problems fixed", "Masalah yang dibaiki"), &[
        ("When only Telegram or the AI does not answer, the message says so and LARIS goes on working", "Apabila hanya Telegram atau AI tidak menjawab, mesej menyatakannya dan LARIS terus berfungsi"),
        ("Phone numbers written as 0060 or +60 (0) open the right WhatsApp chat", "Nombor telefon yang ditulis sebagai 0060 atau +60 (0) membuka sembang WhatsApp yang betul"),
        ("A security update in the part that talks to the Linux desktop", "Kemas kini keselamatan pada bahagian yang berhubung dengan desktop Linux"),
    ]),
    (("Getting started", "Bermula"), &[
        ("Home shows a new shop its first three steps: business details, first customer, first quote", "Utama menunjukkan tiga langkah pertama kepada kedai baharu: butiran perniagaan, pelanggan pertama, sebut harga pertama"),
        ("An empty list says how it gets filled, and reports use plain words in a sensible order", "Senarai kosong menyatakan cara ia diisi, dan laporan menggunakan perkataan mudah dalam susunan yang teratur"),
        ("The sign-in screen helps when you forget your password", "Skrin log masuk membantu apabila anda terlupa kata laluan"),
        ("Sign in by scanning a QR code with the LARIS app", "Log masuk dengan mengimbas kod QR menggunakan aplikasi LARIS"),
        ("Let only devices you approved sign in, and approve or refuse them from here", "Benarkan hanya peranti yang anda luluskan log masuk, dan luluskan atau tolaknya dari sini"),
        ("Add your own picture on the Account page", "Tambah gambar anda sendiri pada halaman Akaun"),
        ("Use several ways of two-step sign-in at once, choose one when you sign in, and ask everybody in your business for it", "Guna beberapa cara log masuk dua langkah serentak, pilih satu semasa log masuk, dan minta daripada semua orang dalam perniagaan anda"),
        ("Give one owner power, such as approving quotes or issuing invoices, to a role without making the person an owner", "Beri satu kuasa pemilik, seperti meluluskan sebut harga atau mengeluarkan invois, kepada peranan tanpa menjadikan orang itu pemilik"),
    ]),
    (("Quotes and orders", "Sebut harga dan pesanan"), &[
        ("An order shows its next step with one main button", "Pesanan menunjukkan langkah seterusnya dengan satu butang utama"),
        ("Type a quote by hand with your own prices, make a new version, and offer upgrades and add-ons", "Taip sebut harga sendiri dengan harga anda, buat versi baharu, dan tawarkan naik taraf serta tambahan"),
        ("Go from a quote to its order in one press", "Pergi dari sebut harga ke pesanannya dengan satu tekan"),
        ("Send a paper by email or Telegram, and be told when one was not sent", "Hantar dokumen melalui e-mel atau Telegram, dan diberitahu apabila ada yang tidak dihantar"),
        ("Choose what each paper shows, and see a sample PDF first", "Pilih apa yang dipaparkan pada setiap dokumen, dan lihat contoh PDF dahulu"),
        ("Number each paper your own way, and carry on from your last number", "Nomborkan setiap dokumen mengikut cara anda, dan sambung dari nombor terakhir"),
        ("A purchase order from another LARIS shop arrives as an order, ready for you to accept", "Pesanan belian daripada kedai LARIS lain tiba sebagai pesanan, sedia untuk anda terima"),
    ]),
    (("Money", "Wang"), &[
        ("Record any payment by hand: bank transfer, e-wallet, cash or cheque", "Rekod sebarang bayaran sendiri: pindahan bank, e-dompet, tunai atau cek"),
        ("When a customer says they paid, see their slip and record it in one press", "Apabila pelanggan berkata sudah membayar, lihat slip mereka dan rekodkan dengan satu tekan"),
        ("Record money given back to a customer, with the credit note", "Rekod wang yang dipulangkan kepada pelanggan, bersama nota kredit"),
        ("Bills to pay lists what you owe your suppliers, with due dates and payments", "Bil perlu dibayar menyenaraikan hutang anda kepada pembekal, dengan tarikh akhir dan bayaran"),
        ("Take a photo of a slip or receipt and the form opens already filled, for you to check", "Ambil gambar slip atau resit dan borang dibuka siap diisi untuk anda semak"),
        ("Bank statements and customer lists are checked first, then saved", "Penyata bank dan senarai pelanggan disemak dahulu, kemudian disimpan"),
        ("Send invoices, payments and credit notes to your own Bukku account. This has not been tried with a real Bukku account yet", "Hantar invois, bayaran dan nota kredit ke akaun Bukku anda sendiri. Ini belum dicuba dengan akaun Bukku sebenar"),
        ("SST filing dates and figures have their own screen", "Tarikh dan angka penyata SST mempunyai skrin sendiri"),
        ("Margin counts only sales whose cost is known, and job profit counts supplier bills", "Margin hanya mengira jualan yang kosnya diketahui, dan untung kerja mengira bil pembekal"),
    ]),
    (("Make it yours", "Jadikan milik anda"), &[
        ("Choose your own colours, corners, spacing and animations, or follow Windows", "Pilih warna, bucu, jarak dan animasi anda sendiri, atau ikut Windows"),
        ("Arrange your own menu and your own Home", "Susun menu dan halaman Utama anda sendiri"),
        ("Set your own keyboard shortcuts", "Tetapkan pintasan papan kekunci anda sendiri"),
        ("Let LARIS open by itself when you sign in to Windows (Settings, General). It is off until you turn it on", "Biarkan LARIS dibuka sendiri apabila anda log masuk ke Windows (Tetapan, Umum). Ia dimatikan sehingga anda menghidupkannya"),
        ("Dates follow the time zone of your business", "Tarikh mengikut zon waktu perniagaan anda"),
        ("Lists do more: right-click a row, choose the columns, move with J and K, edit with F2", "Senarai boleh buat lebih banyak: klik kanan pada baris, pilih lajur, bergerak dengan J dan K, sunting dengan F2"),
        ("Switch off the parts of LARIS your shop does not use", "Matikan bahagian LARIS yang tidak digunakan oleh kedai anda"),
        ("Write your own words for the emails LARIS sends", "Tulis kata-kata anda sendiri untuk e-mel yang dihantar oleh LARIS"),
    ]),
    (("Business and plan", "Perniagaan dan pelan"), &[
        ("See how much storage you use, by kind, and your limit", "Lihat berapa banyak storan yang digunakan mengikut jenis, dan had anda"),
        ("Plans, plan bills, sectors and daily exchange rates are in the app", "Pelan, bil pelan, sektor dan kadar pertukaran harian ada dalam aplikasi"),
        ("A changed plan shows at once, without signing out. Badges can have two colours", "Pelan yang berubah dipaparkan serta-merta tanpa log keluar. Lencana boleh mempunyai dua warna"),
        ("Browse your catalogue, compare supplier quotes, and check an invoice before e-invoicing", "Semak imbas katalog anda, bandingkan sebut harga pembekal, dan semak invois sebelum e-invois"),
        ("Delete the business from the app. You have 7 days to stop it", "Padam perniagaan dari aplikasi. Anda ada 7 hari untuk menghentikannya"),
    ]),
    (("Words and names", "Perkataan dan nama"), &[
        ("Error messages from the server come in Malay and Chinese too", "Mesej ralat daripada pelayan turut tersedia dalam bahasa Melayu dan Cina"),
        ("Customer papers follow the language you choose, quotes included", "Dokumen pelanggan mengikut bahasa pilihan anda, termasuk sebut harga"),
        ("The products are now called LARIS Cloud, LARIS Enterprise, LARIS Desktop and LARIS Mobile", "Produk kini dinamakan LARIS Cloud, LARIS Enterprise, LARIS Desktop dan LARIS Mobile"),
    ]),
    (("Your account", "Akaun anda"), &[
        ("Your plan is shown beside your name, in its own colour", "Pelan anda ditunjukkan di sebelah nama anda, dengan warnanya sendiri"),
    ]),
    (("Finding help", "Mencari bantuan"), &[
        ("Report a problem is in the menu on every screen, and on the sign-in screen", "Lapor masalah ada dalam menu pada setiap skrin, dan pada skrin log masuk"),
    ]),
    (("Installing and updating", "Memasang dan mengemas kini"), &[
        ("The setup lists every step as it happens, with the file it touches and how much is unpacked", "Pemasang menyenaraikan setiap langkah semasa ia berlaku, dengan fail yang disentuh dan berapa banyak telah dibuka"),
        ("If a step fails, the setup says which one, and Report a problem is beside Try again", "Jika satu langkah gagal, pemasang menyatakan yang mana, dan Lapor masalah ada di sebelah Cuba lagi"),
        ("The setup has a grey LARIS icon. The installed LARIS keeps the green one", "Pemasang mempunyai ikon LARIS kelabu. LARIS yang dipasang kekal dengan ikon hijau"),
        ("Uninstalling also removes the program file when its window stays open for a while", "Nyahpasang turut membuang fail program walaupun tetingkapnya dibiarkan terbuka seketika"),
    ]),
    (("Every day", "Setiap hari"), &[
        ("New quote is one button on Home and on Enquiries: pick the customer, type what they want, get the priced draft", "Sebut harga baharu ialah satu butang di Utama dan di Pertanyaan: pilih pelanggan, taip apa yang mereka mahu, dapatkan draf berharga"),
        ("Screens have the same names as on the website: Cost changes, Address book, Account, AI settings", "Skrin mempunyai nama yang sama seperti di laman web: Perubahan kos, Buku alamat, Akaun, Tetapan AI"),
        ("The language you pick is kept with your account and follows you to the website", "Bahasa pilihan anda disimpan bersama akaun dan turut digunakan di laman web"),
    ]),
    (("Signing in", "Log masuk"), &[
        ("Lost your phone? Sign in with a recovery code, and make new codes under Account", "Telefon hilang? Log masuk dengan kod pemulihan, dan buat kod baharu di bawah Akaun"),
        ("With phone approval, you type the number into your phone", "Dengan kelulusan telefon, anda menaip nombor itu pada telefon anda"),
    ]),
    (("Payments", "Bayaran"), &[
        ("Keep up to 5 payment QR codes, from any bank or e-wallet", "Simpan sehingga 5 kod QR pembayaran, daripada mana-mana bank atau e-dompet"),
        ("Upload your bank's own DuitNow QR and LARIS puts the order's amount in", "Muat naik DuitNow QR daripada bank anda dan LARIS memasukkan jumlah pesanan"),
        ("Connect your own Billplz account to take deposits. This has not been tried with a real Billplz account yet", "Sambungkan akaun Billplz anda sendiri untuk menerima deposit. Ini belum dicuba dengan akaun Billplz sebenar"),
    ]),
    (("Help", "Bantuan"), &[
        ("Report a problem opens our own help desk, no GitHub account needed", "Laporkan masalah membuka meja bantuan kami sendiri, tidak perlu akaun GitHub"),
    ]),
    (("Setup and Linux", "Pemasangan dan Linux"), &[
        ("Setup looks at this computer first: it installs LARIS, updates it, or opens the one you have", "Pemasang menyemak komputer ini dahulu: ia memasang LARIS, mengemas kininya, atau membuka yang sedia ada"),
        ("An update keeps your preferences, sign-in and shortcuts, and waits until LARIS is closed", "Kemas kini mengekalkan keutamaan, log masuk dan pintasan anda, dan menunggu sehingga LARIS ditutup"),
        ("LARIS for Linux starts on Ubuntu 22.04, Debian 12, Linux Mint 21, Fedora 36 and newer", "LARIS untuk Linux berjalan pada Ubuntu 22.04, Debian 12, Linux Mint 21, Fedora 36 dan yang lebih baharu"),
    ]),
    (("Online shop", "Kedai dalam talian"), &[
        ("Seven ready-made looks, then your own colours, lettering and corners", "Tujuh rupa sedia ada, kemudian warna, gaya huruf dan bucu pilihan anda"),
        ("Three starter pages, so you never begin with an empty one", "Tiga halaman permulaan, supaya anda tidak bermula dengan halaman kosong"),
        ("New sections: picture with text, gallery, questions and answers, buttons, and products you pick yourself", "Bahagian baharu: gambar dengan teks, galeri, soal jawab, butang, dan produk pilihan anda sendiri"),
        ("Your page is drawn beside you, as a phone or a computer shows it. Click a part to change it", "Halaman anda dipaparkan di sebelah, seperti pada telefon atau komputer. Klik satu bahagian untuk mengubahnya"),
        ("Upload pictures for the page. They are made smaller, and the place stored inside a photo is removed", "Muat naik gambar untuk halaman. Gambar dikecilkan, dan lokasi yang tersimpan dalam foto dibuang"),
        ("One line about you, a notice at the top, and a product search for customers", "Satu baris tentang anda, notis di atas, dan carian produk untuk pelanggan"),
        ("Undo, and a question before unsaved work is lost", "Buat asal, dan soalan sebelum kerja yang belum disimpan hilang"),
        ("Colours that are hard to read are pointed out and fixed in one click", "Warna yang sukar dibaca ditunjukkan dan dibaiki dengan satu klik"),
        ("Save a QR code of your shop for your counter, van or name card", "Simpan kod QR kedai anda untuk kaunter, van atau kad nama"),
    ]),
    (("Home and menu", "Utama dan menu"), &[
        ("A short menu: what you use every day on top, the rest in groups under More", "Menu ringkas: yang digunakan setiap hari di atas, selebihnya dalam kumpulan di bawah Lagi"),
        ("A Shop and marketing group: online shop, web enquiry form, bookings, review requests and loyalty points", "Kumpulan Kedai dan pemasaran: kedai dalam talian, borang pertanyaan web, tempahan, permintaan ulasan dan mata kesetiaan"),
        ("Home lists what needs you now, with late work in red", "Utama menyenaraikan yang perlu tindakan anda, kerja lewat berwarna merah"),
        ("New enquiry, New job and Add customer are at the top of Home", "Pertanyaan baharu, kerja baharu dan tambah pelanggan berada di atas Utama"),
        ("Find anything also starts things and searches your records", "Cari apa sahaja juga memulakan tugas dan mencari rekod anda"),
        ("One calm green look in light, dark and high contrast, with labels that are easy to read", "Satu rupa hijau yang tenang dalam cerah, gelap dan kontras tinggi, dengan label yang mudah dibaca"),
        ("Parts of LARIS that the owner switched off no longer show here", "Bahagian LARIS yang dimatikan oleh pemilik tidak lagi dipaparkan di sini"),
    ]),
    (("Records, quotes and lists", "Rekod, sebut harga dan senarai"), &[
        ("The next step is one green button. The rest is under Download and More", "Langkah seterusnya ialah satu butang hijau. Selebihnya di bawah Muat turun dan Lagi"),
        ("Anything that removes something comes last and is red", "Apa-apa yang membuang sesuatu berada di akhir dan berwarna merah"),
        ("Click a detail of a record to change it", "Klik butiran rekod untuk mengubahnya"),
        ("A quote reads like the paper, with the totals under the lines", "Sebut harga dibaca seperti atas kertas, dengan jumlah di bawah baris"),
        ("Click a column name to sort a list. Amounts line up at the right", "Klik nama lajur untuk menyusun senarai. Jumlah wang sejajar di kanan"),
        ("Go through a list with J and K or the arrow keys", "Lalui senarai dengan J dan K atau kekunci anak panah"),
        ("In Settings, click a value to change it", "Dalam Tetapan, klik satu nilai untuk mengubahnya"),
    ]),
    (("Forms", "Borang"), &[
        ("A calendar for dates, and lists you can search by typing", "Kalendar untuk tarikh, dan senarai yang boleh dicari dengan menaip"),
        ("Real rows for the items of a quote. Pasting from Excel works", "Baris sebenar untuk item sebut harga. Tampal daripada Excel berfungsi"),
        ("A mistake is shown at the box it is in", "Kesilapan ditunjukkan pada kotaknya sendiri"),
        ("Boxes you may leave empty are folded away", "Kotak yang boleh dibiarkan kosong dilipat"),
        ("Ctrl+S saves, and LARIS asks before it throws away what you typed", "Ctrl+S menyimpan, dan LARIS bertanya sebelum membuang apa yang anda taip"),
    ]),
    (("Signing in and safety", "Log masuk dan keselamatan"), &[
        ("Two-step sign-in can also use an e-mailed code, or a tap on your paired phone", "Log masuk dua langkah juga boleh menggunakan kod e-mel, atau ketikan pada telefon yang dipasangkan"),
        ("Sign in with Google, for an account you linked on the website", "Log masuk dengan Google, untuk akaun yang dipautkan di laman web"),
        ("The screen locks after 5, 15 or 30 minutes away, or never. You stay signed in", "Skrin dikunci selepas 5, 15 atau 30 minit, atau tidak pernah. Anda kekal log masuk"),
        ("The kept sign-in only works in this app, for your Windows or Linux user", "Log masuk yang disimpan hanya berfungsi dalam aplikasi ini, untuk pengguna Windows atau Linux anda"),
        ("Each download comes with a checksum, so you can check the file is the real one", "Setiap muat turun disertakan checksum, supaya anda boleh menyemak fail itu yang sebenar"),
    ]),
    (("When something goes wrong", "Apabila berlaku masalah"), &[
        ("When the server cannot be reached, the last list stays on screen and says how old it is", "Apabila pelayan tidak dapat dicapai, senarai terakhir kekal di skrin dan menyatakan usianya"),
        ("A clear page when LARIS is down, which tries again by itself", "Halaman yang jelas apabila LARIS tergendala, yang mencuba semula sendiri"),
        ("Messages say what went wrong and what to do: your connection, the server, or what you asked for", "Mesej menyatakan masalah dan apa yang perlu dibuat: sambungan anda, pelayan, atau permintaan anda"),
    ]),
    (("Languages, help and shipping", "Bahasa, bantuan dan penghantaran"), &[
        ("Chinese (simplified), beside English and Malay. A native speaker has not checked it yet", "Bahasa Cina (ringkas), selain Inggeris dan Melayu. Belum disemak oleh penutur asli"),
        ("Help and guides, from the sign-in screen and Settings", "Bantuan dan panduan, dari skrin log masuk dan Tetapan"),
        ("Shipping companies: checked licences, on-time record and ratings from real shipments. Paying never moves a company up", "Syarikat penghantaran: lesen yang disemak, rekod tepat masa dan penilaian daripada penghantaran sebenar. Bayaran tidak menaikkan kedudukan syarikat"),
    ]),
    (("Lighter", "Lebih ringan"), &[
        ("Fewer background tasks at once", "Kurang tugas latar belakang serentak"),
        ("A limit on the pictures kept in memory", "Had pada gambar yang disimpan dalam memori"),
    ]),
    (("Problems fixed", "Masalah yang dibaiki"), &[
        ("Product pictures were broken on a shop with its own address", "Gambar produk rosak pada kedai yang mempunyai alamat sendiri"),
        ("Status labels were too pale to read easily", "Label status terlalu pucat untuk dibaca dengan mudah"),
    ]),
    (("The rest of LARIS", "Bahagian lain LARIS"), &[
        ("Website: the same shop editor, the same new ways to sign in, and a page that says so when LARIS is down", "Laman web: editor kedai yang sama, cara log masuk baharu yang sama, dan halaman yang memaklumkan apabila LARIS tergendala"),
        ("Website: a Support page with guides for the website and every app", "Laman web: halaman Sokongan dengan panduan untuk laman web dan setiap aplikasi"),
        ("LARIS for Android (beta): approve a sign-in with your fingerprint or screen lock", "LARIS untuk Android (beta): luluskan log masuk dengan cap jari atau kunci skrin anda"),
        ("LARIS Enterprise: LARIS on your own Windows computer or Linux server, with its own backups and updates", "LARIS Enterprise: LARIS pada komputer Windows atau pelayan Linux anda sendiri, dengan sandaran dan kemas kini sendiri"),
    ]),
];

fn whats_new(ui: &mut egui::Ui) {
    ui.weak(format!("{} {VERSION}", t(("Version", "Versi"))));
    ui.weak(t(("Some of these need a LARIS server that is up to date too.", "Sebahagiannya memerlukan pelayan LARIS yang turut dikemas kini.")));
    for (title, items) in WHATS_NEW {
        section(ui, t(*title));
        for item in *items {
            ui.horizontal_top(|ui| {
                let (dot, _) = ui.allocate_exact_size(egui::vec2(10.0, 18.0), egui::Sense::hover());
                ui.painter().circle_filled(dot.center(), 3.0, ui.visuals().weak_text_color());
                ui.add(egui::Label::new(t(*item)).wrap());
            });
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn whats_new_is_in_chinese_and_in_the_changelog() {
        let log = include_str!("../CHANGELOG.md").replace('\r', "");
        assert!(log.split("\n## ").nth(1).is_some_and(|s| s.starts_with(&format!("{VERSION}\n"))), "CHANGELOG.md does not start with this version");
        // the app shows every 2026.3 part: many people come from 0.2.1 and never saw the first one
        let listed: Vec<&str> = log.split("\n## ").filter(|s| s.starts_with("2026.3.")).flat_map(str::lines).filter_map(|l| l.strip_prefix("- ")).collect();
        assert_eq!(listed, WHATS_NEW.iter().flat_map(|g| g.1).map(|l| l.0).collect::<Vec<_>>());
        for l in WHATS_NEW.iter().flat_map(|g| std::iter::once(&g.0).chain(g.1)) {
            assert!(include_str!("zh.tsv").lines().any(|z| z.split_once('\t').is_some_and(|z| z.0 == l.0)), "no Chinese: {}", l.0);
        }
    }
}
