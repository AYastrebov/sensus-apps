# AYastrebov's Sensus apps

Apps for Volvo Sensus head units (IHU), for [Homebrew](https://github.com/aaayd/SPAppstore), the app installer that runs on the unit.

> [!CAUTION]
> Unofficial software can damage a head unit, and nothing here comes with a warranty. **These are betas: Slint Showcase 0.1.0
> has run in one car, everything later and the Stopwatch in a PC simulator only.** Read [Homebrew's own warnings](https://github.com/aaayd/SPAppstore#readme) first, above all with an IHU 3.0 or 3.1.

| App | Version | IHU | Source and licence |
|---|---|---|---|
| Slint Showcase | 0.1.3-beta | 3.2 | [Source](source/apps/slint-showcase), [GPL 3.0](LICENSE), with [other people's parts](source/apps/slint-showcase/THIRD-PARTY.md) |
| Stopwatch | 0.1.2-beta | 3.2 | [Source](source/apps/stopwatch-tile), [MIT](source/apps/stopwatch-tile/LICENSE), with [other people's parts](source/apps/stopwatch-tile/THIRD-PARTY.md) |

## Install

In Homebrew: **Repositories**, **Add repository**, type `AYastrebov/sensus-apps`, **Add**. Then **Apps**, choose one, **Install**.

## Slint Showcase

A demo of the [Slint](https://slint.dev) user interface toolkit, written in Rust: controls, animations, gauges and lists, with
themes: dark, light and night, in six colours. The choice is kept for the next start. The gauges show made-up values. Use it while parked.

![Controls, motion, gauges and the open tile, in the simulator](images/slint-showcase.png)

The **About** page shows how fast the unit draws.

## Stopwatch

Start, stop, laps and reset. It goes on counting while its tile is closed.

![The open tile and the full screen, in the simulator](images/stopwatch.png)

## If you try one in a car

Please [say how it went](../../issues), with your IHU version. The apps write a log: with a USB stick plugged in while the app is open, it
is on the stick as `SlintShowcase.log` or `Stopwatch.log`, and the log of the run before, which tells about a crash, as `...-before.log`.

## What is here

| | |
|---|---|
| `spappstore.json`, `packages/` | what Homebrew reads; written by [`repo-tool.py`](https://github.com/aaayd/SPAppstore-SampleRepo) |
| `source/` | all that is needed to build the apps, with the parts of the [OpenIHU SDK](https://github.com/x119/OpenIHU) (MIT) they use. [How to build](source/apps/slint-showcase/README.md#building) |

Not affiliated with Volvo or SixtyFPS.
