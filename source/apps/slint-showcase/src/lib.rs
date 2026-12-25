// SPDX-License-Identifier: GPL-3.0-only
//! The showcase's Slint side. It draws into a buffer of RGB565 pixels that host/host.cpp puts on the unit's screen.
//! Every function here is called on the host's GUI thread.
#![no_std]
extern crate alloc;
use alloc::{boxed::Box, format, rc::Rc, vec::Vec};
use core::{alloc::{GlobalAlloc, Layout}, cell::RefCell, time::Duration};
use slint::platform::{software_renderer::{MinimalSoftwareWindow, RepaintBufferType, Rgb565Pixel}, Platform, PointerEventButton, WindowAdapter, WindowEvent};
use slint::{LogicalPosition, Model, ModelRc, SharedString, VecModel};
slint::include_modules!();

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
struct App { window: Rc<MinimalSoftwareWindow>, ui: Main, speed: RefCell<Speed> }
struct Slot(RefCell<Option<Rc<App>>>);
unsafe impl Sync for Slot {} // one thread only, see above
static APP: Slot = Slot(RefCell::new(None));
fn app() -> Option<Rc<App>> { APP.0.borrow().clone() }

#[no_mangle] pub extern "C" fn app_start() {
    let window = MinimalSoftwareWindow::new(RepaintBufferType::ReusedBuffer);
    slint::platform::set_platform(Box::new(Unit { window: window.clone(), start: now() })).unwrap();
    let ui = Main::new().unwrap();
    window.dispatch_event(WindowEvent::ScaleFactorChanged { scale_factor: SCALE });
    ui.set_version(env!("CARGO_PKG_VERSION").into());
    let rows: Rc<VecModel<SharedString>> = Rc::new((1..=40).map(|i| format!("Row {i}").into()).collect::<Vec<_>>().into());
    ui.set_rows(ModelRc::from(rows.clone()));
    let next = core::cell::Cell::new(41);
    let r = rows.clone();
    ui.on_add_row(move || { r.insert(0, format!("Row {}, new", next.get()).into()); next.set(next.get() + 1) });
    ui.on_remove_row(move |i| if i >= 0 && (i as usize) < rows.row_count() { rows.remove(i as usize); });
    ui.on_open_full(|| unsafe { host_full_screen() });
    ui.show().unwrap();
    *APP.0.borrow_mut() = Some(Rc::new(App { window, ui, speed: Default::default() }));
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
    let (position, button) = (LogicalPosition::new(x as f32 / SCALE, y as f32 / SCALE), PointerEventButton::Left);
    match kind {
        1 => { a.window.dispatch_event(WindowEvent::PointerMoved { position }); a.window.dispatch_event(WindowEvent::PointerPressed { position, button }) }
        2 => a.window.dispatch_event(WindowEvent::PointerMoved { position }),
        0 => { a.window.dispatch_event(WindowEvent::PointerReleased { position, button }); a.window.dispatch_event(WindowEvent::PointerExited) }
        _ => a.window.dispatch_event(WindowEvent::PointerExited),
    }
}

/// Moves timers and animations on.
#[no_mangle] pub extern "C" fn app_tick() {
    slint::platform::update_timers_and_animations();
    let Some(a) = app() else { return };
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
        else if page == 4 {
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
