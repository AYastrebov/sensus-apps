// SPDX-License-Identifier: MIT
//! What the head unit gives an app besides its screen: second threads, the date, and files that survive a power cut.
use alloc::{boxed::Box, format, rc::Rc, vec, vec::Vec};
use core::{cell::{Cell, RefCell, UnsafeCell}, ffi::c_void, sync::atomic::{AtomicBool, AtomicU32, Ordering::{Acquire, Relaxed, Release}}};

extern "C" {
    #[link_name = "ihu_x_LoadLibraryW"] fn LoadLibraryW(name: *const u16) -> *mut c_void;
    #[link_name = "ihu_x_GetProcAddressW"] fn GetProcAddressW(dll: *mut c_void, name: *const u16) -> *const c_void;
    fn host_write(name: *const u16, bytes: *const u8, n: u32) -> i32;
    fn host_read(name: *const u16, bytes: *mut u8, n: u32) -> i32;
    #[link_name = "ihu_x_GetTickCount"] fn GetTickCount() -> u32;
    fn host_thread(work: unsafe extern "C" fn(*mut c_void) -> u32, arg: *mut c_void) -> i32;
}

/* ---- threads ---- */

/// The working thread's end of the line.
pub struct Line { progress: AtomicU32, stop: AtomicBool, ready: AtomicBool }
impl Line {
    pub fn progress(&self, n: u32) { self.progress.store(n, Relaxed) }
    /// Ask now and then in long work, and return early if so.
    pub fn stopped(&self) -> bool { self.stop.load(Relaxed) }
}
pub enum News<T> { Progress(u32), Done(T) }
/// The GUI thread's end. Dropping it changes nothing: the work goes on.
pub struct Task(Rc<Cell<bool>>);
impl Task { pub fn stop(&self) { self.0.set(true) } }

struct Job<T, W> { line: Line, work: UnsafeCell<Option<W>>, result: UnsafeCell<Option<T>> }
type Poll = Box<dyn FnMut() -> bool>; // false when finished
struct Jobs(RefCell<Vec<Poll>>);
unsafe impl Sync for Jobs {} // the GUI thread only
static JOBS: Jobs = Jobs(RefCell::new(Vec::new()));

unsafe extern "C" fn run<T, W: FnOnce(&Line) -> T>(job: *mut c_void) -> u32 {
    let job = &*(job as *const Job<T, W>);
    let work = (*job.work.get()).take().unwrap();
    *job.result.get() = Some(work(&job.line));
    job.line.ready.store(true, Release); // the GUI thread frees the job from here on
    0
}

/// Does `work` on another thread. `news` runs on the GUI thread, also while the tile is closed: with each new progress, and
/// once with the result. Call this on the GUI thread, and keep everything of Slint out of `work`. None: no thread to be had.
pub fn background<T: Send + 'static, W: FnOnce(&Line) -> T + Send + 'static>(work: W, mut news: impl FnMut(News<T>) + 'static) -> Option<Task> {
    let line = Line { progress: AtomicU32::new(0), stop: AtomicBool::new(false), ready: AtomicBool::new(false) };
    let job = Box::into_raw(Box::new(Job { line, work: UnsafeCell::new(Some(work)), result: UnsafeCell::new(None) }));
    if unsafe { host_thread(run::<T, W>, job as *mut c_void) } == 0 {
        drop(unsafe { Box::from_raw(job) });
        return None;
    }
    let (stop, seen) = (Rc::new(Cell::new(false)), Cell::new(0));
    let asked = stop.clone();
    JOBS.0.borrow_mut().push(Box::new(move || {
        let line = unsafe { &(*job).line };
        if asked.get() { line.stop.store(true, Relaxed) }
        if line.ready.load(Acquire) {
            let job = unsafe { Box::from_raw(job) };
            if let Some(t) = job.result.into_inner() { news(News::Done(t)) }
            return false;
        }
        let p = line.progress.load(Relaxed);
        if p != seen.replace(p) { news(News::Progress(p)) }
        true
    }));
    Some(Task(stop))
}

/// Brings the news, and saves what `later` holds. The host calls it on every beat.
pub fn poll() {
    let t = unsafe { GetTickCount() };
    save_waiting(|w| t.wrapping_sub(w.since) >= 700);
    let mut jobs = JOBS.0.take();
    jobs.retain_mut(|j| j());
    let mut new = JOBS.0.borrow_mut(); // what the news started
    jobs.append(&mut new);
    *new = jobs;
}

/* ---- date and numbers ---- */

/// The unit's date and time, in UTC: year, month, day, hour, minute. None if its clock was never set. How right the clock of a car is, is not known.
pub fn today() -> Option<[u16; 5]> {
    let wide = |s: &str| s.encode_utf16().chain([0]).collect::<Vec<u16>>();
    let mut t = [0u16; 8]; // year, month, weekday, day, hour, minute, second, ms
    unsafe {
        let dll = LoadLibraryW(wide("coredll.dll").as_ptr());
        if dll.is_null() { return None }
        // OpenIHU's import list lacks it
        let get = GetProcAddressW(dll, wide("GetSystemTime").as_ptr());
        if get.is_null() { return None }
        core::mem::transmute::<*const c_void, extern "C" fn(*mut u16)>(get)(t.as_mut_ptr());
    }
    (t[0] >= 2025).then_some([t[0], t[1], t[3], t[4], t[5]])
}

/// What was typed as a number, in hundredths: "1 234,5" is 123450. None if it is no number, is negative, or has more than two decimals.
pub fn hundredths(typed: &str) -> Option<i64> {
    let t: Vec<u8> = typed.bytes().filter(|b| *b != b' ').map(|b| if b == b',' { b'.' } else { b }).collect();
    let mut parts = t.split(|b| *b == b'.');
    let (whole, part) = (parts.next()?, parts.next().unwrap_or(b""));
    if parts.next().is_some() || whole.len() + part.len() == 0 || whole.len() > 12 || part.len() > 2 { return None }
    if !whole.iter().chain(part).all(u8::is_ascii_digit) { return None }
    let n = |d: &[u8]| d.iter().fold(0i64, |n, b| n * 10 + (b - b'0') as i64);
    Some(n(whole) * 100 + n(part) * if part.len() == 1 { 10 } else { 1 })
}

/* ---- files ---- */

// A record is written to NAME.a and NAME.b in turn, so one good copy is left when the power goes in the middle of it.
// Each file: "IHU1", number, length, checksum of all the rest, the bytes. The good one with the higher number counts.
const HEAD: usize = 16;

fn path(name: &str) -> Vec<u16> {
    debug_assert!(name.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'.' || b == b'-'));
    name.encode_utf16().chain([0]).collect()
}

/// A plain file of the data folder.
pub fn read(name: &str) -> Option<Vec<u8>> {
    let name = path(name);
    let n = unsafe { host_read(name.as_ptr(), core::ptr::null_mut(), 0) };
    if !(0..=8 << 20).contains(&n) { return None }
    let mut b = vec![0; n as usize];
    (n == 0 || unsafe { host_read(name.as_ptr(), b.as_mut_ptr(), n as u32) } == n).then_some(b)
}

fn checksum(parts: [&[u8]; 2]) -> u32 { // CRC-32
    !parts.iter().flat_map(|p| p.iter()).fold(!0, |c, b| (0..8).fold(c ^ *b as u32, |c, _| c >> 1 ^ (0xEDB8_8320 & (c & 1).wrapping_neg())))
}

fn slot(name: &str, which: char) -> Option<(u32, Vec<u8>)> {
    let mut b = read(&format!("{name}.{which}"))?;
    if b.len() < HEAD || b[..4] != *b"IHU1" { return None }
    let at = |i: usize| u32::from_le_bytes([b[i], b[i + 1], b[i + 2], b[i + 3]]);
    let (number, n, sum) = (at(4), at(8), at(12));
    if n as usize != b.len() - HEAD || sum != checksum([&b[4..12], &b[HEAD..]]) { return None }
    b.drain(..HEAD);
    Some((number, b))
}

/// The last record that was saved whole. Check what is in it: it may come from an older version of the app.
pub fn load(name: &str) -> Option<Vec<u8>> {
    match (slot(name, 'a'), slot(name, 'b')) {
        (Some(a), Some(b)) => Some(if a.0 > b.0 { a.1 } else { b.1 }),
        (a, b) => a.or(b).map(|x| x.1),
    }
}

/// Waits for the disk. For more than a few kilobytes call it in `background`, and one name never from two threads at once.
pub fn save(name: &str, bytes: &[u8]) -> bool {
    let (a, b) = (slot(name, 'a').map_or(0, |x| x.0), slot(name, 'b').map_or(0, |x| x.0));
    let mut file = Vec::with_capacity(HEAD + bytes.len());
    file.extend(b"IHU1");
    file.extend((a.max(b) + 1).to_le_bytes());
    file.extend((bytes.len() as u32).to_le_bytes());
    let sum = checksum([&file[4..12], bytes]);
    file.extend(sum.to_le_bytes());
    file.extend(bytes);
    let to = path(&format!("{name}.{}", if a > b { 'b' } else { 'a' }));
    unsafe { host_write(to.as_ptr(), file.as_ptr(), file.len() as u32) == 1 }
}

struct Waiting { name: &'static str, bytes: Vec<u8>, since: u32 }
struct Queue(RefCell<Vec<Waiting>>);
unsafe impl Sync for Queue {} // the GUI thread only
static LATER: Queue = Queue(RefCell::new(Vec::new()));

/// Saves 0.7 s after the last change, for what changes with every key or tap: the disk is slow. GUI thread only.
/// Use either this or `save` for a name, not both: what waits here would later replace what `save` wrote meanwhile.
pub fn later(name: &'static str, bytes: Vec<u8>) {
    let mut q = LATER.0.borrow_mut();
    q.retain(|w| w.name != name);
    q.push(Waiting { name, bytes, since: unsafe { GetTickCount() } });
}

fn save_waiting(due: impl Fn(&Waiting) -> bool) {
    LATER.0.borrow_mut().retain(|w| !due(w) || { save(w.name, &w.bytes); false }); // the host logs a failure
}

/// Saves at once what `later` holds. The host has this done when the app leaves the screen: the unit may end it then.
pub fn flush() { save_waiting(|_| true) }
