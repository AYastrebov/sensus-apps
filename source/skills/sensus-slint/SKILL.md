---
name: sensus-slint
description: Build Rust + Slint apps for the Volvo Sensus head unit (IHU, Windows CE 7). Use to start a new app there, change the UI or host of an existing one, or fix its build, simulator tests or behaviour in the car.
---

# Rust + Slint apps for the Sensus head unit

Paths start two folders above this skill's real location: the maintainer's IHU workspace, or `source/` in a clone of
`AYastrebov/sensus-apps`. The `AGENTS.md` there, or beside `source/`, has the layout and the rules that keep a unit working: read it first. For a simple app without Rust logic, QML is smaller:
`apps/stopwatch-tile`.

## Start an app

1. Say in one sentence what the user will want to know or do at a glance: that goes on the open tile. Then list the pages, two to five.
2. Pick a PackageID from `0x50` to `0xFF`. The script refuses those it knows; also check the store. It is the app's identity for ever.
3. Run `skills/sensus-slint/scripts/new-app.py "Fuel Log" --id 0xB7 --author NAME --summary "What it does"`. It makes `apps/fuel-log`, which
   already builds, has a tile, two pages, themes, the keyboard, saved values, and tests.
4. Run `make -C apps/fuel-log test`. Done when every line says PASS. The first build takes about a minute.

If `OpenIHU/sdk/lib` is missing, run `make -C OpenIHU/sdk libs` once.

## Build its screens

1. Read [`KIT.md`](KIT.md): what makes a screen good in a car, and a working example of every component. Build from the kit; own drawing is for what it lacks.
   Read [`SLINT.md`](SLINT.md) before writing a component of your own: this renderer breaks ordinary Slint habits, mostly without an error.
2. The app is these files: `ui/state.slint` (what it knows), `ui/main.slint` (tile, tabs), one `ui/<page>.slint` for each page, `src/lib.rs`
   (`start` loads what was saved and connects the callbacks; other `.rs` files beside it for logic), `tests/run.py`.
   `ui/kit/`, `src/shell.rs`, `src/unit.rs` and `host/` are the same in every app: leave them alone, and report what they lack. `scripts/new-app.py --update fuel-log` brings them up to date, and `host/net` and `host/car` if the app has them; it names the files that are the app's own and need a look.
3. **Use it like a person** after each change:

   ```sh
   sim/ihu_look.py apps/fuel-log tile look full 'tap Add' 'type 42.5' 'tap Done' 'expect 42.5' look
   ```

   It builds, taps by name, prints each screen as text, lists its mistakes (cut, tiny, pale, covered or overlapping text, targets too small for a finger, what lies in
   the unit's banner), and leaves a picture. Fix every MISTAKE in the screen, and open each picture: whether it looks good only you can see.
4. For each thing the app does add a scene to `SCENES` in `tests/run.py`, in the same steps, with what must be saved after it. Cover
   the empty app, the longest text and biggest number, and files that are damaged. Every `look` there is checked for mistakes too.
   Let a scene `expect` what the user should see, or name what must be saved: a scene that only taps proves nothing. Arithmetic and parsing go into a `.rs` file of
   their own, tested on the PC with `ihu_look.rust`. `sim/ihu_cover.py apps/fuel-log` lists the lines that no test runs.
   What a slow or failing unit does: `--fail`, `--net`, `--gps`, `--date` of `sim/ihu-tile-sim.py`, as a scene's fourth part.
5. Draw `icons/icon.svg` (176 x 176, simple, on a rounded square), then from the app's folder
   `../../skills/sensus-slint/scripts/icons.py icons/icon.svg icons/`. It adds the margins without which the icon covers the app's name in the car.
6. Done when `make test` passes everything, and you have seen a picture of the tile and of each page in Dark, Light and Night.

`make run` opens a window for the user: F is full screen, T the tile. `apps/slint-showcase` is the big example: motion, a second thread, internet, position.
It is made of the same kit. The app is GPL-3.0.

## How the pieces meet

- **Host to app:** `host/` calls `src/shell.rs`, which calls the `Hooks` in `src/lib.rs`: `start`, and if needed `tick`, `hidden`, `placed`, `speed`. All
  run on one thread, the GUI's: a `start` or callback that takes long freezes the unit's screen.
- **Files:** `unit::save(name, bytes)` and `unit::load(name)` in `src/unit.rs` survive updates and a power cut. Check what you load: an older
  version of the app may have written it. For what changes with every key or tap use `unit::later`, which writes once, a moment after the last
  change or when the app leaves the screen.
- **Slow work:** `unit::background(work, news)` runs `work` on a second thread and brings progress and result back to the GUI thread. Slint
  objects stay on the GUI thread; `apps/slint-showcase/src/lib.rs` has an example with a Stop button. Keep the `Task`
  until `News::Done`, or a second tap starts the work twice.
- **Text that comes from outside** (files, the internet) can only show characters that are written in some `.slint` file.
- **Numbers from a `Field`** are text: say so on the screen when it is no number. Slint has only `float` and `int` (32 bits): count money in cents.
- **Safe for the unit:** a crash must never come back at every boot. So: no background service, one program in the package (the build refuses both), and `host/guard.h`, which holds the app
  back after three starts that ended early; the test `loop` plays them, and `trouble` a unit without memory, disk or picture. In `start` and `tick`, treat every saved or downloaded byte as possibly damaged: no `unwrap` on it, no endless loop.
- **Date and numbers:** `unit::today()`; `unit::hundredths("1 234,5")` for what was typed.
- **Other system calls:** bind `#[link_name = "ihu_x_<name>"]`: the plain name gives an exe that the unit refuses. This works for the names in
  `OpenIHU/sdk/spec/coredll.spec`; look any other up while running, as `unit::today()` does.
- **No `std`:** use `core`, `alloc` and `no_std` crates. Threads and files come from `unit.rs`.
- **Internet and position:** not in a new app, because no car has run our code for it yet (Weather, which asks the same way, works in one). The showcase tries both on its Car page. To use
  it, run `scripts/new-app.py --update FOLDER --add net`: it copies `host/net/`, `src/net.rs` and `src/http.rs` with the app's names (the Makefile then builds BearSSL in). Add
  `mod http;` and `mod net;` to `src/lib.rs`, and see `car()` in the showcase's `src/lib.rs`; `net.rs` takes `log` and `now` from the root of the crate: `use shell::{log, now};`. Go online only when the user asks for it, and never log a position. The simulator plays the unit's firewall: `--net`, `--gps`.
- **Whether the car drives, the unit's day or night setting, its language:** `--add car` copies `host/car/` and `src/car.rs`; add `mod car;`; in the simulator `--car drives`, `--car night`. A call that the app makes by itself after a start needs the mark that `car.rs` keeps on the disk during every such call (`asking`), or a crash in it would come at every start. Other car data (car signals): not until a car has shown that the call works.
- **The open tile** is 748x576 at 8,320. Its top 179 pixels, `banner`, get no touches: `AppWindow` draws the logo and title there. Full screen is 748x856 at 10,56. One Slint `px` is 1.75 pixels.
- **Drawing** is on the CPU. Nothing should move while nothing changes: the `idle` test holds the tile to that.
- A panic is logged and ends the app. The log goes to a USB stick as `NAME.log`, the one of the run before as `NAME-before.log`.

## When it breaks

| Sign | Cause |
|---|---|
| `ihu_look.py` finds nothing of a name | it prints the names that are there; a name of two things needs `#1` |
| No text view, "does not tell what is on the screen" | the app has an old `src/shell.rs`: `scripts/new-app.py --update FOLDER` |
| A Slint property from the docs is unknown | the docs are newer than the pinned 1.19.1; look in `~/.cargo/registry/src/*/i-slint-compiler-1.19.1/widgets/material` |
| `ihu-a9-check` fails | a crate, C file or flag is for a newer processor than the IHU 3.0's: build that part for the Cortex-A9, as `rustflags.py` and the Makefile do |
| `ihu-check` fails | an import or relocation the unit lacks: change the code, keep the check |
| Makefile reports `sdiv`, `udiv` or `vfma` | code built for a newer processor; an IHU 3.0 crashes on it |
| rustc rejects the target's flags | another nightly than the one in `rust-toolchain.toml` |
| A crate pulls in `std` | `default-features = false`, or another crate |

A failing start in the car: compare `app.conf` with a published app's, then read the log. The workspace also has `docs/packaging.md`.

## Release

The steps are in the `AGENTS.md` of `sensus-apps` (`publish/sensus-apps` in the workspace). A push there reaches people's cars, so ask the user first. State only what is proven:
"simulator only" until someone reports a run in a car, with its IHU version. Slint makes the app GPL-3.0, so its source is published with it.
