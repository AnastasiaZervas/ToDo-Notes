# Troubleshooting

Two places tell you what went wrong:

- the log of the last run: `~/.local/state/todo-notes/todo-notes.log` (the run before is `todo-notes.log.1`);
- the terminal, if you start it by hand: `todo-notes --quit`, then `python3 ~/.local/lib/todo-notes/todo_notes.py`.

## Installing

- **`error: ToDo Notes cannot run without GTK 3 bindings`.** You declined the package installation, or there
  was no terminal to ask on (for example in a script). Run the installer again in a terminal, or with `--yes`,
  or install the packages from the [README](../README.md#requirements) yourself.
- **`could not download ToDo Notes`.** No network access to github.com. Clone the repository on a machine that
  has access, copy it over, and run `./install.sh` from the copy.
- **`~/.local/bin is not on your PATH yet`.** Most distributions add it automatically once the folder exists,
  after you log out and in. Until then use `~/.local/bin/todo-notes`.
- **Unsupported distribution.** The installer knows apt, dnf, zypper and pacman. Elsewhere, install PyGObject
  for Python 3 with GTK 3 yourself; the installer then continues.

## The widget does not appear

- **After installing, nothing shows.** Look at the log. Make sure the session is graphical: the installer
  does not start the widget from an SSH session or a text console, and says so.
- **It does not start at login.** Check that `~/.config/autostart/todo-notes.desktop` exists and does not
  contain `Hidden=true` or `...-Autostart-enabled=false` (that is how desktops record "switched off").
- **It crashed and stopped coming back.** The launcher restarts the widget after a crash, but gives up after
  five crashes in a row so that it cannot loop forever. The reason is at the end of the log.
- **`Gtk-WARNING: cannot open display`.** It was started outside the graphical session.
- **A second start does nothing.** The widget is single-instance: a second start hands over to the running
  copy and exits. If an older version is still running, quit it first with `todo-notes --quit`; if it does
  not react, `pkill -f '^[^ ]*python3 .*todo_notes\.py'`. The installer does this for you.

## Notes are above my application windows, or appear in the dock

Notes ask the window manager to keep them below all windows and out of the taskbar and dock. If a note floats
above windows and shows a dock icon, the window manager is ignoring those hints. That is what GTK's native
Wayland backend does, so on Wayland sessions the widget runs through XWayland by itself. If it still happens:

- Make sure you run the current version: run the install command again.
- Check that XWayland is available: `echo $DISPLAY` should print something like `:0`.
- On a window manager without EWMH support, "keep below" may simply not exist.

Report it with your desktop, version and `echo $XDG_SESSION_TYPE` (see below).

## Text is invisible or hard to read

- Make sure **Keep text readable** is on in the note settings. It raises the opacity where needed to keep a
  4.5:1 contrast, but only when the frosted background is available (see below).
- Raise **Card opacity**, or pick a theme that suits your wallpaper (*Frost* for light wallpapers,
  *Midnight* for dark ones).
- With a nearly white wallpaper, dark themes need a high opacity to stay readable and you get a greyish card.

## No frosted background, the card looks plain

The frosted background needs:

- the cairo bindings (`python3-gi-cairo` on Debian/Ubuntu, `python3-cairo` on Fedora, `python-cairo` on Arch);
- a single wallpaper image. Slideshows, colour-only and animated backgrounds cannot be blurred;
- a desktop whose wallpaper setting the widget can read: GNOME, Budgie, Cinnamon, MATE, KDE Plasma or XFCE.

Without it the card falls back to an opacity of at least 90 % so the text stays readable. A wallpaper change
is picked up within 30 seconds (immediately on GNOME, Cinnamon and MATE).

## The settings panel is clipped, behind the note, or will not close

The panels are separate windows. Close them with `Esc`, by clicking elsewhere, or by clicking the `⋯` button
again. If a panel opens behind another window, your window manager is ignoring its "transient" hint; please
report it.

## No notifications

- Install `notify-send` (`libnotify-bin` on Debian/Ubuntu, `libnotify` elsewhere). The installer offers it.
- Date-only deadlines notify at 09:00 and deadlines missed by more than a day are not replayed.
- Each deadline notifies once. Edit the deadline to re-arm it.
- Test your setup with `notify-send "test" "hello"`.

## The calendar or dates look wrong

- Deadline times are local time. Check the system clock and time zone.
- The calendar is forced to English using the first of `en_GB`, `en_US` or `C.UTF-8` that exists on the
  system. Its first weekday follows that locale (Monday for `en_GB`, Sunday otherwise).

## I cannot delete a note

The last remaining note cannot be deleted, so the desktop always keeps one. Create another note first with
`＋` if you want to replace it.

## Reset or recover

- Notes live in `~/.local/share/todo-notes/notes.json`. To start empty, quit the widget and move the file.
- An unreadable file is renamed to `notes.json.corrupt` automatically. You can open it in a text editor and
  repair it.
- Style overrides live in `~/.config/todo-notes/style.css`. Move the file away to rule it out.

## Reporting a problem

Open an issue with: your distribution and version, desktop environment and version, session type
(`echo $XDG_SESSION_TYPE`), `todo-notes --version`, what you expected and what happened, and the log
(`~/.local/state/todo-notes/todo-notes.log`). A screenshot helps for visual problems.
