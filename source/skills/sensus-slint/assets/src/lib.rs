// SPDX-License-Identifier: GPL-3.0-only
//! The app's Slint side. It draws into a buffer of RGB565 pixels that host/host.cpp puts on the unit's screen.
//! Every function here is called on the host's GUI thread.
#![no_std]
extern crate alloc;
use alloc::{boxed::Box, format, rc::Rc, vec::Vec, string::String};
use core::{alloc::{GlobalAlloc, Layout}, cell::{Cell, RefCell}, time::Duration};
use slint::platform::{software_renderer::{MinimalSoftwareWindow, RepaintBufferType, Rgb565Pixel}, Platform, PointerEventButton, WindowAdapter, WindowEvent};
use slint::LogicalPosition;
slint::include_modules!();
#[allow(dead_code)] mod unit;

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
struct Speed { since: u32, frames: u32, spent: u32, worst: u32 }
struct App { window: Rc<MinimalSoftwareWindow>, ui: Main, speed: RefCell<Speed>, touch: Cell<Touch> }
/// A finger that rests is never quite still. Until it has gone this many pixels it has not moved: else a tap in a text selects some of it.
const STILL: i32 = 12;
#[derive(Clone, Copy, PartialEq)] enum Touch { None, Still(i32, i32), Moving }
struct Slot(RefCell<Option<Rc<App>>>);
unsafe impl Sync for Slot {} // one thread only, see above
static APP: Slot = Slot(RefCell::new(None));
fn app() -> Option<Rc<App>> { APP.0.borrow().clone() }

/// Check what comes back: it may be from an older version of the app.
fn load_state(ui: &Main) {
    let text = |name| unit::load(name).and_then(|b| String::from_utf8(b).ok());
    let s = ui.global::<State>();
    if let Some(n) = text("taps").and_then(|t| t.parse().ok()).filter(|n| (0..=9999).contains(n)) { s.set_taps(n) }
    if let Some(t) = text("name") { s.set_name(t.into()) }
}

#[no_mangle] pub extern "C" fn app_start() {
    let window = MinimalSoftwareWindow::new(RepaintBufferType::ReusedBuffer);
    slint::platform::set_platform(Box::new(Unit { window: window.clone(), start: now() })).unwrap();
    let ui = Main::new().unwrap();
    window.dispatch_event(WindowEvent::ScaleFactorChanged { scale_factor: SCALE });
    ui.set_version(env!("CARGO_PKG_VERSION").into());
    ui.on_open_full(|| unsafe { host_full_screen() });
    load_state(&ui);
    ui.global::<State>().on_save_taps(|n| unit::later("taps", format!("{n}").into_bytes()));
    ui.global::<State>().on_save_name(|t| unit::later("name", t.as_bytes().to_vec()));
    let w = window.clone();
    ui.global::<Keys>().on_press(move |text| {
        w.dispatch_event(WindowEvent::KeyPressed { text: text.clone() });
        w.dispatch_event(WindowEvent::KeyReleased { text });
    });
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
    log(&format!("[ui] {w} x {h} at {x}, {y}"));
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
#[no_mangle] pub extern "C" fn app_hidden() { unit::flush() }

/// Moves timers and animations on.
#[no_mangle] pub extern "C" fn app_tick() {
    let Some(a) = app() else { return };
    // the keyboard moves the page, so it waits until the finger is off the screen
    let (keys, focused) = (a.ui.global::<Keys>(), a.ui.get_typing());
    if !focused || a.touch.get() == Touch::None { keys.set_open(focused) }
    slint::platform::update_timers_and_animations();
    let t = now();
    let mut s = a.speed.borrow_mut();
    if t.wrapping_sub(s.since) >= 5000 {
        if s.frames > 0 { log(&format!("[ui] {} frames in {} ms, drawing {} ms, slowest {} ms", s.frames, t.wrapping_sub(s.since), s.spent, s.worst)) }
        *s = Speed { since: t, ..Default::default() };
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
    s.frames += 1; s.spent += took; s.worst = s.worst.max(took);
    *from = y0.max(0); *to = y1.min(lines as i32);
    1
}
