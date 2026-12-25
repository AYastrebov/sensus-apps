---
name: sensus-slint
description: Build Rust + Slint apps for the Volvo Sensus head unit (IHU, Windows CE 7). Use to start a new app there, change the UI or host of an existing one, or fix its build, simulator tests or behaviour in the car.
---

# Rust + Slint apps for the Sensus head unit

Paths start two folders above this skill's real location: the maintainer's IHU workspace, or `source/` in a clone of
`AYastrebov/sensus-apps`. The `AGENTS.md` there, or beside `source/`, has the layout and the rules that keep a unit working: read it first. For a simple app without Rust logic, QML is smaller:
`apps/stopwatch-tile`.

## Start an app

1. Pick a PackageID from `0x50` to `0xFF`. The script refuses those it knows; also check the store.
   It is the app's identity for ever.
2. Run `skills/sensus-slint/scripts/new-app.py "Fuel Log" --id 0xB7 --author NAME --summary "What it does"`. It makes `apps/fuel-log`: a counter
   with a tile, a full screen, a text field, saved values and tests, on the showcase's host.
3. Run `make -C apps/fuel-log test`. Done when every line says PASS. The first build takes about a minute.
4. Draw `icons/icon.svg`, then `skills/sensus-slint/scripts/icons.py icons/icon.svg icons/` from the app's folder. It adds the margins
   without which the icon covers the app's name in the car.

If `OpenIHU/sdk/lib` is missing, run `make -C OpenIHU/sdk libs` once.

## Change an app

1. Read [`SLINT.md`](SLINT.md): this renderer and screen break ordinary Slint habits, mostly without an error.
2. Edit. `ui/` is the interface, `src/lib.rs` the logic, `host/` the C++ side that talks to Qt and the HMI.
3. Look at it: `make run` for a window (F is full screen), or pictures without one:
   `sim/ihu-tile-sim.py build/pkg/NAME.exe --root DIR --state 0.3,4 --tap 1,380,755 --shot 2,a.png --exit-after 2.5`.
   State 3 is the open tile, 4 full screen. Taps and pictures use the whole 768x1024 screen. View every screen you changed, as tile
   and full screen, light and dark if it has both.
4. Add a scene to `tests/run.py` that fails without your change. Taps are fixed positions, so a moved button breaks them: correct the
   position from a picture.
5. Done when `make test` passes everything.

`apps/slint-showcase/ui` has working examples of tabs, dials, bars, easing, a long list, themes, big − / + buttons, text fields and a page that
scrolls above the keyboard. The app is GPL-3.0.

## How the pieces meet

- **Host to Rust:** the `app_*` functions in `host/host.h`. All run on Qt's GUI thread. Only `screen_draw`, which
  uploads the finished pixels, runs where Qt renders, so keep app code out of it.
- **Files:** `unit::save(name, bytes)` and `unit::load(name)` in `src/unit.rs` survive updates and a power cut. Check what you load: an older
  version of the app may have written it. For what changes with every key or tap use `unit::later`, which writes once, a moment after the last
  change or when the app leaves the screen.
- **Slow work:** `unit::background(work, news)` runs `work` on a second thread and brings progress and result back to the GUI thread. Slint
  objects stay on the GUI thread; `apps/slint-showcase/src/lib.rs` has an example with a Stop button. Keep the `Task`
  until `News::Done`, or a second tap starts the work twice.
- **Text:** `ui/keyboard.slint` appears while a `LineEdit` has the focus. The field sets `Keys.numbers` when it gets the focus, saves in
  `edited` and calls `clear-focus()` in `accepted`; place it in the upper half, or scroll it there.
- **Other system calls:** bind `#[link_name = "ihu_x_<name>"]`: the plain name gives an exe that the unit refuses.
- **No `std`:** use `core`, `alloc` and `no_std` crates. Threads and files come from `unit.rs`.
- **Internet and position:** not in a new app, because no car has shown yet that this code gets out. The showcase tries both on its Car page. To use
  it, copy `host/net/`, `src/net.rs` and `src/http.rs` from `apps/slint-showcase` (the Makefile then builds BearSSL in), add
  `mod http;` and `mod net;` to `src/lib.rs`, put the app's own name in the two places in `net.c`, and see `car()` in the showcase's `src/lib.rs`. Go online only when the user asks for it, and never log a position. The simulator plays the unit's firewall: `--net`, `--gps`.
- **The open tile** is 748x576 at 8,320. Its top 179 pixels, `banner`, get no touches: put the logo and title there. Full screen is 748x856 at 10,56.
- **Drawing** is on the CPU. Nothing should move while nothing changes: the `idle` test holds the tile to that.
- A panic is logged and ends the app. The log goes to a USB stick as `NAME.log`, the one of the run before as `NAME-before.log`.

## When it breaks

| Sign | Cause |
|---|---|
| A Slint property from the docs is unknown | the docs are newer than the pinned 1.19.1; look in `~/.cargo/registry/src/*/i-slint-compiler-1.19.1/widgets/material` |
| `ihu-check` fails | an import or relocation the unit lacks: change the code, keep the check |
| Makefile reports `sdiv`, `udiv` or `vfma` | code built for a newer processor; an IHU 3.0 crashes on it |
| rustc rejects the target's flags | another nightly than the one in `rust-toolchain.toml` |
| A crate pulls in `std` | `default-features = false`, or another crate |

A failing start in the car: compare `app.conf` with a published app's, then read the log. The workspace also has `docs/packaging.md`.

## Release

The steps are in the `AGENTS.md` of `sensus-apps` (`publish/sensus-apps` in the workspace). A push there reaches people's cars, so ask the user first. State only what is proven:
"simulator only" until someone reports a run in a car, with its IHU version. Slint makes the app GPL-3.0, so its source is published with it.
