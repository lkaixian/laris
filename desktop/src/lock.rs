//! Lock after a quiet spell: a shared shop computer should not stay open on a customer list.
//! The screen hides and asks for the password again; the session itself stays signed in.
use crate::api::ApiError;
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::Duration;

/// Minutes of no mouse or keyboard before locking; 0 is never.
pub const CHOICES: [u32; 4] = [5, 15, 30, 0];

/// Fifteen unless the person chose otherwise.
static MINUTES: AtomicU32 = AtomicU32::new(15);

pub fn minutes() -> u32 {
    MINUTES.load(Ordering::Relaxed)
}

pub fn set(m: u32) {
    if CHOICES.contains(&m) {
        MINUTES.store(m, Ordering::Relaxed);
    }
}

/// As kept in the preferences file; an empty or odd value leaves the default.
pub fn load(s: &str) {
    if let Ok(m) = s.trim().parse() {
        set(m);
    }
}

pub fn save() -> String {
    minutes().to_string()
}

pub fn due(idle: Duration) -> bool {
    let m = minutes();
    m > 0 && idle >= Duration::from_secs(u64::from(m) * 60)
}

/// The server checks the password before it asks for a code or for which business, so these answers mean the password was right.
pub fn password_ok(e: &ApiError) -> bool {
    matches!(e.code.as_str(), "totp_required" | "email_code_required" | "app_approval_required" | "choose_business")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn locks_only_after_the_chosen_quiet_time() {
        set(15);
        assert!(!due(Duration::from_secs(14 * 60)) && due(Duration::from_secs(15 * 60)));
        set(0);
        assert!(!due(Duration::from_secs(99_999)), "never means never");
        load("7");
        assert_eq!(minutes(), 0, "an odd value is ignored");
        load("30");
        assert_eq!((minutes(), save()), (30, "30".to_string()));
        set(15);
    }

    #[test]
    fn a_wrong_password_does_not_unlock() {
        let e = |code: &str| ApiError { code: code.into(), ..ApiError::local("x") };
        assert!(password_ok(&e("totp_required")) && password_ok(&e("choose_business")));
        assert!(password_ok(&e("email_code_required")) && password_ok(&e("app_approval_required")));
        assert!(!password_ok(&e("bad_credentials")) && !password_ok(&e("")));
    }
}
