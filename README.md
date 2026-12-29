# AYastrebov's Sensus apps

Apps for Volvo Sensus head units (IHU), for [Homebrew](https://github.com/aaayd/SPAppstore), the app installer that runs on the unit.

> [!CAUTION]
> **Unofficial software can permanently damage a head unit.** You use this at your own risk, without any warranty. **Use it only while parked.**

**Files and Booboink are stable: each has run in a car. The others are betas.** What has been tried in a car so far:

| | IHU 3.2 | IHU 3.0 | IHU 3.1 |
|---|---|---|---|
| Slint Showcase | 0.1.0 worked in one car; no report yet that names a later version | not tried | not tried |
| Stopwatch | not tried | not tried | not tried |
| Files | 0.1.2-beta worked in one car; 0.1.2 differs only in a line of its log | not tried | not tried |
| NES Player | not tried | not tried | not tried |
| Booboink | 0.2.0-beta worked in one car; 0.2.0 is the same program | not tried | not tried |

Everything else was tested in a PC simulator only. With an IHU 3.0 or 3.1, read [If a unit keeps restarting](#if-a-unit-keeps-restarting) before you install Homebrew.

| App | Version | IHU | Source and licence |
|---|---|---|---|
| Slint Showcase | 0.1.11-beta | 3.2 | [Source](https://github.com/AYastrebov/sensus-slint/tree/slint-showcase-0.1.11-beta/apps/slint-showcase), [GPL 3.0](LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-slint/blob/slint-showcase-0.1.11-beta/apps/slint-showcase/THIRD-PARTY.md) |
| Stopwatch | 0.1.4-beta | 3.2 | [Source](https://github.com/AYastrebov/sensus-slint/tree/stopwatch-0.1.4-beta/apps/stopwatch-tile), [MIT](https://github.com/AYastrebov/sensus-slint/blob/stopwatch-0.1.4-beta/apps/stopwatch-tile/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-slint/blob/stopwatch-0.1.4-beta/apps/stopwatch-tile/THIRD-PARTY.md) |
| Files | 0.1.2 | 3.2 | [Source](https://github.com/AYastrebov/sensus-files/tree/v0.1.2), [MIT](https://github.com/AYastrebov/sensus-files/blob/v0.1.2/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-files/blob/v0.1.2/THIRD-PARTY.md) |
| NES Player | 0.1.2-beta | 3.2 | [Source](https://github.com/AYastrebov/sensus-nes/tree/v0.1.2-beta), [GPL 2.0](https://github.com/AYastrebov/sensus-nes/blob/v0.1.2-beta/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-nes/blob/v0.1.2-beta/THIRD-PARTY.md) |
| Booboink | 0.2.0 | 3.2 | [Source](https://github.com/AYastrebov/sensus-boink/tree/v0.2.0), [MIT](https://github.com/AYastrebov/sensus-boink/blob/v0.2.0/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-boink/blob/v0.2.0/THIRD-PARTY.md) |

Files, NES Player and Booboink have repositories of their own; their packages are the ones GitHub built from the tag, attached to the release there. **NES Player is here since 2026-12-27 without a report from a car**, by the maintainer's decision.
Homebrew can go back to [Files 0.1.2-beta](https://github.com/AYastrebov/sensus-files/tree/v0.1.2-beta).
The source of the Showcase and the Stopwatch is in **[sensus-slint](https://github.com/AYastrebov/sensus-slint)**, under the tag with its number. So is that of [Showcase 0.1.8](https://github.com/AYastrebov/sensus-slint/tree/slint-showcase-0.1.8-beta/apps/slint-showcase), which Homebrew can go back to; that of Showcase 0.1.7 and Stopwatch 0.1.3 is
[in this repository's history](https://github.com/AYastrebov/sensus-apps/tree/529146b/source).
**Showcase 0.1.11 is here since 2026-12-27 without a report from a car too**: 0.1.0 worked in one, and no report names a later version.

Apps run with full access to the head unit. Install only what you trust.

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

- They have no background program, which the unit would start at every boot. The tools that make the packages refuse one.
- They are built for the older processor of the 3.0 too, and tested on both in the simulator.
- If an app is set to **Start with car** in Homebrew and fails early three times in a row right after the unit's start, it does nothing during the unit's first five minutes. Opened later, it
  starts as always, and an update gets a new try. A USB stick then gets a log whose name ends in `-held.log`.

None of these safeguards has had to work in a car yet. If a unit restarts after you opened one of these apps: turn **Start with car** off, uninstall the app in Homebrew, and please
[report it](https://github.com/AYastrebov/sensus-apps/issues) with your IHU version and the logs.

## Slint Showcase

A demo of the [Slint](https://slint.dev) user interface toolkit, written in Rust. Use it while parked.

| Open tile | Controls | Gauges | Car |
|---|---|---|---|
| ![Open tile](images/showcase-tile.png) | ![Controls page](images/showcase-controls.png) | ![Gauges page](images/showcase-gauges.png) | ![Car page](images/showcase-car.png) |

It also has pages for animations, lists, themes and the drawing speed: [all pictures](https://github.com/AYastrebov/sensus-slint#screenshots).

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

## Files

A file manager: it shows USB sticks and the unit's folders, with pictures and texts, and copies between them. **It has run in one car, an IHU 3.2.** For a first try use a stick whose files you have elsewhere too.

- From the unit to a stick: any file or folder. From a stick to the unit: into **My files**, a folder of its own on the hard disk.
- It moves and deletes only on sticks and in My files. All other folders of the unit are view only.
- From 0.1.2: whole folders, chosen volumes or everything it can read go to a stick, and **Tree to USB** writes a list of the unit's whole folder tree there. That part is by Lucas Sacramento. A copy of everything has private data in it.
- If a picture on a stick or in the unit's folders says "This picture cannot be shown", copy it to **My files** and open it there.
- Leave the stick in while it copies. Uninstalling the app may delete My files.

| ![Places](images/files-places.png) | ![Chosen files](images/files-chosen.png) |
|---|---|
| USB sticks and the unit's folders | Files on a stick, to copy, move or delete |

[More about it, with all pictures](https://github.com/AYastrebov/sensus-files/tree/v0.1.2#readme).

## NES Player

Plays games for the Nintendo Entertainment System from a USB stick. **No car has run it yet, and it has no games in it**: put `.nes` files that you may use on the stick, at its top or in folders.

- **Copy** puts a game on the unit's hard disk, **Copy all** every one: then you need the stick no more. **Remove** deletes only that copy.
- **Only while parked.** A game waits as soon as the unit says that the car drives. If the unit does not say, the app asks you each time, and cannot stop a game by itself.
- It takes the car's music output during a game, so the radio stops until you pause.
- Nothing is saved yet: a game begins anew each time. No gamepads.

| ![The games](images/nes-list.png) | ![A game](images/nes-game.png) |
|---|---|
| The games on the unit and on a stick | A game, with its pad |

The game shown is [Thwaite](https://github.com/pinobatch/thwaite-nes) by Damian Yerrick (GPL 3.0 or later); it is not part of the app. Not affiliated with Nintendo.
[More about it, and what its log tells](https://github.com/AYastrebov/sensus-nes/tree/v0.1.2-beta#readme).

## Booboink

**For adults.** An interactive 3D bust in a red bikini top, on Jelly's springs: drag one side into the other and it boinks, lift it or let it swing back. Four looks: studio, soap bubble, liquid metal and a stress map.
**It has run in one car, an IHU 3.2.** If a unit is too slow for it, it leaves out smooth edges, the satin sheen and resolution by itself. **Only while parked:** it cannot tell whether the car drives. It makes no sound and does not go online.
The idea, the springs and the looks owe much to [Booboink](https://github.com/SlimeCodex/Booboink) by SlimeCodex (MIT); this is an unofficial app for the Sensus screen, not theirs.

| ![Booboink](images/booboink-full.png) | ![Liquid metal](images/booboink-metal.png) |
|---|---|
| Studio | Liquid metal |

The pictures and the speed in them are from the PC simulator. [More about it, and how it is made](https://github.com/AYastrebov/sensus-boink/tree/v0.2.0#readme).

## If you try one in a car

Please [say how it went](../../issues), with your IHU version. The apps write a log: with a USB stick plugged in while the app is open, it
is on the stick as `SlintShowcase.log`, `Stopwatch.log`, `Files.log`, `NESPlayer.log` or `Booboink.log`, and the log of the run before, which tells about a crash, as `...-before.log`.

The Showcase from 0.1.10 on, Files, NES Player and Booboink also keep the logs of the last ten runs on the unit, in `\HDD3\homebrew\logs`, the folder that Homebrew's own apps use. Other apps can read them there, and
RemoteLogger sends them to your server if you have set it up. If the app fails, the log says where. It never holds the car's position, and never names a file.

## Make your own app

**[sensus-kit](https://github.com/AYastrebov/sensus-kit)** has what Stopwatch, Files, NES Player and Booboink are made with: the view program, the build, a simulator, and a script that starts a new app in a repository of its own, with a page in QML.
**[sensus-slint](https://github.com/AYastrebov/sensus-slint)** has the same for apps in Rust with Slint, like the Showcase: components, and a skill for coding agents.

Each app's own repository has its source, its changes and the package of every version: [sensus-stopwatch](https://github.com/AYastrebov/sensus-stopwatch), [sensus-files](https://github.com/AYastrebov/sensus-files), [sensus-nes](https://github.com/AYastrebov/sensus-nes), [sensus-boink](https://github.com/AYastrebov/sensus-boink).

## What is here

| | |
|---|---|
| `spappstore.json`, `packages/` | what Homebrew reads; written by [`repo-tool.py`](https://github.com/aaayd/SPAppstore-SampleRepo) |
| `images/` | the pictures above |
| `AGENTS.md` | rules for working on this repository, for agents and people |

Not affiliated with Volvo or SixtyFPS.
