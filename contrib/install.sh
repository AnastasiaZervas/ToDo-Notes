#!/usr/bin/env bash
# Install, check or remove ToDo Notes's start-at-login integration.
#
#   bash contrib/install.sh              install the systemd user service (default)
#   bash contrib/install.sh autostart    use a plain XDG autostart entry instead
#   bash contrib/install.sh check        only verify the dependencies
#   bash contrib/install.sh uninstall    remove the service and the autostart entry
#
# Your notes (~/.local/share/todo-notes) are never touched.
set -euo pipefail

mode="${1:-service}"
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
app="$repo/todo_notes.py"
python="$(command -v python3 || true)"
unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
autostart_dir="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"

die() { echo "error: $*" >&2; exit 1; }

# escape a value for use as a sed replacement ( \ / & | )
esc() { printf '%s' "$1" | sed -e 's/[\\/&|]/\\&/g'; }

# fill the @PYTHON@ and @APP@ placeholders of a template
render() {
    sed -e "s|@PYTHON@|$(esc "$python")|g" -e "s|@APP@|$(esc "$app")|g" "$1"
}

check_deps() {
    [ -n "$python" ] || die "python3 not found"
    [ -f "$app" ] || die "cannot find $app"
    "$python" - <<'PY'
import sys
try:
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import Gtk, Gdk, GdkPixbuf  # noqa: F401
except (ImportError, ValueError) as e:
    sys.exit("error: missing dependency (%s). See the Requirements section of the README." % e)
try:
    gi.require_foreign("cairo")
except (ImportError, ValueError):
    print("warning: python3-gi-cairo not found, so the blurred backdrop will be disabled")
PY
    command -v notify-send >/dev/null 2>&1 \
        || echo "warning: notify-send not found, so deadline notifications are disabled (libnotify-bin)"
    echo "dependencies ok"
}

install_service() {
    command -v systemctl >/dev/null 2>&1 || die "systemctl not found; try: bash contrib/install.sh autostart"
    check_deps
    mkdir -p "$unit_dir"
    render "$repo/contrib/todo-notes.service.in" > "$unit_dir/todo-notes.service"
    rm -f "$autostart_dir/todo-notes.desktop"   # the service replaces the autostart entry
    systemctl --user daemon-reload
    # a copy started by hand would collide with the service's single instance
    pkill -f "$app" 2>/dev/null || true
    systemctl --user enable --now todo-notes.service
    sleep 1
    systemctl --user status todo-notes.service --no-pager || true
    cat <<'EOF'

Installed. Useful commands:
  systemctl --user restart todo-notes    restart (e.g. after updating the code)
  systemctl --user stop todo-notes       stop until next login
  journalctl --user -u todo-notes -f     live log
EOF
}

install_autostart() {
    check_deps
    mkdir -p "$autostart_dir"
    render "$repo/contrib/todo-notes.desktop.in" > "$autostart_dir/todo-notes.desktop"
    echo "installed $autostart_dir/todo-notes.desktop (starts at next login)"
}

uninstall() {
    if command -v systemctl >/dev/null 2>&1; then
        systemctl --user disable --now todo-notes.service 2>/dev/null || true
    fi
    rm -f "$unit_dir/todo-notes.service" "$autostart_dir/todo-notes.desktop"
    if command -v systemctl >/dev/null 2>&1; then
        systemctl --user daemon-reload
    fi
    echo "removed. Your notes were left in place."
}

case "$mode" in
    service)   install_service ;;
    autostart) install_autostart ;;
    check)     check_deps ;;
    uninstall) uninstall ;;
    -h|--help|help) sed -n '2,9p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' ;;
    *) die "unknown mode '$mode' (use: service | autostart | check | uninstall)" ;;
esac
