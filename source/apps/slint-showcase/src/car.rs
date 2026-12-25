// SPDX-License-Identifier: GPL-3.0-only
//! The unit's own settings: day or night, and the language; and whether the car drives. host/car/car.c does the calls. They are made only when the user asks, but for "like the
//! car", which goes on after a start, and that only once it has worked. Should the question end the app, `asking` still says so at the next start, and the switch goes off.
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

const EVERY: u32 = 10_000; // ms from one question to the next
const WELL: u32 = 5_000; // the app lives this long after the first one: it did no harm

#[derive(Clone, Copy, PartialEq)]
enum Trial { Before, Since(u32), Over }
pub struct Follow { asked: Cell<u32>, own: Cell<i32>, trial: Cell<Trial> }
impl Follow {
    /// The first question of this run is well past.
    fn over(&self) { if let Trial::Since(_) = self.trial.get() { self.trial.set(Trial::Over); unit::save("asking", b"0"); } }
}

pub fn start(ui: &Main) -> Rc<Follow> {
    let s = ui.global::<State>();
    let f = Rc::new(Follow { asked: Cell::new(now().wrapping_sub(60_000)), own: Cell::new(ui.global::<Look>().get_mode()), trial: Cell::new(Trial::Before) });
    // "1 0": on, and the user's own look is 0
    if let Some([on, b' ', own @ b'0'..=b'2']) = unit::load("follow").as_deref() { if *on == b'1' { f.own.set((own - b'0') as i32); s.set_follow(true) } }
    if unit::load("asking").as_deref() == Some(b"1") {
        log("[car] the app ended while it asked for the night setting: it does not ask again by itself");
        if s.get_follow() {
            s.set_follow(false);
            ui.global::<Look>().set_mode(f.own.get());
            unit::save("follow", format!("0 {}", f.own.get()).as_bytes());
        }
        s.set_follow_text("Turned off: the app ended while it asked the car".into());
        unit::save("asking", b"0");
    }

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
        if s.get_listening() { unlisten(&s) } else if unsafe { car_listen() } == 1 {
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

fn unlisten(s: &State) {
    unsafe { car_unlisten() }
    s.set_listening(false); s.set_restricted(false); s.set_drive_state(0); s.set_drive_text("Not asked for".into());
}

/// The app has left the screen. The unit may end it now, which must not look as if a question had.
pub fn hidden(ui: &Main, f: &Follow) {
    f.over();
    let s = ui.global::<State>();
    if s.get_listening() { unlisten(&s) }
}

/// On every beat while the app can be seen.
pub fn tick(ui: &Main, f: &Follow) {
    if let Trial::Since(t) = f.trial.get() { if now().wrapping_sub(t) >= WELL { f.over() } }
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

/// Now and then: night on the unit is Night here, day is Light.
fn follow(ui: &Main, f: &Follow) {
    let s = ui.global::<State>();
    if !s.get_follow() || now().wrapping_sub(f.asked.get()) < EVERY { return }
    f.asked.set(now());
    if f.trial.get() == Trial::Before {
        // on the disk before the question; without that a question that ends the app would do so at every start
        if !unit::save("asking", b"1") { s.set_follow(false); s.set_follow_text("The disk is full".into()); return }
        f.trial.set(Trial::Since(now()));
    }
    let n = unsafe { car_night() };
    if n < 0 { s.set_follow(false); s.set_follow_text("This unit does not tell".into()); return }
    let (l, mode) = (ui.global::<Look>(), if n == 1 { NIGHT } else { DAY });
    s.set_follow_text(if n == 1 { "The car says: night" } else { "The car says: day" }.into());
    if l.get_mode() != mode { l.set_mode(mode); l.invoke_show() }
}
