# AYastrebov's Sensus apps

Apps for Volvo Sensus head units (IHU), for [Homebrew](https://github.com/aaayd/SPAppstore), the app installer that runs on the unit.

> [!CAUTION]
> **Unofficial software can permanently damage a head unit.** You use this at your own risk, without any warranty. **Use it only while parked.**

**Files 0.1.5 and Booboink 0.2.1 are stable by the maintainer's decision. Earlier versions of both have run in a car (0.1.2-beta and 0.2.0-beta); no report names these two yet. The other apps are betas.** What has been tried in a car so far:

| | IHU 3.2 | IHU 3.0 | IHU 3.1 |
|---|---|---|---|
| Slint Showcase | 0.1.0 worked in one car; no report yet that names a later version | not tried | not tried |
| Stopwatch | not tried | not tried | not tried |
| Files | 0.1.2-beta worked in one car; 0.1.2 differs only in a line of its log. 0.1.3-beta to 0.1.5: not tried | not tried | not tried |
| NES Player | not tried | not tried | not tried |
| Jelly | not tried | not tried | not tried |
| Booboink | 0.2.0-beta worked in one car; 0.2.0 is the same program. 0.2.1-beta and 0.2.1: not tried | not tried | not tried |
| VolvAmp | not tried | not tried | not tried |
| Quake II | not tried | not tried | not tried |
| Gracenote Restore | not tried | not tried | not tried |

Everything else was tested on a PC only.

**Not in this store: [Gamepad](https://ayastrebov.github.io/sensus-gamepad/)**, the driver for an Xbox One pad on USB, an alpha for people who know what they are doing. The driver was reported to work in one car, details not known yet. Quake II uses it.

**New on 2026-12-30:** Showcase 0.1.12, Stopwatch 0.1.8, Files 0.1.3, NES Player 0.2.0, Jelly 0.1.2 and Booboink 0.2.1 are protected against a fault of the unit's own system, which can make an app skip a few instructions and close. It was seen in an emulation of the unit on a PC; whether it happens in a car is not known.

With an IHU 3.0 or 3.1, read [If a unit keeps restarting](#if-a-unit-keeps-restarting) before you install Homebrew.

| App | Version | IHU | Source and licence |
|---|---|---|---|
| Slint Showcase | 0.1.12-beta | 3.2 | [Source](https://github.com/AYastrebov/sensus-slint/tree/slint-showcase-0.1.12-beta/apps/slint-showcase), [GPL 3.0](LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-slint/blob/slint-showcase-0.1.12-beta/apps/slint-showcase/THIRD-PARTY.md) |
| Stopwatch | 0.1.9-beta | 3.2 | [Source](https://github.com/AYastrebov/sensus-stopwatch/tree/v0.1.9-beta), [MIT](https://github.com/AYastrebov/sensus-stopwatch/blob/v0.1.9-beta/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-stopwatch/blob/v0.1.9-beta/THIRD-PARTY.md) |
| Files | 0.1.5 | 3.2 | [Source](https://github.com/AYastrebov/sensus-files/tree/v0.1.5), [MIT](https://github.com/AYastrebov/sensus-files/blob/v0.1.5/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-files/blob/v0.1.5/THIRD-PARTY.md) |
| NES Player | 0.2.1-beta | 3.2 | [Source](https://github.com/AYastrebov/sensus-nes/tree/v0.2.1-beta), [GPL 2.0](https://github.com/AYastrebov/sensus-nes/blob/v0.2.1-beta/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-nes/blob/v0.2.1-beta/THIRD-PARTY.md) |
| Jelly | 0.1.2-beta | 3.2 | [Source](https://github.com/AYastrebov/sensus-jelly/tree/v0.1.2-beta), [MIT](https://github.com/AYastrebov/sensus-jelly/blob/v0.1.2-beta/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-jelly/blob/v0.1.2-beta/THIRD-PARTY.md) |
| Booboink | 0.2.1 | 3.2 | [Source](https://github.com/AYastrebov/sensus-boink/tree/v0.2.1), [MIT](https://github.com/AYastrebov/sensus-boink/blob/v0.2.1/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-boink/blob/v0.2.1/THIRD-PARTY.md) |
| VolvAmp | 0.1.4-beta | 3.2 | [Source](https://github.com/AYastrebov/sensus-volvamp/tree/v0.1.4-beta), [MIT](https://github.com/AYastrebov/sensus-volvamp/blob/v0.1.4-beta/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-volvamp/blob/v0.1.4-beta/THIRD-PARTY.md) |
| Quake II | 0.1.1-beta | 3.2 | [Source](https://github.com/AYastrebov/sensus-quake2/tree/v0.1.1-beta), [GPL 2.0](https://github.com/AYastrebov/sensus-quake2/blob/v0.1.1-beta/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-quake2/blob/v0.1.1-beta/THIRD-PARTY.md) |
| Gracenote Restore | 0.1.0-beta | 3.2 | [Source](https://github.com/AYastrebov/sensus-gracenote-restore/tree/v0.1.0-beta), [MIT](https://github.com/AYastrebov/sensus-gracenote-restore/blob/v0.1.0-beta/LICENSE), with [other people's parts](https://github.com/AYastrebov/sensus-gracenote-restore/blob/v0.1.0-beta/THIRD-PARTY.md) |

Stopwatch, Files, NES Player, Jelly, Booboink, VolvAmp, Quake II and Gracenote Restore have repositories of their own (the first since 2026-12-27); their packages from then on are the ones GitHub built from the tag, attached to the release there.
The source of the older versions that Homebrew can go back to, in the app's own repository or in **[sensus-slint](https://github.com/AYastrebov/sensus-slint)**, under the tag with its number:
Showcase [0.1.11](https://github.com/AYastrebov/sensus-slint/tree/slint-showcase-0.1.11-beta/apps/slint-showcase), [0.1.10](https://github.com/AYastrebov/sensus-slint/tree/slint-showcase-0.1.10-beta/apps/slint-showcase), [0.1.9](https://github.com/AYastrebov/sensus-slint/tree/slint-showcase-0.1.9-beta/apps/slint-showcase) and [0.1.8](https://github.com/AYastrebov/sensus-slint/tree/slint-showcase-0.1.8-beta/apps/slint-showcase),
Stopwatch [0.1.8](https://github.com/AYastrebov/sensus-stopwatch/tree/v0.1.8-beta), [0.1.7](https://github.com/AYastrebov/sensus-stopwatch/tree/v0.1.7-beta), [0.1.6](https://github.com/AYastrebov/sensus-slint/tree/stopwatch-0.1.6-beta/apps/stopwatch-tile), [0.1.5](https://github.com/AYastrebov/sensus-slint/tree/stopwatch-0.1.5-beta/apps/stopwatch-tile) and [0.1.4](https://github.com/AYastrebov/sensus-slint/tree/stopwatch-0.1.4-beta/apps/stopwatch-tile),
Files [0.1.5-beta](https://github.com/AYastrebov/sensus-files/tree/v0.1.5-beta), [0.1.4](https://github.com/AYastrebov/sensus-files/tree/v0.1.4-beta), [0.1.3](https://github.com/AYastrebov/sensus-files/tree/v0.1.3-beta), [0.1.2](https://github.com/AYastrebov/sensus-files/tree/v0.1.2), [0.1.2-beta](https://github.com/AYastrebov/sensus-files/tree/v0.1.2-beta), [0.1.1](https://github.com/AYastrebov/sensus-files/tree/v0.1.1-beta) and [0.1.0](https://github.com/AYastrebov/sensus-slint/tree/files-0.1.0-beta/apps/files),
Booboink [0.2.1-beta](https://github.com/AYastrebov/sensus-boink/tree/v0.2.1-beta), [0.2.0](https://github.com/AYastrebov/sensus-boink/tree/v0.2.0) and [0.2.0-beta](https://github.com/AYastrebov/sensus-boink/tree/v0.2.0-beta),
NES Player [0.2.0](https://github.com/AYastrebov/sensus-nes/tree/v0.2.0-beta), [0.1.2](https://github.com/AYastrebov/sensus-nes/tree/v0.1.2-beta), [0.1.1](https://github.com/AYastrebov/sensus-slint/tree/nes-0.1.1-beta/apps/nes) and [0.1.0](https://github.com/AYastrebov/sensus-slint/tree/nes-0.1.0-beta/apps/nes). That of Showcase 0.1.7 and Stopwatch 0.1.3 is
[in this repository's history](https://github.com/AYastrebov/sensus-apps/tree/529146b/source).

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

Start, stop, laps and reset. It goes on counting while its tile is closed, and if the unit ends the app, the time and laps are there when it is opened again. After a restart of the unit it comes back stopped,
at the last time it saved.
From 0.1.9 it looks like the unit's own screens, with a new icon.

| ![Open tile](images/stopwatch-tile.png) | ![Full screen](images/stopwatch-full.png) |
|---|---|
| The open tile, running | Full screen, with all laps |

[A short tour](https://ayastrebov.github.io/sensus-stopwatch/). [More about it](https://github.com/AYastrebov/sensus-stopwatch/tree/v0.1.9-beta#readme).

## Files

A file manager: it shows USB sticks and the unit's folders, with pictures and texts, and copies between them. **It has run in one car, an IHU 3.2.** For a first try use a stick whose files you have elsewhere too.

- From 0.1.4 it looks like the unit's own screens, with a new icon. What it does is the same.
- 0.1.5 does the same too, but its part that talks to the unit is new: a report from a car, good or bad, is welcome.
- From the unit to a stick: any file or folder. From a stick to the unit: into **My files**, a folder of its own on the hard disk.
- It moves and deletes only on sticks and in My files. All other folders of the unit are view only.
- From 0.1.2: whole folders, chosen volumes or everything it can read go to a stick, and **Tree to USB** writes a list of the unit's whole folder tree there. That part is by Lucas Sacramento. A copy of everything has private data in it.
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

## Jelly

A wobbling jelly to drag and poke, in four looks: red gel, soap bubble, liquid metal, and a map of its own stress. **No car has run it yet**, and nobody knows how fast it is on a unit: if it is too slow, it leaves out
smooth edges, bubbles and resolution by itself, and its log says how long a frame takes. **Only while parked:** it cannot tell whether the car drives. It makes no sound and does not go online.

| ![Jelly](images/jelly-full.png) | ![Soap bubble](images/jelly-soap.png) |
|---|---|
| Jelly | The same body as a soap bubble |

The pictures and the speed in them are from the unit's own system in an emulator on a PC. [A short tour](https://ayastrebov.github.io/sensus-jelly/). [More about it, and how it is made](https://github.com/AYastrebov/sensus-jelly/tree/v0.1.2-beta#readme). The versions before, to go back to: [0.1.1](https://github.com/AYastrebov/sensus-jelly/tree/v0.1.1-beta) and [0.1.0](https://github.com/AYastrebov/sensus-jelly/tree/v0.1.0-beta).

## Booboink

**For adults.** An interactive 3D bust in a red bikini top, on Jelly's springs: drag one side into the other and it boinks, lift it or let it swing back. Four looks: studio, soap bubble, liquid metal and a stress map.
**It has run in one car, an IHU 3.2.** If a unit is too slow for it, it leaves out smooth edges, the satin sheen and resolution by itself. **Only while parked:** it cannot tell whether the car drives. It makes no sound and does not go online.
The idea, the springs and the looks owe much to [Booboink](https://github.com/SlimeCodex/Booboink) by SlimeCodex (MIT); this is an unofficial app for the Sensus screen, not theirs.

| ![Booboink](images/booboink-full.png) | ![Liquid metal](images/booboink-metal.png) |
|---|---|
| Studio | Liquid metal |

The pictures and the speed in them are from the PC simulator. [A short tour](https://ayastrebov.github.io/sensus-boink/). [More about it, and how it is made](https://github.com/AYastrebov/sensus-boink/tree/v0.2.1#readme).

## VolvAmp

A music player that opens Winamp3 skins (`.wal`). It plays MP3, FLAC and WAV files from a USB stick or from the unit's own disk, also behind another app, with shuffle, repeat and a ten-band equaliser. **No car has run it yet.**

- It is a media app: it takes the media tile of the home screen, where the radio is, and the driver display shows the song and its cover.
- It has a skin of its own, in the style of the unit's screens, and a short demo song, "Megasong" by Emma M. Andersson. **Other skins are not included:** put a `.wal` on the stick, open **Files** and tap it.
- Four skins were tried; others may look wrong. Classic skins (`.wsz`) do not open.
- When the radio or the phone takes the sound, the song waits and goes on afterwards. It does not go online.
- **Files** copies songs and whole folders from a stick to the unit, where they play without the stick, and deletes them there after a second tap. 200 MB of the unit's disk always stay free. Removing the app may delete the copies.
- The part that talks to the unit is new since 0.1.3: a report from a car, good or bad, is welcome.
- **Only while parked:** it cannot tell whether the car drives.

| ![The player](images/volvamp-player.png) | ![Open tile](images/volvamp-tile.png) |
|---|---|
| The player with its list | The open tile |

The player is shown in the unit's own system in an emulator on a PC, the open tile in the PC simulator. [A short tour](https://ayastrebov.github.io/sensus-volvamp/). Winamp is a trademark of its owner; this app has nothing to do with them. [More about it, and what does not work](https://github.com/AYastrebov/sensus-volvamp/tree/v0.1.4-beta#readme). Versions before, to go back to: [0.1.3](https://github.com/AYastrebov/sensus-volvamp/tree/v0.1.3-beta), [0.1.2](https://github.com/AYastrebov/sensus-volvamp/tree/v0.1.2-beta), [0.1.1](https://github.com/AYastrebov/sensus-volvamp/tree/v0.1.1-beta), [0.1.0](https://github.com/AYastrebov/sensus-volvamp/tree/v0.1.0-beta).

## Quake II

The engine [Yamagi Quake II](https://github.com/yquake2/yquake2), with touch controls or an Xbox pad. **No car has run it yet**, and nobody knows whether a unit is fast enough for it or takes its graphics set-up at all.

- **It has no game data and does nothing without it.** Put `pak0.pak` on a FAT32 USB stick as `baseq2/pak0.pak`, from your own copy of Quake II or from id Software's [free demo](https://github.com/yquake2/yquake2/blob/master/doc/020_installation.md). The stick stays in while you play.
- **Only while parked.** It plays in full screen only and stops as soon as the unit says that the car drives. If the unit does not say, the app asks you each time, and cannot stop by itself.
- An Xbox pad needs the app [Gamepad](https://github.com/AYastrebov/sensus-gamepad), an alpha that is not in this store. With a pad the picture fills the whole app area.
- It takes the car's music output while you play. No music, no rumble and no typing yet.

| ![Quake II fills the app area](images/quake2-game-pad.png) | ![The game above, a stick and buttons below it](images/quake2-game-touch.png) | ![The question whether the car is parked](images/quake2-parked.png) |
|---|---|---|
| With an Xbox pad | With touch | Before a game |

[A short tour](https://ayastrebov.github.io/sensus-quake2/). The pictures are from the unit's own system in an emulator on a PC, with id Software's free demo; the frame rate in one of them is the PC's, not a unit's. Quake II is a trademark of id Software, which has nothing to do with this app. The game's graphics in the pictures belong to id Software and are not included in the app. [More about it, and the pad's buttons](https://github.com/AYastrebov/sensus-quake2/tree/v0.1.1-beta#readme).

## Gracenote Restore

Puts the unit's Gracenote database back, which tells it the titles of a CD. Installing an app from a USB stick removes that database: the unit takes such a file for a Gracenote update and clears the old one first. **No car has run this app yet**; in an emulated head unit on a PC it restored the whole database.

- **You need Volvo's own Gracenote update, `31667039AA.vbf`** (2.8 GB). It is not part of the app.
- **First try it without the app:** the file alone at the top of a FAT32 stick, parked, and Yes when the unit asks whether to update the Gracenote database. The emulated unit restored its database that way. The app is for a unit that does not ask, refuses, or ends without the database.
- With the app: the file in a folder `gracenote` on the stick, then **Restore**. Several minutes; keep the unit on and the stick in.
- It takes this one file only, and an old database is replaced only after the whole file has been read and found right.

| ![The open tile](images/gracenote-tile.png) | ![Full screen](images/gracenote-full.png) |
|---|---|
| The open tile | Each file of the database |

The pictures are from a PC.

## If you try one in a car

Please [say how it went](../../issues), with your IHU version. The apps write a log: with a USB stick plugged in while the app is open, it
is on the stick as `SlintShowcase.log`, `Stopwatch.log`, `Files.log`, `NESPlayer.log`, `Jelly.log`, `Booboink.log`, `VolvAmp.log` or `Quake2.log`, and the log of the run before, which tells about a crash, as `...-before.log`.

From Showcase 0.1.10, Stopwatch 0.1.6, Files 0.1.0, NES Player 0.1.0, Jelly 0.1.0, Booboink 0.2.0, VolvAmp 0.1.0 and Quake II 0.1.1 on, the logs of the last ten runs are also on the unit, in `\HDD3\homebrew\logs`, the folder that Homebrew's own apps use. Other apps can read them there, and
RemoteLogger sends them to your server if you have set it up. If the app fails, the log says where. It never holds the car's position; the Showcase's does name the test sites and the unit's language number. Those of Files, NES Player and VolvAmp never name a file.

## Make your own app

**[sensus-kit](https://github.com/AYastrebov/sensus-kit)** has what Stopwatch, Files, NES Player, Jelly, Booboink, VolvAmp and Quake II are made with: the view program, the build, a simulator, and a script that starts a new app in a repository of its own, with a page in QML.
**[sensus-slint](https://github.com/AYastrebov/sensus-slint)** has the same for apps in Rust with Slint, like the Showcase: components, and a skill for coding agents.

Each app's own repository has its source, its changes and the package of every version: [sensus-stopwatch](https://github.com/AYastrebov/sensus-stopwatch), [sensus-files](https://github.com/AYastrebov/sensus-files), [sensus-nes](https://github.com/AYastrebov/sensus-nes), [sensus-jelly](https://github.com/AYastrebov/sensus-jelly), [sensus-boink](https://github.com/AYastrebov/sensus-boink), [sensus-volvamp](https://github.com/AYastrebov/sensus-volvamp), [sensus-quake2](https://github.com/AYastrebov/sensus-quake2).

## What is here

| | |
|---|---|
| `spappstore.json`, `packages/` | what Homebrew reads; written by [`repo-tool.py`](https://github.com/aaayd/SPAppstore-SampleRepo) |
| `images/` | the pictures above |
| `AGENTS.md` | rules for working on this repository, for agents and people |

Not affiliated with Volvo or SixtyFPS.
