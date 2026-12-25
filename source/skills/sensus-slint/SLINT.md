# Slint 1.19.1 on the head unit

Found with the PC simulator, unless marked **car**. File names are those of `apps/slint-showcase`.

- Licence: GPL-3.0, commercial, or royalty-free; the royalty-free one **excludes embedded systems**, which a head unit most
  likely is. Plan on GPL-3.0 for anything published.
- Fonts and images are embedded at build time.
- `apps/slint-showcase` is a tile: `host/` draws Slint's RGB565 buffer from Qt's `afterRendering`; QML passes touches in.
- Set the scale in `build.rs` (1.75 there), or the widgets are too small to touch. Dark greys that RGB565 cannot hold turn blue or
  green: use values such as `#181818`.
- Software renderer: no rotation or scaling, no opacity for a group. `ListView` needs `mouse-drag-pan-enabled: true`.
- `Palette.accent-color` is in Slint's newest docs but not in 1.19.1. The host side can set the same thing: `set_accent_color` on the
  window's context (`src/shell.rs`), which recolours all standard widgets. Look at docs for the version in use.
- Only font sizes written as plain numbers are built into the program: a calculated `font-size` falls back to a smaller one.
- Pages under `if` are made anew each time, so keep their state in a global (`State` in `ui/state.slint`).
- A binding that reads `animation-tick()` redraws all the time, even inside `floor()`: use a `Timer` for slow changes.
- `for x in model` rebuilds its items when the model is swapped, so nothing animates: repeat over a count and index the model.
- Let Rust's `memcpy` win over OpenIHU's byte-by-byte one (`host/start.c`). `rustflags.py` keeps local paths out of the exe.
- Only characters written somewhere in the `.slint` files (and ASCII) can be drawn. The keys of `ui/kit/keyboard.slint` bring in the accented
  letters; text from a file or the network may hold others. Every letter costs space, in each font size used.
- Children under `if` do not count for their parent's height: give such a parent a `height` of its own, or it takes half the page.
- A page that moves under a resting finger selects text in a field, and the next key replaces it: let the keyboard come after the release
  (`Keys.open`). `app_touch` also holds back moves of less than 12 pixels. `Page` and `Field` do all of it.
- `TouchArea` sends no `clicked` when the finger slides off: reset what a press started in `pointer-event`.
- A `changed` handler goes with its page: do not save there.
- A Material `Button` pads its icon by 24px a side: below a width of 66px the icon is off its centre.
- `Main` gets no Rust functions for properties it inherits, and `TextInputInterface` cannot be read in a global: hence the global `App`, and `text_input_focused()` in
  `src/shell.rs`.
- Slint leaves out all `accessible-*` properties when it builds for this renderer. The kit's `Tag` does that job for tests and agents.
- `changed` with arguments and callback aliases: `callback released <=> slider.released;`, without parentheses.
- `parent` works only inside the component that has it: a root element cannot measure what it is put into.
- `TextInputInterface` is built in: use it without an import. Its `text-input-focused` stays true when the field goes with its page: set it to false there.
