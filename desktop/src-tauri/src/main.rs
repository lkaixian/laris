// A native window onto the hosted LARIS. No commands are registered and the remote page gets no native access.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    tauri::Builder::default()
        .run(tauri::generate_context!())
        .expect("LARIS failed to start");
}
