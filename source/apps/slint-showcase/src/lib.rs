// SPDX-License-Identifier: GPL-3.0-only
//! What the showcase does behind its pages. How it gets onto the screen is in shell.rs, files and threads in unit.rs.
#![no_std]
extern crate alloc;
use alloc::{format, rc::Rc, vec::Vec};
use core::cell::{Cell, RefCell};
use slint::{Model, ModelRc, SharedString, VecModel};
slint::include_modules!();
mod car;
mod http;
mod net;
mod shell;
mod unit;
use shell::{log, now};
use unit::News;

struct Slot(RefCell<Option<Rc<car::Follow>>>);
unsafe impl Sync for Slot {} // the GUI thread only
static FOLLOW: Slot = Slot(RefCell::new(None));

pub struct AppHooks;
impl shell::Hooks for AppHooks {
    fn start(ui: &Main) {
        let rows: Rc<VecModel<SharedString>> = Rc::new((1..=40).map(|i| format!("Row {i}").into()).collect::<Vec<_>>().into());
        ui.set_rows(ModelRc::from(rows.clone()));
        let next = Cell::new(41);
        let r = rows.clone();
        ui.on_add_row(move || { r.insert(0, format!("Row {}, new", next.get()).into()); next.set(next.get() + 1) });
        ui.on_remove_row(move |i| if i >= 0 && (i as usize) < rows.row_count() { rows.remove(i as usize); });
        text_and_work(ui);
        car(ui);
        *FOLLOW.0.borrow_mut() = Some(car::start(ui));
    }
    fn tick(ui: &Main) {
        show_position(&ui.global::<State>());
        if let Some(f) = &*FOLLOW.0.borrow() { car::tick(ui, f) }
    }
    fn hidden(ui: &Main) {
        ui.global::<State>().invoke_gps_stop();
        if let Some(f) = &*FOLLOW.0.borrow() { car::hidden(ui, f) }
    }
    fn placed(ui: &Main, x: i32, y: i32, w: u32, h: u32) { ui.set_place(format!("{w} x {h} at {x}, {y}").into()) }
    fn speed(ui: &Main, last: Option<shell::Second>) {
        let (speed, worst) = match last {
            None => ("measuring".into(), "measuring".into()),
            Some(_) if ui.global::<App>().get_page() != 6 => return,
            Some(s) => (format!("{} fps, {} ms each", s.frames, s.each).into(), format!("{} ms", s.worst).into()),
        };
        ui.set_speed(speed); ui.set_worst(worst);
    }
}

/// Counts the primes below `end` the slow way: something to do for a second thread.
fn primes(end: u32, line: &unit::Line) -> Option<u32> {
    let mut found = 1;
    for n in (3..end).step_by(2) {
        if n % 2048 == 1 { if line.stopped() { return None } line.progress((n as u64 * 100 / end as u64) as u32) }
        let (mut d, mut prime) = (3, true);
        while d * d <= n { if n % d == 0 { prime = false; break } d += 2 }
        found += prime as u32;
    }
    Some(found)
}

fn text_and_work(ui: &Main) {
    let s = ui.global::<State>();
    if let Some(t) = unit::load("note").and_then(|b| alloc::string::String::from_utf8(b).ok()) { s.set_note(t.into()) }
    s.on_save_note(|t| unit::later("note", t.as_bytes().to_vec()));

    let task: Rc<RefCell<Option<unit::Task>>> = Rc::default();
    let weak = ui.as_weak();
    s.on_work(move || {
        let Some(ui) = weak.upgrade() else { return };
        // the task stays here until its thread has ended: a second tap must not start another one beside it
        if let Some(t) = &*task.borrow() { t.stop(); ui.global::<State>().set_stopping(true); return }
        let (done, weak, start) = (task.clone(), weak.clone(), now());
        *task.borrow_mut() = unit::background(|line| primes(400_000, line), move |news| {
            let Some(ui) = weak.upgrade() else { return };
            let s = ui.global::<State>();
            match news {
                News::Progress(n) => s.set_work_done(n as f32 / 100.),
                News::Done(n) => {
                    done.borrow_mut().take();
                    let ms = now().wrapping_sub(start);
                    s.set_working(false);
                    s.set_stopping(false);
                    s.set_work_done(if n.is_some() { 1. } else { 0. });
                    s.set_work_result(match n { Some(n) => format!("{n} primes in {}.{} s", ms / 1000, ms / 100 % 10), None => "Stopped".into() }.into());
                    log(&format!("[ui] second thread: {n:?} after {ms} ms"));
                }
            }
        });
        let s = ui.global::<State>();
        s.set_working(task.borrow().is_some());
        s.set_work_result(if task.borrow().is_some() { "Counting primes" } else { "No thread" }.into());
    });
}

/// The Car page: goes online, or asks for the position, only when its buttons are pressed.
fn car(ui: &Main) {
    let sites: Rc<VecModel<Site>> = Rc::default();
    let s = ui.global::<State>();
    s.set_sites(ModelRc::from(sites.clone()));
    let weak = ui.as_weak();
    s.on_go_online(move || {
        let Some(ui) = weak.upgrade() else { return };
        if ui.global::<State>().get_online() { return }
        ui.global::<State>().set_online(true);
        sites.set_vec(net::SITES.iter().map(|t| Site { name: t.name.into(), result: "Waits for its turn".into(), ..Default::default() }).collect::<Vec<_>>());
        let (weak, sites) = (weak.clone(), sites.clone());
        net::test(move |i, step| {
            let Some(mut row) = sites.row_data(i) else { return };
            match step {
                net::Step::Doing(what) => row.result = what.into(),
                net::Step::Done { good, result, detail } => { row.state = if good { 1 } else { 2 }; row.result = result.into(); row.detail = detail.into() }
            }
            let last = row.state != 0 && i + 1 == sites.row_count();
            sites.set_row_data(i, row);
            if let (true, Some(ui)) = (last, weak.upgrade()) { ui.global::<State>().set_online(false) }
        });
    });
    let weak = ui.as_weak();
    s.on_gps_start(move || {
        let Some(ui) = weak.upgrade() else { return };
        let (s, ok) = (ui.global::<State>(), net::gps_on());
        s.set_gps(ok);
        s.set_position(if ok { "Waiting for the unit" } else { "This unit does not give it" }.into());
        s.set_positions(0);
    });
    let weak = ui.as_weak();
    s.on_gps_stop(move || {
        let Some(ui) = weak.upgrade() else { return };
        if ui.global::<State>().get_gps() { net::gps_off(); ui.global::<State>().set_gps(false) }
    });
}

fn show_position(s: &State) {
    if !s.get_gps() { return }
    let seen = s.get_positions();
    let Some((n, text)) = net::position(seen as u32) else { return };
    s.set_positions(n as i32);
    s.set_position(text.into());
}
