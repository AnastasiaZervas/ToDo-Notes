# ToDo Notes

[![CI](https://github.com/AnastasiaZervas/ToDo-Notes/actions/workflows/ci.yml/badge.svg)](https://github.com/AnastasiaZervas/ToDo-Notes/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Local, customizable to-do notes that live on your Linux desktop. Each note is a frosted-glass card with
tasks, deadlines, colours and reminders. There is no account, no cloud and no network access: your notes
are one JSON file on your disk.

## Install

One command, no `sudo` needed unless system packages are missing:

```sh
curl -fsSL https://raw.githubusercontent.com/AnastasiaZervas/ToDo-Notes/main/install.sh | bash
```

The installer:

1. checks for Python 3 and GTK 3, and offers to install anything missing with your distribution's package
   manager (apt, dnf, zypper or pacman). It asks before using `sudo`;
2. installs ToDo Notes for your user only, under `~/.local`;
3. adds it to your desktop's startup applications, so it starts at every login;
4. starts it.

Run the same command again to **update**. To **uninstall**: `todo-notes --uninstall` (your notes are kept).

Prefer to read the script before running it? Download, inspect, then run:

```sh
curl -fsSLO https://raw.githubusercontent.com/AnastasiaZervas/ToDo-Notes/main/install.sh
less install.sh
bash install.sh
```

From a clone of this repository, `./install.sh` does the same with the local files. More detail, manual
installation and removal: [docs/INSTALL.md](docs/INSTALL.md).

## Features

- **Multiple notes.** Every note is its own borderless window on the desktop layer, below your
  applications, on all workspaces, with no taskbar or dock icon. Move, resize, rename and recolour each one.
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
- **Starts with your desktop.** A standard autostart entry you can switch off in your desktop's settings,
  and a launcher that restarts the widget if it ever crashes.

## Supported desktops

ToDo Notes uses only freedesktop standards (XDG autostart, EWMH window hints), so it runs on the common
Linux desktops. The frosted background needs to know your wallpaper, which each desktop stores differently.

| Desktop | Notes below windows, no dock icon | Frosted background | Status |
|---|---|---|---|
| GNOME on X11 | yes | yes | tested (Debian 12, GNOME 43) |
| GNOME on Wayland | yes, through XWayland | yes | expected to work |
| KDE Plasma (X11 or Wayland) | yes (Wayland through XWayland) | yes | expected to work |
| XFCE | yes | yes | expected to work |
| Cinnamon | yes | yes | expected to work |
| MATE | yes | yes | expected to work |
| Budgie | yes | yes | expected to work |
| LXQt, other window managers | if the window manager supports EWMH | no, a plain card is used | best effort |

"Expected to work" means the code path exists but has not been checked on that desktop yet. Reports, good or
bad, are welcome as issues.

## Requirements

The installer checks all of these. To install them yourself:

| Need | Debian / Ubuntu / Mint | Fedora | openSUSE | Arch |
|---|---|---|---|---|
| Python 3 + GTK 3 bindings | `python3-gi gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0` | `python3-gobject gtk3 gdk-pixbuf2` | `python3-gobject python3-gobject-Gdk typelib-1_0-Gtk-3_0` | `python-gobject gtk3 gdk-pixbuf2` |
| Frosted background (optional) | `python3-gi-cairo` | `python3-cairo` | `python3-gobject-cairo` | `python-cairo` |
| Reminders (optional) | `libnotify-bin` | `libnotify` | `libnotify-tools` | `libnotify` |

An X11 session, or a Wayland session with XWayland (the default on GNOME and KDE), is required.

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
| Delete a note | `⋯` in the note header → **Delete this note**. The last remaining note cannot be deleted. |
| Quit | `⋯` in the note header → **Quit widget**, or `todo-notes --quit`. |
| Start again | `todo-notes` (it also starts at every login). |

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

## Command line

```sh
todo-notes               # start (does nothing if it is already running)
todo-notes --quit        # close it; notes are kept
todo-notes --version
todo-notes --uninstall   # remove the program, keep the notes
todo-notes --purge       # remove the program and the notes
```

## Your data

| What | Where |
|---|---|
| Notes | `~/.local/share/todo-notes/notes.json` |
| Optional style overrides | `~/.config/todo-notes/style.css` |
| Log of the last run | `~/.local/state/todo-notes/todo-notes.log` |

Set `TODO_NOTES_DATA=/path/to/notes.json` to use a different data file. The file format is described in
[docs/USAGE.md](docs/USAGE.md#data-file). Nothing is ever sent anywhere. The only external programs that
are run are `notify-send` for reminders and, on XFCE, `xfconf-query` to read the wallpaper.

## Documentation

- [Installation guide](docs/INSTALL.md): what the installer does, manual installation, update, removal
- [Usage guide](docs/USAGE.md): every control, shortcuts, deadlines, reminders, the data file
- [Customization](docs/CUSTOMIZATION.md): themes, CSS overrides, tuning the blur
- [Architecture](docs/ARCHITECTURE.md): how it is built and why
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Contributing](CONTRIBUTING.md) and [Changelog](CHANGELOG.md)

## Limitations

- **Wayland through XWayland.** The notes need X11 window hints ("keep below", "skip taskbar") and their own
  window position, which GTK's native Wayland backend does not offer. On Wayland the widget therefore runs
  through XWayland automatically. Without XWayland it cannot stay below other windows.
- **The blur uses your wallpaper image.** Slideshows and animated or colour-only backgrounds fall back to a
  nearly opaque card. Only the *zoom/fill* fit mode is modelled, and fractional display scaling has not
  been tested.
- **Deadline times are local.** Date-only deadlines notify at 09:00.

## License

[MIT](LICENSE)
