// SPDX-License-Identifier: MIT
//! src/unit.rs on a PC, with stand-ins for the unit. It runs on one thread (`--test-threads=1`): the stand-ins are shared.
extern crate alloc;
#[path = "../src/unit.rs"] mod unit;
use std::{collections::HashMap, ffi::c_void, sync::{atomic::{AtomicBool, AtomicU32, Ordering::SeqCst}, Arc, Mutex}, time::Duration};
use unit::{background, flush, hundredths, later, load, poll, save, today, News};

static DISK: Mutex<Option<HashMap<String, Vec<u8>>>> = Mutex::new(None);
static FULL: AtomicBool = AtomicBool::new(false);
static NO_THREAD: AtomicBool = AtomicBool::new(false);
static WRITES: AtomicU32 = AtomicU32::new(0);
static TICK: AtomicU32 = AtomicU32::new(0);
static DATE: Mutex<[u16; 8]> = Mutex::new([0; 8]);

unsafe fn text(p: *const u16) -> String { let n = (0..).take_while(|i| *p.add(*i) != 0).count(); String::from_utf16(std::slice::from_raw_parts(p, n)).unwrap() }
#[no_mangle] unsafe extern "C" fn host_write(name: *const u16, b: *const u8, n: u32) -> i32 {
    WRITES.fetch_add(1, SeqCst);
    if FULL.load(SeqCst) { return 0 }
    DISK.lock().unwrap().get_or_insert_default().insert(text(name), std::slice::from_raw_parts(b, n as usize).to_vec());
    1
}
#[no_mangle] unsafe extern "C" fn host_read(name: *const u16, to: *mut u8, n: u32) -> i32 {
    let disk = DISK.lock().unwrap();
    let Some(b) = disk.as_ref().and_then(|d| d.get(&text(name))) else { return -1 };
    if n > 0 { std::ptr::copy_nonoverlapping(b.as_ptr(), to, b.len().min(n as usize)) }
    b.len() as i32
}
#[export_name = "ihu_x_GetTickCount"] extern "C" fn tick() -> u32 { TICK.load(SeqCst) }
#[no_mangle] extern "C" fn host_thread(work: unsafe extern "C" fn(*mut c_void) -> u32, arg: *mut c_void) -> i32 {
    if NO_THREAD.load(SeqCst) { return 0 }
    let arg = arg as usize;
    std::thread::spawn(move || unsafe { work(arg as *mut c_void) });
    1
}
extern "C" fn system_time(t: *mut u16) { unsafe { std::ptr::copy_nonoverlapping(DATE.lock().unwrap().as_ptr(), t, 8) } }
#[export_name = "ihu_x_LoadLibraryW"] extern "C" fn library(_: *const u16) -> *mut c_void { 1 as *mut c_void }
#[export_name = "ihu_x_GetProcAddressW"] unsafe extern "C" fn proc(_: *mut c_void, name: *const u16) -> *const c_void {
    if text(name) == "GetSystemTime" { system_time as *const c_void } else { std::ptr::null() }
}

fn put(name: &str, b: &[u8]) { DISK.lock().unwrap().get_or_insert_default().insert(name.into(), b.to_vec()); }
fn disk(name: &str) -> Option<Vec<u8>> { DISK.lock().unwrap().as_ref()?.get(name).cloned() }
fn fresh() { flush(); *DISK.lock().unwrap() = None; FULL.store(false, SeqCst); WRITES.store(0, SeqCst) }

#[test] fn numbers_as_people_type_them() {
    for (typed, n) in [("0", 0), ("5", 500), ("5.5", 550), ("5,05", 505), ("1 234,5", 123450), (".5", 50), ("5.", 500), ("999999999999.99", 99_999_999_999_999)] { assert_eq!(hundredths(typed), Some(n), "{typed}") }
    for typed in ["", " ", ".", "-1", "+1", "1.234", "1.2.3", "1,2.3", "12a", "1e3", "٣", "1000000000000"] { assert_eq!(hundredths(typed), None, "{typed:?}") }
}
#[test] fn the_date() {
    *DATE.lock().unwrap() = [2027, 1, 0, 31, 23, 59, 58, 0];
    assert_eq!(today(), Some([2027, 1, 31, 23, 59]));
    *DATE.lock().unwrap() = [2012, 1, 0, 1, 0, 0, 0, 0]; // never set
    assert_eq!(today(), None);
}
#[test] fn a_record_comes_back() {
    fresh();
    assert_eq!(load("x"), None);
    for t in [&b"one"[..], b"", b"three \xff\0", b"four"] { assert!(save("x", t)); assert_eq!(load("x").as_deref(), Some(t)) }
    // the last two are there, in turn in the two files
    assert_eq!((&disk("x.a").unwrap()[16..], &disk("x.b").unwrap()[16..]), (&b"three \xff\0"[..], &b"four"[..]));
}
#[test] fn a_cut_or_a_changed_byte_gives_the_one_before() {
    fresh();
    assert!(save("x", b"old") && save("x", b"newer"));
    let good = disk("x.b").unwrap();
    for n in 0..good.len() { put("x.b", &good[..n]); assert_eq!(load("x").unwrap(), b"old", "cut after {n}") }
    for i in 0..good.len() { let mut b = good.clone(); b[i] ^= 1; put("x.b", &b); assert_eq!(load("x").unwrap(), b"old", "byte {i}") }
    // and the next save goes over the damaged one, not over the good one
    assert!(save("x", b"next"));
    assert_eq!((&disk("x.a").unwrap()[16..], load("x").unwrap()), (&b"old"[..], b"next".to_vec()));
}
#[test] fn a_full_disk() {
    fresh();
    assert!(save("x", b"old"));
    FULL.store(true, SeqCst);
    assert!(!save("x", b"new"));
    assert_eq!(load("x").unwrap(), b"old");
}
#[test] fn later_saves_once_after_a_rest() {
    fresh();
    TICK.store(u32::MAX - 300, SeqCst); // the clock wraps around on the way
    later("a", b"1".to_vec()); later("b", b"1".to_vec());
    TICK.store(u32::MAX - 200, SeqCst); poll();
    TICK.store(100, SeqCst);
    later("a", b"2".to_vec());
    poll();
    assert_eq!(WRITES.load(SeqCst), 0);
    TICK.store(500, SeqCst); poll();
    assert_eq!((load("a"), load("b").as_deref()), (None, Some(&b"1"[..])));
    TICK.store(800, SeqCst); poll(); poll();
    assert_eq!((load("a").as_deref(), WRITES.load(SeqCst)), (Some(&b"2"[..]), 2));
    later("a", b"3".to_vec()); flush();
    assert_eq!(load("a").unwrap(), b"3");
}
fn wait_for(done: impl Fn() -> bool) { for _ in 0..2000 { poll(); if done() { return } std::thread::sleep(Duration::from_millis(1)) } panic!("nothing came in 2 s") }
#[test] fn work_brings_progress_and_one_result() {
    let (go, got) = (Arc::new(AtomicBool::new(false)), std::rc::Rc::new(std::cell::RefCell::new(vec![])));
    let (go2, to) = (go.clone(), got.clone());
    let _task = background(move |line| { line.progress(7); while !go2.load(SeqCst) { std::thread::yield_now() } "done" }, move |n| to.borrow_mut().push(match n { News::Progress(n) => n.to_string(), News::Done(t) => t.into() })).unwrap();
    wait_for(|| got.borrow().len() == 1);
    go.store(true, SeqCst);
    wait_for(|| got.borrow().len() == 2);
    poll(); poll();
    assert_eq!(*got.borrow(), ["7", "done"]);
}
#[test] fn work_stops_when_asked_and_news_can_start_more() {
    let got = std::rc::Rc::new(std::cell::Cell::new(0));
    let to = got.clone();
    let task = background(|line| while !line.stopped() { std::thread::yield_now() }, move |n| if let News::Done(()) = n {
        let to = to.clone();
        background(|_| 5, move |n| if let News::Done(n) = n { to.set(n) }).unwrap();
    }).unwrap();
    for _ in 0..20 { poll() }
    assert_eq!(got.get(), 0);
    task.stop();
    wait_for(|| got.get() == 5);
}
#[test] fn no_thread_to_be_had() {
    NO_THREAD.store(true, SeqCst);
    let owned = Arc::new(());
    let inside = owned.clone();
    assert!(background(move |_| drop(inside), |_| panic!("news without work")).is_none());
    NO_THREAD.store(false, SeqCst);
    poll();
    assert_eq!(Arc::strong_count(&owned), 1); // what the work held is freed
}
