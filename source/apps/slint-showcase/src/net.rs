// SPDX-License-Identifier: MIT
//! The internet and the position, tried out. host/net/net.c does the work with the unit; the log says how far each step came.
//! The position itself is never logged: testers send their logs to others.
use crate::{http, log, now, unit::{background, News}};
use alloc::{ffi::CString, format, rc::Rc, string::{String, ToString}, vec};
use core::ffi::c_char;

#[repr(C)] #[derive(Default)] struct Route { address: u32, found: i32, tried: i32 }
extern "C" {
    fn net_ask(host: *const c_char) -> i32;
    fn net_give_back();
    fn net_answer() -> i32;
    fn net_firewall(all: i32) -> i32;
    fn net_firewall_end();
    fn net_connect(host: *const c_char, r: *mut Route) -> i32;
    fn net_fetch(socket: i32, host: *const c_char, path: *const c_char, seconds: u32, buf: *mut u8, n: u32, got: *mut u32) -> i32;
    fn net_clock(t: *mut u16) -> i32;
    fn gps_start() -> i32;
    fn gps_stop();
    fn gps_read(x: *mut i32, y: *mut i32) -> u32;
    #[link_name = "ihu_x_Sleep"] fn sleep(ms: u32);
}

pub struct Target { pub name: &'static str, host: &'static str, path: &'static str }
/// The first is the only host that a car has been seen to let out; the second shows whether others pass too.
pub const SITES: [Target; 2] = [
    Target { name: "GitHub", host: "raw.githubusercontent.com", path: "/AYastrebov/sensus-apps/main/spappstore.json" },
    Target { name: "Open-Meteo", host: "api.open-meteo.com", path: "/v1/forecast?latitude=52.52&longitude=13.41&current=temperature_2m" },
];

pub enum Step { Doing(&'static str), Done { good: bool, result: String, detail: String } }
const DOING: [&str; 4] = ["Asks the unit", "Opens the firewall", "Connects", "Downloads"];

const TOO_SLOW: i32 = 1003;
const REFUSED: i32 = 10013;
const NO_NAMES: i32 = 2;
const NO_MEMORY: i32 = 1004;
const CLOSED: i32 = 31; // without TLS's goodbye
struct Outcome { tries: u32, answer: Option<i32>, all: bool, firewall: i32, route: Route, socket: i32, tls: i32, text: String, bytes: u32, ms: u32 }

/// Tries the sites one after the other. `tell` runs on the GUI thread, for the last time with `Done` of the last site.
pub fn test(tell: impl Fn(usize, Step) + 'static) { one(0, Rc::new(tell)) }

fn one(i: usize, tell: Rc<dyn Fn(usize, Step)>) {
    let Some(t) = SITES.get(i) else { return };
    log(&format!("[net] {}", t.host));
    let host = CString::new(t.host).unwrap();
    let asked = unsafe { net_ask(host.as_ptr()) } == 1;
    let news = tell.clone();
    tell(i, Step::Doing(DOING[0]));
    let task = background(move |line| fetch(t, asked, |n| line.progress(n)), move |n| match n {
        News::Progress(n) => news(i, Step::Doing(DOING[n as usize & 3])),
        News::Done(o) => {
            unsafe { net_give_back() };
            let (good, result) = judge(t, &o);
            let detail = format!("Permission: {}, firewall: {}, address {} of {}, {}.{} s", match o.answer {
                None if asked => "no answer".into(), None => "not asked".into(), Some(0) => "yes".into(), Some(n) => format!("no ({n})") },
                if o.firewall == 0 { if o.all { "open for all".into() } else { "open for this app".into() } } else { format!("error {:x}", o.firewall) }, o.route.tried, o.route.found, o.ms / 1000, o.ms / 100 % 10);
            log(&format!("[net] {}: {result}. {detail}. socket {}, tls {}, {} bytes, tries {}", t.host, o.socket, o.tls, o.bytes, o.tries));
            news(i, Step::Done { good, result, detail });
            one(i + 1, news.clone());
        }
    });
    if task.is_none() {
        unsafe { net_give_back() };
        tell(i, Step::Done { good: false, result: "No thread".into(), detail: String::new() });
        one(i + 1, tell);
    }
}

/// On the second thread.
fn fetch(t: &Target, asked: bool, step: impl Fn(u32)) -> Outcome {
    let start = now();
    let mut o = Outcome { tries: 0, answer: None, all: false, firewall: 0, route: Route::default(), socket: 0, tls: 0, text: String::new(), bytes: 0, ms: 0 };
    let (host, path) = (CString::new(t.host).unwrap(), CString::new(t.path).unwrap());
    unsafe {
        // in the one car that is known the unit opened the way without ever calling back
        while asked && o.answer.is_none() && now().wrapping_sub(start) < 2000 {
            sleep(20);
            o.answer = Some(net_answer()).filter(|a| *a != -1);
        }
        step(1);
        o.firewall = net_firewall(0);
        if o.firewall != 0 { o.all = true; o.firewall = net_firewall(1) }
        // sites leave a connection without any answer now and then (Open-Meteo: 12 of 80, from a PC); the next one is answered
        for seconds in [8, 12] {
            step(2);
            o.tries += 1;
            o.socket = net_connect(host.as_ptr(), &mut o.route);
            if !o.all && matches!(-o.socket, REFUSED | NO_NAMES | 11001..=11004) {
                // The unit does not go by the rule for this program alone, for the connection or already for the lookup, which another program may do:
                // for all of them, then, until the end of this site
                net_firewall_end();
                o.all = true;
                o.firewall = net_firewall(1);
                o.socket = net_connect(host.as_ptr(), &mut o.route);
            }
            if o.socket < 0 { break }
            step(3);
            let mut b = vec![0u8; 32 << 10];
            o.tls = net_fetch(o.socket, host.as_ptr(), path.as_ptr(), seconds, b.as_mut_ptr(), b.len() as u32, &mut o.bytes);
            b.truncate(o.bytes as usize);
            o.text = String::from_utf8_lossy(&b).to_string();
            if !matches!(o.tls, TOO_SLOW | CLOSED) || o.bytes > 0 { break } // no answer, or hung up on: once more
        }
        net_firewall_end();
    }
    o.ms = now().wrapping_sub(start);
    o
}

fn judge(t: &Target, o: &Outcome) -> (bool, String) {
    if o.socket < 0 {
        return (false, match -o.socket {
            1 => "The unit has no sockets for apps".into(),
            NO_NAMES => "No connection: the address lookup got no answer in 10 s".into(),
            NO_MEMORY => "The unit has no memory left".into(),
            REFUSED => "Blocked by the unit (10013)".into(),
            e @ (11001..=11004) => format!("No connection: the address is not found ({e})"),
            e => format!("No connection ({e})"),
        });
    }
    let mut date = [0u16; 8];
    unsafe { net_clock(date.as_mut_ptr()) };
    match o.tls {
        0 => {}
        CLOSED if o.bytes > 0 => {}
        // BearSSL: the certificate is not valid at this time
        54 => return (false, format!("Certificate refused: the unit's date is {}-{:02}-{:02}", date[0], date[1], date[3])),
        1001 => return (false, "The unit gives no random numbers".into()),
        NO_MEMORY => return (false, "The unit has no memory left".into()),
        1002 => return (false, "The unit gives no time".into()),
        TOO_SLOW => return (false, "Too slow: stopped after 20 s".into()),
        e @ 32..=63 => return (false, format!("Certificate refused ({e})")),
        e => return (false, format!("Encryption failed ({e})")),
    }
    let http::Answer { status, body, whole } = http::read(&o.text, o.tls == 0);
    if status != "200" { return (false, format!("The site answers {status}")) }
    if !whole { return (false, "The download was cut off".into()) }
    let degrees = body.split_once("\"current\":").and_then(|x| x.1.split_once("\"temperature_2m\":")).and_then(|x| x.1.split(['}', ',']).next());
    (true, match degrees { Some(d) => format!("Works: {d} °C in Berlin now"), None => format!("Works: {} bytes from {}", body.len(), t.host) })
}

pub fn gps_on() -> bool { unsafe { gps_start() == 1 } }
pub fn gps_off() { unsafe { gps_stop() } }

/// How many positions came, if that is no longer `seen`, and the last one as text.
pub fn position(seen: u32) -> Option<(u32, String)> {
    let (mut x, mut y) = (0, 0);
    let n = unsafe { gps_read(&mut x, &mut y) };
    if n == 0 || n == seen { return None }
    if seen == 0 { log(if fits(x, y) { "[gps] a position came" } else { "[gps] numbers came that are no position" }) }
    Some((n, if fits(x, y) { format!("{}, {}", degrees(y, 'N', 'S'), degrees(x, 'E', 'W')) } else { "The numbers are no position".into() }))
}
fn fits(x: i32, y: i32) -> bool { (x, y) != (0, 0) && x.unsigned_abs() <= 180 * 3_600_000 && y.unsigned_abs() <= 90 * 3_600_000 }
/// from thousandths of an arcsecond
fn degrees(v: i32, plus: char, minus: char) -> String {
    let d = v.unsigned_abs() / 36; // hundred-thousandths of a degree
    format!("{}.{:05}° {}", d / 100_000, d % 100_000, if v < 0 { minus } else { plus })
}
