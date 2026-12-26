//! Keyboard shortcuts the person can change, and add to any page or button. One key combination each, kept in the preferences file.
//! A shortcut is known by its name: `refresh` (this app), `go/stock` (a page), `do/inbox/New quote` (a button on a page).
use crate::i18n::{t, L};
use crate::screens::{Action, Screen, SCREENS};
use eframe::egui::{Key, KeyboardShortcut, Modifiers};
use std::sync::Mutex;

/// (name, what it does, default)
pub const ACTIONS: &[(&str, L, &str)] = &[
    ("find", ("Find a screen", "Cari skrin"), "Ctrl+K"),
    ("commands", ("Commands", "Arahan"), "Ctrl+Shift+P"),
    ("new", ("Main button of this page", "Butang utama halaman ini"), "Ctrl+N"),
    ("filter", ("Filter this list", "Tapis senarai ini"), "Ctrl+F"),
    ("refresh", ("Refresh", "Muat semula"), "F5"),
    ("back", ("Go back", "Kembali"), "Alt+Left"),
    ("forward", ("Go forward", "Ke hadapan"), "Alt+Right"),
    ("csv", ("Save as spreadsheet", "Simpan sebagai hamparan"), "Ctrl+E"),
    ("menu", ("Show or hide the menu", "Tunjuk atau sembunyi menu"), "Ctrl+B"),
    ("settings", ("Open Settings", "Buka Tetapan"), "Ctrl+Comma"),
    ("theme", ("Switch light and dark", "Tukar cerah dan gelap"), "Ctrl+Shift+D"),
    ("account", ("Next business", "Perniagaan seterusnya"), "Ctrl+Shift+A"),
    ("lock", ("Lock the screen", "Kunci skrin"), "Ctrl+L"),
    ("keys", ("Show all shortcuts", "Tunjuk semua pintasan"), "F1"),
];

/// Pages and buttons that have a shortcut from the start.
const PRESET: &[(&str, &str)] = &[
    ("go/home", "Alt+1"),
    ("go/inbox", "Alt+2"),
    ("go/tracker", "Alt+3"),
    ("go/jobs", "Alt+4"),
    ("go/customers", "Alt+5"),
    ("go/receivables", "Alt+6"),
    ("go/stock", "Alt+7"),
    ("go/assistant", "Alt+8"),
    ("do/inbox/New quote", "Ctrl+Shift+N"),
];

/// Changed shortcuts only; None is switched off. A name that is not here has its default.
static CHANGED: Mutex<Vec<(String, Option<KeyboardShortcut>)>> = Mutex::new(Vec::new());

fn changed() -> std::sync::MutexGuard<'static, Vec<(String, Option<KeyboardShortcut>)>> {
    CHANGED.lock().unwrap_or_else(std::sync::PoisonError::into_inner)
}

fn write(k: KeyboardShortcut) -> String {
    let m = k.modifiers;
    let mut s = String::new();
    for (on, name) in [(m.command || m.ctrl, "Ctrl+"), (m.alt, "Alt+"), (m.shift, "Shift+")] {
        if on {
            s.push_str(name);
        }
    }
    s + k.logical_key.name()
}

fn read(s: &str) -> Option<KeyboardShortcut> {
    let mut parts: Vec<&str> = s.split('+').collect();
    let key = Key::from_name(parts.pop()?)?;
    let mut m = Modifiers::NONE;
    for p in parts {
        m = m.plus(match p {
            "Ctrl" => Modifiers::COMMAND,
            "Alt" => Modifiers::ALT,
            "Shift" => Modifiers::SHIFT,
            _ => return None,
        });
    }
    Some(KeyboardShortcut::new(m, key))
}

fn defaults() -> impl Iterator<Item = (&'static str, &'static str)> {
    ACTIONS.iter().map(|a| (a.0, a.2)).chain(PRESET.iter().copied())
}

fn default(id: &str) -> Option<KeyboardShortcut> {
    defaults().find(|d| d.0 == id).and_then(|d| read(d.1))
}

pub fn get(id: &str) -> Option<KeyboardShortcut> {
    changed().iter().find(|c| c.0 == id).map_or_else(|| default(id), |c| c.1)
}

pub fn shown(k: KeyboardShortcut) -> String {
    // "," reads better than "Comma", but the arrows are not in every font
    let (all, key, symbol) = (write(k), k.logical_key.name(), k.logical_key.symbol_or_name());
    match all.strip_suffix(key) {
        Some(m) if symbol.is_ascii() => format!("{m}{symbol}"),
        _ => all,
    }
}

/// As shown to the person, for example "Ctrl+,". Empty when it has none.
pub fn text(id: &str) -> String {
    get(id).map(shown).unwrap_or_default()
}

/// `Refresh (F5)`, or only the words when there is no shortcut.
pub fn tip(words: &str, id: &str) -> String {
    let k = text(id);
    if k.is_empty() { words.to_string() } else { format!("{words} ({k})") }
}

/// False for one the person added: that one is removed, not reset.
pub fn has_default(id: &str) -> bool {
    default(id).is_some()
}

pub fn is_default(id: &str) -> bool {
    get(id) == default(id)
}

/// The page and button behind a `do/` name.
pub fn button(id: &str) -> Option<(&'static Screen, &'static Action)> {
    let (page, label) = id.strip_prefix("do/")?.split_once('/')?;
    let s = SCREENS.iter().find(|s| s.id == page)?;
    Some((s, s.top.iter().find(|a| a.label.0 == label)?))
}

/// In the person's words. None when this version does not have it.
pub fn name(id: &str) -> Option<String> {
    if let Some(page) = id.strip_prefix("go/") {
        return SCREENS.iter().find(|s| s.id == page).map(|s| t(s.title).to_string());
    }
    if let Some((s, a)) = button(id) {
        return Some(format!("{} ({})", t(a.label), t(s.title)));
    }
    ACTIONS.iter().find(|a| a.0 == id).map(|a| t(a.1).to_string())
}

/// Every shortcut in use. Those with more keys come first, or Ctrl+P would take Ctrl+Shift+P.
pub fn all() -> Vec<(String, KeyboardShortcut)> {
    let mut ids: Vec<String> = defaults().map(|d| d.0.to_string()).collect();
    ids.extend(changed().iter().map(|c| c.0.clone()).filter(|c| default(c).is_none()));
    let mut v: Vec<(String, KeyboardShortcut)> = ids.into_iter().filter_map(|id| get(&id).map(|k| (id, k))).collect();
    v.sort_by_key(|(_, k)| std::cmp::Reverse(u8::from(k.modifiers.command || k.modifiers.ctrl) + u8::from(k.modifiers.alt) + u8::from(k.modifiers.shift)));
    v
}

/// Pages and buttons to list on the Keyboard page: the presets, then the person's own in the order they were added.
pub fn places() -> Vec<String> {
    let mut v: Vec<String> = PRESET.iter().map(|p| p.0.to_string()).collect();
    v.extend(changed().iter().map(|c| c.0.clone()).filter(|c| default(c).is_none()));
    v
}

/// Back to the default, unless something else has taken those keys meanwhile. One without a default goes away.
pub fn reset(id: &str) -> Result<(), Refused> {
    match default(id) {
        Some(k) => set(id, k),
        None => {
            changed().retain(|c| c.0 != id);
            Ok(())
        }
    }
}

pub fn off(id: &str) {
    let has_default = default(id).is_some();
    let mut c = changed();
    c.retain(|x| x.0 != id);
    if has_default {
        c.push((id.to_string(), None));
    }
}

pub fn reset_all() {
    changed().clear();
}

/// Why a combination cannot be used.
#[derive(Debug, PartialEq)]
pub enum Refused {
    /// A plain letter would fire while typing.
    NeedsCtrl,
    /// Copy, paste, undo, select all, zoom and the keys of Windows keep their usual meaning.
    Reserved,
    /// By the one with this name.
    Taken(String),
}

fn allowed(k: KeyboardShortcut) -> Result<(), Refused> {
    let m = k.modifiers;
    let ctrl = m.command || m.ctrl;
    let function_key = k.logical_key.name().strip_prefix('F').is_some_and(|n| n.parse::<u8>().is_ok());
    if !(ctrl || m.alt || function_key) {
        return Err(Refused::NeedsCtrl);
    }
    use Key::{Enter, Equals, Escape, Minus, Num0, Plus, Space, Tab, A, C, F4, V, X, Y, Z};
    let windows = matches!(k.logical_key, Tab | Escape | Enter) || (m.alt && matches!(k.logical_key, F4 | Space));
    if windows || (ctrl && !m.alt && matches!(k.logical_key, A | C | V | X | Y | Z | Plus | Minus | Equals | Num0) && !(m.shift && k.logical_key == A)) {
        return Err(Refused::Reserved);
    }
    Ok(())
}

pub fn set(id: &str, k: KeyboardShortcut) -> Result<(), Refused> {
    allowed(k)?;
    let k = read(&write(k)).ok_or(Refused::Reserved)?;
    if let Some((other, _)) = all().into_iter().find(|(o, x)| o != id && *x == k) {
        return Err(Refused::Taken(other));
    }
    let same = default(id) == Some(k);
    let mut c = changed();
    match c.iter_mut().find(|x| x.0 == id) {
        Some(x) if !same => x.1 = Some(k),
        None if !same => c.push((id.to_string(), Some(k))),
        _ => c.retain(|x| x.0 != id),
    }
    Ok(())
}

/// The preferences line: "find:Ctrl+J;go/shop:Alt+9;lock:off". Empty when everything is default.
pub fn save() -> String {
    changed().iter().map(|(id, k)| format!("{id}:{}", k.map_or_else(|| "off".to_string(), write))).collect::<Vec<_>>().join(";")
}

/// Applies a saved line. Anything unreadable or no longer there is left out. The person's own keys win from a default:
/// a new version may bring a default on keys that were already chosen for something else.
pub fn load(line: &str) {
    reset_all();
    let mut v: Vec<(String, Option<KeyboardShortcut>)> = Vec::new();
    for (id, combo) in line.split(';').filter_map(|p| p.rsplit_once(':')) {
        let k = read(combo).filter(|k| allowed(*k).is_ok());
        let clash = k.is_some() && v.iter().any(|x| x.1 == k);
        if name(id).is_some() && (k.is_some() || combo == "off") && !clash && !v.iter().any(|x| x.0 == id) {
            v.push((id.to_string(), k));
        }
    }
    let lost: Vec<_> = defaults().filter(|d| !v.iter().any(|x| x.0 == d.0) && v.iter().any(|x| x.1.is_some() && x.1 == read(d.1))).map(|d| (d.0.to_string(), None)).collect();
    v.extend(lost);
    *changed() = v;
}

#[cfg(test)]
mod tests {
    use super::*;

    // one test, because the shortcuts are shared by the whole process
    #[test]
    fn change_refuse_save_and_reset() {
        reset_all();
        let k = |s: &str| read(s).unwrap();
        // every default can be used, means something and is alone on its keys
        for (id, combo) in defaults() {
            assert!(allowed(k(combo)).is_ok(), "{combo}");
            assert!(name(id).is_some(), "{id}");
            assert_eq!(all().iter().filter(|a| a.1 == k(combo)).count(), 1, "{combo}");
        }
        assert_eq!((text("settings"), text("back")), ("Ctrl+,".to_string(), "Alt+Left".to_string()));
        assert_eq!(set("find", k("J")), Err(Refused::NeedsCtrl));
        assert_eq!(set("find", k("Ctrl+C")), Err(Refused::Reserved));
        assert_eq!(set("find", k("Alt+F4")), Err(Refused::Reserved));
        assert_eq!(set("find", k("Ctrl+B")), Err(Refused::Taken("menu".into())));
        set("find", k("Ctrl+J")).unwrap();
        set("refresh", k("Alt+Shift+R")).unwrap();
        // a page and a button of one's own
        set("go/shop", k("Alt+9")).unwrap();
        set("do/jobs/New job", k("Ctrl+Shift+J")).unwrap();
        off("lock");
        assert_eq!(set("go/costs", k("Alt+9")), Err(Refused::Taken("go/shop".into())));
        let line = save();
        reset_all();
        assert!(is_default("find") && get("go/shop").is_none());
        load(&line);
        assert_eq!((text("find"), text("refresh"), text("go/shop"), text("do/jobs/New job"), text("lock")), ("Ctrl+J".into(), "Alt+Shift+R".into(), "Alt+9".into(), "Ctrl+Shift+J".into(), String::new()));
        reset("lock").unwrap();
        reset("go/shop").unwrap();
        assert_eq!((text("lock"), text("go/shop")), ("Ctrl+L".into(), String::new()));
        load("find:nonsense;what:Ctrl+J;go/nowhere:Alt+9");
        assert!(is_default("find") && save().is_empty());
        load("find:Ctrl+B;menu:Ctrl+K");
        assert_eq!((text("find"), text("menu")), ("Ctrl+B".to_string(), "Ctrl+K".to_string()), "a swap survives");
        assert_eq!(reset("find"), Err(Refused::Taken("menu".into())));
        load("go/shop:Alt+1");
        assert_eq!((text("go/shop"), text("go/home")), ("Alt+1".to_string(), String::new()), "a chosen key wins from a default");
        load("go/shop:Alt+9;go/costs:Alt+9");
        assert_eq!((text("go/shop"), text("go/costs")), ("Alt+9".to_string(), String::new()));
        reset_all();
    }
}
