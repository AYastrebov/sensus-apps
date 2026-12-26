# AYastrebov's Sensus apps

Apps for Volvo Sensus head units (IHU), for [Homebrew](https://github.com/aaayd/SPAppstore), the app installer that runs on the unit.

> [!CAUTION]
> **Unofficial software can permanently damage a head unit.** You use this at your own risk, without any warranty. **Use it only while parked.**

**These are betas.** What has been tried in a car so far:

| | IHU 3.2 | IHU 3.0 | IHU 3.1 |
|---|---|---|---|
| Slint Showcase | 0.1.0 worked in one car; no report yet that names a later version | not tried | not tried |
| Stopwatch | not tried | not tried | not tried |

Everything else was tested in a PC simulator only. With an IHU 3.0 or 3.1, read [If a unit keeps restarting](#if-a-unit-keeps-restarting) before you install Homebrew.

| App | Version | IHU | Source and licence |
|---|---|---|---|
| Slint Showcase | 0.1.8-beta | 3.2 | [Source](source/apps/slint-showcase), [GPL 3.0](LICENSE), with [other people's parts](source/apps/slint-showcase/THIRD-PARTY.md) |
| Stopwatch | 0.1.4-beta | 3.2 | [Source](source/apps/stopwatch-tile), [MIT](source/apps/stopwatch-tile/LICENSE), with [other people's parts](source/apps/stopwatch-tile/THIRD-PARTY.md) |

## Install

In Homebrew: **Repositories**, **Add repository**, type `AYastrebov/sensus-apps`, **Add**. Then **Apps**, choose one, **Install**.

For an update: **Repositories**, the refresh arrow, then **Update** next to the app. When there is a `beta` branch, the **Branch** button under the repository switches to it: it has versions that
nobody has tried in a car yet.

## If a unit keeps restarting

Owners of an IHU 3.0 and 3.1 report endless restarts after installing **Homebrew 1.1.3 or older**. The likely cause on a 3.0 is a background program that the unit starts at every boot and
that crashes on that processor. Homebrew has [steps for such a unit](https://github.com/aaayd/SPAppstore/blob/main/docs/car-install.md#a-unit-that-keeps-restarting).
Homebrew 1.1.4 and later are made to prevent this. One owner of an **IHU 3.0** reported on 2026-12-26 that a current version installs and opens there; that is one car, shortly after the
installation. For the **IHU 3.1** there is no such report: do not install Homebrew there for these apps. **Never install 1.1.3 or older on either.** The apps here are listed for the IHU 3.2 only.

The apps here are made so that they do not add to it:

- They have no background program, so the unit never starts them by itself. The tools that make the packages refuse one.
- They are built for the older processor of the 3.0 too, and tested on both in the simulator.
- If an app is set to **Start with car** in Homebrew and fails early three times in a row right after the unit's start, it does nothing during the unit's first five minutes. Opened later, it
  starts as always, and an update gets a new try. A USB stick then gets a log whose name ends in `-held.log`.

None of this has been tried in a car. If a unit restarts after you opened one of these apps: turn **Start with car** off, uninstall the app in Homebrew, and please
[report it](https://github.com/AYastrebov/sensus-apps/issues) with your IHU version and the logs.

## Slint Showcase

A demo of the [Slint](https://slint.dev) user interface toolkit, written in Rust. Use it while parked.

| | | |
|---|---|---|
| ![Open tile](images/showcase-tile.png) | ![Controls page](images/showcase-controls.png) | ![Motion page](images/showcase-motion.png) |
| The open tile on the home screen | **Controls:** buttons, sliders, switches, choices | **Motion:** easing curves and other animations |
| ![On-screen keyboard](images/showcase-keyboard.png) | ![Number pad](images/showcase-numbers.png) | ![Work on a second thread](images/showcase-thread.png) |
| **Keyboard:** appears with a text field, has accented letters; the note is kept | **Number pad** for number fields | **Second thread:** slow work while the screen goes on moving |
| ![Gauges page](images/showcase-gauges.png) | ![Lists page](images/showcase-lists.png) | ![About page](images/showcase-about.png) |
| **Gauges:** a dial and bars, with made-up values | **Lists:** scroll, choose, add, remove | **About:** how fast the unit draws |
| ![Night theme in blue](images/showcase-theme-night.png) | ![Light theme in orange](images/showcase-theme-light.png) | ![Teal theme with square corners](images/showcase-theme-square.png) |
| **Theme:** night, in blue | **Theme:** light, in orange | **Theme:** teal, with square corners |
| ![Car page](images/showcase-car.png) | ![Position](images/showcase-position.png) | ![The unit's settings](images/showcase-unit.png) |
| **Car:** an internet test | **Car:** the position, here of the Brandenburg Gate | **Car:** driving, and the unit's settings |
| ![Blocked connection](images/showcase-blocked.png) | | |
| **Car:** what it says when the unit lets nothing out | | |

All pictures are from the PC simulator, version 0.1.8-beta; the speed on the About page is the PC's.

**What the Car page does.** Nothing until you press a button. **Start** downloads one small file each from `raw.githubusercontent.com` and
`api.open-meteo.com`, over the car's connection. For that it opens the unit's firewall (TCP 443, UDP 53) for itself or, if the unit does not accept
that, for all programs, until the test of that site ends. **Show** asks the unit for the car's position. It is only shown: not sent, not saved, not in the log.
**Listen** hears from the car whether it drives; while it does, the other pages are locked, until you stop it or close the app.
**Read** shows whether the unit is set to day or night, and its language, which it gives as a number. On the Theme page, **Day and night like the car**
follows the unit from then on. Should the app end during that question, or twice in a row right after it, the switch is off at the next start.

The internet and the position are asked for the way the Weather app does it, which works in a car. The showcase's own calls, the driving state and the unit's settings have run in the simulator only:
a report helps, also when something fails.

## Stopwatch

Start, stop, laps and reset. It goes on counting while its tile is closed.

| ![Open tile](images/stopwatch-tile.png) | ![Full screen](images/stopwatch-full.png) |
|---|---|
| The open tile, running | Full screen, with all laps |

## If you try one in a car

Please [say how it went](../../issues), with your IHU version. The apps write a log: with a USB stick plugged in while the app is open, it
is on the stick as `SlintShowcase.log` or `Stopwatch.log`, and the log of the run before, which tells about a crash, as `...-before.log`.

## Make your own app

The repository can start a Rust + Slint app for you: a counter with an open tile, a full screen, a text field with an on-screen keyboard,
saved values, a way to do slow work on a second thread, icons and tests (also of failing starts, no memory and a full disk), made of the same components as the showcase. It has no internet access yet; the skill says how to take that from the showcase. On Linux, with
clang, lld, llvm, make, rustup, uv and ImageMagick:

```sh
git clone https://github.com/AYastrebov/sensus-apps && cd sensus-apps/source
make -C OpenIHU/sdk libs
skills/sensus-slint/scripts/new-app.py "Fuel Log" --id 0xB7 --author "Your name"
make -C apps/fuel-log test     # in the simulator
sim/ihu_look.py apps/fuel-log full look     # the screen as text and picture, with the mistakes in it
```

Choose an ID from `0x50` to `0xFF` that no other app in the store has. [`SKILL.md`](source/skills/sensus-slint/SKILL.md) explains the rest and
[`KIT.md`](source/skills/sensus-slint/KIT.md) shows every component with a working example, and
[`SLINT.md`](source/skills/sensus-slint/SLINT.md) lists what Slint does differently here. They are written as a skill for coding agents such as
Claude Code, and can be read by people too. An app made this way is under the GPL 3.0, because of Slint; for one without it, start from the
[Stopwatch](source/apps/stopwatch-tile) (QML, MIT).

## What is here

| | |
|---|---|
| `spappstore.json`, `packages/` | what Homebrew reads; written by [`repo-tool.py`](https://github.com/aaayd/SPAppstore-SampleRepo) |
| `source/` | all that is needed to build the apps, with the parts of the [OpenIHU SDK](https://github.com/x119/OpenIHU) (MIT) they use, and [BearSSL](https://www.bearssl.org) (MIT). [How to build](source/apps/slint-showcase/README.md#building) |
| `images/` | the pictures above |
| `source/skills/` | the skill for making new apps |
| `source/sim/` | the simulator: runs an app, uses it by the names on its screen, checks its screens, and plays a unit that fails |
| `AGENTS.md` | rules for working on this repository, for agents and people |

Not affiliated with Volvo or SixtyFPS.
