//! The REST client. Blocking ureq on a small pool of worker threads; nothing here writes to disk or logs.

use serde_json::Value;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{mpsc, Arc, Mutex};
use std::time::Duration;

pub const DEFAULT_SERVER: &str = "https://larisniaga.com";
/// Our address until 2026-12-26. Saved settings and sign-ins that still have it move to the new one by themselves: it is the same server.
const OLD_SERVER: &str = "https://laris.larmkx.com";
/// A response bigger than this is refused (exports are far smaller).
const MAX_BYTES: u64 = 64 * 1024 * 1024;

/// Normalise what the person typed. https is required except for this computer.
pub fn base_url(input: &str) -> Result<String, &'static str> {
    let url = checked(input)?;
    Ok(if url.eq_ignore_ascii_case(OLD_SERVER) { DEFAULT_SERVER.into() } else { url })
}

fn checked(input: &str) -> Result<String, &'static str> {
    let s = input.trim();
    let (scheme, host) = match s.split_once("://") {
        Some(x) => x,
        None => ("https", s),
    };
    let host = host.trim_end_matches('/');
    let scheme = scheme.to_ascii_lowercase();
    if scheme != "http" && scheme != "https" {
        return Err("scheme");
    }
    // No path, query or user info: "http://localhost@evil.example" must not pass as localhost.
    if host.is_empty() || host.contains(['/', '\\', '?', '#', '@']) || host.contains(char::is_whitespace) {
        return Err("address");
    }
    let name = match host.strip_prefix('[') {
        Some(v6) => v6.split_once(']').map(|x| x.0).ok_or("address")?,
        None => host.split(':').next().unwrap_or(""),
    };
    if name.is_empty() {
        return Err("address");
    }
    let local = name.eq_ignore_ascii_case("localhost") || name == "127.0.0.1" || name == "::1";
    if scheme == "http" && !local {
        return Err("https");
    }
    Ok(format!("{scheme}://{host}"))
}

pub fn encode(s: &str) -> String {
    let mut out = String::new();
    for b in s.bytes() {
        if b.is_ascii_alphanumeric() || b"-_.~".contains(&b) {
            out.push(b as char);
        } else {
            out.push_str(&format!("%{b:02X}"));
        }
    }
    out
}

#[derive(Debug, Clone, Default)]
pub struct ApiError {
    /// 0 = never reached the server.
    #[cfg_attr(not(test), allow(dead_code))]
    pub status: u16,
    pub code: String,
    pub message: String,
    pub request_id: String,
    /// The whole `error` object (choose_business carries `businesses`).
    pub extra: Value,
}

impl ApiError {
    pub fn local(message: impl Into<String>) -> Self {
        ApiError {
            code: "network".into(),
            message: message.into(),
            ..Default::default()
        }
    }

    /// What to put on screen: the message plus the server reference.
    pub fn text(&self) -> String {
        // sign-in and other one-line notices: say what to do, not just what failed
        if matches!(self.trouble(), Some(Trouble::Unreachable)) {
            return format!("{} {}", self.message, crate::i18n::t(("Check your internet connection and the server address, or try again in a minute: the server may be restarting.", "Semak sambungan internet dan alamat pelayan, atau cuba lagi sebentar lagi: pelayan mungkin sedang dimulakan semula.")));
        }
        if self.request_id.is_empty() {
            self.message.clone()
        } else {
            format!("{} (request_id: {})", self.message, self.request_id)
        }
    }
}

/// What is wrong when the problem is the service and not the request. Same words and rules as web/src/serverHealth.ts.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Trouble {
    /// The computer got no answer from LARIS: no network, the server is off, the address is wrong, or a proxy in front answered with its own 502 or 504.
    Unreachable,
    /// LARIS answered that it cannot work right now (503 with its own message, such as the database being down).
    Unavailable,
    /// LARIS answered with a 500: a fault of ours, with a reference to quote.
    ServerError,
}

impl ApiError {
    pub fn trouble(&self) -> Option<Trouble> {
        match self.status {
            0 if self.code == "network" || self.code == "timeout" => Some(Trouble::Unreachable),
            502 | 504 => Some(Trouble::Unreachable),
            503 if self.code.is_empty() || self.code == "http_error" => Some(Trouble::Unreachable), // a proxy's own page, not ours
            503 if self.code == "db_unavailable" => Some(Trouble::Unavailable),
            503 => None, // LARIS answers; one other service (Telegram, the AI) does not, and the message says which
            500..=599 => Some(Trouble::ServerError),
            _ => None,
        }
    }
}

/// Since when the server has not been answering (None = it is). Set by every request, read by the screen.
static DOWN: Mutex<Option<(std::time::Instant, Trouble)>> = Mutex::new(None);
static RETRY: AtomicBool = AtomicBool::new(false);

pub fn down() -> Option<(std::time::Instant, Trouble)> {
    *DOWN.lock().unwrap_or_else(|p| p.into_inner())
}

fn note(out: &Result<Reply, ApiError>) {
    let mut d = DOWN.lock().unwrap_or_else(|p| p.into_inner());
    match out.as_ref().err().and_then(ApiError::trouble) {
        Some(Trouble::ServerError) => {} // one failed request is not an outage; the server answered
        Some(t) => *d = Some((d.map_or_else(std::time::Instant::now, |x| x.0), t)),
        None => *d = None,
    }
}

pub fn mark_up() {
    *DOWN.lock().unwrap_or_else(|p| p.into_inner()) = None;
}

/// A "Try again" button anywhere asks the app to load the screen again.
pub fn ask_retry() {
    RETRY.store(true, Ordering::Relaxed);
}

pub fn take_retry() -> bool {
    RETRY.swap(false, Ordering::Relaxed)
}

/// The same reading of the error envelope as web/src/api.ts.
/// In a refusal it is beside the error's code, in the answer to the switch it stands alone.
fn device_key(body: &[u8]) -> Option<String> {
    let v: Value = serde_json::from_slice(body).ok()?;
    [&v["error"]["device_key"], &v["device_key"]].iter().find_map(|k| k.as_str()).filter(|k| !k.is_empty()).map(str::to_string)
}

pub fn parse_error(status: u16, header_id: Option<&str>, body: &[u8]) -> ApiError {
    let v: Value = serde_json::from_slice(body).unwrap_or(Value::Null);
    let er = v.get("error").cloned().unwrap_or(Value::Null);
    let s = |k: &str| er.get(k).and_then(Value::as_str).unwrap_or("");
    let request_id = if s("request_id").is_empty() { header_id.unwrap_or("") } else { s("request_id") };
    let mut message = if s("message").is_empty() {
        format!("Request failed ({status})")
    } else {
        s("message").to_string()
    };
    // 5xx: never show server internals; a 503 with its own message (database, vision) keeps it.
    if status >= 500 && !(status == 503 && !s("message").is_empty()) {
        message = format!("Server error ({status}).");
    }
    if status == 422 {
        if let Some(f) = er.get("fields").and_then(|f| f.get(0)) {
            if let Some(m) = f.get("message").and_then(Value::as_str) {
                let name = f.get("field").and_then(Value::as_str).unwrap_or("");
                message = if name.is_empty() { m.to_string() } else { format!("{name}: {m}") };
            }
        }
    }
    ApiError {
        status,
        code: s("code").to_string(),
        message,
        request_id: request_id.to_string(),
        extra: er,
    }
}

/// A 401 means sign in again, except when it is only a wrong two-step code typed while signed in.
fn ends_session(e: &ApiError) -> bool {
    e.status == 401 && !matches!(e.code.as_str(), "bad_code" | "totp_required" | "bad_credentials")
}

pub enum Body {
    None,
    Json(Value),
    /// (field, file name for a file part, bytes)
    Multipart(Vec<(String, Option<String>, Vec<u8>)>),
}

fn multipart(parts: &[(String, Option<String>, Vec<u8>)], boundary: &str) -> Vec<u8> {
    let clean = |s: &str| s.replace(['"', '\r', '\n'], "_");
    let mut out = Vec::new();
    for (name, file, bytes) in parts {
        out.extend_from_slice(format!("--{boundary}\r\nContent-Disposition: form-data; name=\"{}\"", clean(name)).as_bytes());
        if let Some(f) = file {
            let ext = f.rsplit('.').next().unwrap_or("").to_ascii_lowercase();
            let mime = match ext.as_str() {
                "csv" => "text/csv",
                "pdf" => "application/pdf",
                "png" => "image/png",
                "jpg" | "jpeg" => "image/jpeg",
                "webp" => "image/webp",
                _ => "application/octet-stream",
            };
            out.extend_from_slice(format!("; filename=\"{}\"\r\nContent-Type: {mime}", clean(f)).as_bytes());
        }
        out.extend_from_slice(b"\r\n\r\n");
        out.extend_from_slice(bytes);
        out.extend_from_slice(b"\r\n");
    }
    out.extend_from_slice(format!("--{boundary}--\r\n").as_bytes());
    out
}

pub struct Reply {
    pub bytes: Vec<u8>,
    /// From Content-Disposition, already reduced to a bare file name.
    pub filename: Option<String>,
}

impl Reply {
    pub fn json(&self) -> Value {
        serde_json::from_slice(&self.bytes).unwrap_or(Value::Null)
    }
}

pub fn disposition_name(header: &str) -> Option<String> {
    let rest = header.split("filename=").nth(1)?;
    let name = rest.split(';').next()?.trim().trim_matches('"');
    // never let the server choose a folder
    let name: String = name.chars().map(|c| if "\\/:*?\"<>|".contains(c) || c.is_control() { '_' } else { c }).collect();
    let name = name.trim_start_matches('.').to_string();
    (!name.is_empty()).then_some(name)
}

fn agent() -> ureq::Agent {
    let tls = ureq::tls::TlsConfig::builder()
        .provider(ureq::tls::TlsProvider::NativeTls)
        .root_certs(ureq::tls::RootCerts::PlatformVerifier)
        .build();
    ureq::Agent::config_builder()
        .tls_config(tls)
        .http_status_as_error(false)
        // an API never redirects; following one could carry a request somewhere else
        .max_redirects(0)
        .max_redirects_will_error(false)
        .timeout_global(Some(Duration::from_secs(130)))
        .user_agent(concat!("laris-desktop/", env!("CARGO_PKG_VERSION")))
        .build()
        .into()
}

#[derive(Clone)]
pub struct Client {
    pub base: String,
    /// The sign-in name, kept so the lock screen can ask for the password again.
    pub user: String,
    token: Option<Arc<str>>,
    agent: ureq::Agent,
    /// Set by any signed-in request that gets a 401; the app then returns to sign-in.
    pub expired: Arc<AtomicBool>,
}

impl Client {
    pub fn new(base: String) -> Self {
        Client {
            base,
            user: String::new(),
            token: None,
            agent: agent(),
            expired: Arc::new(AtomicBool::new(false)),
        }
    }

    pub fn base(&self) -> &str {
        &self.base
    }

    pub fn token(&self) -> Option<&str> {
        self.token.as_deref()
    }

    pub fn set_token(&mut self, token: &str) {
        self.token = Some(token.into());
    }

    /// `path` starts with /api/. With developer mode on, each request is noted in `log()`.
    pub fn call(&self, method: &str, path: &str, body: Body) -> Result<Reply, ApiError> {
        let start = std::time::Instant::now();
        let out = self.send(method, path, body);
        note(&out);
        if DEV_LOG.load(Ordering::Relaxed) {
            let status = match &out {
                Ok(_) => "ok".to_string(),
                Err(e) => e.code.clone(),
            };
            let mut q = LOG.lock().unwrap_or_else(|p| p.into_inner());
            if q.len() >= 200 {
                q.pop_front();
            }
            q.push_back(LogLine { method: method.to_string(), path: path.split('?').next().unwrap_or("").to_string(), status, ms: start.elapsed().as_millis() as u64 });
        }
        out
    }

    fn send(&self, method: &str, path: &str, body: Body) -> Result<Reply, ApiError> {
        let (ctype, bytes) = match body {
            Body::None => (None, None),
            Body::Json(v) => (Some("application/json".to_string()), Some(v.to_string().into_bytes())),
            Body::Multipart(parts) => {
                let nanos = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_nanos());
                let b = format!("laris{nanos:x}");
                (Some(format!("multipart/form-data; boundary={b}")), Some(multipart(&parts, &b)))
            }
        };
        let mut req = ureq::http::Request::builder().method(method).uri(format!("{}{path}", self.base));
        // emails to someone the server does not know yet (a sign-in code) follow the language of the app
        req = req.header("Accept-Language", crate::i18n::code());
        if let Some(t) = &self.token {
            req = req.header("Authorization", format!("Bearer {t}"));
        }
        // where a server with "only approved devices" asks which device this is; it answers with the key to keep
        let asks = path.starts_with("/api/login") || (method == "PUT" && path == "/api/settings/devices");
        if asks {
            req = req.header("X-Laris-Device", crate::remember::device(&self.base).as_deref().unwrap_or("new"));
        }
        if let Some(c) = ctype {
            req = req.header("Content-Type", c);
        }
        let bad = |_| ApiError::local("The request could not be built.");
        let sent = match bytes {
            Some(b) => self.agent.run(req.body(b).map_err(bad)?),
            None if method == "GET" || method == "DELETE" => self.agent.run(req.body(()).map_err(bad)?),
            None => self.agent.run(req.body(Vec::<u8>::new()).map_err(bad)?),
        };
        let mut res = sent.map_err(|e| match e {
            ureq::Error::Timeout(_) => ApiError::local("The server took too long to answer. Check your connection and try again."),
            _ => ApiError::local("Cannot reach the server."),
        })?;
        let status = res.status().as_u16();
        let header = |k: &str| res.headers().get(k).and_then(|v| v.to_str().ok()).map(str::to_string);
        let request_id = header("x-request-id");
        let filename = header("content-disposition").and_then(|h| disposition_name(&h));
        let bytes = res
            .body_mut()
            .with_config()
            .limit(MAX_BYTES)
            .read_to_vec()
            .map_err(|_| ApiError::local("The answer from the server could not be read."))?;
        if let Some(key) = asks.then(|| device_key(&bytes)).flatten() {
            crate::remember::keep_device(&self.base, &key);
        }
        if (200..300).contains(&status) {
            return Ok(Reply { bytes, filename });
        }
        let error = parse_error(status, request_id.as_deref(), &bytes);
        if self.token.is_some() && ends_session(&error) {
            self.expired.store(true, Ordering::Relaxed);
        }
        Err(error)
    }
}

type Job = Box<dyn FnOnce() + Send>;

/// Requests wait in a line for one of a few worker threads, instead of each starting a thread of its own:
/// clicking quickly through screens cannot pile up threads (each holds its own stack) or flood the server.
const WORKERS: usize = 8;

fn run(job: Job) {
    static POOL: std::sync::OnceLock<mpsc::Sender<Job>> = std::sync::OnceLock::new();
    let tx = POOL.get_or_init(|| {
        let (tx, rx) = mpsc::channel::<Job>();
        let rx = Arc::new(std::sync::Mutex::new(rx));
        for _ in 0..WORKERS {
            let rx = rx.clone();
            std::thread::spawn(move || loop {
                // the lock is held only while waiting for the next job, never while running one
                let next = rx.lock().unwrap_or_else(|p| p.into_inner()).recv();
                match next {
                    Ok(job) => job(),
                    Err(_) => break,
                }
            });
        }
        tx
    });
    let _ = tx.send(job);
}

/// One piece of work on a worker thread. Dropping it drops the receiver, so a late answer is ignored.
pub struct Load<T> {
    rx: Option<mpsc::Receiver<Result<T, ApiError>>>,
    pub val: Option<Result<T, ApiError>>,
}

impl<T> Default for Load<T> {
    fn default() -> Self {
        Load { rx: None, val: None }
    }
}

impl<T: Send + 'static> Load<T> {
    pub fn start(ctx: &eframe::egui::Context, f: impl FnOnce() -> Result<T, ApiError> + Send + 'static) -> Self {
        let (tx, rx) = mpsc::channel();
        let ctx = ctx.clone();
        run(Box::new(move || {
            let _ = tx.send(f());
            ctx.request_repaint();
        }));
        Load { rx: Some(rx), val: None }
    }

    #[cfg(test)]
    pub fn done(val: Result<T, ApiError>) -> Self {
        Load { rx: None, val: Some(val) }
    }

    /// True once, when the answer arrives.
    pub fn poll(&mut self) -> bool {
        let Some(rx) = &self.rx else { return false };
        match rx.try_recv() {
            Ok(v) => self.val = Some(v),
            Err(mpsc::TryRecvError::Empty) => return false,
            Err(mpsc::TryRecvError::Disconnected) => self.val = Some(Err(ApiError::local("The request failed."))),
        }
        self.rx = None;
        true
    }

    pub fn busy(&self) -> bool {
        self.rx.is_some()
    }

    pub fn ok(&self) -> Option<&T> {
        self.val.as_ref()?.as_ref().ok()
    }
}

/// GET returning JSON.
pub fn get(ctx: &eframe::egui::Context, client: &Client, path: String) -> Load<Value> {
    let c = client.clone();
    Load::start(ctx, move || c.call("GET", &path, Body::None).map(|r| r.json()))
}

#[cfg(test)]
mod tests {
    /// Goes out to the internet, so by hand: cargo test bad_tls -- --ignored
    /// The app must refuse a server that cannot prove who it is. badssl.com exists for this test; nothing about anyone is sent.
    #[test]
    #[ignore]
    fn bad_tls() {
        use super::*;
        for bad in ["expired", "wrong.host", "self-signed", "untrusted-root", "tls-v1-0:1010", "tls-v1-1:1011", "rc4"] {
            let (name, port) = bad.split_once(':').unwrap_or((bad, "443"));
            let url = format!("https://{name}.badssl.com:{port}/");
            assert!(agent().get(&url).call().is_err(), "{url} was accepted");
        }
        assert!(agent().get("https://sha256.badssl.com/").call().is_ok());
    }
    #[test]
    fn service_trouble_is_told_apart_from_a_refused_request() {
        use super::*;
        let e = |status: u16, code: &str| ApiError { status, code: code.into(), ..Default::default() };
        assert_eq!(ApiError::local("x").trouble(), Some(Trouble::Unreachable));
        assert_eq!(e(502, "").trouble(), Some(Trouble::Unreachable));
        assert_eq!(e(503, "").trouble(), Some(Trouble::Unreachable), "a proxy's own page");
        assert_eq!(e(503, "db_unavailable").trouble(), Some(Trouble::Unavailable));
        assert_eq!(e(503, "telegram_unreachable").trouble(), None);
        assert_eq!(e(500, "internal").trouble(), Some(Trouble::ServerError));
        assert_eq!(e(401, "unauthorized").trouble(), None);
        assert_eq!(e(422, "invalid").trouble(), None);
        assert!(ApiError::local("Cannot reach the server.").text().contains("internet"));
    }

    use super::*;

    #[test]
    fn requests_share_a_few_workers() {
        use std::sync::atomic::{AtomicUsize, Ordering::SeqCst};
        static NOW: AtomicUsize = AtomicUsize::new(0);
        static MOST: AtomicUsize = AtomicUsize::new(0);
        let (tx, rx) = mpsc::channel();
        for _ in 0..40 {
            let tx = tx.clone();
            run(Box::new(move || {
                let n = NOW.fetch_add(1, SeqCst) + 1;
                MOST.fetch_max(n, SeqCst);
                std::thread::sleep(Duration::from_millis(5));
                NOW.fetch_sub(1, SeqCst);
                let _ = tx.send(());
            }));
        }
        for _ in 0..40 {
            rx.recv_timeout(Duration::from_secs(10)).expect("a request never ran");
        }
        assert!(MOST.load(SeqCst) <= WORKERS, "more than {WORKERS} at once");
    }

    #[test]
    fn server_url() {
        assert_eq!(base_url(" https://larisniaga.com/ ").unwrap(), "https://larisniaga.com");
        assert_eq!(base_url("https://LARIS.larmkx.com/").unwrap(), DEFAULT_SERVER);
        assert_eq!(base_url("laris.larmkx.com").unwrap(), DEFAULT_SERVER);
        assert_eq!(base_url("laris.example.my:8443").unwrap(), "https://laris.example.my:8443");
        for ok in ["http://localhost:8000", "http://127.0.0.1", "http://[::1]:5000"] {
            assert_eq!(base_url(ok).unwrap(), ok);
        }
        for bad in [
            "http://larisniaga.com",
            "http://localhost.evil.com",
            "http://localhost@evil.com",
            "http://127.0.0.1.evil.com",
            "https://a.com/path",
            "https://a.com?x=1",
            "ftp://a.com",
            "https://",
            "",
            "https://a b",
        ] {
            assert!(base_url(bad).is_err(), "{bad}");
        }
    }

    #[test]
    fn errors() {
        let e = parse_error(409, Some("hdr"), br#"{"error":{"code":"conflict","message":"Nope","request_id":"abc"}}"#);
        assert_eq!((e.code.as_str(), e.text().as_str()), ("conflict", "Nope (request_id: abc)"));
        let e = parse_error(500, Some("hdr-1"), br#"{"error":{"code":"internal","message":"Traceback secret"}}"#);
        assert_eq!(e.text(), "Server error (500). (request_id: hdr-1)");
        let e = parse_error(503, None, br#"{"error":{"code":"db_unavailable","message":"Database down"}}"#);
        assert_eq!(e.message, "Database down");
        let e = parse_error(422, None, br#"{"error":{"message":"x","fields":[{"field":"qty","message":"too small"}]}}"#);
        assert_eq!(e.message, "qty: too small");
        assert_eq!(parse_error(404, None, b"<html>").message, "Request failed (404)");
        assert!(ends_session(&parse_error(401, None, br#"{"error":{"code":"bad_token"}}"#)));
        assert!(!ends_session(&parse_error(401, None, br#"{"error":{"code":"bad_code"}}"#)));
        assert!(!ends_session(&parse_error(403, None, b"")));
    }

    #[test]
    fn names_and_encoding() {
        assert_eq!(disposition_name(r#"attachment; filename="QT-1.pdf""#).unwrap(), "QT-1.pdf");
        assert_eq!(disposition_name(r#"attachment; filename="..\..\x.exe""#).unwrap(), "_.._x.exe");
        assert_eq!(encode("a b&c=1/é"), "a%20b%26c%3D1%2F%C3%A9");
        let m = multipart(&[("f".into(), Some("a\".csv".into()), b"1".to_vec())], "B");
        assert_eq!(
            m,
            b"--B\r\nContent-Disposition: form-data; name=\"f\"; filename=\"a_.csv\"\r\nContent-Type: text/csv\r\n\r\n1\r\n--B--\r\n"
        );
    }
}

// ---------------------------------------------------------------- developer request log (method, path and outcome only: no bodies, no tokens)

pub static DEV_LOG: AtomicBool = AtomicBool::new(false);
static LOG: std::sync::Mutex<std::collections::VecDeque<LogLine>> = std::sync::Mutex::new(std::collections::VecDeque::new());

#[derive(Clone)]
pub struct LogLine {
    pub method: String,
    pub path: String,
    pub status: String,
    pub ms: u64,
}

pub fn log() -> Vec<LogLine> {
    LOG.lock().unwrap_or_else(|p| p.into_inner()).iter().rev().cloned().collect()
}

pub fn clear_log() {
    LOG.lock().unwrap_or_else(|p| p.into_inner()).clear();
}
