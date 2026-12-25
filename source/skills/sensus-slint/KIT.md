# The kit

`ui/kit/` in every app. Build screens from it: sizes, colours, looks, names for tests and the keyboard are then right without further work.
Import what you use: `import { Card, Page, Stat } from "kit/kit.slint";`. The `.slint` files hold every property with its comment.
`scripts/kit-check.py` builds the examples below and looks at each, so they work as they stand.

## A good screen in a car

- **One glance.** The number or state the user opened the app for is the biggest thing, at the top: `Stat` or `Dial`. A screen has one `BigButton`.
- **The open tile answers the question by itself**: one value and one action. Its place is 427 x 226, some three lines. The full screen holds the rest.
- **Short words.** Titles name the content ("Last trip"), buttons say what happens ("Delete", "Start"). Units stand beside their number.
- **Few taps, little typing.** Offer a `Stepper`, `Choice` or the last value; use `Field` for what only the user knows.
- **Say what is going on.** Give each list and value an `Empty` for the time before there is data; show slow work with a progress bar and a Stop button; say an error in words, with what to do.
- **Undo or ask.** `Confirm` before anything that deletes.
- **Stand still.** Animate changes the user caused, up to 0.7 s; nothing moves by itself.
- **Every look.** Take colours from `Theme`, then the screen works in Dark, Light and Night with each accent. Put `ModeChoice` and `ColourChoice` on the settings page.
- **Meaning in words too**: a red or green dot has its text beside it (`Status`).

## Window, tabs, tile

`Main` inherits `AppWindow` and shows a page for each state, each with `width: 100%; height: 100%`. `ui/main.slint` of a new app is the example.
`App` (a global) has `full`, `page`, `version` and `open-full()`, for use on any page. Two to five tabs read best; seven fit. The children of the window get
427 x 427 with tabs, 427 x 489 without. Icons: `kit/icons/`, 24 x 24 with strokes of 2; a new one in the same style goes to `ui/icons/`.

## State

Pages are made anew each time they open, so what must last stands in a global that `src/lib.rs` fills and saves:

```slint state
export global State {
    in-out property <int> litres: 42;
    in-out property <string> place: "Göteborg";
    in-out property <string> price;
    in-out property <string> date;
    in-out property <int> grade;
    in-out property <int> city;
    in-out property <float> volume: 40;
    in-out property <bool> alarm: true;
    in-out property <int> chosen: -1;
    in-out property <bool> asking;
    in-out property <float> done: 0.3;
    in-out property <[{day: string, note: string, amount: string}]> trips: [
        { day: "Monday", note: "To work and back", amount: "38 km" },
        { day: "Tuesday", note: "Torslanda, then the long way home over the bridge", amount: "61 km" },
        { day: "Wednesday", note: "", amount: "12 km" },
    ];
    callback save-place(string);
    callback save-litres(int);
}
```

A new list from Rust: `state.set_trips(ModelRc::new(VecModel::from(rows)))`; to change rows later keep the `Rc<VecModel<_>>`, as `rows` in `apps/slint-showcase/src/lib.rs`.

## Values: `Stat`, `Dial`, `BarChart`, `Fact`

`Format.grouped(15000)` writes 15 000.

```slint values
export component Values inherits Page {
    Card {
        HorizontalLayout {
            spacing: 16px;
            Stat { name: "Used on this trip"; value: Format.grouped(State.litres); unit: "l"; }
            Dial { small: true; width: 90px; value: State.litres / 60; top: 60; thickness: 9px; }
        }
        BigButton { text: "Add a stop"; icon: @image-url("kit/icons/plus.svg"); clicked => { State.litres += 1; State.save-litres(State.litres); } }
    }
    Card {
        title: "Litres on each day";
        BarChart { height: 120px; values: [0.2, 0.5, 0.9, 0.4, 0.7]; names: ["Mon", "Tue", "Wed", "Thu", "Fri"]; }
    }
    Card {
        Fact { name: "Since the start"; value: "1 h 12 min"; }
        Fact { name: "Average"; value: "6.4 l/100 km"; }
    }
}
```

## Input: `Field`, `Stepper`, `Choice`, `Select`, `Toggle`, `Level`

`edited` and `chosen` tell of the user's changes: save there. The keyboard needs nothing else than the `Field`, inside a `Page`; `BigButton` and `IconButton` close it.
A `placeholder` says what happens if the field stays empty. Two fields fit side by side, three only with short titles.

```slint input
export component Input inherits Page {
    Card {
        Field { title: "Place"; placeholder: "Where was it?"; text <=> State.place; edited(t) => { State.save-place(t); } }
        HorizontalLayout {
            spacing: 12px;
            Field { title: "Price"; number: true; placeholder: "0.00"; text <=> State.price; }
            Field { title: "Date"; digits: true; placeholder: "Today"; text <=> State.date; }
        }
    }
    Card {
        title: "Litres";
        Stepper { name: "litres"; minimum: 1; maximum: 90; unit: " l"; value <=> State.litres; edited(n) => { State.save-litres(n); } }
        Choice { names: ["E5", "E10", "Diesel"]; current: State.grade; chosen(i) => { State.grade = i; } }
    }
    Card {
        title: "Reminder";
        Select { name: "City"; options: ["Göteborg", "Torslanda", "Ghent", "Chengdu"]; current <=> State.city; }
        Toggle { text: "Sound"; checked <=> State.alarm; }
        Level { name: "Volume"; maximum: 100; value <=> State.volume; }
    }
    BigButton { text: "Save"; enabled: State.price != ""; }
}
```

## Lists: `ListRow` in a `ListView`

`ListView` (from `std-widgets.slint`) scrolls by itself, so it stands in a layout that fills the page instead of a `Page`, and it needs `mouse-drag-pan-enabled: true`.

```slint list
export component Trips inherits VerticalLayout {
    padding: 12px;
    spacing: 10px;
    if State.trips.length == 0: Empty { title: "No trips yet"; hint: "A trip appears here when you press Start."; }
    if State.trips.length > 0: Rectangle {
        vertical-stretch: 1;
        background: Theme.card;
        border-radius: Theme.corner;
        clip: true;
        ListView {
            mouse-drag-pan-enabled: true;
            for trip[i] in State.trips: ListRow {
                text: trip.day;
                detail: trip.note;
                value: trip.amount;
                chosen: State.chosen == i;
                clicked => { State.chosen = self.chosen ? -1 : i; }
            }
        }
    }
    HorizontalLayout {
        spacing: 8px;
        IconButton { name: "Edit"; icon: @image-url("kit/icons/edit.svg"); enabled: State.chosen >= 0; }
        BigButton { text: "Delete"; icon: @image-url("kit/icons/trash.svg"); primary: false; enabled: State.chosen >= 0; clicked => { State.asking = true; } }
    }
}
```

The question stands beside the page, not in it, so that it covers the page and does not scroll away:

```slint confirm
export component TripsAndQuestion inherits Rectangle {
    Trips { width: 100%; height: 100%; }
    if State.asking: Confirm {
        title: "Delete this trip?";
        text: "It cannot be brought back.";
        yes: "Delete";
        accepted => { State.asking = false; State.chosen = -1; }
        rejected => { State.asking = false; }
    }
}
```

## A page opened from another: `Header`

Keep which one is open in the state (`-1`: none) and show this instead of the list; `back` closes it.

```slint one
export component OneTrip inherits Page {
    Header { title: "Tuesday"; back => { State.chosen = -1; } }
    Card {
        Fact { name: "Distance"; value: "61 km"; }
        Status { name: "Tyres"; text: "Worn in about 2 000 km"; state: 3; }
    }
}
```

## Words, results, progress: `Body`, `Note`, `Heading`, `Status`

```slint words
export component Words inherits Page {
    Card {
        title: "Two servers";
        Status { name: "GitHub"; text: "Works"; detail: "Answered in 0.4 s"; state: 1; }
        Status { name: "Weather"; text: "No connection. Try again outside the garage."; state: 2; }
    }
    Card {
        title: "Reading the file";
        ProgressIndicator { progress: State.done; }
        HorizontalLayout { alignment: start; Button { text: "Stop"; } }
        Note { text: "You can close the tile meanwhile."; }
    }
    Card {
        Heading { text: "About"; }
        Body { text: "Body wraps by itself and is for what should be read."; }
        ModeChoice { }
        ColourChoice { }
    }
}
```

`Button`, `ProgressIndicator`, `Spinner` and `CheckBox` come from `std-widgets.slint` and follow the look. Where both have a control, take the kit's:
the slider, spin box, combo box and text field of `std-widgets` are hard to hit or to see here, or do not work with the keyboard.

## A component of your own

Put it in `ui/`, on `Theme` colours, with the touch area at least 35px each way. A place that takes touches and holds no text gets a
`Tag { kind: "button"; name: "Mute"; on: root.muted; }` beside its `TouchArea`: that is how tests and `ihu_look.py` know it. Read `SLINT.md` for what this renderer cannot do.
