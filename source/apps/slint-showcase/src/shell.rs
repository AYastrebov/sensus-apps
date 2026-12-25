// SPDX-License-Identifier: GPL-3.0-only
//! Between host/host.cpp and the app: it draws `Main` into the buffer of RGB565 pixels that the host puts on the screen, brings
//! touches and keys, moves time on, keeps the look, logs the speed, and tells the simulator in words what is on the screen.
//! The same file in every app: what an app does by itself is in lib.rs. The host calls every function here on its GUI thread.
use alloc::{boxed::Box, format, rc::Rc, string::String, vec::Vec};
use core::{alloc::{GlobalAlloc, Layout}, cell::{Cell, RefCell}, sync::atomic::{AtomicBool, Ordering::Relaxed}, time::Duration};
use i_slint_core::{item_tree::{ItemRc, ItemTreeRc}, items, layout::Orientation, lengths::{LogicalPoint, LogicalRect}, window::{PopupWindowLocation, WindowInner}};
use slint::platform::{software_renderer::{MinimalSoftwareWindow, RepaintBufferType, Rgb565Pixel}, Platform, PointerEventButton, WindowAdapter, WindowEvent};
use slint::{ComponentHandle, LogicalPosition, Model};
use crate::{unit, App, Keys, Look, Main};

/// What an app may do besides starting. All of it runs on the GUI thread.
pub trait Hooks {
    /// Once, before the first picture: bring back what was saved, and connect the callbacks.
    fn start(ui: &Main);
    /// About fifty times a second while the app can be seen. Most apps do not need it.
    fn tick(_: &Main) {}
    /// The app has left the screen. What `unit::later` holds is saved by then.
    fn hidden(_: &Main) {}
    /// The place on the screen has changed, in pixels.
    fn placed(_: &Main, _x: i32, _y: i32, _w: u32, _h: u32) {}
    /// The speed of drawing over the last second; None when another page has come up and measuring starts anew.
    fn speed(_: &Main, _: Option<Second>) {}
}
/// Milliseconds, but for `frames`.
#[allow(dead_code)]
pub struct Second { pub frames: u32, pub each: u32, pub worst: u32 }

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

/// A line in the log, which goes to a USB stick. Testers pass their logs on: nothing private in here.
pub fn log(s: &str) { let w: Vec<u16> = s.encode_utf16().chain([0]).collect(); unsafe { host_log(w.as_ptr()) } }
static FAILED: AtomicBool = AtomicBool::new(false);
/// Writing down what happened takes memory. When there is none left, that fails too: then only a text that is there already.
#[panic_handler] fn panic(i: &core::panic::PanicInfo) -> ! {
    if FAILED.swap(true, Relaxed) {
        const TEXT: &[u8] = b"[ui] out of memory, or failed twice\0";
        const WIDE: [u16; TEXT.len()] = { let (mut w, mut i) = ([0; TEXT.len()], 0); while i < w.len() { w[i] = TEXT[i] as u16; i += 1 } w };
        unsafe { host_log(WIDE.as_ptr()); host_fail() }
    }
    log(&format!("[ui] {i}"));
    unsafe { host_fail() }
}
/// Milliseconds since the unit started; compare with `wrapping_sub`.
pub fn now() -> u32 { unsafe { GetTickCount() } }

struct Unit { window: Rc<MinimalSoftwareWindow>, start: u32 }
impl Platform for Unit {
    fn create_window_adapter(&self) -> Result<Rc<dyn WindowAdapter>, slint::PlatformError> { Ok(self.window.clone()) }
    fn duration_since_start(&self) -> Duration { Duration::from_millis(now().wrapping_sub(self.start) as u64) }
}

#[derive(Default)]
struct Speed { since: u32, frames: u32, spent: u32, worst: u32, logged: u32, all: u32, all_spent: u32, all_worst: u32, page: i32, settled: bool }
struct Shell { window: Rc<MinimalSoftwareWindow>, ui: Main, speed: RefCell<Speed>, touch: Cell<Touch> }
/// A finger that rests is never quite still. Until it has gone this many pixels it has not moved: else a tap in a text selects some of it.
const STILL: i32 = 12;
#[derive(Clone, Copy, PartialEq)] enum Touch { None, Still(i32, i32), Moving }
struct Slot(RefCell<Option<Rc<Shell>>>);
unsafe impl Sync for Slot {} // one thread only, see above
static SHELL: Slot = Slot(RefCell::new(None));
fn shell() -> Option<Rc<Shell>> { SHELL.0.borrow().clone() }

/// Keeps the look: three numbers, each within its range.
fn look(ui: &Main, window: &Rc<MinimalSoftwareWindow>) {
    let l = ui.global::<Look>();
    let old = unit::load("look").or_else(|| unit::read("settings.txt")).unwrap_or_default(); // the second: Slint Showcase 0.1.3
    let v: Vec<i32> = core::str::from_utf8(&old).unwrap_or("").split_whitespace().filter_map(|w| w.parse().ok()).collect();
    if let [mode @ 0..=2, accent, corners @ 0..=2] = v[..] {
        if accent >= 0 && (accent as usize) < l.get_accents().row_count() { l.set_mode(mode); l.set_accent(accent); l.set_corners(corners) }
    }
    // what Slint's own backends do with the accent colour of the desktop
    let w = window.clone();
    l.on_use_accent(move |c| WindowInner::from_pub(w.window()).context().set_accent_color(c));
    l.invoke_show();
    let weak = ui.as_weak();
    l.on_changed_by_user(move || {
        let Some(ui) = weak.upgrade() else { return };
        let l = ui.global::<Look>();
        unit::later("look", format!("{} {} {}", if l.get_own() < 0 { l.get_mode() } else { l.get_own() }, l.get_accent(), l.get_corners()).into_bytes());
    });
}

#[no_mangle] pub extern "C" fn app_start() {
    let window = MinimalSoftwareWindow::new(RepaintBufferType::ReusedBuffer);
    slint::platform::set_platform(Box::new(Unit { window: window.clone(), start: now() })).unwrap();
    let ui = Main::new().unwrap();
    window.dispatch_event(WindowEvent::ScaleFactorChanged { scale_factor: SCALE });
    ui.global::<App>().set_version(env!("CARGO_PKG_VERSION").into());
    ui.global::<App>().on_open_full(|| unsafe { host_full_screen() });
    let w = window.clone();
    ui.global::<Keys>().on_press(move |text| {
        w.dispatch_event(WindowEvent::KeyPressed { text: text.clone() });
        w.dispatch_event(WindowEvent::KeyReleased { text });
    });
    look(&ui, &window);
    <crate::AppHooks as Hooks>::start(&ui);
    ui.show().unwrap();
    window.dispatch_event(WindowEvent::WindowActiveChanged(true));
    *SHELL.0.borrow_mut() = Some(Rc::new(Shell { window, ui, speed: Default::default(), touch: Cell::new(Touch::None) }));
    log("[ui] ready");
}

/// The place the app has on the screen, in pixels. Its first `banner` lines get no touches.
#[no_mangle] pub extern "C" fn app_place(x: i32, y: i32, w: u32, h: u32, full: i32, banner: i32) {
    let Some(a) = shell() else { return };
    a.ui.global::<App>().set_full(full != 0);
    a.ui.global::<App>().set_banner(banner as f32 / SCALE);
    <crate::AppHooks as Hooks>::placed(&a.ui, x, y, w, h);
    log(&format!("[ui] {w} x {h} at {x}, {y}"));
    a.window.set_size(slint::PhysicalSize::new(w, h));
    a.window.request_redraw();
}

/// kind: 0 released, 1 pressed, 2 moved, 3 taken away, 9 the simulator asks what is on the screen; x and y in pixels within the place.
#[no_mangle] pub extern "C" fn app_touch(kind: i32, x: i32, y: i32) {
    let Some(a) = shell() else { return };
    if kind == 9 { return see(&a.window) }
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
    if let Some(a) = shell() { <crate::AppHooks as Hooks>::hidden(&a.ui) }
    unit::flush(); // last: the app may have put something aside just now
}

/// Moves timers and animations on.
#[no_mangle] pub extern "C" fn app_tick() {
    let Some(a) = shell() else { return };
    // the keyboard moves the page, so it waits until the finger is off the screen
    let (keys, focused) = (a.ui.global::<Keys>(), WindowInner::from_pub(a.window.window()).text_input_focused());
    if !focused || a.touch.get() == Touch::None { keys.set_open(focused) }
    slint::platform::update_timers_and_animations();
    <crate::AppHooks as Hooks>::tick(&a.ui);
    let t = now();
    let mut s = a.speed.borrow_mut();
    let page = { let p = a.ui.global::<App>(); if p.get_full() { p.get_page() } else { -1 } };
    if page != s.page {
        // measure each page by itself, and from its second second on: opening it draws everything once
        s.page = page; s.worst = 0; s.since = t; s.frames = 0; s.spent = 0; s.settled = false;
        <crate::AppHooks as Hooks>::speed(&a.ui, None);
    }
    if t.wrapping_sub(s.since) >= 1000 {
        if !s.settled { s.settled = true; s.worst = 0 }
        else { <crate::AppHooks as Hooks>::speed(&a.ui, Some(Second { frames: s.frames, each: s.spent.checked_div(s.frames).unwrap_or(0), worst: s.worst })) }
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
    let Some(a) = shell() else { return 0 };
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

/* ---- what is on the screen, in words: sim/ihu_look.py reads it ---- */

/// One line for each text, each place that takes touches, and each component of the kit with a `Tag`:
/// number|number of the touch area it is in|kind|x|y|w|h|the part in sight: x|y|w|h|marks|size of the letters|width and height the text needs|name|value
/// In pixels of the app's place. Marks: d disabled, c on or chosen, s in something that scrolls, w wraps, e may end in dots, p in a pop-up.
struct Eye { adapter: Rc<dyn WindowAdapter>, next: u32, popup: bool }
#[derive(Default)] struct Seen { kind: String, letters: f32, needs: (f32, f32), name: String, value: String }
fn see(window: &Rc<MinimalSoftwareWindow>) {
    let inner = WindowInner::from_pub(window.window());
    let size = window.size().to_logical(SCALE);
    let all = LogicalRect::new(LogicalPoint::default(), [size.width, size.height].into());
    let mut eye = Eye { adapter: window.clone(), next: 0, popup: false };
    log("[see] begin");
    if let Some(tree) = inner.try_component() { eye.tree(&tree, all) }
    let popups: Vec<ItemTreeRc> = inner.active_popups().iter().filter(|p| matches!(p.location, PopupWindowLocation::ChildWindow(_))).map(|p| p.component.clone()).collect();
    eye.popup = true;
    for tree in &popups { eye.tree(tree, all) }
    log("[see] end");
}
impl Eye {
    fn tree(&mut self, tree: &ItemTreeRc, seen: LogicalRect) {
        i_slint_core::item_tree::ensure_item_tree_instantiated(tree);
        self.item(&ItemRc::new_root(tree.clone()), 0, seen, false)
    }
    fn item(&mut self, item: &ItemRc, within: u32, seen: LogicalRect, scrolls: bool) {
        let g = item.geometry();
        let mut r = LogicalRect::new(item.map_to_native_window(g.origin), g.size);
        let mut marks = String::new();
        if self.popup { marks.push('p') }
        if scrolls { marks.push('s') }
        let mut thing = None;
        if let Some(t) = item.downcast::<items::TouchArea>() {
            if !t.as_pin_ref().enabled() { marks.push('d') }
            thing = Some(Seen { kind: "touch".into(), ..Default::default() });
        } else if let Some(t) = item.downcast::<items::SimpleText>() {
            let t = t.as_pin_ref();
            thing = Some(Seen { kind: "text".into(), letters: t.font_size().get(), needs: self.needs(item, false, r), name: t.text().as_str().into(), ..Default::default() });
        } else if let Some(t) = item.downcast::<items::ComplexText>() {
            let t = t.as_pin_ref();
            let wraps = t.wrap() != items::TextWrap::NoWrap;
            if wraps { marks.push('w') }
            if t.overflow() == items::TextOverflow::Elide { marks.push('e') }
            thing = Some(Seen { kind: "text".into(), letters: t.font_size().get(), needs: self.needs(item, wraps, r), name: t.text().as_str().into(), ..Default::default() });
        }
        if item.downcast::<items::Flickable>().is_some() {
            thing = Some(Seen { kind: "scroll".into(), ..Default::default() });
        }
        let mut id = within;
        if let Some(mut t) = thing {
            if let Some(tag) = String::from(t.name.as_str()).strip_prefix("@tag ") {
                let mut part = tag.rsplitn(4, '|'); // the texts may hold a | themselves
                let mut size = || part.next().and_then(|n| n.parse::<f32>().ok()).unwrap_or(0.);
                (r.size.height, r.size.width) = (size(), size());
                marks.push_str(part.next().unwrap_or(""));
                let mut part = part.next().unwrap_or("").splitn(3, '|');
                let mut next = || String::from(part.next().unwrap_or(""));
                t = Seen { kind: next(), name: next(), value: next(), ..Default::default() };
            }
            let sight = r.intersection(&seen).unwrap_or_default();
            self.next += 1;
            id = self.next;
            let px = |v: f32| (v * SCALE + 0.5) as i32;
            let short = |s: String| -> String { s.chars().map(|c| if c == '|' || c < ' ' { ' ' } else { c }).take(160).collect() };
            log(&format!("[see] {id}|{within}|{}|{}|{}|{}|{}|{}|{}|{}|{}|{marks}|{}|{}|{}|{}|{}", t.kind, px(r.origin.x), px(r.origin.y), px(r.size.width), px(r.size.height),
                px(sight.origin.x), px(sight.origin.y), px(sight.size.width), px(sight.size.height), px(t.letters), px(t.needs.0), px(t.needs.1), short(t.name), short(t.value)));
        }
        let scrolls = scrolls || item.downcast::<items::Flickable>().is_some();
        let seen = if item.borrow().as_ref().clips_children() { r.intersection(&seen).unwrap_or_default() } else { seen };
        let mut child = item.first_child();
        while let Some(c) = child { self.item(&c, id, seen, scrolls); child = c.next_sibling() }
    }
    fn needs(&self, item: &ItemRc, wraps: bool, r: LogicalRect) -> (f32, f32) {
        let ask = |o, across| item.borrow().as_ref().layout_info(o, across, &self.adapter, item);
        let (w, h) = (ask(Orientation::Horizontal, -1.), ask(Orientation::Vertical, if wraps { r.size.width } else { -1. }));
        (if wraps { w.min } else { w.preferred }, h.preferred)
    }
}
