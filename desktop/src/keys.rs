//! Keyboard shortcuts the person can change. One key combination per action, kept in the preferences file.
use crate::i18n::L;
use eframe::egui::{Key, KeyboardShortcut, Modifiers};
use std::sync::Mutex;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Act {
    Find,
    Commands,
    Menu,
    Settings,
    Refresh,
}

/// (action, name in the preferences file, what it does, default)
pub const ACTIONS: [(Act, &str, L, &str); 5] = [
    (Act::Find, "find", ("Find a screen", "Cari skrin"), "Ctrl+K"),
    (Act::Commands, "commands", ("Commands", "Arahan"), "Ctrl+Shift+P"),
    (Act::Menu, "menu", ("Show or hide the menu", "Tunjuk atau sembunyi menu"), "Ctrl+B"),
    (Act::Settings, "settings", ("Open Settings", "Buka Tetapan"), "Ctrl+Comma"),
    (Act::Refresh, "refresh", ("Refresh", "Muat semula"), "F5"),
];

/// Changed shortcuts only; an action that is not here has its default.
static CHANGED: Mutex<Vec<(Act, KeyboardShortcut)>> = Mutex::new(Vec::new());

fn changed() -> std::sync::MutexGuard<'static, Vec<(Act, KeyboardShortcut)>> {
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

fn default(act: Act) -> KeyboardShortcut {
    ACTIONS.iter().find(|a| a.0 == act).and_then(|a| read(a.3)).expect("every default reads")
}

pub fn get(act: Act) -> KeyboardShortcut {
    changed().iter().find(|c| c.0 == act).map_or_else(|| default(act), |c| c.1)
}

/// As shown to the person, for example "Ctrl+,".
pub fn text(act: Act) -> String {
    let k = get(act);
    let s = write(k);
    s.strip_suffix(k.logical_key.name()).map_or_else(|| s.clone(), |m| format!("{m}{}", k.logical_key.symbol_or_name()))
}

pub fn is_default(act: Act) -> bool {
    get(act) == default(act)
}

/// Back to the default, unless another action has taken those keys meanwhile.
pub fn reset(act: Act) -> Result<(), Refused> {
    set(act, default(act))
}

pub fn reset_all() {
    changed().clear();
}

/// Why a combination cannot be used.
#[derive(Debug, PartialEq)]
pub enum Refused {
    /// A plain letter would fire while typing.
    NeedsCtrl,
    /// Copy, paste, undo, select all and zoom keep their usual keys.
    Reserved,
    Taken(Act),
}

fn allowed(k: KeyboardShortcut) -> Result<(), Refused> {
    let m = k.modifiers;
    let ctrl = m.command || m.ctrl;
    let function_key = k.logical_key.name().strip_prefix('F').is_some_and(|n| n.parse::<u8>().is_ok());
    if !(ctrl || m.alt || function_key) {
        return Err(Refused::NeedsCtrl);
    }
    use Key::{Equals, Minus, Num0, Plus, A, C, V, X, Y, Z};
    if ctrl && !m.alt && matches!(k.logical_key, A | C | V | X | Y | Z | Plus | Minus | Equals | Num0) {
        return Err(Refused::Reserved);
    }
    Ok(())
}

pub fn set(act: Act, k: KeyboardShortcut) -> Result<(), Refused> {
    allowed(k)?;
    if let Some(other) = ACTIONS.iter().find(|a| a.0 != act && write(get(a.0)) == write(k)) {
        return Err(Refused::Taken(other.0));
    }
    changed().retain(|c| c.0 != act);
    if write(k) != write(default(act)) {
        changed().push((act, read(&write(k)).ok_or(Refused::Reserved)?));
    }
    Ok(())
}

/// The preferences line: "find:Ctrl+K;refresh:F6". Empty when everything is default.
pub fn save() -> String {
    changed().iter().filter_map(|(act, k)| ACTIONS.iter().find(|a| a.0 == *act).map(|a| format!("{}:{}", a.1, write(*k)))).collect::<Vec<_>>().join(";")
}

/// Applies a saved line; anything unreadable or clashing keeps its default.
pub fn load(line: &str) {
    reset_all();
    // all at once, so that two swapped shortcuts come back as they were
    for (name, combo) in line.split(';').filter_map(|p| p.split_once(':')) {
        if let (Some(a), Some(k)) = (ACTIONS.iter().find(|a| a.1 == name), read(combo)) {
            if allowed(k).is_ok() {
                changed().push((a.0, k));
            }
        }
    }
    let mut all: Vec<String> = ACTIONS.iter().map(|a| write(get(a.0))).collect();
    all.sort();
    if all.windows(2).any(|w| w[0] == w[1]) {
        reset_all();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // one test, because the shortcuts are shared by the whole process
    #[test]
    fn change_refuse_save_and_reset() {
        reset_all();
        assert_eq!(text(Act::Settings), "Ctrl+,");
        assert_eq!(set(Act::Find, read("J").unwrap()), Err(Refused::NeedsCtrl));
        assert_eq!(set(Act::Find, read("Ctrl+C").unwrap()), Err(Refused::Reserved));
        assert_eq!(set(Act::Find, read("Ctrl+B").unwrap()), Err(Refused::Taken(Act::Menu)));
        set(Act::Find, read("Ctrl+J").unwrap()).unwrap();
        set(Act::Refresh, read("Alt+Shift+R").unwrap()).unwrap();
        let line = save();
        reset_all();
        assert!(is_default(Act::Find));
        load(&line);
        assert_eq!((text(Act::Find), text(Act::Refresh)), ("Ctrl+J".to_string(), "Alt+Shift+R".to_string()));
        load("find:nonsense;what:Ctrl+L");
        assert!(is_default(Act::Find) && save().is_empty());
        load("find:Ctrl+B;menu:Ctrl+K");
        assert_eq!((text(Act::Find), text(Act::Menu)), ("Ctrl+B".to_string(), "Ctrl+K".to_string()), "a swap survives");
        assert_eq!(reset(Act::Find), Err(Refused::Taken(Act::Menu)));
        load("find:Ctrl+B");
        assert!(save().is_empty(), "a file with two actions on one key is not used");
        reset_all();
    }
}
