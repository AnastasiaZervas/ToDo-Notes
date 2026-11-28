# Customization

## Themes and colours in the UI

Everything on the note settings panel (`⋯` in the header) is stored per note: theme, custom background,
custom accent and opacity. See the [usage guide](USAGE.md#note-settings--in-the-header).

## CSS overrides

If `~/.config/todo-notes/style.css` exists (or `$XDG_CONFIG_HOME/todo-notes/style.css`) it is loaded
after the built-in styles at GTK's *user* priority, so it wins over them without needing extra
specificity. Restart the widget after editing it. A file with a syntax error is ignored and a message is
printed to the terminal or the journal.

The syntax is [GTK 3 CSS](https://docs.gtk.org/gtk3/css-overview.html), which is a subset of web CSS.

### Selectors

| Selector | Element |
|---|---|
| `.note-window` | the note window (and the floating panels) |
| `.note-title` | the title field |
| `.counter` | the `3 of 7 done` line |
| `.item-row` | one task row |
| `.item-text` | a task's text (a wrapping text view; style its colours on `.item-text text`) |
| `.item-text.done` | a completed task |
| `.add-entry` | the "Add a task" field |
| `.due-chip` | the deadline chip; `.due-overdue`, `.due-today`, `.due-soon`, `.due-later`, `.due-done` by state |
| `.grip` | the move handle and the resize grip |
| `progressbar progress` / `progressbar trough` | the progress bar |
| `.pop-btn`, `.pop-primary`, `.pop-section` | buttons and headings inside the floating panels |
| `window.panel` | the floating panel itself |

### Examples

Use a different font and larger task text:

```css
.note-window { font-family: "Inter", "Cantarell", sans-serif; }
.item-text   { font-size: 12pt; }
```

Make the title lighter and smaller:

```css
.note-title { font-size: 12pt; font-weight: 400; }
```

Square corners on the chips and a wider progress bar:

```css
.due-chip { border-radius: 3px; }
.note-window progressbar trough,
.note-window progressbar progress { min-height: 5px; }
```

Colours are set per note by the theme, so overriding `color` or `background-color` globally affects every
note. To restyle one note only, use the class `n-<note id>` that is added to its window. The id is the full
`id` value of the note in `notes.json`:

```css
.note-window.n-c6dc1a8709174f4b96faffdcebdc9a2e .counter { color: #ffd479; }
```

## Changing the built-in themes

The themes are a table at the top of `todo_notes.py`:

```python
THEMES = {
    "midnight": dict(name="Midnight", bg="#10121c", alpha=0.60, fg="#e6e9f5", accent="#8aa8ff"),
    ...
}
```

| Key | Meaning |
|---|---|
| `bg` | card colour |
| `alpha` | default tint opacity |
| `fg` | text colour |
| `accent` | check marks, progress, selection |
| `shadow` | optional, adds a soft text shadow (useful for very transparent themes) |

Add an entry to add a theme. It appears as a new swatch automatically. Keep the text at a contrast of at
least 7:1 against `bg`. The unit tests check that for every built-in theme.

Task colours are the `TASK_COLORS` table next to it.

## Tuning the blur

Two constants near the top of `todo_notes.py` control the blur strength:

| Constant | Default | Effect |
|---|---|---|
| `LOAD_DIV` | `4` | the wallpaper is decoded at 1/4 size, which is faster and already softens it |
| `BLUR_DIV` | `5` | an extra down-then-up scale by this factor; larger means blurrier |

The total blur radius is roughly `LOAD_DIV × BLUR_DIV` pixels (20 by default). The readability floor
(`READABLE_CONTRAST`, 4.5:1) and the lowest opacity the slider offers (`MIN_ALPHA`, 5 %) are in the same file.

## Other settings

| Setting | How |
|---|---|
| Data file location | environment variable `TODO_NOTES_DATA` |
| Hour for date-only reminders | `DEFAULT_REMINDER_HOUR` |
| Card corner radius | `RADIUS` |
| UI font | the `FONT` constant, or a CSS override |
