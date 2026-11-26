# ToDo Notes

[![CI](https://github.com/AnastasiaZervas/ToDo-Notes/actions/workflows/ci.yml/badge.svg)](https://github.com/AnastasiaZervas/ToDo-Notes/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Local, customizable to-do notes that live on your Linux desktop. Each note is a frosted-glass card with
tasks, deadlines, colours and reminders. There is no account, no cloud and no network access: your notes
are one JSON file on your disk.

## Features

- **Multiple notes.** Every note is its own borderless window on the desktop layer, below your
  applications, on all workspaces and hidden from the taskbar. Move, resize, rename and recolour each one.
- **To-do lists.** Round check boxes, completed tasks struck through, a progress bar and a counter
  such as `3 of 7 done · 1 overdue`.
- **Deadlines.** A date and an optional time per task, shown as a chip (`Today`, `Tomorrow`, `Fri 18:00`,
  `2d overdue`) coloured by urgency. Type `call mum friday 18:00` in the add field and the deadline is
  filled in for you.
- **Reminders.** A desktop notification when a deadline arrives.
- **Colours.** Seven task colours, seven note themes, a custom background and a custom accent colour.
- **Frosted glass.** The card shows a blurred slice of your wallpaper behind a translucent tint. The
  opacity is adjustable, and it never drops below the point where the text stays readable.
- **Private and local.** Plain JSON file, atomic saves, no telemetry.
- **Customizable.** Override any style with a CSS file.
- **Runs at login.** One command installs a systemd user service that restarts the widget after a crash.

## Requirements

| Requirement | Notes |
|---|---|
| Linux with an **X11** session | Developed and used on Debian 12 / GNOME 43. Wayland is not supported, see [Limitations](#limitations). |
| Python 3.9 or newer | |
| GTK 3.24 and PyGObject | |
| `python3-gi-cairo` | Needed for the blurred backdrop. Without it the cards are drawn almost opaque. |
| `notify-send` (libnotify) | Needed for deadline notifications. Optional. |

Install the dependencies:

```sh
# Debian / Ubuntu
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 libnotify-bin

# Fedora
sudo dnf install python3-gobject python3-cairo gtk3 gdk-pixbuf2 libnotify

# Arch
sudo pacman -S python-gobject python-cairo gtk3 gdk-pixbuf2 libnotify
```

## Install and run

A step-by-step guide with verification, updating and uninstalling is in
[docs/INSTALL.md](docs/INSTALL.md). The short version:

```sh
git clone https://github.com/AnastasiaZervas/ToDo-Notes.git todo-notes
cd todo-notes

python3 todo_notes.py        # run it once to try it out
```

Start it automatically at login, with automatic restart after a crash:

```sh
bash contrib/install.sh
```

The installer checks your dependencies and writes a systemd user unit that points at this checkout, so keep
the directory where it is. Alternatives and removal:

```sh
bash contrib/install.sh autostart   # plain XDG autostart entry instead of systemd
bash contrib/install.sh check       # only verify the dependencies
bash contrib/install.sh uninstall   # remove the service/autostart entry (your notes are kept)
```

## A quick tour

| To do this | Do this |
|---|---|
| Add a task | Type in **Add a task** and press `Enter`. |
| Add a task with a deadline | End the text with a date or time: `pay rent friday`, `report in 3 days`, `gym 07:30`. |
| Add a task below another | `Enter` inside a task. |
| Complete a task | Click its round check box. |
| Set a deadline or colour | `⋯` on the task row. |
| Delete a task | `×` on the row, `⋯` → **Delete task**, or `Backspace` in an empty task. |
| New note | `＋` in the note header. |
| Move a note | Drag the `⠿` handle, or the counter text under the title. |
| Resize a note | Drag the `◢` grip, bottom right. |
| Change theme, colours, opacity | `⋯` in the note header. |
| Sort by deadline | `⋯` in the note header → **Sort by deadline**. |
| Quit until next login | `⋯` in the note header → **Quit widget**. |

The full reference is in [docs/USAGE.md](docs/USAGE.md).

## Quick-add syntax

Put a date and/or a time at the end of a new task. They become the deadline and are removed from the text.

| Write | Meaning |
|---|---|
| `today`, `tomorrow` (`tmrw`) | that day |
| `mon` … `sun`, `monday` … `sunday` | the next such weekday, always after today |
| `in 3 days`, `in 2 weeks` | relative |
| `2026-12-02` | ISO date |
| `18:00` | 24-hour time; on its own it means today |

`call mum friday 18:00` creates the task *call mum* due Friday at 18:00. A task is never reduced to
nothing: typing just `friday` creates a task called "friday".

## Your data

| What | Where |
|---|---|
| Notes | `~/.local/share/todo-notes/notes.json` |
| Optional style overrides | `~/.config/todo-notes/style.css` |

Set `TODO_NOTES_DATA=/path/to/notes.json` to use a different data file. The file format is described in
[docs/USAGE.md](docs/USAGE.md#data-file). Nothing is ever sent anywhere. The only external program that is
run is `notify-send`, for reminders.

## Documentation

- [Installation guide](docs/INSTALL.md): dependencies per distribution, start at login, update, uninstall
- [Usage guide](docs/USAGE.md): every control, shortcuts, deadlines, reminders, the data file
- [Customization](docs/CUSTOMIZATION.md): themes, CSS overrides, tuning the blur
- [Architecture](docs/ARCHITECTURE.md): how it is built and why
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Contributing](CONTRIBUTING.md) and [Changelog](CHANGELOG.md)

## Limitations

- **X11 only.** The widget relies on the window manager honouring "keep below", on reading its own window
  position, and on client-side window moves. These do not exist on Wayland. Under Wayland it can run through
  XWayland (`GDK_BACKEND=x11`) but this is untested.
- **Tested on GNOME only.** Other X11 desktops should work but are untested.
- **The blur uses your wallpaper.** It is computed from the single wallpaper image set in GNOME
  (`picture-uri`). Slideshow (XML) wallpapers are not supported and fall back to a nearly opaque card.
  Only the *zoom* fit mode is modelled, and fractional display scaling has not been tested.
- **Deadline times are local.** Date-only deadlines notify at 09:00.

## License

[MIT](LICENSE)
