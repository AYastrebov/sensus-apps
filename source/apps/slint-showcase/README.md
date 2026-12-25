# Slint Showcase

A demo of the [Slint](https://slint.dev) user interface toolkit on the Volvo Sensus centre display (IHU, Windows CE 7), written in
Rust. It has pages for controls (with an on-screen keyboard and work on a second thread), animations, gauges, lists and themes (dark, light and night, six colours, three kinds of corners), a small view for the open tile and
a large one for the full screen. The **About** page shows how fast the unit draws.

**Beta.** Version 0.1.0 ran in one car: it installed, opened, drew its pages and took touches. Later versions have run in a PC
simulator only. Use it while parked. The app does not read or change anything in the car. It
writes a log, the chosen theme and your note to its own `data` folder and, if a USB stick is plugged in, to `SlintShowcase.log` on the stick, with the log of the run before in
`SlintShowcase-before.log`.

**IHU versions:** the way it starts follows apps that run on an IHU 3.2, so only that is listed. The program is built for the older
processor of the IHU 3.0 as well, and is tested on both processors in the simulator. It has no background service, so the unit never
starts it by itself.

## How it works

| | |
|---|---|
| `ui/`, `src/lib.rs` | the app: Slint with its software renderer, `no_std` Rust, drawing into a 16-bit picture |
| `src/unit.rs` | second threads (`background`), and files that survive a power cut (`save`, `load`). MIT |
| `ui/keyboard.slint` | keyboard and number pad, shown while a text field has the focus |
| `host/` | the program the unit starts: a see-through window of the unit's own Qt 5.1, the HMI's signals, and the picture as an OpenGL ES 2 texture. MIT; made to be reused with other apps |
| `app/qml/main.qml` | passes touches on |
| `app.conf` | name, package ID, versions |

## Building

On Linux, with clang, lld, llvm, make, Python 3 and rustup. In a copy of this source, build the SDK's import libraries first:

```sh
make -C OpenIHU/sdk libs
cd apps/slint-showcase
make            # build/pkg, the package
make run        # in the simulator: click to touch; F full screen, T tile, H hide (needs uv)
make test       # scripted runs (needs uv)
make shots      # build/shots, a picture of every page (needs uv)
make dist       # zips
```

For a release, raise `Version` and `VersionName` in `app.conf`, and `version` in `Cargo.toml`.

## Licence

[GPL 3.0](LICENSE), because Slint is used under it. Files marked `SPDX-License-Identifier: MIT` may also be used under the MIT licence.
Everything else in the program: [THIRD-PARTY.md](THIRD-PARTY.md). What the HMI expects of an app was learnt from sls13n's
[sensus-sdk](https://github.com/sls13n/sensus-sdk) and [sensus-capture](https://github.com/sls13n/sensus-capture) and from aaayd's
[SensusDoom](https://github.com/aaayd/SensusDoom). Not affiliated with Volvo or SixtyFPS.
