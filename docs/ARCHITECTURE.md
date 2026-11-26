# Architecture

ToDo Notes is one Python file, `todo_notes.py`, built on GTK 3 through PyGObject. It has no runtime
dependencies beyond the system's GTK stack and, optionally, `notify-send`.

```mermaid
flowchart LR
  subgraph Process["todo_notes.py (one Gtk.Application)"]
    App --> Store[("Store<br/>notes.json")]
    App --> Backdrop
    App --> NoteWindow
    NoteWindow --> ItemRow
    NoteWindow --> Panel
    ItemRow --> Panel
  end
  Backdrop -- reads --> GS["GSettings<br/>org.gnome.desktop.background"]
  App -- "every 30 s" --> NS["notify-send"]
```

## Layout of the file

| Section | Contents |
|---|---|
| Design tokens | `THEMES`, `TASK_COLORS`, fonts, radius, blur constants |
| Colour helpers | `mix`, `rel_luminance`, `contrast`, `legible_alpha`, `note_tokens` |
| `blur_cover`, `Backdrop` | wallpaper loading and blurring, one cached copy per monitor size |
| CSS | `BASE_CSS`, `NOTE_CSS` templates, `build_base_css`, `note_css` |
| Dates | `due_moment`, `due_info`, `parse_quick` |
| Model | `new_note`, `new_item`, `Store` (load, migrate, atomic save) |
| UI | `Panel`, `ItemRow`, `NoteWindow` |
| `App` | startup, single-instance, reminder timer, note lifecycle |

Everything above the `UI` marker is independent of any display, which is what lets the unit tests run in CI
without a screen.

## Design decisions

### Windows, not a desktop surface

Each note is a normal `Gtk.Window`: undecorated, sticky, "keep below", skipped by the taskbar and pager, with
an RGBA visual for transparency. This is the portable way to get a desktop widget on X11 without extensions.
A handler on `window-state-event` puts a note back below if the window manager ever lifts it.

### Faking the glass

GNOME gives applications no "blur what is behind me" request. Notes sit directly above the wallpaper, though,
so the widget paints a blurred slice of the wallpaper itself:

1. `Backdrop` reads the wallpaper from GSettings (`picture-uri-dark` when the dark colour scheme is active).
2. `blur_cover` scales it to cover the monitor like GNOME's *zoom* mode, crops the centre, and blurs it by
   decoding at a fraction of the size and scaling back up in doubling steps with bilinear filtering. This
   needs only gdk-pixbuf, no image library.
3. The result is cached as a cairo surface per monitor size.
4. A `draw` handler on the note window paints that surface, offset by the window's position, clipped to the
   rounded card. GTK then paints the translucent CSS tint and the widgets on top.

The window position is tracked from `configure-event` and every move queues a redraw, so the glass stays
fixed relative to the screen as a note is dragged.

### Readability floor

A fixed translucent tint is unreadable on a bright wallpaper. `legible_alpha` computes the average colour of
the blurred wallpaper under the note, then raises the tint opacity in 2 % steps until the text reaches a
contrast ratio of 6:1 against the composite. Muted and dim text tones are mixed against that composite colour,
not against the theme background, so they stay readable too. The check runs when the note settles after a
move (500 ms), on resize, on theme or opacity change, and when the wallpaper changes.

### Styling: one provider per note

GTK 3 style providers attached to a widget affect only that widget, not its children. Each note therefore
registers a screen-level `Gtk.CssProvider` whose rules are all scoped by the note's own class
(`.note-window.n-<id>`). This is what makes per-note themes, custom colours and accents possible. User CSS is
loaded at user priority so it overrides everything.

Two GTK 3 behaviours worth knowing:

- Do not call `set_app_paintable(True)` on a window styled with CSS: GTK then skips drawing the CSS
  background and the card is fully transparent.
- Popovers inherit the CSS of the widget they are attached to, so descendant selectors leak into them.

### Floating panels instead of popovers

GTK 3 clips a `Gtk.Popover` to the window that hosts it, and a note is small. The settings and the task
editor are therefore `Panel`s: tiny borderless toplevel windows, transient for their note, positioned next to
the button that opened them and clamped to the monitor's work area. They carry the note's CSS classes, so
they follow its theme. They are deliberately *not* "keep above": a window-manager group promotes its
other windows with it, which lifted the notes above applications.

### Dates and reminders

Deadlines are stored as local `YYYY-MM-DD` and optional `HH:MM` strings. `due_info` turns them into the chip
label and state, `due_moment` into the instant a reminder fires (09:00 for date-only deadlines). A 30-second
timer sends each reminder once (`notified` flag), refreshes the chips so they roll over at midnight, and skips
reminders that are more than 24 hours late.

### Storage

`Store` keeps the notes in memory and writes the whole file 400 ms after the last change, to a temporary file
that is then renamed over the original, so a crash cannot leave a half-written file. `version` in the file
drives migrations in `Store.load`.

## Testing

`tests/test_logic.py` covers the display-independent code: quick-add parsing, deadline labels, colour maths,
theme contrast, storage and migrations, CSS validity, and the blur pipeline. The GUI itself is checked by
hand, see [CONTRIBUTING.md](../CONTRIBUTING.md#manual-checklist).
