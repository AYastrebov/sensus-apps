# AYastrebov's Sensus apps

Apps for Volvo Sensus head units (IHU), for [Homebrew](https://github.com/aaayd/SPAppstore), the app installer that runs on the unit.

> [!CAUTION]
> Unofficial software can damage a head unit, and nothing here comes with a warranty. **These are betas: Slint Showcase 0.1.0
> has run in one car, everything later and the Stopwatch in a PC simulator only.** Read [Homebrew's own warnings](https://github.com/aaayd/SPAppstore#readme) first, above all with an IHU 3.0 or 3.1.

| App | Version | IHU | Source and licence |
|---|---|---|---|
| Slint Showcase | 0.1.4-beta | 3.2 | [Source](source/apps/slint-showcase), [GPL 3.0](LICENSE), with [other people's parts](source/apps/slint-showcase/THIRD-PARTY.md) |
| Stopwatch | 0.1.2-beta | 3.2 | [Source](source/apps/stopwatch-tile), [MIT](source/apps/stopwatch-tile/LICENSE), with [other people's parts](source/apps/stopwatch-tile/THIRD-PARTY.md) |

## Install

In Homebrew: **Repositories**, **Add repository**, type `AYastrebov/sensus-apps`, **Add**. Then **Apps**, choose one, **Install**.

## Slint Showcase

A demo of the [Slint](https://slint.dev) user interface toolkit, written in Rust: controls, an on-screen keyboard, work on a second thread, animations, gauges and lists, with
themes: dark, light and night, six colours and three kinds of corners. The choice is kept for the next start. The gauges show made-up values. Use it while parked.

![Controls, keyboard, gauges, themes and the open tile, in the simulator](images/slint-showcase.png)

The **About** page shows how fast the unit draws.

## Stopwatch

Start, stop, laps and reset. It goes on counting while its tile is closed.

![The open tile and the full screen, in the simulator](images/stopwatch.png)

## If you try one in a car

Please [say how it went](../../issues), with your IHU version. The apps write a log: with a USB stick plugged in while the app is open, it
is on the stick as `SlintShowcase.log` or `Stopwatch.log`, and the log of the run before, which tells about a crash, as `...-before.log`.

## Make your own app

The repository can start a Rust + Slint app for you: a counter with an open tile, a full screen, a text field with an on-screen keyboard,
saved values, a way to do slow work on a second thread, icons and tests. On Linux, with
clang, lld, llvm, make, rustup, uv and ImageMagick:

```sh
git clone https://github.com/AYastrebov/sensus-apps && cd sensus-apps/source
make -C OpenIHU/sdk libs
skills/sensus-slint/scripts/new-app.py "Fuel Log" --id 0xB7 --author "Your name"
make -C apps/fuel-log test     # in the simulator
```

Choose an ID from `0x50` to `0xFF` that no other app in the store has. [`SKILL.md`](source/skills/sensus-slint/SKILL.md) explains the rest and
[`SLINT.md`](source/skills/sensus-slint/SLINT.md) lists what Slint does differently here. Both are written as a skill for coding agents such as
Claude Code, and can be read by people too. An app made this way is under the GPL 3.0, because of Slint; for one without it, start from the
[Stopwatch](source/apps/stopwatch-tile) (QML, MIT).

## What is here

| | |
|---|---|
| `spappstore.json`, `packages/` | what Homebrew reads; written by [`repo-tool.py`](https://github.com/aaayd/SPAppstore-SampleRepo) |
| `source/` | all that is needed to build the apps, with the parts of the [OpenIHU SDK](https://github.com/x119/OpenIHU) (MIT) they use. [How to build](source/apps/slint-showcase/README.md#building) |
| `source/skills/` | the skill for making new apps |
| `AGENTS.md` | rules for working on this repository, for agents and people |

Not affiliated with Volvo or SixtyFPS.
