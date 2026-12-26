# Slint Showcase

A demo of the [Slint](https://slint.dev) user interface toolkit on the Volvo Sensus centre display (IHU, Windows CE 7), written in
Rust. It has pages for controls (with an on-screen keyboard and work on a second thread), animations, gauges, lists and themes (dark, light and night, six colours, three kinds of corners),
a **Car** page that tries the internet connection, the car's position, whether it drives, and the unit's settings, a small view for the open tile and
a large one for the full screen. The **About** page shows how fast the unit draws.

> [!CAUTION]
> Unofficial software can permanently damage a head unit. You use this at your own risk, and only while parked.

| Open tile | Controls | Gauges | Car |
|---|---|---|---|
| ![Open tile](https://github.com/AYastrebov/sensus-apps/raw/main/images/showcase-tile.png) | ![Controls](https://github.com/AYastrebov/sensus-apps/raw/main/images/showcase-controls.png) | ![Gauges](https://github.com/AYastrebov/sensus-apps/raw/main/images/showcase-gauges.png) | ![Car](https://github.com/AYastrebov/sensus-apps/raw/main/images/showcase-car.png) |

From the PC simulator. [All pictures](https://github.com/AYastrebov/sensus-apps#slint-showcase)

**Beta.** Version 0.1.0 ran in one car, with an IHU 3.2: it installed, opened, drew its pages and took touches. Later versions have run in a PC
simulator only. Use it while parked. The app does not change the car's settings. It goes online only when
**Start** is pressed on the Car page: one download each from raw.githubusercontent.com and api.open-meteo.com (for a fixed place, Berlin), while a
temporary rule opens the unit's firewall (TCP 443 and UDP 53) for this program or, if the unit does not accept that, for all programs on it. The position is asked for with **Show**, and only shown: not sent, saved or logged.
**Listen** hears whether the car drives, and locks the other pages meanwhile, until you stop it or close the app.
**Read** shows the unit's day or night setting and the number of its language; **Day and night like the car** on the Theme page follows the first; should the app end during that question, or twice in a row right after it, the switch is off at the next start. The app
writes a log, the chosen theme and your note to its own `data` folder and, if a USB stick is plugged in at any time while it runs, to `SlintShowcase.log` on the stick within ten seconds, with the log of the run before in
`SlintShowcase-before.log`.

**IHU versions:** the way it starts follows apps that run on an IHU 3.2, so only that is listed. The program is built for the older
processor of the IHU 3.0 as well, and is tested on both processors in the simulator. It has no background service, so the unit never
starts it by itself. If Homebrew starts it with the car and it fails early three times in a row, it does nothing during the unit's first five minutes; an update gets a new try.

## Install

With [Homebrew](https://github.com/aaayd/SPAppstore) on the unit: **Repositories**, **Add repository**, type `AYastrebov/sensus-apps`, **Add**. Then **Apps**, **Slint Showcase**, **Install**. It is listed for the IHU 3.2.
There is no file for a USB stick. Read [what to know first](https://github.com/AYastrebov/sensus-apps#readme), above all with an IHU 3.0 or 3.1.

## How it works

| | |
|---|---|
| `ui/`, `src/lib.rs` | the app: its pages, and what is behind them |
| `ui/kit/` | the components the pages are made of: cards, fields with a keyboard and number pad, dials, lists, tabs, themes. Every app of ours has the same |
| `src/shell.rs` | between the host and the app: Slint's software renderer drawing into a 16-bit picture, touches, time, and the screen described in words for tests |
| `src/unit.rs` | second threads (`background`), and files that survive a power cut (`save`, `load`). MIT |
| `src/net.rs`, `src/http.rs`, `host/net/` | HTTPS and the position: asks the unit as aaayd's Homebrew and Weather do, with BearSSL for TLS 1.2. MIT. Not tried in a car. A build without the folder `host/net` leaves BearSSL out |
| `src/car.rs`, `host/car/` | whether the car drives, the unit's day or night setting and its language. `host/car` is MIT. Our own calls have not run in a car yet |
| `host/` | the program the unit starts: a see-through window of the unit's own Qt 5.1, the HMI's signals, and the picture as an OpenGL ES 2 texture. MIT; made to be reused with other apps |
| `app/qml/main.qml` | passes touches on |
| `app.conf` | name, package ID, versions |
| `tests/` | `run.py` uses the app in the simulator by the names on its screen; `unit.rs` and `rt64.c` test files, threads and division on the PC; `shots.py` makes the pictures |

## Building

On Linux, with clang, lld, llvm, make, Python 3 and rustup. In a copy of this source, build the SDK's import libraries first:

```sh
make -C OpenIHU/sdk libs
cd apps/slint-showcase
make            # build/pkg, the package
make run        # in the simulator: click to touch; F full screen, T tile, H hide (needs uv)
make test       # all tests, about 4 minutes (needs uv and the internet); ONLY=gps for those whose name starts so
make look       # each screen as text and picture, with the mistakes in it (needs uv)
make shots      # build/shots, a picture of every page (needs uv and the internet)
make dist       # zips
../../sim/ihu_cover.py .    # which lines no test runs, about 7 minutes; run nothing beside it
```

For a release, raise `Version` and `VersionName` in `app.conf`, and `version` in `Cargo.toml`.

## Licence

[GPL 3.0](LICENSE), because Slint is used under it. Files marked `SPDX-License-Identifier: MIT` may also be used under the MIT licence.
Everything else in the program: [THIRD-PARTY.md](THIRD-PARTY.md). What the HMI expects of an app was learnt from sls13n's
[sensus-sdk](https://github.com/sls13n/sensus-sdk) and [sensus-capture](https://github.com/sls13n/sensus-capture) and from aaayd's
[SensusDoom](https://github.com/aaayd/SensusDoom). Not affiliated with Volvo or SixtyFPS.
