# Installation guide

## The one-line install

```sh
curl -fsSL https://raw.githubusercontent.com/AnastasiaZervas/ToDo-Notes/main/install.sh | bash
```

That is all. The same command also **updates** an existing installation. Read on for what it does, how to
check it first, and how to install by hand.

## What the installer does

1. **Checks the dependencies**: Python 3 with GTK 3 bindings (required), cairo bindings for the frosted
   background and `notify-send` for reminders (both optional).
2. If something is missing, it names the packages for your distribution and **asks** before installing them
   with `sudo` (apt on Debian/Ubuntu/Mint, dnf on Fedora, zypper on openSUSE, pacman on Arch). Answering
   *no* stops the installation only when a required package is missing.
3. **Downloads** the latest code from GitHub over HTTPS into a temporary folder, or uses the files next to the
   script when you run it from a clone.
4. **Stops** a running copy, and removes the systemd service used by version 0.1.0 if it is present.
5. **Installs** for the current user only:

   | File | Purpose |
   |---|---|
   | `~/.local/lib/todo-notes/todo_notes.py` | the program |
   | `~/.local/lib/todo-notes/install.sh` | kept for `todo-notes --uninstall` |
   | `~/.local/bin/todo-notes` | the `todo-notes` command; restarts the widget if it crashes |
   | `~/.config/autostart/todo-notes.desktop` | starts it at login |
   | `~/.local/share/icons/hicolor/scalable/apps/todo-notes.svg` | icon shown in startup-applications settings |

6. **Starts** the widget (when run inside a graphical session).

Your notes (`~/.local/share/todo-notes/`) are never touched by installing, updating or uninstalling. Only
`--purge` deletes them.

The script is written so that an interrupted download runs nothing: all of it is inside one function that
is called on the last line. Prompts are read from the terminal even though the script arrives through a pipe.

### Options

```sh
bash install.sh --yes        # install missing packages without asking (scripts, provisioning)
bash install.sh --no-start   # install but do not start now
bash install.sh --uninstall  # remove the program, keep the notes
bash install.sh --purge      # remove the program and the notes
```

Through the pipe, pass options after `bash -s --`:

```sh
curl -fsSL https://raw.githubusercontent.com/AnastasiaZervas/ToDo-Notes/main/install.sh | bash -s -- --yes
```

To install a specific tag or branch, set `TODO_NOTES_REF`, for example `TODO_NOTES_REF=v0.2.0`.

## Check the script first

```sh
curl -fsSLO https://raw.githubusercontent.com/AnastasiaZervas/ToDo-Notes/main/install.sh
less install.sh
bash install.sh
```

Or clone the repository and run `./install.sh` from it.

## Starting, quitting, autostart

- ToDo Notes has **no dock, taskbar or application-menu icon**. It lives on the desktop.
- **Quit**: `⋯` on any note → **Quit widget**, or `todo-notes --quit`. It stays closed until the next login.
- **Start**: `todo-notes`, or log out and in.
- **Autostart** is a standard XDG autostart entry, so most desktops list it in their own settings, where you
  can switch it off:

  | Desktop | Where |
  |---|---|
  | GNOME | no built-in panel for such entries: add the line `Hidden=true` to `~/.config/autostart/todo-notes.desktop` |
  | KDE Plasma | *System Settings* → *Autostart* |
  | XFCE | *Settings* → *Session and Startup* → *Application Autostart* |
  | Cinnamon | *System Settings* → *Startup Applications* |
  | MATE | *Control Center* → *Startup Applications* |

  Updating with the installer keeps autostart switched off if you switched it off.

## Updating

Run the install command again. It replaces the program, keeps your notes and settings, and restarts the widget.
File-format changes are migrated automatically when the new version loads your notes.

## Uninstalling

```sh
todo-notes --uninstall    # program, autostart entry and icon; notes are kept
todo-notes --purge        # the above plus your notes and style overrides
```

If the `todo-notes` command is gone already, run `bash ~/.local/lib/todo-notes/install.sh --uninstall`,
or download `install.sh` again and run it with `--uninstall`.

## Installing by hand

If you prefer no installer at all:

1. Install the packages listed in the [README](../README.md#requirements).
2. Put `todo_notes.py` anywhere and run `python3 /path/to/todo_notes.py`.
3. For autostart, create `~/.config/autostart/todo-notes.desktop`:

   ```ini
   [Desktop Entry]
   Type=Application
   Name=ToDo Notes
   Exec=python3 /path/to/todo_notes.py
   Terminal=false
   ```

This skips the crash-restarting launcher and the `todo-notes` command.

## Upgrading from 0.1.0

Version 0.1.0 started through a systemd user service, which never starts on desktops that do not use
systemd's graphical session (XFCE, MATE, Cinnamon, LXQt). The installer removes that service
automatically and switches to the autostart entry. Your notes stay where they are. If you cloned the
repository only to install it, you can delete the clone afterwards.
