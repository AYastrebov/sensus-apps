# sensus-apps

A Homebrew (SPAppstore) repository for Volvo Sensus head units (IHU): Windows CE 7 on ARM, Qt 5.1.0, 768x1024 portrait. Not Android.
**`main` is live:** units read `spappstore.json` and `packages/` straight from it, so a push there is a release.
**Beta first:** a new version of an app goes to the branch `beta`, which testers choose in Homebrew, and to `main` after somebody reports that it works in a car. Exception: a fix for something
that can harm a unit or lock a user out, if the maintainer decides so. Docs alone may go straight to `main`.

## Layout

- `spappstore.json`, `packages/`: written by `repo-tool.py`. Change them only through it; the index holds each package's size and SHA-256.
- `source/`: the complete source of the published packages. The GPL requires it to match them, so both change in the same commit.
  It is exported from the maintainer's workspace: tell the maintainer about a change made here, or the next export overwrites it.
- `source/apps/slint-showcase`: the app. `src/` and `ui/` are Rust and Slint, `host/` is the C++ Qt host, `app.conf` feeds the manifest.
- `source/apps/stopwatch-tile`: a QML app. `qml/` is all of it; its `host/` is the showcase's without the drawing. **The smaller start for a new
  app.** It takes `qt51.h`, `qt.imports` and `rt64.c` from `slint-showcase/host`, so a change there needs both apps' tests.
- `source/apps/slint-showcase/ui/kit` and `src/shell.rs`: the components and the Slint side that every Rust app here shares. After a change there, or to `KIT.md` or
  `source/sim/ihu_look.py`, run `source/skills/sensus-slint/scripts/kit-check.py`: every line must say PASS.
- `source/sim/ihu_look.py`: uses an app by the names on its screen, prints the screen as text and lists its mistakes. Look at each screen you change with it.
- `source/apps/slint-showcase/tests/run.py`: `USE` has scenes by name, `DRAWN` what only pixels tell, `TIMED` what must happen at a moment. A new scene must `expect` something: one that only taps proves nothing.
- `source/skills/sensus-slint`: an agent skill for making and changing Rust + Slint apps here. Read its `SKILL.md` for such work;
  `scripts/new-app.py` starts an app in `source/apps` and copies the host from `slint-showcase`, so after a change to that host, its
  Makefile or the skill, make a trial app, run its tests (12 PASS lines) and delete it.
- `source/third_party/bearssl`: BearSSL (MIT), for the showcase's Car page. Keep it unmodified.
- `source/OpenIHU/sdk`: other people's code (x119/OpenIHU, MIT). Keep it unmodified.

## Build and test

Linux with clang, lld, llvm, make, rustup and uv; ImageMagick for icons. `rust-toolchain.toml` pins the nightly: newer ones may refuse the target's flags.

```sh
make -C source/OpenIHU/sdk libs            # once per clone
make -C source/apps/slint-showcase test    # builds, then scripted runs; must end in "97 of 97 passed", in about 4 min; needs internet; ONLY=gps for a part
make -C source/apps/stopwatch-tile test    # expect 6 PASS lines
python3 source/tools/test.py               # after a change to source/tools, a Makefile, new-app.py or icons.py
source/sim/ihu_cover.py source/apps/slint-showcase    # which lines no test runs, about 7 min
make -C source/apps/slint-showcase run     # by hand in the simulator
make -C source/apps/slint-showcase dist    # package zip in dist/; the stopwatch has it too
```

`make usb` needs a packer that is not in this repository.

The simulator runs the real ARM program against stand-ins for Qt and the HMI. A pass says nothing about installing, starting from the
launcher, or speed on a unit. So far Showcase 0.1.0 has run in one car, with an IHU 3.2. Say "simulator only" of
any other version until somebody reports a run in a car, with the IHU version.

## Rules that keep a unit working

- Build for the Cortex-A9 of the IHU 3.0: it has no `sdiv`, `udiv` or `vfma`, and a program that uses them crashes there. The Makefile
  sets the flags, `source/tools/ihu-a9-check.py` looks through the finished program; the tests run on both an A9 and an A15.
- No background service (`ServiceProcessName`): the unit starts it at every boot, so a crash in it can restart the unit endlessly, as reported of Homebrew up to 1.1.3 on the IHU 3.0
  and 3.1. `ihu-manifest.py` refuses one, and a second program in a package. Keep both checks.
- `slint-showcase/host/guard.h` keeps an app that Homebrew starts with the car from failing at every boot. It runs before Qt and the HMI in `ihu_main`: put nothing in front of it. The test
  `loop` (`source/sim/ihu_loop.py`) must pass in every app, and so must `trouble` (`source/sim/ihu_trouble.py`): no memory, no disk, no picture.
- `PackageID` identifies an app: keep it for ever. Taken here: `0xB5` Slint Showcase, `0xB6` Stopwatch. A new app needs its own, from `0x50` to `0xFF`.
- `IHU` in `app.conf` lists only versions with evidence. Now 3.2: other apps that start the same way run there.
- Icons need a margin (62 of 84 pixels, 60 of 80, 126 of 176), or they cover the name in the car's menu. The top 179 pixels of the open
  tile get no touches: the app draws its logo and title there.
- Car data: the showcase has the position, the driving state, the unit's night setting and its language. Add others (car signals) only once a car has shown that the call works. Going online and the position: only when the user presses a button. A call of the unit that an app makes by itself after a start needs a mark on the disk during it, every time, as in `src/car.rs`: if it ends the app, the next start must leave it out. Never log a position, since testers pass their logs on. Say in `README.md` which
  hosts an app talks to and what it does to the firewall.
- Imports must exist on the unit. `ihu-check.py` runs in the build and refuses compiler helpers and relocations the unit lacks; it only lists the other imports. **It cannot tell whether a name exists on a unit**, and the
  simulator forgives a wrong Qt signature: compare a new line in `host/qt.imports` or `GetProcAddressW` with a unit's export list.
- A program that fails a check is deleted by make. Keep `.DELETE_ON_ERROR:` and `ihu-a9-check.py` in every app's Makefile.
- `host/qt51.h` declares Qt 5.1.0 by hand. Check any addition against the 5.1.0 source: a wrong virtual order crashes only on the unit.

## Release

`repo-tool.py` comes from [SPAppstore-SampleRepo](https://github.com/aaayd/SPAppstore-SampleRepo). Its licence is noncommercial: run it
from outside this repository and do not commit it.

1. Raise `Version` (a whole number; no update is offered without it) and `VersionName` in `app.conf`, and for the showcase `version` in `Cargo.toml`.
2. `make test`, then `make dist`.
3. `python3 repo-tool.py add . <package zip>`, then `python3 repo-tool.py check .`: it must end in "all good".
4. Make `source/` match what the package was built from, and update the version and IHU column in `README.md`. `make shots` in the showcase
   makes the pictures for `images/`.
5. Commit to `beta` (made from `main`, so that it lists the other apps too) and push it, then `python3 repo-tool.py check AYastrebov/sensus-apps@beta`, which downloads what units get.
   After a good report from a car: merge `beta` into `main`, update the table of tried versions in `README.md`, push, and check without `@beta`. GitHub may serve the old
   files for up to 5 minutes.

A new app also needs its row, section and picture in `README.md`, its ID in the rules above, and its source in `source/apps`. A push that leaves
`packages/` and `spappstore.json` alone, such as one to the docs, gives nobody an update.

## Licences

The showcase is GPL-3.0-only, because it uses Slint under the GPL; its `host/` and the stopwatch are MIT, so keep GPL code out of them. SensusDoom (GPL-2.0) and SPAppstore (noncommercial) may be
read for facts, but their code cannot be copied in. After changing dependencies, `licences.py` rewrites `THIRD-PARTY.md`.
