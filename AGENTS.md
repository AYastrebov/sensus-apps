# sensus-apps

A Homebrew (SPAppstore) repository for Volvo Sensus head units (IHU). It holds finished packages; the source, its tests and the rules for apps are in the apps' own repositories (`sensus-stopwatch`, `sensus-files`, `sensus-nes`, `sensus-jelly`, `sensus-boink`, `sensus-volvamp`, `sensus-quake2`, on
[`sensus-kit`](https://github.com/AYastrebov/sensus-kit)) and, for the showcase and every version from before 2026-12-27, in [`sensus-slint`](https://github.com/AYastrebov/sensus-slint).

**`main` is live:** units read `spappstore.json` and `packages/` straight from it, so a push there is a release. Ask the maintainer first.
**Beta first:** a new version of an app goes to the branch `beta`, which testers choose in Homebrew, and to `main` after somebody reports that it works in a car. Exception: a fix for something
that can harm a unit or lock a user out, if the maintainer decides so. Docs alone may go straight to `main`.

**The Slint Showcase is only in `beta`** (the maintainer's decision, 2026-12-31): after a merge of `beta` into `main`, take it and its README parts out again (`repo-tool.py remove . 0x000000B5`). Its pictures stay in both branches.

- `spappstore.json`, `packages/`: written by `repo-tool.py`. Change them only through it; the index holds each package's size and SHA-256.
- `images/`: a few pictures for `README.md`, copied from `images/` in the app's own repository (the Showcase's: `sensus-slint`). They show the version that the branch offers, so those of `main` may be older. Keep these names: the READMEs under the tags `slint-showcase-0.1.8-beta` and `stopwatch-0.1.4-beta` show them from here.
- `repo-tool.py` comes from [SPAppstore-SampleRepo](https://github.com/aaayd/SPAppstore-SampleRepo). Its licence is noncommercial: run it from outside this repository and do not commit it.
- Units and the showcase's internet test load `spappstore.json` from this address: do not rename the repository.

## Release

1. In the app's repository: `kit/skills/sensus-kit/scripts/release.py --tag`, then push `main` and the tag `v<VersionName>`; GitHub builds, tests and makes the release with the package. Download that package
   (`gh release download v<VersionName> -R AYastrebov/sensus-<app>`): the store gets what GitHub built. For the showcase: the release steps of `sensus-slint`'s `AGENTS.md`, up to the pushed tag.
   The GPL requires the source of each package to be public, so **no package without its tag**.
2. `python3 repo-tool.py add . <package zip>`, then `python3 repo-tool.py check .`: it must end in "all good".
   The version it replaces stays as one to go back to. Remove one that can harm a unit: `repo-tool.py remove . <ID> --version <old>`.
3. In `README.md`: version, IHU column, the links to the new tags, and the links to the source of every older version still offered. Changed pictures: copy those that are here from the app's repository.
4. Commit to `beta` (made from `main`, so that it lists the other apps too) and push it, then `python3 repo-tool.py check AYastrebov/sensus-apps@beta`, which downloads what units get.
   After a good report from a car: merge `beta` into `main`, update the table of tried versions in `README.md`, push, and check without `@beta`. GitHub may serve the old files for up to 5 minutes.

GitHub repeats the check of step 2 for each push to any branch, and looks for public source of each version (`.github/check.py`). It publishes nothing, and a push to `main` is live before it is done: push to `beta` first.

A new app also needs its row, section and picture in `README.md`. A push that leaves `packages/` and `spappstore.json` alone, such as one to the docs, gives nobody an update.

Say "simulator only" of any version until somebody reports a run in a car, with the IHU version.
