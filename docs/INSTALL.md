# Installation guide

ToDo Notes runs straight from a checkout of the repository. There is nothing to compile and no package to
install with pip.

## 1. Check that your system is supported

- A Linux desktop session running on **X11**. Check with `echo $XDG_SESSION_TYPE`: it should print `x11`.
  On Wayland, see [Limitations](../README.md#limitations).
- GNOME is the tested desktop.
- Python 3.9 or newer: `python3 --version`.

## 2. Install the dependencies

| Package role | Debian / Ubuntu | Fedora | Arch |
|---|---|---|---|
| Python bindings for GTK | `python3-gi` | `python3-gobject` | `python-gobject` |
| cairo support (blurred backdrop) | `python3-gi-cairo` | `python3-cairo` | `python-cairo` |
| GTK 3 and image loading | `gir1.2-gtk-3.0` `gir1.2-gdkpixbuf-2.0` | `gtk3` `gdk-pixbuf2` | `gtk3` `gdk-pixbuf2` |
| Notifications (optional) | `libnotify-bin` | `libnotify` | `libnotify` |

```sh
# Debian / Ubuntu
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 libnotify-bin

# Fedora
sudo dnf install python3-gobject python3-cairo gtk3 gdk-pixbuf2 libnotify

# Arch
sudo pacman -S python-gobject python-cairo gtk3 gdk-pixbuf2 libnotify
```

Without `python3-gi-cairo` the widget still works, but cards are drawn almost opaque instead of frosted.
Without `libnotify` there are no deadline notifications; the deadline chips still work.

## 3. Get the code

```sh
git clone https://github.com/AnastasiaZervas/ToDo-Notes.git todo-notes
cd todo-notes
```

Choose a permanent location, for example `~/.local/share/todo-notes-app` or `~/apps/todo-notes`. The
start-at-login setup points at this directory, so do not move it afterwards (if you do, run the installer
again).

## 4. Verify the dependencies

```sh
bash contrib/install.sh check
```

It prints `dependencies ok`, or tells you exactly what is missing.

## 5. Try it

```sh
python3 todo_notes.py
```

A note called **To-do** appears on your desktop. Type a task in the add field, press `Enter`, and you are
done. Leave the terminal open to see any warnings. Close the widget with `⋯` in the note header, then
**Quit widget**, or with `Ctrl+C` in the terminal.

To experiment without touching real notes, use a throw-away data file:

```sh
TODO_NOTES_DATA=/tmp/try-notes.json python3 todo_notes.py
```

## 6. Start it at login

Pick one.

### Option A: systemd user service (recommended)

```sh
bash contrib/install.sh
```

This writes `~/.config/systemd/user/todo-notes.service` for this checkout, enables it for every login and
starts it now. Unlike a plain autostart entry, systemd restarts the widget if it crashes. "Quit widget" exits
cleanly and is not restarted.

```sh
systemctl --user status todo-notes      # is it running?
systemctl --user restart todo-notes     # after updating the code
systemctl --user stop todo-notes        # stop until next login
journalctl --user -u todo-notes -f      # live log
```

### Option B: XDG autostart entry

For desktops without systemd user sessions:

```sh
bash contrib/install.sh autostart
```

This writes `~/.config/autostart/todo-notes.desktop`. There is no automatic restart after a crash.

### Manual systemd setup

If you prefer not to run the script, copy `contrib/todo-notes.service.in` to
`~/.config/systemd/user/todo-notes.service`, replace `@PYTHON@` with the output of `command -v python3` and
`@APP@` with the absolute path of `todo_notes.py`, then:

```sh
systemctl --user daemon-reload
systemctl --user enable --now todo-notes.service
```

## Updating

```sh
cd todo-notes
git pull
systemctl --user restart todo-notes     # if you use the service
```

Your notes are upgraded automatically if the file format changed (see the [changelog](../CHANGELOG.md)).
An older widget that is still running keeps the old code until restarted, because the widget allows
only one instance.

## Uninstalling

```sh
bash contrib/install.sh uninstall    # removes the service and the autostart entry
rm -r path/to/todo-notes           # removes the program
```

Your notes stay in `~/.local/share/todo-notes/`. Delete that directory too (and
`~/.config/todo-notes/` if you created style overrides) to remove everything.

## Next

- [Usage guide](USAGE.md): every control, shortcuts, deadlines, reminders
- [Customization](CUSTOMIZATION.md)
- [Troubleshooting](TROUBLESHOOTING.md)
