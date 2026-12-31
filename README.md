# AYastrebov's Sensus apps

Apps for Volvo Sensus head units (IHU), for [Homebrew](https://github.com/aaayd/SPAppstore), the app installer that runs on the unit.

> [!CAUTION]
> **Unofficial software can permanently damage a head unit.** You use this at your own risk, without any warranty. **Use it only while parked.**

**Files 0.1.5 and Booboink 0.2.1 are stable by the maintainer's decision. Earlier versions of both have run in a car (0.1.2-beta and 0.2.0-beta); no report names these two yet. The others are betas.** The versions before stay in Homebrew to go back to. What has been tried in a car so far:

| | IHU 3.2 | IHU 3.0 | IHU 3.1 |
|---|---|---|---|
| Stopwatch | not tried | not tried | not tried |
| Files | 0.1.2-beta worked in one car; 0.1.2 differs only in a line of its log. 0.1.5: no report yet | not tried | not tried |
| NES Player | not tried | not tried | not tried |
| Booboink | 0.2.0-beta worked in one car; 0.2.0 is the same program. 0.2.1: no report yet | not tried | not tried |

Everything else was tested on a PC only. With an IHU 3.0 or 3.1, read [If a unit keeps restarting](#if-a-unit-keeps-restarting) before you install Homebrew.

| App | Version | IHU | Source and licence |
|---|---|---|---|
| Stopwatch | 0.1.9-beta | 3.2 | [Source](https://github.com/AYastrebov/sensus-stopwatch/tree/v0.1.9-beta), [MIT](https://github.com/AYastrebov/sensus-stopwatch/blob/v0.1.9-beta/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-stopwatch/blob/v0.1.9-beta/THIRD-PARTY.md) |
| Files | 0.1.5 | 3.2 | [Source](https://github.com/AYastrebov/sensus-files/tree/v0.1.5), [MIT](https://github.com/AYastrebov/sensus-files/blob/v0.1.5/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-files/blob/v0.1.5/THIRD-PARTY.md) |
| NES Player | 0.2.1-beta | 3.2 | [Source](https://github.com/AYastrebov/sensus-nes/tree/v0.2.1-beta), [GPL 2.0](https://github.com/AYastrebov/sensus-nes/blob/v0.2.1-beta/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-nes/blob/v0.2.1-beta/THIRD-PARTY.md) |
| Booboink | 0.2.1 | 3.2 | [Source](https://github.com/AYastrebov/sensus-boink/tree/v0.2.1), [MIT](https://github.com/AYastrebov/sensus-boink/blob/v0.2.1/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-boink/blob/v0.2.1/THIRD-PARTY.md) |

Each app has a repository of its own; the packages are the ones GitHub built from the tag, attached to the release there. **Stopwatch and NES Player are here without a report from a car**, by the maintainer's decision: Stopwatch 0.1.9-beta and NES Player 0.2.1-beta since 2026-12-31.
Homebrew can go back to Files [0.1.2](https://github.com/AYastrebov/sensus-files/tree/v0.1.2) and [0.1.2-beta](https://github.com/AYastrebov/sensus-files/tree/v0.1.2-beta), to Booboink [0.2.0](https://github.com/AYastrebov/sensus-boink/tree/v0.2.0),
to NES Player [0.1.2-beta](https://github.com/AYastrebov/sensus-nes/tree/v0.1.2-beta), which saves nothing, and to Stopwatch [0.1.4-beta](https://github.com/AYastrebov/sensus-slint/tree/stopwatch-0.1.4-beta/apps/stopwatch-tile) and 0.1.3-beta.
The source of Stopwatch 0.1.3 is [in this repository's history](https://github.com/AYastrebov/sensus-apps/tree/529146b/source).
**The Slint Showcase is only in the branch `beta` since 2026-12-31**: choose that branch in Homebrew for its updates. One that is installed stays as it is.

**More in the branch `beta`**, none of it tried in a car but for an early Showcase:

- [Jelly](https://ayastrebov.github.io/sensus-jelly/): a wobbling jelly to drag and poke
- [VolvAmp](https://ayastrebov.github.io/sensus-volvamp/): a music player that opens Winamp3 skins
- [Quake II](https://ayastrebov.github.io/sensus-quake2/): the game, with touch controls or an Xbox pad; you bring its data
- [Slint Showcase](https://ayastrebov.github.io/sensus-slint/): a demo of the Slint toolkit

**Not in this store: [Gamepad](https://ayastrebov.github.io/sensus-gamepad/)**, the driver for an Xbox One pad on USB, an alpha for people who know what they are doing. The driver was reported to work in one car, details not known yet. Quake II uses it.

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

## Stopwatch

Start, stop, laps and reset. It goes on counting while its tile is closed, and if the unit ends the app, the time and laps are there when it is opened again. After a restart of the unit it comes back stopped,
at the last time it saved.
From 0.1.9 it looks like the unit's own screens, with a new icon.

| ![Open tile](images/stopwatch-tile.png) | ![Full screen](images/stopwatch-full.png) |
|---|---|
| The open tile, running | Full screen, with all laps |

[A short tour](https://ayastrebov.github.io/sensus-stopwatch/). [More about it](https://github.com/AYastrebov/sensus-stopwatch/tree/v0.1.9-beta#readme).

## Files

A file manager: it shows USB sticks and the unit's folders, with pictures and texts, and copies between them. **It has run in one car, an IHU 3.2.** For a first try use a stick whose files you have elsewhere too.

- From the unit to a stick: any file or folder. From a stick to the unit: into **My files**, a folder of its own on the hard disk.
- It moves and deletes only on sticks and in My files. All other folders of the unit are view only.
- From 0.1.2: whole folders, chosen volumes or everything it can read go to a stick, and **Tree to USB** writes a list of the unit's whole folder tree there. That part is by Lucas Sacramento. A copy of everything has private data in it.
- From 0.1.5: a look after the unit's own screens with a new icon, and protection against a fault of the unit's system that can close an app. The part that talks to the unit is new too: a report from a car, good or bad, is welcome.
- If a picture on a stick or in the unit's folders says "This picture cannot be shown", copy it to **My files** and open it there.
- Leave the stick in while it copies. Uninstalling the app may delete My files.

| ![Places](images/files-places.png) | ![Chosen files](images/files-chosen.png) |
|---|---|
| USB sticks and the unit's folders | Files on a stick, to copy, move or delete |

The pictures are from the unit's own system in an emulator on a PC, with made-up files. [A short tour](https://ayastrebov.github.io/sensus-files/). [More about it, with all pictures](https://github.com/AYastrebov/sensus-files/tree/v0.1.5#readme).

## NES Player

Plays games for the Nintendo Entertainment System from a USB stick. **No car has run it yet, and it has no games in it**: put `.nes` files that you may use on the stick, at its top or in folders.

- **Copy** puts a game on the unit's hard disk, **Copy all** every one: then you need the stick no more. **Remove** deletes only that copy.
- **Only while parked.** A game waits as soon as the unit says that the car drives. If the unit does not say, the app asks you each time, and cannot stop a game by itself.
- It takes the car's music output during a game, so the radio stops until you pause.
- From 0.2.1 it looks like the unit's own screens, with a new icon and a dark pad. Every button is where it was.
- From 0.2.0: a game goes on where you left it, one place for each game, and the battery memory of its cartridge is kept. No gamepads.

| ![The games](images/nes-list.png) | ![A game](images/nes-game.png) |
|---|---|
| The games on the unit and on a stick | A game, with its pad |

The game shown is [Thwaite](https://github.com/pinobatch/thwaite-nes) by Damian Yerrick (GPL 3.0 or later); it is not part of the app. The pictures are from the unit's own system in an emulator on a PC. Not affiliated with Nintendo.
[A short tour](https://ayastrebov.github.io/sensus-nes/). [More about it, and what its log tells](https://github.com/AYastrebov/sensus-nes/tree/v0.2.1-beta#readme).

## Booboink

**For adults.** An interactive 3D bust in a red bikini top, on Jelly's springs: drag one side into the other and it boinks, lift it or let it swing back. Four looks: studio, soap bubble, liquid metal and a stress map.
**It has run in one car, an IHU 3.2.** If a unit is too slow for it, it leaves out smooth edges, the satin sheen and resolution by itself. **Only while parked:** it cannot tell whether the car drives. It makes no sound and does not go online.
From 0.2.1 it is protected against a fault of the unit's system that can close an app.
The idea, the springs and the looks owe much to [Booboink](https://github.com/SlimeCodex/Booboink) by SlimeCodex (MIT); this is an unofficial app for the Sensus screen, not theirs.

| ![Booboink](images/booboink-full.png) | ![Liquid metal](images/booboink-metal.png) |
|---|---|
| Studio | Liquid metal |

The pictures and the speed in them are from the PC simulator. [A short tour](https://ayastrebov.github.io/sensus-boink/). [More about it, and how it is made](https://github.com/AYastrebov/sensus-boink/tree/v0.2.1#readme).

## If you try one in a car

Please [say how it went](../../issues), with your IHU version. The apps write a log: with a USB stick plugged in while the app is open, it
is on the stick as `Stopwatch.log`, `Files.log`, `NESPlayer.log` or `Booboink.log`, and the log of the run before, which tells about a crash, as `...-before.log`.

All four also keep the logs of the last ten runs on the unit, in `\HDD3\homebrew\logs`, the folder that Homebrew's own apps use. Other apps can read them there, and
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
