# Stopwatch

A stopwatch with lap times for Volvo Sensus head units (IHU). **Beta: it has run in a PC simulator only, not in a car.**

The open tile has start, stop, lap, reset and the last lap; full screen lists all laps, each with its own time and the total. Reset asks once more
before it wipes the time. The app goes on
counting while the tile is closed, and a correction of the car's clock does not change it. The unit may still end an app it needs the
memory of; the time is then lost. If Homebrew starts it with the car and it fails early three times in a row, it does nothing during the unit's first five minutes; an update gets a new try.

The app is `qml/`: QtQuick 2.0 for the unit's Qt 5.1. `host/host.cpp` is the program the unit starts; it opens the window, answers the
HMI, and gives the QML its place on the screen and a clock. It shares some files with `../slint-showcase/host`. With a USB stick plugged in while
the app is open, its log is on the stick as `Stopwatch.log`, and that of the run before as `Stopwatch-before.log`.

## Building

On Linux, with clang, lld, llvm, make, Python 3 and uv:

```sh
make -C ../../OpenIHU/sdk libs     # once
make            # build/pkg, the package
make test       # the program in the simulator, also with a unit that fails; the QML in the PC's Qt
make dist       # the package as a zip
```

## Licence

[MIT](LICENSE), with [other people's parts](THIRD-PARTY.md).
