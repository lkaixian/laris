//! Puts the LARIS icon inside the Windows program, so shortcuts and the Apps list show it.
fn main() {
    println!("cargo:rerun-if-changed=icon.ico");
    #[cfg(windows)]
    if let Err(e) = winresource::WindowsResource::new().set_icon("icon.ico").compile() {
        println!("cargo:warning=no program icon: {e}");
    }
}
