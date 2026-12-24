//! Puts the LARIS icon inside the Windows program, so shortcuts and the Apps list show it. With LARIS_PAYLOAD set to a finished
//! laris-desktop.exe this builds the setup file instead: that program packed inside, and the grey icon.
use std::{env, fs, io, path::Path};

fn main() {
    for f in ["icon.ico", "icon-setup.ico"] {
        println!("cargo:rerun-if-changed={f}");
    }
    println!("cargo:rerun-if-env-changed=LARIS_PAYLOAD");
    println!("cargo:rustc-check-cfg=cfg(payload)");
    let app = env::var("LARIS_PAYLOAD").ok().filter(|p| !p.is_empty());
    if let Some(app) = &app {
        println!("cargo:rerun-if-changed={app}");
        println!("cargo:rustc-cfg=payload");
        let out = fs::File::create(Path::new(&env::var("OUT_DIR").unwrap()).join("app.gz")).unwrap();
        let mut gz = flate2::write::GzEncoder::new(out, flate2::Compression::best());
        io::copy(&mut fs::File::open(app).expect("LARIS_PAYLOAD must be a file"), &mut gz).unwrap();
        gz.finish().unwrap();
    }
    #[cfg(windows)]
    {
        let (icon, name) = if app.is_some() { ("icon-setup.ico", "LARIS setup") } else { ("icon.ico", "LARIS") };
        if let Err(e) = winresource::WindowsResource::new().set_icon(icon).set("FileDescription", name).set("ProductName", "LARIS").compile() {
            println!("cargo:warning=no program icon: {e}");
        }
    }
}
