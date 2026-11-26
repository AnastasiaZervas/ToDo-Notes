# Troubleshooting

Start by running the widget from a terminal, which prints warnings and errors:

```sh
python3 todo_notes.py
```

If it runs as a service, read its log with `journalctl --user -u todo-notes -f`.

## The widget does not start

- **`ModuleNotFoundError: No module named 'gi'` or a `Namespace Gtk not available` error.** The GTK bindings
  are missing. See [Requirements](../README.md#requirements). `bash contrib/install.sh check` verifies them.
- **Nothing happens when started from the service.** The service needs the graphical session's `DISPLAY`
  variable. Check `systemctl --user status todo-notes`. If it says the condition `ConditionEnvironment=DISPLAY`
  failed, the session has not exported the display yet: log out and in, or run
  `systemctl --user import-environment DISPLAY XAUTHORITY` and restart the service.
- **A second launch does nothing.** The widget is single-instance. If an old version is still running, a new
  start only signals it and your new code does not load. Run `pkill -f todo_notes.py` and start again, or
  `systemctl --user restart todo-notes`.

## Text is invisible or hard to read

- Raise **Card opacity** in the note settings, or pick a theme that suits your wallpaper (*Frost* for light
  wallpapers, *Midnight* for dark ones). The widget already raises the opacity to keep a 6:1 contrast, but
  only when the blur is available (see below).
- With a nearly white wallpaper, dark themes need a high opacity to stay readable and you get a greyish card.

## No blur, the card looks plain

The blur needs all of the following:

- `python3-gi-cairo` is installed (`bash contrib/install.sh check` warns if not).
- The wallpaper is a single image. Slideshow or dynamic wallpapers (`.xml`) cannot be blurred.
- GNOME's wallpaper settings are readable: `gsettings get org.gnome.desktop.background picture-uri`.

Without the blur the card falls back to an opacity of at least 90 % so the text stays readable.

## Notes are above my application windows

Notes ask the window manager to keep them below everything and re-apply that if it changes. If a note still
rises above windows, report it with your desktop and window manager (see below). Starting from a clean state
with `pkill -f todo_notes.py` and a fresh start often resolves a stuck stacking order.

## The settings panel is clipped, behind the note, or will not close

The panels are separate windows. Close them with `Esc`, by clicking elsewhere, or by clicking the `⋯` button
again. If a panel opens behind another window, your window manager is ignoring its "transient" hint; please
report it.

## No notifications

- Install `libnotify-bin` (`notify-send`).
- Date-only deadlines notify at 09:00 and deadlines missed by more than a day are not replayed.
- Each deadline notifies once. Edit the deadline to re-arm it.
- Test your setup with `notify-send "test" "hello"`.

## The calendar or dates look wrong

- Deadline times are local time. Check the system clock and time zone.
- The calendar is forced to English; its first weekday follows `en_GB` (Monday) when that locale is
  installed, otherwise Sunday.

## Reset or recover

- Notes live in `~/.local/share/todo-notes/notes.json`. To start empty, stop the widget and move the file.
- An unreadable file is renamed to `notes.json.corrupt` automatically. You can open it in a text editor and
  repair it.
- Style overrides live in `~/.config/todo-notes/style.css`. Move the file away to rule it out.

## Wayland

The widget needs X11 (see [Limitations](../README.md#limitations)). On a Wayland session you can try
`GDK_BACKEND=x11 python3 todo_notes.py`, which is untested.

## Reporting a problem

Open an issue with: your distribution and version, desktop environment and version, session type
(`echo $XDG_SESSION_TYPE`), `python3 --version`, what you expected and what happened, and the terminal or
`journalctl` output. A screenshot helps for visual problems.
