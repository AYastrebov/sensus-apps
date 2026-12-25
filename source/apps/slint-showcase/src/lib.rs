// SPDX-License-Identifier: GPL-3.0-only
//! The showcase's Slint side. It draws into a buffer of RGB565 pixels that host/host.cpp puts on the unit's screen.
//! Every function here is called on the host's GUI thread.
#![no_std]
extern crate alloc;
use alloc::{boxed::Box, format, rc::Rc, vec::Vec};
use core::{alloc::{GlobalAlloc, Layout}, cell::{Cell, RefCell}, time::Duration};
use slint::platform::{software_renderer::{MinimalSoftwareWindow, RepaintBufferType, Rgb565Pixel}, Platform, PointerEventButton, WindowAdapter, WindowEvent};
use slint::{LogicalPosition, Model, ModelRc, SharedString, VecModel};
slint::include_modules!();
mod http;
mod net;
mod unit;
use unit::News;

const SCALE: f32 = 1.75; // as in build.rs

extern "C" {
    fn ihu_alloc(n: usize) -> *mut u8;
    fn ihu_free(p: *mut u8);
    #[link_name = "ihu_x_GetTickCount"] fn GetTickCount() -> u32;
    fn host_log(utf16: *const u16);
    fn host_full_screen();
    fn host_fail() -> !;
}

struct Heap;
unsafe impl GlobalAlloc for Heap {
    unsafe fn alloc(&self, l: Layout) -> *mut u8 {
        let a = l.align().max(8);
        let raw = ihu_alloc(l.size() + a);
        if raw.is_null() { return raw }
        let p = raw.add(a - raw as usize % a);
        *(p as *mut usize).sub(1) = raw as usize;
        p
    }
    unsafe fn dealloc(&self, p: *mut u8, _: Layout) { ihu_free(*(p as *mut usize).sub(1) as *mut u8) }
}
#[global_allocator] static HEAP: Heap = Heap;

fn log(s: &str) { let w: Vec<u16> = s.encode_utf16().chain([0]).collect(); unsafe { host_log(w.as_ptr()) } }
#[panic_handler] fn panic(i: &core::panic::PanicInfo) -> ! { log(&format!("[ui] {i}")); unsafe { host_fail() } }
fn now() -> u32 { unsafe { GetTickCount() } }

struct Unit { window: Rc<MinimalSoftwareWindow>, start: u32 }
impl Platform for Unit {
    fn create_window_adapter(&self) -> Result<Rc<dyn WindowAdapter>, slint::PlatformError> { Ok(self.window.clone()) }
    fn duration_since_start(&self) -> Duration { Duration::from_millis(now().wrapping_sub(self.start) as u64) }
}

#[derive(Default)]
struct Speed { since: u32, frames: u32, spent: u32, worst: u32, logged: u32, all: u32, all_spent: u32, all_worst: u32, page: i32, settled: bool }
struct App { window: Rc<MinimalSoftwareWindow>, ui: Main, speed: RefCell<Speed>, touch: Cell<Touch> }
/// A finger that rests is never quite still. Until it has gone this many pixels it has not moved: else a tap in a text selects some of it.
const STILL: i32 = 12;
#[derive(Clone, Copy, PartialEq)] enum Touch { None, Still(i32, i32), Moving }
struct Slot(RefCell<Option<Rc<App>>>);
unsafe impl Sync for Slot {} // one thread only, see above
static APP: Slot = Slot(RefCell::new(None));
fn app() -> Option<Rc<App>> { APP.0.borrow().clone() }

/// Takes the look of the last run, if the file holds one: three numbers, each within its range.
fn load_look(ui: &Main) {
    let Some(b) = unit::load("look").or_else(|| unit::read("settings.txt")) else { return }; // the file of 0.1.3
    let v: Vec<i32> = core::str::from_utf8(&b).unwrap_or("").split_whitespace().filter_map(|w| w.parse().ok()).collect();
    let l = ui.global::<Look>();
    if let [mode @ 0..=2, accent, corners @ 0..=2] = v[..] {
        if accent < 0 || accent as usize >= l.get_accents().row_count() { return }
        l.set_mode(mode); l.set_accent(accent); l.set_corners(corners);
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

fn text_and_work(ui: &Main, window: &Rc<MinimalSoftwareWindow>) {
    let w = window.clone();
    ui.global::<Keys>().on_press(move |text| {
        w.dispatch_event(WindowEvent::KeyPressed { text: text.clone() });
        w.dispatch_event(WindowEvent::KeyReleased { text });
    });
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

#[no_mangle] pub extern "C" fn app_start() {
    let window = MinimalSoftwareWindow::new(RepaintBufferType::ReusedBuffer);
    slint::platform::set_platform(Box::new(Unit { window: window.clone(), start: now() })).unwrap();
    let ui = Main::new().unwrap();
    window.dispatch_event(WindowEvent::ScaleFactorChanged { scale_factor: SCALE });
    ui.set_version(env!("CARGO_PKG_VERSION").into());
    let rows: Rc<VecModel<SharedString>> = Rc::new((1..=40).map(|i| format!("Row {i}").into()).collect::<Vec<_>>().into());
    ui.set_rows(ModelRc::from(rows.clone()));
    let next = Cell::new(41);
    let r = rows.clone();
    ui.on_add_row(move || { r.insert(0, format!("Row {}, new", next.get()).into()); next.set(next.get() + 1) });
    ui.on_remove_row(move |i| if i >= 0 && (i as usize) < rows.row_count() { rows.remove(i as usize); });
    ui.on_open_full(|| unsafe { host_full_screen() });
    load_look(&ui);
    // what Slint's own backends do with the accent colour of the desktop
    let w = window.clone();
    ui.global::<Look>().on_use_accent(move |c| i_slint_core::window::WindowInner::from_pub(w.window()).context().set_accent_color(c));
    ui.global::<Look>().invoke_show();
    let weak = ui.as_weak();
    ui.global::<Look>().on_changed_by_user(move || {
        let Some(ui) = weak.upgrade() else { return };
        let l = ui.global::<Look>();
        let s = format!("{} {} {}", l.get_mode(), l.get_accent(), l.get_corners());
        unit::later("look", s.into_bytes());
    });
    text_and_work(&ui, &window);
    car(&ui);
    ui.show().unwrap();
    window.dispatch_event(WindowEvent::WindowActiveChanged(true));
    *APP.0.borrow_mut() = Some(Rc::new(App { window, ui, speed: Default::default(), touch: Cell::new(Touch::None) }));
    log("[ui] ready");
}

/// The place the app has on the screen, in pixels. Its first `banner` lines get no touches.
#[no_mangle] pub extern "C" fn app_place(x: i32, y: i32, w: u32, h: u32, full: i32, banner: i32) {
    let Some(a) = app() else { return };
    a.ui.set_full(full != 0);
    a.ui.set_banner(banner as f32 / SCALE);
    a.ui.set_place(format!("{w} x {h} at {x}, {y}").into());
    a.window.set_size(slint::PhysicalSize::new(w, h));
    a.window.request_redraw();
}

/// kind: 0 released, 1 pressed, 2 moved, 3 taken away; x and y in pixels within the place.
#[no_mangle] pub extern "C" fn app_touch(kind: i32, x: i32, y: i32) {
    let Some(a) = app() else { return };
    match (kind, a.touch.get()) {
        (1, _) => a.touch.set(Touch::Still(x, y)),
        (2, Touch::Still(x0, y0)) if (x - x0).abs().max((y - y0).abs()) < STILL => return,
        (2, _) => a.touch.set(Touch::Moving),
        _ => {}
    }
    // a still finger is released where it was pressed
    let (x, y) = match a.touch.get() { Touch::Still(x0, y0) => (x0, y0), _ => (x, y) };
    if kind != 1 && kind != 2 { a.touch.set(Touch::None) }
    let (position, button) = (LogicalPosition::new(x as f32 / SCALE, y as f32 / SCALE), PointerEventButton::Left);
    match kind {
        1 => { a.window.dispatch_event(WindowEvent::PointerMoved { position }); a.window.dispatch_event(WindowEvent::PointerPressed { position, button }) }
        2 => a.window.dispatch_event(WindowEvent::PointerMoved { position }),
        0 => { a.window.dispatch_event(WindowEvent::PointerReleased { position, button }); a.window.dispatch_event(WindowEvent::PointerExited) }
        _ => a.window.dispatch_event(WindowEvent::PointerExited),
    }
}

/// Brings the news of second threads, also while the tile is closed.
#[no_mangle] pub extern "C" fn app_poll() { unit::poll() }
#[no_mangle] pub extern "C" fn app_hidden() {
    unit::flush();
    if let Some(a) = app() { a.ui.global::<State>().invoke_gps_stop() }
}

/// Moves timers and animations on.
#[no_mangle] pub extern "C" fn app_tick() {
    let Some(a) = app() else { return };
    // the keyboard moves the page, so it waits until the finger is off the screen
    let (keys, focused) = (a.ui.global::<Keys>(), a.ui.get_typing());
    if !focused || a.touch.get() == Touch::None { keys.set_open(focused) }
    slint::platform::update_timers_and_animations();
    show_position(&a.ui.global::<State>());
    let t = now();
    let mut s = a.speed.borrow_mut();
    let page = if a.ui.get_full() { a.ui.get_page() } else { -1 };
    if page != s.page {
        // measure each page by itself, and from its second second on: opening it draws everything once
        s.page = page; s.worst = 0; s.since = t; s.frames = 0; s.spent = 0; s.settled = false;
        a.ui.set_speed("measuring".into()); a.ui.set_worst("measuring".into());
    }
    if t.wrapping_sub(s.since) >= 1000 {
        if !s.settled { s.settled = true; s.worst = 0 }
        else if page == 5 {
            let each = if s.frames > 0 { s.spent / s.frames } else { 0 };
            a.ui.set_speed(format!("{} fps, {} ms each", s.frames, each).into());
            a.ui.set_worst(format!("{} ms", s.worst).into());
        }
        s.all += s.frames; s.all_spent += s.spent;
        s.since = t; s.frames = 0; s.spent = 0;
        if t.wrapping_sub(s.logged) >= 5000 {
            if s.all > 0 { log(&format!("[ui] page {}: {} frames in {} ms, drawing {} ms, slowest {} ms", page, s.all, t.wrapping_sub(s.logged), s.all_spent, s.all_worst)) }
            s.logged = t; s.all = 0; s.all_spent = 0; s.all_worst = 0;
        }
    }
}

/// Draws what changed. Returns 1 and the first and last+1 changed line if there was anything.
/// # Safety
/// buf holds stride * lines pixels, at least as many as the place needs.
#[no_mangle] pub unsafe extern "C" fn app_draw(buf: *mut Rgb565Pixel, stride: usize, lines: usize, from: *mut i32, to: *mut i32) -> i32 {
    let Some(a) = app() else { return 0 };
    let px = core::slice::from_raw_parts_mut(buf, stride * lines);
    let t = now();
    let mut changed = None;
    a.window.draw_if_needed(|r| {
        let region = r.render(px, stride);
        let (o, s) = (region.bounding_box_origin(), region.bounding_box_size());
        if s.width > 0 && s.height > 0 { changed = Some((o.y, o.y + s.height as i32)) }
    });
    let Some((y0, y1)) = changed else { return 0 };
    let mut s = a.speed.borrow_mut();
    let took = now().wrapping_sub(t);
    s.frames += 1; s.spent += took; s.worst = s.worst.max(took); s.all_worst = s.all_worst.max(took);
    *from = y0.max(0); *to = y1.min(lines as i32);
    1
}
