# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-11-28

### Added

- One-command installer: `curl -fsSL .../install.sh | bash`. It checks the dependencies and offers to install
  missing ones with apt, dnf, zypper or pacman, installs for the current user under `~/.local`, adds an
  autostart entry and starts the widget. Running it again updates; `--uninstall` and `--purge` remove it.
- `todo-notes` command with `--quit`, `--version`, `--uninstall` and `--purge`. It restarts the widget after a
  crash (giving up after five crashes in a row) and keeps a log in `~/.local/state/todo-notes/`.
- Frosted background on KDE Plasma, XFCE, Cinnamon, MATE and Budgie, not only GNOME. Wallpaper changes are
  picked up within 30 seconds on desktops that do not announce them.
- An application icon, shown in startup-applications settings.

### Changed

- Start at login now uses a standard XDG autostart entry instead of a systemd user service. The service never
  started on XFCE, MATE, Cinnamon or LXQt, which do not activate systemd's graphical session. The installer
  removes the old service. The entry appears in each desktop's startup settings and can be switched off there;
  updates keep it off.
- `contrib/install.sh` and the systemd unit templates are replaced by the top-level `install.sh`.
- Long tasks are shown in full: the text wraps onto as many lines as it needs and re-wraps when the note is
  resized, instead of being cut off on one line. `↑`/`↓` move between the lines of a wrapped task first.
  In custom CSS the task text is now `.item-text` (was `.item-entry`).
- Cards can be much more transparent: the opacity slider goes down to 5 % (was 30 %). The readability floor
  targets a 4.5:1 contrast (was 6:1), can be switched off per note with **Keep text readable**, and the
  settings panel says when it is raising the opacity.
- The frosted background follows the wallpaper live while a note is dragged (the position is tracked on
  every display frame during a move), and the tint adapts while the note moves instead of after it stops.
- The last remaining note can no longer be deleted: the button is disabled and explains why. Previously
  deleting it silently created a new empty note.
- The top bar and window lists show "ToDo Notes" instead of `todo_notes.py`.

### Fixed

- The widget aborted at start on systems without GNOME's GSettings schemas (for example a plain KDE or XFCE
  installation), because a missing schema is fatal in GLib. Schemas are now looked up first.
- On Wayland sessions the notes floated above other windows and appeared in the dock, because GDK's native
  Wayland backend ignores the "keep below" and "skip taskbar" hints. The widget now runs through XWayland
  there (`GDK_BACKEND=x11`).
- `Locale not supported by C library` warning on systems where `en_GB.UTF-8` is not generated. The calendar
  locale is now the first of `en_GB`, `en_US` or `C.UTF-8` that exists.
- Installing while a copy started by hand was running left the new start-up unable to run. The installer now
  quits running copies first.

## [0.1.0] - 2026-11-27

First release.

### Added

- Multiple independent notes, each a borderless window on the desktop layer, sticky across workspaces and
  hidden from the taskbar. Drag to move, grip to resize, rename in place.
- To-do lists with round check boxes, strike-through for completed tasks, a progress bar and a counter that
  includes overdue tasks.
- Deadlines with an optional time, relative deadline chips coloured by urgency, a calendar editor and
  one-click presets (Today, Tomorrow, Next week).
- Quick add: a trailing date or time in a new task becomes its deadline
  (`call mum friday 18:00`, `report in 3 days`).
- Desktop notifications when a deadline arrives (through `notify-send`).
- Seven task colours; seven note themes; custom background and accent colours; card opacity slider.
- Frosted-glass cards: a blurred slice of the wallpaper behind a translucent tint, with an automatic
  readability floor (contrast of at least 6:1).
- Sort by deadline, delete completed tasks, two-step note deletion.
- Local JSON storage with atomic writes, versioned migrations and quarantine of unreadable files.
- CSS overrides through `~/.config/todo-notes/style.css`.
- `contrib/install.sh` to install a systemd user service (restarts after a crash) or an XDG autostart entry.
- Unit tests for the display-independent logic and a continuous-integration workflow.

[Unreleased]: https://github.com/AnastasiaZervas/ToDo-Notes/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/AnastasiaZervas/ToDo-Notes/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/AnastasiaZervas/ToDo-Notes/releases/tag/v0.1.0
