//! "Keep me signed in": the session token, never the password, in `signin.bin` next to the preferences.
//! On Windows the file is encrypted for this Windows user (DPAPI); on Linux only the owner can read it.
//! The server ends a session after its own time limit whatever is stored here.
use std::path::PathBuf;

#[derive(Clone, Debug, PartialEq)]
pub struct Saved {
    pub server: String,
    pub user: String,
    /// Empty once the session has ended: the name stays, to fill in the sign-in box.
    pub token: String,
}

fn file() -> Option<PathBuf> {
    // tests never read or write the real one
    if cfg!(test) {
        return None;
    }
    Some(crate::prefs_file()?.with_file_name("signin.bin"))
}

fn encode(all: &[Saved]) -> String {
    let clean = |s: &str| s.replace(['\t', '\n', '\r'], "");
    all.iter().map(|s| format!("{}\t{}\t{}\n", clean(&s.server), clean(&s.user), clean(&s.token))).collect()
}

fn decode(text: &str) -> Vec<Saved> {
    text.lines()
        .filter_map(|l| {
            let mut p = l.split('\t');
            Some(Saved { server: p.next()?.into(), user: p.next()?.into(), token: p.next()?.into() })
        })
        .collect()
}

/// Extra secret mixed into the encryption, so another program running as the same Windows user cannot
/// simply call CryptUnprotectData on the file: it has to know this too. It is in this program, so it
/// raises the effort, it does not make the file safe from someone who reads the program.
const ENTROPY: &[u8] = b"laris-desktop signin v1";

#[cfg(windows)]
fn crypt(data: &[u8], protect: bool, entropy: bool) -> Option<Vec<u8>> {
    use windows_sys::Win32::Foundation::LocalFree;
    use windows_sys::Win32::Security::Cryptography::{CryptProtectData, CryptUnprotectData, CRYPTPROTECT_UI_FORBIDDEN, CRYPT_INTEGER_BLOB};
    let input = CRYPT_INTEGER_BLOB { cbData: u32::try_from(data.len()).ok()?, pbData: data.as_ptr().cast_mut() };
    let extra = CRYPT_INTEGER_BLOB { cbData: ENTROPY.len() as u32, pbData: ENTROPY.as_ptr().cast_mut() };
    let extra: *const CRYPT_INTEGER_BLOB = if entropy { &extra } else { std::ptr::null() };
    let mut out = CRYPT_INTEGER_BLOB { cbData: 0, pbData: std::ptr::null_mut() };
    // SAFETY: `input` points at `data` for the length given and is only read; on success Windows allocates `out`,
    // which is copied and then freed exactly once.
    unsafe {
        let ok = if protect {
            CryptProtectData(&input, std::ptr::null(), extra, std::ptr::null(), std::ptr::null(), CRYPTPROTECT_UI_FORBIDDEN, &mut out)
        } else {
            CryptUnprotectData(&input, std::ptr::null_mut(), extra, std::ptr::null(), std::ptr::null(), CRYPTPROTECT_UI_FORBIDDEN, &mut out)
        };
        if ok == 0 {
            return None;
        }
        let copy = std::slice::from_raw_parts(out.pbData, out.cbData as usize).to_vec();
        LocalFree(out.pbData.cast());
        Some(copy)
    }
}

#[cfg(not(windows))]
fn crypt(data: &[u8], _protect: bool, _entropy: bool) -> Option<Vec<u8>> {
    Some(data.to_vec())
}

pub fn load() -> Vec<Saved> {
    // a file written by 0.2 has no extra secret: read it that way once, the next store adds it
    let read = || {
        let bytes = std::fs::read(file()?).ok()?;
        String::from_utf8(crypt(&bytes, false, true).or_else(|| crypt(&bytes, false, false))?).ok()
    };
    decode(&read().unwrap_or_default())
}

fn store(all: &[Saved]) {
    let Some(path) = file() else { return };
    if all.is_empty() {
        let _ = std::fs::remove_file(path);
        return;
    }
    let Some(bytes) = crypt(encode(all).as_bytes(), true, true) else { return };
    if let Some(dir) = path.parent() {
        let _ = std::fs::create_dir_all(dir);
    }
    let mut options = std::fs::OpenOptions::new();
    options.write(true).create(true).truncate(true);
    #[cfg(unix)]
    std::os::unix::fs::OpenOptionsExt::mode(&mut options, 0o600);
    // a failure only means signing in again next time
    let _ = options.open(path).and_then(|mut f| std::io::Write::write_all(&mut f, &bytes));
}

pub fn add(new: Saved) {
    let mut all = load();
    // one entry per sign-in name on a server
    all.retain(|s| !(s.server == new.server && s.user.eq_ignore_ascii_case(&new.user)));
    all.push(new);
    store(&all);
}

/// The person signed out: nothing about this session is kept.
pub fn forget(token: &str) {
    let mut all = load();
    all.retain(|s| s.token != token);
    store(&all);
}

/// The server ended the session: drop the token, keep the name.
pub fn ended(token: &str) {
    let mut all = load();
    all.iter_mut().filter(|s| s.token == token).for_each(|s| s.token.clear());
    store(&all);
}

pub fn clear() {
    store(&[]);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn saved_sign_ins_survive_encryption() {
        let all = vec![
            Saved { server: "https://x.test".into(), user: "aminah".into(), token: "tok-secret".into() },
            Saved { server: "https://x.test".into(), user: "bo\tb".into(), token: String::new() },
        ];
        let hidden = crypt(encode(&all).as_bytes(), true, true).unwrap();
        if cfg!(windows) {
            assert!(!hidden.windows(10).any(|w| w == b"tok-secret"), "the token is readable in the file");
            assert!(crypt(&hidden, false, false).is_none(), "Windows alone, without the extra secret, opened it");
            let old = crypt(b"x\ty\tz\n", true, false).unwrap();
            assert!(crypt(&old, false, true).is_none() && crypt(&old, false, false).is_some(), "a 0.2 file must still open");
        }
        let back = decode(&String::from_utf8(crypt(&hidden, false, true).unwrap()).unwrap());
        assert_eq!(back[0], all[0]);
        assert_eq!((back[1].user.as_str(), back[1].token.as_str()), ("bob", ""));
    }
}
