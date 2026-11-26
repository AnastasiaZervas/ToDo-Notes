# Usage guide

## Notes

A note is a card with a title, a progress bar, a list of tasks and an add field.

```
┌───────────────────────────────────────┐
│ ⠿  Title                       ＋   ⋯ │  header: move handle, title, new note, settings
│    3 of 7 done · 1 overdue            │  counter (also a move handle)
│ ───────────────────────────────────── │  progress
│ ○  Buy milk                Today  ⋯ × │  task row
│ ●  Send invoice            12 Nov ⋯ × │  completed task
│ ＋  Add a task                      ◢ │  add field and resize grip
└───────────────────────────────────────┘
```

| Control | Action |
|---|---|
| `⠿` handle, or the counter text | Drag to move the note. |
| Title | Click to rename. |
| `＋` | Create a new note. |
| `⋯` (header) | Open the note settings panel. |
| `◢` | Drag to resize. |

Notes stay on the desktop layer: they sit below your application windows, appear on every workspace and
do not show in the taskbar or the window switcher.

The counter reads `No tasks yet`, `N of M done` or `All N done`, followed by `· K overdue` when open tasks
are past their deadline. Empty rows are not counted.

## Tasks

| Action | How |
|---|---|
| Add at the end | Type in **Add a task**, `Enter`. A trailing date/time becomes the deadline ([quick add](#quick-add)). |
| Add below a task | `Enter` inside the task. |
| Edit | Click the text. |
| Complete / reopen | Click the round check box. Completed tasks are struck through and dimmed. |
| Move between tasks | `↑` / `↓`. `↓` from the last task goes to the add field. |
| Delete | `×` on the row; `⋯` → **Delete task**; or `Backspace` in an empty task (focus moves to the previous task). |

### Task panel (`⋯` on a row)

- **Deadline**: *Today*, *Tomorrow*, *Next week* and *None* set it in one click. Or pick a day in the calendar
  and press **Set deadline** (double-clicking a day also works). Tick **Time** to add an hour and minute.
- **Colour**: seven colours or none. The colour is used for the task's check ring and fill.
- **Delete task**.

`Esc`, a click outside, or a second click on `⋯` closes the panel.

### Deadline chips

The chip next to a task shows the deadline relative to today:

| Chip | Meaning | Look |
|---|---|---|
| `2d overdue` | the date has passed (or today's time has passed) | red |
| `Today`, `Today 18:00` | due today | amber |
| `Tomorrow`, `Fri` | within the next two days | accent colour |
| `Sat 08:00`, `20 Dec`, `5 Jan 2027` | further away | muted |
| any date | the task is completed | dimmed, shows the real date |

Names within a week are weekdays, further dates are `day month`, and the year is added when it is not the
current one.

### Quick add

End a new task with a date and/or time and it becomes the deadline:

| Write | Result |
|---|---|
| `today`, `tomorrow`, `tmrw` | that day |
| `mon`, `tue`, `wed`, `thu`, `fri`, `sat`, `sun` (full names also work) | the next such day, strictly after today |
| `in 3 days`, `in 2d`, `in 1 week`, `in 2w` | relative to today |
| `2026-12-02` | ISO date |
| `18:00` | time, 24-hour; without a date it means today |

They can be combined, and the time can come last: `call mum friday 18:00`. Only the **end** of the text is
read. The text is never emptied: if everything would be consumed, nothing is parsed.

## Reminders

The widget checks deadlines every 30 seconds and sends a desktop notification (through `notify-send`) when a
task's deadline arrives:

- A deadline **with a time** fires at that time. A **date-only** deadline fires at 09:00 that day.
- Each deadline notifies **once**. Changing the deadline re-arms it.
- Completed tasks never notify.
- If the widget starts and finds a deadline that was missed by more than 24 hours, it does not replay the
  notification (the red chip already shows it).

## Note settings (`⋯` in the header)

| Item | What it does |
|---|---|
| Theme swatches | Choose one of seven themes. Each swatch is split: background on one side, accent on the other. |
| Rainbow swatch | Pick a custom background colour. Text colour switches between light and dark automatically. |
| Custom accent colour… | Colour of check marks, progress, selected items and the "soon" chip. |
| Card opacity | 30 % to 100 %. See the note on readability below. |
| Sort by deadline | Dated tasks first by date, then undated, completed tasks last. |
| Delete completed tasks | Removes every ticked task. |
| Quit widget | Stops the widget until next login (or until you start it again). Nothing is lost. |
| Delete this note | Click twice: the second click confirms. |

Choosing a theme resets the accent and the opacity to that theme's defaults.

### Opacity and readability

The card is a translucent tint over a blurred copy of your wallpaper. To keep text readable on bright
wallpapers the widget raises the tint as needed so that text keeps a contrast ratio of at least 6:1 against
the colour behind it. The check is repeated when the note is moved, resized or recoloured and when the
wallpaper changes. On a dark area the opacity you chose is used as is.

## Data file

Notes are stored in `~/.local/share/todo-notes/notes.json` (or `$XDG_DATA_HOME/todo-notes/` and
`$TODO_NOTES_DATA` if set). Writes are atomic (temporary file then rename) and debounced by 400 ms. If the
file cannot be parsed it is renamed to `notes.json.corrupt` and the widget starts with an empty note.

```json
{
  "version": 3,
  "notes": [
    {
      "id": "c6dc1a8709174f4b96faffdcebdc9a2e",
      "title": "Today",
      "x": 179, "y": 255, "w": 340, "h": 400,
      "theme": "midnight",
      "color": "#10121c",
      "accent": null,
      "alpha": 0.6,
      "items": [
        {
          "text": "Call mum",
          "done": false,
          "due": "2026-11-27",
          "time": "18:00",
          "color": "red",
          "notified": false
        }
      ]
    }
  ]
}
```

| Field | Meaning |
|---|---|
| `theme` | `midnight`, `glass`, `frost`, `paper`, `moss`, `ember`, `nord` or `custom` |
| `color` | background colour, used only when `theme` is `custom` |
| `accent` | optional accent override (hex), otherwise the theme's own |
| `alpha` | card tint opacity, 0.3 to 1.0 |
| `x`, `y`, `w`, `h` | position and size in pixels |
| `due`, `time` | `YYYY-MM-DD` and optional `HH:MM`, or `null` |
| `color` (item) | `red`, `orange`, `yellow`, `green`, `blue`, `purple`, `pink` or `null` |
| `notified` | set after the reminder fired |

Files from older versions are upgraded when loaded. The `version` field drives these migrations.
Back up your notes by copying the file.
