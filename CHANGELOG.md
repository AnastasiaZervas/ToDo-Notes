# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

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
