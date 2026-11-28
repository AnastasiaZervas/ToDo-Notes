#!/usr/bin/env bash
# ToDo Notes installer: one command installs, updates or removes the widget for the current user.
#
#   curl -fsSL https://raw.githubusercontent.com/AnastasiaZervas/ToDo-Notes/main/install.sh | bash
#
#   ./install.sh               install or update (from a checkout, or by downloading the latest code)
#   ./install.sh --uninstall   remove the program; your notes are kept
#   ./install.sh --purge       remove the program and your notes
#
# Options:
#   --yes        install missing system packages without asking (for scripts)
#   --no-start   do not start the widget after installing
#   --help       show this help
#
# Nothing is installed system-wide except missing system packages, and only after asking.
# Files go to ~/.local/lib/todo-notes, ~/.local/bin/todo-notes, the icon theme in ~/.local/share
# and the autostart entry in ~/.config/autostart.

# Everything lives in main() so that an interrupted download runs nothing at all.
main() {
    set -euo pipefail

    local repo="AnastasiaZervas/ToDo-Notes"
    local ref="${TODO_NOTES_REF:-main}"

    local data_home="${XDG_DATA_HOME:-$HOME/.local/share}"
    local config_home="${XDG_CONFIG_HOME:-$HOME/.config}"
    local state_home="${XDG_STATE_HOME:-$HOME/.local/state}"
    lib_dir="$HOME/.local/lib/todo-notes"
    bin_dir="$HOME/.local/bin"
    launcher="$bin_dir/todo-notes"
    icon_file="$data_home/icons/hicolor/scalable/apps/todo-notes.svg"
    autostart_file="$config_home/autostart/todo-notes.desktop"
    log_dir="$state_home/todo-notes"
    notes_dir="$data_home/todo-notes"
    style_dir="$config_home/todo-notes"
    legacy_units=("$config_home/systemd/user/todo-notes.service" "$config_home/systemd/user/desktop-todo.service")
    legacy_autostart="$config_home/autostart/desktop-todo.desktop"

    assume_yes=0
    local start=1 mode=install arg
    for arg in "$@"; do
        case "$arg" in
            -y|--yes) assume_yes=1 ;;
            --no-start) start=0 ;;
            --uninstall) mode=uninstall ;;
            --purge) mode=purge ;;
            -h|--help) mode=help ;;
            *) die "unknown option '$arg' (see --help)" ;;
        esac
    done

    case "$mode" in
        help) usage ;;
        uninstall|purge) uninstall "$mode" ;;
        install) install_app "$repo" "$ref" "$start" ;;
    esac
}

# ---------------------------------------------------------------- output helpers

if [ -t 1 ]; then
    bold=$'\033[1m' green=$'\033[32m' yellow=$'\033[33m' red=$'\033[31m' reset=$'\033[0m'
else
    bold="" green="" yellow="" red="" reset=""
fi
say()  { printf '%s==>%s %s\n' "$bold" "$reset" "$*"; }
ok()   { printf '%s  ✓%s %s\n' "$green" "$reset" "$*"; }
warn() { printf '%swarning:%s %s\n' "$yellow" "$reset" "$*" >&2; }
die()  { printf '%serror:%s %s\n' "$red" "$reset" "$*" >&2; exit 1; }

usage() { sed -n '2,18p' "${BASH_SOURCE[0]:-/dev/null}" 2>/dev/null | sed 's/^# \{0,1\}//' \
    || echo "Usage: install.sh [--uninstall | --purge] [--yes] [--no-start]"; }

have() { command -v "$1" >/dev/null 2>&1; }

# command line of a running widget: python (any path or version), options, then .../todo_notes.py
APP_PATTERN='^[^ ]*python[0-9.]*( [^ ]+)* [^ ]*(todo_notes|desktop_todo)\.py( |$)'

# Ask a yes/no question on the terminal, even when the script itself arrives through a pipe.
ask() {
    [ "$assume_yes" = 1 ] && return 0
    { : </dev/tty; } 2>/dev/null || return 1       # no terminal (CI, cron): never assume yes
    local reply
    printf '%s [Y/n] ' "$1" >/dev/tty
    read -r reply </dev/tty || return 1
    case "$reply" in ""|y|Y|yes|Yes|YES) return 0 ;; *) return 1 ;; esac
}

fetch() {  # fetch URL -> stdout, HTTPS only
    if have curl; then curl --proto '=https' --tlsv1.2 -fsSL "$1"
    elif have wget; then wget --https-only -qO- "$1"
    else die "neither curl nor wget is installed"
    fi
}

# ---------------------------------------------------------------- dependencies

gtk_ok()    { have python3 && python3 -c 'import gi; gi.require_version("Gtk", "3.0"); gi.require_version("GdkPixbuf", "2.0"); from gi.repository import Gtk, GdkPixbuf' >/dev/null 2>&1; }
cairo_ok()  { have python3 && python3 -c 'import gi; gi.require_foreign("cairo")' >/dev/null 2>&1; }
notify_ok() { have notify-send; }

package_manager() {
    local pm
    for pm in apt-get dnf zypper pacman; do have "$pm" && { echo "$pm"; return; }; done
    echo none
}

packages_for() {
    case "$1" in
        apt-get) echo "python3 python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-gdkpixbuf-2.0 libnotify-bin" ;;
        dnf)     echo "python3 python3-gobject python3-cairo gtk3 gdk-pixbuf2 libnotify" ;;
        zypper)  echo "python3 python3-gobject python3-gobject-cairo python3-gobject-Gdk typelib-1_0-Gtk-3_0 libnotify-tools" ;;
        pacman)  echo "python python-gobject python-cairo gtk3 gdk-pixbuf2 libnotify" ;;
    esac
}

install_packages() {  # install_packages PM PACKAGES...
    local pm="$1"; shift
    local sudo=""
    [ "$(id -u)" -eq 0 ] || { have sudo || die "sudo is needed to install: $*"; sudo="sudo"; }
    case "$pm" in
        apt-get) $sudo apt-get update -qq && $sudo apt-get install -y "$@" ;;
        dnf)     $sudo dnf install -y "$@" ;;
        zypper)  $sudo zypper --non-interactive install "$@" ;;
        pacman)  $sudo pacman -S --needed --noconfirm "$@" ;;
    esac
}

ensure_dependencies() {
    local missing=() optional=()
    gtk_ok    || missing+=("Python 3 with GTK 3 bindings")
    cairo_ok  || optional+=("cairo bindings (frosted-glass background)")
    notify_ok || optional+=("notify-send (deadline reminders)")
    if [ ${#missing[@]} -eq 0 ] && [ ${#optional[@]} -eq 0 ]; then
        ok "dependencies are installed"
        return
    fi

    local pm; pm="$(package_manager)"
    local item
    for item in "${missing[@]}"; do warn "missing: $item"; done
    for item in "${optional[@]}"; do warn "missing (optional): $item"; done
    if [ "$pm" = none ]; then
        [ ${#missing[@]} -eq 0 ] && return
        die "install Python 3 GTK 3 bindings (PyGObject) with your package manager, then run this again"
    fi

    local pkgs; pkgs="$(packages_for "$pm")"
    say "These system packages provide them: $pkgs"
    # shellcheck disable=SC2086  # the package list is meant to be split
    if ask "Install them now with $pm (needs your password)?"; then
        install_packages "$pm" $pkgs || die "installing the packages failed"
    elif [ ${#missing[@]} -gt 0 ]; then
        die "ToDo Notes cannot run without GTK 3 bindings"
    else
        warn "continuing without the optional packages"
        return
    fi
    gtk_ok || die "GTK 3 bindings are still not importable from python3"
    ok "dependencies are installed"
}

# ---------------------------------------------------------------- install

get_source() {  # get_source REPO REF TMPDIR -> prints the directory that holds todo_notes.py
    local self="${BASH_SOURCE[0]:-}" tmp="$3"
    if [ -n "$self" ] && [ -f "$self" ] && [ -f "$(dirname "$self")/todo_notes.py" ]; then
        (cd "$(dirname "$self")" && pwd)
        return
    fi
    fetch "https://github.com/$1/archive/$2.tar.gz" | tar -xz -C "$tmp" --strip-components=1 \
        || die "could not download ToDo Notes from github.com/$1"
    [ -f "$tmp/todo_notes.py" ] || die "the download does not contain todo_notes.py"
    echo "$tmp"
}

stop_running() {
    if [ -f "$lib_dir/todo_notes.py" ] && have python3; then
        python3 "$lib_dir/todo_notes.py" --quit >/dev/null 2>&1 || true
        sleep 1
    fi
    # Older versions and copies started by hand ("python3 todo_notes.py"). Anchored so that only a process
    # whose program is python matches, never a shell or editor that merely mentions the file name.
    pkill -f "$APP_PATTERN" 2>/dev/null || true
}

remove_legacy() {  # the 0.1.0 systemd service and the pre-release names
    local unit
    if have systemctl; then
        systemctl --user disable --now todo-notes.service desktop-todo.service >/dev/null 2>&1 || true
    fi
    for unit in "${legacy_units[@]}"; do rm -f "$unit"; done
    rm -f "$legacy_autostart"
    if have systemctl; then systemctl --user daemon-reload >/dev/null 2>&1 || true; fi
}

write_launcher() {
    cat >"$launcher" <<EOF
#!/bin/sh
# ToDo Notes launcher, written by install.sh. Starts the widget and restarts it if it crashes.
APP='$lib_dir/todo_notes.py'
LOG_DIR='$log_dir'

case "\${1:-}" in
    --uninstall|--purge) exec bash '$lib_dir/install.sh' "\$1" ;;
    --autostart) sleep 3 ;;                       # let the desktop and the wallpaper settle
    "") ;;
    *) exec python3 "\$APP" "\$@" ;;              # --quit, --version, --help
esac

mkdir -p "\$LOG_DIR"
[ -f "\$LOG_DIR/todo-notes.log" ] && mv -f "\$LOG_DIR/todo-notes.log" "\$LOG_DIR/todo-notes.log.1"

stopping=0
pid=""
trap 'stopping=1; [ -n "\$pid" ] && kill "\$pid" 2>/dev/null' TERM INT HUP

crashes=0
while :; do
    started=\$(date +%s)
    python3 "\$APP" >>"\$LOG_DIR/todo-notes.log" 2>&1 &
    pid=\$!
    wait "\$pid"
    status=\$?
    pid=""
    # a clean exit means "Quit widget" was used, or another copy is already running
    [ "\$status" -eq 0 ] && exit 0
    [ "\$stopping" -eq 1 ] && exit 0
    [ \$(( \$(date +%s) - started )) -ge 60 ] && crashes=0
    crashes=\$((crashes + 1))
    if [ "\$crashes" -ge 5 ]; then
        echo "todo-notes: crashed 5 times in a row, giving up (exit status \$status)" >>"\$LOG_DIR/todo-notes.log"
        exit "\$status"
    fi
    sleep 3
done
EOF
    chmod 755 "$launcher"
}

write_autostart() {
    # keep the user's choice if they switched autostart off in their desktop's settings
    local disabled=0
    if [ -f "$autostart_file" ] \
        && grep -qiE '^(Hidden=true|X-(GNOME|MATE)-Autostart-enabled=false)' "$autostart_file"; then
        disabled=1
    fi
    {
        echo "[Desktop Entry]"
        echo "Type=Application"
        echo "Name=ToDo Notes"
        echo "GenericName=Desktop to-do notes"
        echo "Comment=Translucent to-do notes on your desktop"
        echo "Exec=\"$launcher\" --autostart"
        echo "Icon=todo-notes"
        echo "Terminal=false"
        echo "StartupNotify=false"
        echo "Categories=Utility;"
        if [ "$disabled" = 1 ]; then
            echo "Hidden=true"
            echo "X-GNOME-Autostart-enabled=false"
            echo "X-MATE-Autostart-enabled=false"
        else
            echo "X-GNOME-Autostart-enabled=true"
        fi
    } >"$autostart_file"
    [ "$disabled" = 1 ] && warn "autostart stays off, as you set it in your desktop's settings"
    return 0
}

start_widget() {
    if [ -z "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
        say "No graphical session in this terminal; ToDo Notes will start at your next login."
        return
    fi
    if have setsid; then
        setsid "$launcher" </dev/null >/dev/null 2>&1 &
    else
        nohup "$launcher" </dev/null >/dev/null 2>&1 &
    fi
    ok "started"
}

install_app() {
    local repo="$1" ref="$2" start="$3"
    work_dir="$(mktemp -d)"
    trap 'rm -rf "$work_dir"' EXIT

    say "Installing ToDo Notes for $(id -un)"
    ensure_dependencies

    local src; src="$(get_source "$repo" "$ref" "$work_dir")"
    local version
    version="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$src/todo_notes.py" | head -n1)"

    stop_running
    remove_legacy

    mkdir -p "$lib_dir" "$bin_dir" "$(dirname "$icon_file")" "$(dirname "$autostart_file")" "$log_dir"
    install -m 644 "$src/todo_notes.py" "$lib_dir/todo_notes.py"
    install -m 755 "$src/install.sh" "$lib_dir/install.sh"
    [ -f "$src/data/todo-notes.svg" ] && install -m 644 "$src/data/todo-notes.svg" "$icon_file"
    write_launcher
    write_autostart
    # no gtk-update-icon-cache here: a per-user cache that nobody refreshes hides other apps' icons
    ok "installed version ${version:-unknown} to $lib_dir"
    ok "starts automatically at login (switch this off in your desktop's startup-applications settings)"

    [ "$start" = 1 ] && start_widget

    case ":$PATH:" in
        *":$bin_dir:"*) ;;
        *) warn "$bin_dir is not on your PATH yet; log out and in, or use the full path $launcher" ;;
    esac

    cat <<EOF

${bold}ToDo Notes is ready.${reset}
  Quit       the ⋯ menu on a note → Quit widget     (or: todo-notes --quit)
  Start      todo-notes                               (it also starts at every login)
  Update     run the install command again
  Uninstall  todo-notes --uninstall                   (your notes are kept)
EOF
}

# ---------------------------------------------------------------- uninstall

uninstall() {
    say "Removing ToDo Notes"
    stop_running
    remove_legacy
    rm -f "$launcher" "$autostart_file" "$icon_file"
    rm -rf "$lib_dir" "$log_dir"
    ok "program removed"
    if [ "$1" = purge ]; then
        rm -rf "$notes_dir" "$style_dir"
        ok "notes and style overrides removed"
    else
        say "Your notes are kept in $notes_dir (delete them with: install.sh --purge)"
    fi
}

main "$@"
