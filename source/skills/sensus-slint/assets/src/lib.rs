// SPDX-License-Identifier: GPL-3.0-only
//! What the app does. How it gets onto the screen is in shell.rs, files and threads are in unit.rs: neither needs a change.
#![no_std]
extern crate alloc;
use alloc::{format, string::String};
slint::include_modules!();
mod shell;
#[allow(dead_code)] mod unit;

pub struct AppHooks;
impl shell::Hooks for AppHooks {
    fn start(ui: &Main) {
        let s = ui.global::<State>();
        // check what comes back: an older version of the app may have saved it
        let text = |name| unit::load(name).and_then(|b| String::from_utf8(b).ok());
        if let Some(n) = text("taps").and_then(|t| t.parse().ok()).filter(|n| (0..=9999).contains(n)) { s.set_taps(n) }
        if let Some(t) = text("name") { s.set_name(t.into()) }
        s.on_save_taps(|n| unit::later("taps", format!("{n}").into_bytes()));
        s.on_save_name(|t| unit::later("name", t.as_bytes().to_vec()));
    }
}
