// SPDX-License-Identifier: GPL-3.0-only
//! The unit's own settings: day or night, and the language; and whether the car drives. host/car/car.c does the calls. They are made only when the user asks, but for "like the
//! car", which goes on after a start, and that only once it has worked.
use crate::{shell::{log, now}, unit, Look, Main, State};
use alloc::{format, rc::Rc};
use core::cell::Cell;
use slint::ComponentHandle;

extern "C" {
    fn car_night() -> i32;
    fn car_language() -> i32;
    fn car_listen() -> i32;
    fn car_unlisten();
    fn car_driving(level: *mut i32) -> i32;
}
const GOOD: i32 = 1; // Status
const BAD: i32 = 2;
const SOON: i32 = 3;
const DAY: i32 = 1; // Look.mode
const NIGHT: i32 = 2;

pub struct Follow { asked: Cell<u32>, own: Cell<i32> }

pub fn start(ui: &Main) -> Rc<Follow> {
    let s = ui.global::<State>();
    let f = Rc::new(Follow { asked: Cell::new(now().wrapping_sub(60_000)), own: Cell::new(ui.global::<Look>().get_mode()) });
    // "1 0": on, and the user's own look is 0
    if let Some([on, b' ', own @ b'0'..=b'2']) = unit::load("follow").as_deref() { if *on == b'1' { f.own.set((own - b'0') as i32); s.set_follow(true) } }

    let (weak, g) = (ui.as_weak(), f.clone());
    s.on_follow_changed(move |on| {
        let Some(ui) = weak.upgrade() else { return };
        let (s, l) = (ui.global::<State>(), ui.global::<Look>());
        s.set_follow(on);
        if on {
            g.own.set(l.get_mode());
            g.asked.set(now().wrapping_sub(60_000));
            follow(&ui, &g);
            if !s.get_follow() { return } // the unit does not tell
        } else {
            s.set_follow_text("".into());
            l.set_mode(g.own.get());
            l.invoke_show();
            l.invoke_changed_by_user();
        }
        // only now that the unit has answered: were the question to end the app, it would at every start
        unit::later("follow", format!("{} {}", on as u8, g.own.get()).into_bytes());
    });

    let weak = ui.as_weak();
    s.on_listen(move || {
        let Some(ui) = weak.upgrade() else { return };
        let s = ui.global::<State>();
        if s.get_listening() {
            unsafe { car_unlisten() }
            s.set_listening(false); s.set_restricted(false); s.set_drive_state(0); s.set_drive_text("Not asked for".into());
        } else if unsafe { car_listen() } == 1 {
            s.set_listening(true); s.set_drive_state(0); s.set_drive_text("No message from the car yet".into());
        } else { s.set_drive_state(BAD); s.set_drive_text("This unit does not tell".into()) }
    });

    let weak = ui.as_weak();
    s.on_read_unit(move || {
        let Some(ui) = weak.upgrade() else { return };
        let s = ui.global::<State>();
        s.set_unit_night(match unsafe { car_night() } { -1 => "This unit does not tell".into(), 1 => "Night".into(), 0 => "Day".into(), n => format!("Number {n}").into() });
        s.set_unit_language(match unsafe { car_language() } { -1 => "This unit does not tell".into(), n => format!("Number {n}").into() });
    });
    f
}

/// On every beat while the app can be seen.
pub fn tick(ui: &Main, f: &Follow) {
    follow(ui, f);
    let s = ui.global::<State>();
    if !s.get_listening() { return }
    let mut level = 0;
    let state = unsafe { car_driving(&mut level) };
    if state < 0 { return }
    let text = format!("{} (speed level {level})", if state == 1 { "Restricted: the car drives" } else { "Free to use everything" });
    if s.get_drive_text() == text.as_str() { return }
    log(&format!("[car] {text}"));
    s.set_drive_state(if state == 1 { SOON } else { GOOD });
    s.set_restricted(state == 1);
    s.set_drive_text(text.into());
}

/// Every two seconds: night on the unit is Night here, day is Light.
fn follow(ui: &Main, f: &Follow) {
    let s = ui.global::<State>();
    if !s.get_follow() || now().wrapping_sub(f.asked.get()) < 2000 { return }
    f.asked.set(now());
    let n = unsafe { car_night() };
    if n < 0 { s.set_follow(false); s.set_follow_text("This unit does not tell".into()); return }
    let (l, mode) = (ui.global::<Look>(), if n == 1 { NIGHT } else { DAY });
    s.set_follow_text(if n == 1 { "The car says: night" } else { "The car says: day" }.into());
    if l.get_mode() != mode { l.set_mode(mode); l.invoke_show() }
}
