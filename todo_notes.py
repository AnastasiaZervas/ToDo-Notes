#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""ToDo Notes: local, multi-note to-do widgets for GTK3/X11.

Each note is its own borderless window on the desktop layer. The card
background is semi-transparent; text, icons and controls are always opaque.

Data:   ~/.local/share/todo-notes/notes.json   (plain JSON, yours)
Style:  ~/.config/todo-notes/style.css          (optional, overrides defaults)

Layout concept: a calm card. Title and progress on top, round-check tasks in
the middle (each with an optional deadline chip and colour), one add-field at
the bottom. Secondary controls are muted, never faded.
"""
import argparse
import datetime as dt
import json
import locale
import math
import os
import re
import signal
import string
import subprocess
import sys
import tempfile
import uuid


def _english_time_locale():
    """First English locale this system really has, or None.

    Forcing a locale that is not generated makes GTK print "Locale not supported by C
    library", so every candidate is tried before it is used.
    """
    previous = locale.setlocale(locale.LC_TIME)
    try:
        for name in ("en_GB.UTF-8", "en_US.UTF-8", "C.UTF-8"):
            try:
                locale.setlocale(locale.LC_TIME, name)
            except locale.Error:
                continue
            return name
        return None
    finally:
        locale.setlocale(locale.LC_TIME, previous)


def _prefer_xwayland(env):
    """True when GTK should be told to use X11 although the session is Wayland.

    The notes depend on X11 window hints (keep below, hidden from the taskbar) and on
    absolute window positions. GDK's native Wayland backend has none of these, so a
    note would float above other windows and show up in the dock. Under XWayland they work.
    """
    return bool(env.get("WAYLAND_DISPLAY") and env.get("DISPLAY") and "GDK_BACKEND" not in env)


# Both must run before GTK loads.
# The whole UI is English; keep GTK's own widgets (the calendar's month and day names)
# consistent with it whatever the system locale is.
_time_locale = _english_time_locale()
if _time_locale:
    os.environ["LC_TIME"] = _time_locale
if _prefer_xwayland(os.environ):
    os.environ["GDK_BACKEND"] = "x11"

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk  # noqa: E402

try:  # lets GTK hand us a real cairo.Context in draw handlers (python3-gi-cairo)
    gi.require_foreign("cairo")
    CAIRO_OK = True
except (ImportError, ValueError):
    CAIRO_OK = False

__version__ = "0.2.0"
APP_ID = "org.local.TodoNotes"
DATA_DIR = os.path.join(
    os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "todo-notes"
)
CONF_DIR = os.path.join(
    os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "todo-notes"
)
DATA_FILE = os.environ.get("TODO_NOTES_DATA", os.path.join(DATA_DIR, "notes.json"))
USER_CSS = os.path.join(CONF_DIR, "style.css")

# ---- design tokens ---------------------------------------------------------
FONT = '"Lato", "Cantarell", "Noto Sans", sans-serif'
RADIUS = 14  # px, card corners
DATA_VERSION = 3
LOAD_DIV = 4   # wallpaper is decoded at 1/4 size (it gets blurred anyway)
BLUR_DIV = 5   # then down/up-scaled by a further 1/5: ~20x total = frosted glass
DEFAULT_REMINDER_HOUR = 9  # date-only deadlines notify at this hour

# bg: card colour, alpha: default card opacity (text is never transparent),
# fg: text, accent: checks/progress. Neutrals lean toward each accent hue.
THEMES = {
    "midnight": dict(name="Midnight", bg="#10121c", alpha=0.60, fg="#e6e9f5", accent="#8aa8ff"),
    "glass":    dict(name="Glass",    bg="#05060a", alpha=0.42, fg="#ffffff", accent="#7ee0d0", shadow=True),
    "frost":    dict(name="Frost",    bg="#f4f7fb", alpha=0.64, fg="#15202b", accent="#2f6fed"),
    "paper":    dict(name="Paper",    bg="#f7e9a0", alpha=0.82, fg="#3a3320", accent="#b4501a"),
    "moss":     dict(name="Moss",     bg="#0e2119", alpha=0.62, fg="#d9f2e3", accent="#5fd39a"),
    "ember":    dict(name="Ember",    bg="#1f1411", alpha=0.62, fg="#f6e4d8", accent="#ff8a4c"),
    "nord":     dict(name="Nord",     bg="#2b303b", alpha=0.64, fg="#e5e9f0", accent="#88c0d0"),
}
# per-task colours (check ring / fill)
TASK_COLORS = {
    "red": "#ff6b6b", "orange": "#ff9f43", "yellow": "#f2c230", "green": "#3fcf8e",
    "blue": "#4f9dff", "purple": "#b18cff", "pink": "#ff7eb6",
}


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgba_css(h, a):
    r, g, b = hex_rgb(h)
    return "rgba(%d,%d,%d,%.2f)" % (r, g, b, a)


def mix(h1, h2, t):
    """Solid colour: t of h1 over h2. Used so muted text is never see-through."""
    a, b = hex_rgb(h1), hex_rgb(h2)
    return "#%02x%02x%02x" % tuple(round(a[i] * t + b[i] * (1 - t)) for i in range(3))


def to_hex(rgba):
    return "#%02x%02x%02x" % (round(rgba.red * 255), round(rgba.green * 255), round(rgba.blue * 255))


def luminance(rgba):
    return 0.2126 * rgba.red + 0.7152 * rgba.green + 0.0722 * rgba.blue


def parse_hex(s, fallback="#10121c"):
    rgba = Gdk.RGBA()
    if not rgba.parse(s or ""):
        rgba.parse(fallback)
    return rgba


def note_tokens(n):
    a = n["alpha"]
    if n["theme"] == "custom":
        rgba = parse_hex(n.get("color"))
        bg = to_hex(rgba)
        light_text = luminance(rgba) < 0.5 or a < 0.35
        fg = "#f0f0f4" if light_text else "#1a1c22"
        accent = "#8aa8ff" if light_text else "#2f6fed"
    else:
        t = THEMES[n["theme"]]
        bg, fg, accent = t["bg"], t["fg"], t["accent"]
        light_text = luminance(parse_hex(fg)) > 0.5
    if n.get("accent"):
        accent = n["accent"]
    return dict(
        bg=bg, fg=fg, ac=accent, alpha=a,
        muted=mix(fg, bg, 0.68), dim=mix(fg, bg, 0.50),
        danger="#ff7b72" if light_text else "#b3261e",
        warn="#ffc457" if light_text else "#8a5a00",
        shadow=THEMES.get(n["theme"], {}).get("shadow", False),
    )


def blur_cover(path, w, h):
    """Wallpaper scaled to cover w x h (GNOME 'zoom'), centre-cropped, heavily blurred."""
    info = GdkPixbuf.Pixbuf.get_file_info(path)
    if not info or not info[0]:
        return None
    iw, ih = info[1], info[2]
    s = max(w / iw, h / ih)
    cw, ch = max(1, math.ceil(iw * s / LOAD_DIV)), max(1, math.ceil(ih * s / LOAD_DIV))
    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, cw, ch, False)
    ww, hh = max(2, w // LOAD_DIV), max(2, h // LOAD_DIV)
    ox, oy = max(0, (pb.get_width() - ww) // 2), max(0, (pb.get_height() - hh) // 2)
    ww, hh = min(ww, pb.get_width() - ox), min(hh, pb.get_height() - oy)
    pb = pb.new_subpixbuf(ox, oy, ww, hh)
    bilinear = GdkPixbuf.InterpType.BILINEAR
    cur = pb.scale_simple(max(2, ww // BLUR_DIV), max(2, hh // BLUR_DIV), bilinear)
    while cur.get_width() < ww or cur.get_height() < hh:  # upscale in x2 steps: no blocky edges
        cur = cur.scale_simple(min(cur.get_width() * 2, ww), min(cur.get_height() * 2, hh), bilinear)
    return cur.scale_simple(w, h, bilinear)


def gsettings(schema_id):
    """Gio.Settings for a schema, or None when the schema is not installed.

    Gio.Settings.new() on a missing schema aborts the whole process, which would happen on
    KDE or XFCE systems without GNOME's schemas, so the schema is looked up first.
    """
    source = Gio.SettingsSchemaSource.get_default()
    if source is None or source.lookup(schema_id, True) is None:
        return None
    return Gio.Settings.new(schema_id)


def image_path(value):
    """Local path for a wallpaper setting (file:// URI or plain path), else None."""
    value = (value or "").strip().strip("'\"")
    if value.startswith("file://"):
        return Gio.File.new_for_uri(value).get_path()
    return value if value.startswith("/") else None


def kde_wallpaper(text):
    """First desktop wallpaper in KDE Plasma's plasma-org.kde.plasma.desktop-appletsrc."""
    section = ""
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("["):
            section = line
        elif line.startswith("Image=") and "[Wallpaper][org.kde.image]" in section:
            return line[len("Image="):].strip()
    return None


def kde_package_image(folder):
    """Largest image of a Plasma wallpaper package (a folder with contents/images/WxH.ext)."""
    images = os.path.join(folder, "contents", "images")
    try:
        names = os.listdir(images)
    except OSError:
        return None
    best, best_area = None, -1
    for name in names:
        m = re.match(r"(\d+)x(\d+)\.\w+$", name)
        area = int(m.group(1)) * int(m.group(2)) if m else 0
        if area > best_area:
            best, best_area = os.path.join(images, name), area
    return best


def usable_image(path):
    return bool(path) and os.path.isfile(path) and GdkPixbuf.Pixbuf.get_file_info(path)[0] is not None


class Backdrop:
    """Blurred copy of the desktop wallpaper, one per monitor size.

    Desktops give applications no blur-behind, but notes sit on the desktop layer
    right above the wallpaper, so painting a blurred slice of it is the real
    frosted-glass effect. The wallpaper is read from GNOME, Budgie, Cinnamon, MATE,
    KDE Plasma or XFCE settings. Falls back to a plain (more opaque) card if the
    wallpaper or python3-gi-cairo is unavailable.
    """

    def __init__(self):
        self.path = None
        self._surf = {}
        self._pbs = {}
        self._gnome = gsettings("org.gnome.desktop.background")
        self._ui = gsettings("org.gnome.desktop.interface")
        self._cinnamon = gsettings("org.cinnamon.desktop.background")
        self._mate = gsettings("org.mate.background")
        self.reload()

    def watch(self, callback):
        """Instant updates where the desktop notifies through GSettings (others are polled)."""
        for s in (self._gnome, self._ui, self._cinnamon, self._mate):
            if s is not None:
                s.connect("changed", lambda *_: callback())

    # ---- one reader per desktop; each returns a path or None
    def _from_gnome(self):
        if self._gnome is None:
            return None
        schema = self._gnome.props.settings_schema
        dark = self._ui is not None and self._ui.get_string("color-scheme") == "prefer-dark"
        order = ["picture-uri-dark", "picture-uri"] if dark else ["picture-uri", "picture-uri-dark"]
        for key in order:
            if schema.has_key(key):
                path = image_path(self._gnome.get_string(key))
                if usable_image(path):  # a slideshow .xml is not an image
                    return path
        return None

    def _from_cinnamon(self):
        return image_path(self._cinnamon.get_string("picture-uri")) if self._cinnamon else None

    def _from_mate(self):
        return image_path(self._mate.get_string("picture-filename")) if self._mate else None

    @staticmethod
    def _from_kde():
        conf = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")),
                            "plasma-org.kde.plasma.desktop-appletsrc")
        try:
            with open(conf, encoding="utf-8", errors="replace") as f:
                path = image_path(kde_wallpaper(f.read()))
        except OSError:
            return None
        return kde_package_image(path) if path and os.path.isdir(path) else path

    @staticmethod
    def _from_xfce():
        def query(*args):
            return subprocess.run(["xfconf-query", "-c", "xfce4-desktop", *args],
                                  capture_output=True, text=True, timeout=2).stdout
        try:
            keys = sorted(k for k in query("-l").split() if k.endswith("/last-image"))
            for key in keys:
                path = image_path(query("-p", key))
                if usable_image(path):
                    return path
        except (OSError, subprocess.SubprocessError):
            pass
        return None

    def _find(self):
        desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
        readers = []
        if "KDE" in desktop:
            readers.append(self._from_kde)
        if "XFCE" in desktop:
            readers.append(self._from_xfce)
        if "CINNAMON" in desktop:
            readers.append(self._from_cinnamon)
        if "MATE" in desktop:
            readers.append(self._from_mate)
        readers += [self._from_gnome, self._from_cinnamon, self._from_mate]
        for read in readers:
            path = read()
            if usable_image(path):
                return path
        return None

    def reload(self):
        self._surf.clear()
        self._pbs = {}
        self.path = self._find()

    def refresh(self):
        """Re-read the wallpaper setting; True when it changed (used by the 30 s timer)."""
        if self._find() != self.path:
            self.reload()
            return True
        return False

    def average(self, gw, gh, rx, ry, rw, rh):
        """Mean colour (hex) of the blurred wallpaper under a rectangle of a gw x gh monitor."""
        if self.surface(gw, gh) is None:
            return None
        pb = self._pbs[(self.path, gw, gh)]
        x0, y0 = max(0, min(gw - 1, int(rx))), max(0, min(gh - 1, int(ry)))
        x1, y1 = min(gw, int(rx + rw)), min(gh, int(ry + rh))
        sub = pb.new_subpixbuf(x0, y0, max(1, x1 - x0), max(1, y1 - y0))
        px = sub.scale_simple(1, 1, GdkPixbuf.InterpType.BILINEAR).get_pixels()
        return "#%02x%02x%02x" % (px[0], px[1], px[2])

    @property
    def available(self):
        return CAIRO_OK and self.path is not None

    def surface(self, w, h):
        if not self.available:
            return None
        key = (self.path, w, h)
        if key not in self._surf:
            try:
                pb = blur_cover(self.path, w, h)
                self._surf[key] = Gdk.cairo_surface_create_from_pixbuf(pb, 1, None) if pb else None
                if pb:
                    self._pbs[key] = pb
            except GLib.Error:
                self._surf[key] = None
        return self._surf[key]


BASE_CSS = string.Template("""
.note-window { font-family: $font; }
.note-window entry {
    background: transparent; background-image: none; border: none; box-shadow: none;
    outline: none; min-height: 0; padding: 4px 6px; border-radius: 7px;
    transition: background-color 120ms ease;
}
.note-window .note-title { font-size: 15pt; font-weight: 700; padding: 1px 6px; }
.note-window .counter { font-size: 9pt; font-weight: 600; letter-spacing: 0.4px;
    font-feature-settings: "tnum"; padding: 0 6px; }
.note-window textview, .note-window textview text { background: transparent; background-image: none; }
.note-window .item-text { font-size: 11pt; font-weight: 500; }
.note-window .item-text text { border-radius: 7px; transition: background-color 120ms ease; }
.note-window .item-text.done { font-style: italic; }
.note-window .add-entry { font-size: 10.5pt; font-weight: 500; }
.note-window .item-row { border-radius: 8px; transition: background-color 120ms ease; }
.note-window button {
    background: transparent; background-image: none; border: none; box-shadow: none;
    min-height: 0; min-width: 0; padding: 3px 6px; border-radius: 7px;
    transition: background-color 120ms ease;
}
.note-window .due-chip { padding: 0 8px; margin: 0 2px; border-radius: 10px;
    font-size: 8.5pt; font-weight: 700; font-feature-settings: "tnum"; }
.note-window .grip { font-size: 9pt; }
.note-window scrolledwindow, .note-window viewport { background: transparent; border: none; }
.note-window scrollbar { background: transparent; border: none; }
.note-window scrollbar slider { min-width: 4px; min-height: 24px; border-radius: 2px; border: none; }
.note-window progressbar trough { min-height: 3px; border: none; border-radius: 2px; }
.note-window progressbar progress { min-height: 3px; border: none; border-radius: 2px; }
.note-window check, .note-window check:checked, .note-window check:hover,
.note-window check:active, .note-window check:checked:hover {
    min-width: 16px; min-height: 16px; margin: 0 2px; padding: 0;
    border-width: 2px; border-style: solid; border-radius: 50%;
    background-image: none; box-shadow: none; -gtk-icon-source: none;
    transition: background-color 120ms ease, border-color 120ms ease;
}
.pop-section { font-size: 8pt; font-weight: 700; letter-spacing: 0.8px; }
.note-window .swatch { min-width: 22px; min-height: 22px; padding: 0; border-radius: 50%;
    border: 2px solid rgba(128,128,128,0.55); }
.note-window .swatch.selected { border-color: rgba(255,255,255,0.95); box-shadow: 0 0 0 1px rgba(0,0,0,0.6); }
.note-window .swatch-custom {
    background-image: linear-gradient(135deg, #ff7a8a, #ffd36a 34%, #6ee7a8 67%, #7aa2ff); }
.danger label { color: #ff6b6b; }
""")

NOTE_CSS = string.Template("""
window${s} { background-color: ${bg_a}; background-image: none;
    border: 1px solid ${edge}; border-radius: ${radius}px; }
${s} label, ${s} entry { color: ${fg}; }
${s} button, ${s} button label, ${s} button image { color: ${muted}; }
${s} button:hover, ${s} button:hover label, ${s} button:hover image
    { color: ${fg}; background-color: ${fg12}; }
${s} .muted, ${s} .muted label { color: ${muted}; }
${s} .grip, ${s} .grip image { color: ${dim}; }
${s} entry placeholder { color: ${dim}; }
${s} entry:focus { background-color: ${fg09}; }
${s} entry selection { background-color: ${ac45}; color: ${fg}; }
${s} .item-row:hover { background-color: ${fg06}; }
${s} textview text { color: ${fg}; caret-color: ${fg}; }
${s} textview text selection { background-color: ${ac45}; color: ${fg}; }
${s} .item-text:focus text { background-color: ${fg09}; }
${s} .item-text.done text { color: ${dim}; }
${s} check { border-color: ${dim}; background-color: transparent; }
${s} check:hover { border-color: ${ac}; }
${s} check:checked, ${s} check:checked:hover { background-color: ${ac}; border-color: ${ac}; }
${s} progressbar trough { background-color: ${fg12}; }
${s} progressbar progress { background-color: ${ac}; }
${s} scrollbar slider { background-color: ${dim}; }
${s} .due-chip { border: 1px solid ${dim}; background-color: transparent; }
${s} .due-chip, ${s} .due-chip label { color: ${muted}; }
${s} .due-later { border-color: ${dim}; }
${s} .due-soon, ${s} .due-soon label { color: ${ac}; }
${s} .due-soon { border-color: ${ac}; }
${s} .due-today, ${s} .due-today label { color: ${warn}; }
${s} .due-today { border-color: ${warn}; background-color: ${warn14}; }
${s} .due-overdue, ${s} .due-overdue label { color: ${danger}; }
${s} .due-overdue { border-color: ${danger}; background-color: ${danger14}; }
${s} .due-done, ${s} .due-done label { color: ${dim}; }

/* floating panels (settings, task editor) carry the note's classes, so the
   rules above apply to them too; they only need a solid card and controls */
window${s}.panel { background-color: ${popbg}; background-image: none;
    border: 1px solid ${edge}; border-radius: 12px; }
${s} .pop-section { color: ${muted}; }
${s} separator { background-color: ${fg12}; min-height: 1px; }
${s} .pop-btn { background-color: ${fg09}; border-radius: 8px; padding: 5px 10px; }
${s} .pop-btn, ${s} .pop-btn label, ${s} .pop-btn:hover label { color: ${fg}; }
${s} .pop-btn:hover { background-color: ${fg12}; }
${s} .pop-primary, ${s} .pop-primary:hover { background-color: ${ac}; }
${s} .pop-primary, ${s} .pop-primary label, ${s} .pop-primary:hover label
    { color: ${onac}; font-weight: 700; }
${s} modelbutton { color: ${fg}; border-radius: 8px; padding: 6px 10px; min-height: 0; }
${s} modelbutton:hover { background-color: ${fg12}; }
${s} spinbutton { background-color: ${fg09}; border: none; border-radius: 8px; box-shadow: none; }
${s} spinbutton, ${s} spinbutton text { color: ${fg}; }
${s} spinbutton button { color: ${muted}; border-radius: 6px; }
${s} scale trough { background-color: ${fg12}; min-height: 4px; border: none; border-radius: 2px; }
${s} scale highlight { background-color: ${ac}; border: none; border-radius: 2px; }
${s} scale slider { background-color: ${fg}; background-image: none; border: none; box-shadow: none;
    min-width: 14px; min-height: 14px; border-radius: 50%; margin: -5px; }
${s} calendar { color: ${fg}; background-color: transparent; border: 1px solid ${edge};
    border-radius: 8px; padding: 2px; }
${s} calendar.header { color: ${muted}; border: none; background-color: transparent; }
${s} calendar.button, ${s} calendar.highlight { color: ${muted}; }
${s} calendar.button:hover { color: ${fg}; }
${s} calendar:selected { background-color: ${ac}; color: ${onac}; border-radius: 6px; }
${s} calendar:indeterminate { color: ${dim}; }
${extra}
""")


def rel_luminance(h):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in hex_rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(h1, h2):
    a, b = sorted((rel_luminance(h1), rel_luminance(h2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


MIN_ALPHA = 0.05          # lowest card opacity the slider offers
READABLE_CONTRAST = 4.5   # WCAG AA for body text: the floor "Keep text readable" enforces


def legible_alpha(fg, bg, backdrop, want, target=READABLE_CONTRAST):
    """Lowest tint opacity >= want at which fg text still reads on tint-over-backdrop."""
    a = want
    while a < 1.0 and contrast(fg, mix(bg, backdrop, a)) < target:
        a += 0.02
    return min(a, 1.0)


def effective_alpha(n, blurred, backdrop):
    """Opacity the card is drawn with: the user's choice, raised only if they asked for readable text."""
    k = note_tokens(n)
    if not n.get("readable", True):
        return k["alpha"]
    if not blurred:  # no blurred backdrop: a see-through card would be unreadable
        return max(k["alpha"], 0.9)
    if backdrop:  # do not let a bright wallpaper wash the text out
        return legible_alpha(k["fg"], k["bg"], backdrop, k["alpha"])
    return k["alpha"]


def note_css(n, cls, blurred=True, backdrop=None):
    k = note_tokens(n)
    alpha = effective_alpha(n, blurred, backdrop)
    # muted/dim text is mixed against the colour the card really shows
    card = mix(k["bg"], backdrop, alpha) if (blurred and backdrop) else k["bg"]
    k["muted"], k["dim"] = mix(k["fg"], card, 0.72), mix(k["fg"], card, 0.56)
    popbg = mix(k["fg"], k["bg"], 0.07)  # solid popover card: theme colour, nudged toward text
    onac = "#10121c" if rel_luminance(k["ac"]) > 0.35 else "#ffffff"  # text on an accent fill
    return NOTE_CSS.substitute(
        s=".note-window." + cls, radius=RADIUS,
        bg_a=rgba_css(k["bg"], alpha), edge=rgba_css(k["fg"], .16),
        fg=k["fg"], muted=k["muted"], dim=k["dim"], ac=k["ac"],
        warn=k["warn"], danger=k["danger"], popbg=popbg, onac=onac,
        fg06=rgba_css(k["fg"], .07), fg09=rgba_css(k["fg"], .10), fg12=rgba_css(k["fg"], .14),
        ac45=rgba_css(k["ac"], .45), warn14=rgba_css(k["warn"], .14),
        danger14=rgba_css(k["danger"], .14),
        extra=(".note-window.%s label { text-shadow: 0 1px 2px rgba(0,0,0,0.55); }" % cls)
        if k["shadow"] else "",
    )


def build_base_css():
    out = [BASE_CSS.substitute(font=FONT)]
    for tid, t in THEMES.items():
        out.append(".note-window .sw-%s, .note-window .sw-%s:hover { background-image:"
                   " linear-gradient(135deg, %s 50%%, %s 50%%); }" % (tid, tid, t["bg"], t["accent"]))
    for name, c in TASK_COLORS.items():
        # per-task colour beats the note's accent (higher specificity, incl. hover)
        sel = ".note-window .item-row check.tc-" + name
        out.append("%s, %s:hover { border-color: %s; }" % (sel, sel, c))
        out.append("%s:checked, %s:checked:hover { background-color: %s; border-color: %s; }"
                   % (sel, sel, c, c))
        out.append(".note-window .swatch.tcs-%s, .note-window.note-window .swatch.tcs-%s:hover"
                   " { background-color: %s; }" % (name, name, c))
    return "\n".join(out).encode()


# --------------------------------------------------------------------------- dates
WEEKDAYS = {}
for _i, _names in enumerate([("mon", "monday"), ("tue", "tues", "tuesday"), ("wed", "wednesday"),
                             ("thu", "thur", "thurs", "thursday"), ("fri", "friday"),
                             ("sat", "saturday"), ("sun", "sunday")]):
    for _n in _names:
        WEEKDAYS[_n] = _i


# fixed English names: strftime would follow the system locale
DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def due_moment(item):
    """Datetime a deadline fires at; date-only deadlines fire at 09:00."""
    try:
        day = dt.date.fromisoformat(item.get("due") or "")
    except ValueError:
        return None
    try:
        t = dt.time.fromisoformat(item["time"]) if item.get("time") else dt.time(DEFAULT_REMINDER_HOUR)
    except ValueError:
        t = dt.time(DEFAULT_REMINDER_HOUR)
    return dt.datetime.combine(day, t)


def due_info(item, now):
    """(label, state) for the deadline chip, or None when the task has no date."""
    try:
        day = dt.date.fromisoformat(item.get("due") or "")
    except ValueError:
        return None
    tm = item.get("time") or ""
    delta = (day - now.date()).days
    if item.get("done"):
        state = "done"
    elif delta < 0:
        state = "overdue"
    elif delta == 0:
        m = dt.datetime.combine(day, dt.time.fromisoformat(tm)) if tm else None
        state = "overdue" if (m and m < now) else "today"
    elif delta <= 2:
        state = "soon"
    else:
        state = "later"
    finished = item.get("done")
    if delta < 0 and not finished:
        label = "%dd overdue" % -delta
    elif delta == 0:
        label = "Today"
    elif delta == 1:
        label = "Tomorrow"
    elif 1 < delta < 7:
        label = DAY_NAMES[day.weekday()]
    else:  # far away, or already done: show the real date
        label = "%d %s" % (day.day, MONTH_NAMES[day.month - 1])
        if day.year != now.year:
            label += " %d" % day.year
    if tm and (delta >= 0 or finished):
        label += " " + tm
    return label, state


def parse_quick(text, today):
    """Pull a trailing date/time out of a new task: 'call mum friday 18:00'."""
    rest, due, tm = text.strip(), None, None
    for _ in range(3):
        m = re.search(r"\s+(\d{1,2}):(\d{2})$", rest)
        if m and tm is None and int(m.group(1)) < 24 and int(m.group(2)) < 60:
            tm, rest = "%02d:%s" % (int(m.group(1)), m.group(2)), rest[:m.start()]
            continue
        m = re.search(r"\s+in\s+(\d+)\s*(d|day|days|w|week|weeks)$", rest, re.I)
        if m and due is None:
            n = int(m.group(1)) * (7 if m.group(2).lower().startswith("w") else 1)
            due, rest = today + dt.timedelta(days=n), rest[:m.start()]
            continue
        m = re.search(r"\s+(\d{4}-\d{2}-\d{2})$", rest)
        if m and due is None:
            try:
                due, rest = dt.date.fromisoformat(m.group(1)), rest[:m.start()]
                continue
            except ValueError:
                pass
        m = re.search(r"\s+([A-Za-z]+)$", rest)
        if m and due is None:
            w = m.group(1).lower()
            if w == "today":
                due = today
            elif w in ("tomorrow", "tmrw"):
                due = today + dt.timedelta(days=1)
            elif w in WEEKDAYS:
                due = today + dt.timedelta(days=(WEEKDAYS[w] - today.weekday() - 1) % 7 + 1)
            if due is not None:
                rest = rest[:m.start()]
                continue
        break
    if not rest.strip():  # never swallow the whole task
        return text.strip(), None, None
    if tm and due is None:
        due = today
    return rest.strip(), due, tm


# --------------------------------------------------------------------------- model
def one_paragraph(text):
    """A task is a single paragraph: line breaks (e.g. from a paste) become spaces."""
    return re.sub(r"\s*[\r\n]+\s*", " ", text).strip()


def new_item(text="", **kw):
    it = {"text": text, "done": False, "due": None, "time": None, "color": None, "notified": False}
    it.update(kw)
    return it


def new_note(index=0):
    return {
        "id": uuid.uuid4().hex,
        "title": "To-do",
        "x": 80 + 40 * (index % 8),
        "y": 80 + 40 * (index % 8),
        "w": 340,
        "h": 400,
        "theme": "midnight",
        "color": "#10121c",
        "accent": None,
        "alpha": THEMES["midnight"]["alpha"],
        "readable": True,
        "items": [new_item()],
    }


MIN_NOTES = 1  # at least this many notes always stay on the desktop


def may_delete_note(count):
    """A note can be deleted only while another one remains."""
    return count > MIN_NOTES


class Store:
    def __init__(self, path):
        self.path = path
        self.notes = []
        self._timer = 0
        self.migrated = False
        self.load()

    def load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            self.notes = data.get("notes", [])
            version = data.get("version", 1)
        except FileNotFoundError:
            self.notes, version = [], DATA_VERSION
        except (json.JSONDecodeError, OSError) as e:
            backup = self.path + ".corrupt"
            try:
                os.replace(self.path, backup)
            except OSError:
                pass
            print(f"notes file unreadable ({e}); moved to {backup}", file=sys.stderr)
            self.notes, version = [], DATA_VERSION
        for n in self.notes:  # migrate notes saved by older versions
            if "theme" not in n:
                n["theme"] = "midnight" if n.get("color", "#1e1e2e") == "#1e1e2e" else "custom"
            if n["theme"] not in THEMES and n["theme"] != "custom":
                n["theme"] = "midnight"
            n.setdefault("color", "#10121c")
            n.setdefault("accent", None)
            n.setdefault("readable", True)
            n.setdefault("alpha", THEMES.get(n["theme"], THEMES["midnight"])["alpha"])
            n["items"] = [dict(new_item(), **i) for i in n.get("items", [])]
            if version < DATA_VERSION:  # v3: frosted glass, opacity means "tint" now
                n["alpha"] = THEMES.get(n["theme"], THEMES["midnight"])["alpha"]
                self.migrated = True

    def save_soon(self):
        if self._timer:
            GLib.source_remove(self._timer)
        self._timer = GLib.timeout_add(400, self._write)

    def _write(self):
        self._timer = 0
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.path), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"version": DATA_VERSION, "notes": self.notes}, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)
        return False

    def flush(self):
        if self._timer:
            GLib.source_remove(self._timer)
            self._write()


# --------------------------------------------------------------------------- UI

def icon_widget(names, fallback):
    """Theme icon if the icon theme has one, else a plain text glyph."""
    theme = Gtk.IconTheme.get_default()
    for n in names:
        if theme.has_icon(n):
            return Gtk.Image.new_from_icon_name(n, Gtk.IconSize.MENU)
    return Gtk.Label(label=fallback)


def icon_button(names, fallback, tooltip):
    b = Gtk.Button()
    b.add(icon_widget(names, fallback))
    b.set_tooltip_text(tooltip)
    b.set_can_focus(False)
    return b


def section_label(text):
    lab = Gtk.Label(label=text, xalign=0)
    lab.get_style_context().add_class("pop-section")
    return lab


class Panel(Gtk.Window):
    """Borderless floating panel anchored to a button.

    GTK3 popovers are clipped to the window that hosts them, and a note is
    small, so settings and the task editor live in a window of their own.
    It carries the note's CSS classes and so inherits the note's theme.
    """

    def __init__(self, note_win):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.note_win = note_win
        self._anchor = None
        self._closed_at = 0
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        # A child of the note, not keep_above: "always on top" on one window of
        # the app makes the window manager lift the notes (same group) with it.
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_transient_for(note_win)
        self.set_destroy_with_parent(True)
        visual = self.get_screen().get_rgba_visual()
        if visual is not None:
            self.set_visual(visual)
        ctx = self.get_style_context()
        for c in ("note-window", note_win._cls, "panel"):
            ctx.add_class(c)
        self.connect("focus-out-event", lambda *_: (self.hide(), False)[1])
        self.connect("key-press-event", self._on_key)
        self.connect("hide", self._on_hide)

    def _on_hide(self, *_):
        self._closed_at = GLib.get_monotonic_time()
        self.note_win.set_keep_below(True)  # make sure the note stays on the desktop layer

    def _on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.hide()
            return True
        return False

    def popdown(self):
        self.hide()

    def toggle(self, anchor, before_show=None):
        if self.get_visible():
            self.hide()
            return
        # clicking the anchor while open first unfocuses (hides) the panel;
        # do not reopen it on that same click
        if anchor is self._anchor and GLib.get_monotonic_time() - self._closed_at < 250000:
            return
        self._anchor = anchor
        if before_show:
            before_show()
        self.show_at(anchor)

    def show_at(self, anchor):
        child = self.get_child()
        child.show_all()
        nat = child.get_preferred_size()[1]
        pw, ph = nat.width + 2, nat.height + 2
        nx, ny = anchor.translate_coordinates(self.note_win, 0, 0) or (0, 0)
        ox, oy = self.note_win._pos
        aw, ah = anchor.get_allocated_width(), anchor.get_allocated_height()
        x, y = int(ox + nx + aw - pw), int(oy + ny + ah + 6)  # right-aligned, below the anchor
        mon = self.get_display().get_monitor_at_point(int(ox + nx), int(oy + ny))
        if mon is not None:
            area = mon.get_workarea()
            if y + ph > area.y + area.height - 8:  # no room below: open above
                y = int(oy + ny - ph - 6)
            x = max(area.x + 8, min(x, area.x + area.width - pw - 8))
            y = max(area.y + 8, min(y, area.y + area.height - ph - 8))
        self.move(x, y)
        self.present_with_time(Gtk.get_current_event_time())


class ItemRow(Gtk.EventBox):
    def __init__(self, win, item):
        super().__init__()
        self.win, self.item = win, item
        self._pop = None
        self._tc = None
        self.get_style_context().add_class("item-row")
        box = Gtk.Box(spacing=2)
        self.add(box)

        # The check box and the buttons sit at the top of the row, next to the first line of the text,
        # however many lines the text wraps onto.
        self.check = Gtk.CheckButton()
        self.check.set_valign(Gtk.Align.START)
        self.check.set_margin_top(6)
        self.check.set_active(item["done"])

        # A wrapping TextView instead of a one-line Entry: the task takes as many lines as it needs,
        # and re-wraps when the note is resized.
        self.text = Gtk.TextView(hexpand=True)
        self.text.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.text.set_accepts_tab(False)  # Tab moves to the next control
        self.text.set_left_margin(6)
        self.text.set_right_margin(6)
        self.text.set_top_margin(4)
        self.text.set_bottom_margin(4)
        self.text.get_style_context().add_class("item-text")
        self.buf = self.text.get_buffer()
        self.buf.set_text(item["text"])
        self._strike = self.buf.create_tag("strike", strikethrough=True)

        self.chip = Gtk.Button()
        self.chip.get_style_context().add_class("due-chip")
        self.chip.set_valign(Gtk.Align.START)
        self.chip.set_margin_top(4)
        self.chip.set_can_focus(False)
        self.chip.set_no_show_all(True)
        self.chip.set_tooltip_text("Change deadline")
        self.more = icon_button(["view-more-symbolic", "open-menu-symbolic"], "⋯",
                                "Deadline, colour, delete")
        self.rm = icon_button(["window-close-symbolic"], "×", "Delete task")
        for b in (self.more, self.rm):
            b.set_valign(Gtk.Align.START)
            b.set_margin_top(2)

        box.pack_start(self.check, False, False, 2)
        box.pack_start(self.text, True, True, 0)
        box.pack_start(self.chip, False, False, 0)
        box.pack_start(self.more, False, False, 0)
        box.pack_start(self.rm, False, False, 0)

        self._apply_done()
        self._apply_color()
        self.refresh_due(dt.datetime.now())
        self.check.connect("toggled", self._on_toggle)
        self.buf.connect("changed", self._on_changed)
        self.text.connect("key-press-event", self._on_key)
        self.rm.connect("clicked", lambda *_: win.remove_row(self))
        self.more.connect("clicked", self._open_menu)
        self.chip.connect("clicked", self._open_menu)

    def get_text(self):
        return self.buf.get_text(self.buf.get_start_iter(), self.buf.get_end_iter(), False)

    def focus(self, at_end=True):
        self.text.grab_focus()
        self.buf.place_cursor(self.buf.get_end_iter() if at_end else self.buf.get_start_iter())

    # ---- state -> look
    def _apply_done(self):
        ctx = self.text.get_style_context()
        start, end = self.buf.get_bounds()
        self.buf.remove_tag(self._strike, start, end)
        if self.item["done"]:
            ctx.add_class("done")
            self.buf.apply_tag(self._strike, start, end)
        else:
            ctx.remove_class("done")

    def _apply_color(self):
        ctx = self.check.get_style_context()
        if self._tc:
            ctx.remove_class("tc-" + self._tc)
        self._tc = self.item.get("color") if self.item.get("color") in TASK_COLORS else None
        if self._tc:
            ctx.add_class("tc-" + self._tc)

    def refresh_due(self, now):
        info = due_info(self.item, now)
        ctx = self.chip.get_style_context()
        for s in ("later", "soon", "today", "overdue", "done"):
            ctx.remove_class("due-" + s)
        if info is None:
            self.chip.hide()
            return
        label, state = info
        self.chip.set_label(label)
        ctx.add_class("due-" + state)
        self.chip.show()

    def overdue(self, now):
        info = due_info(self.item, now)
        return bool(info and info[1] == "overdue")

    # ---- editing
    def _on_toggle(self, check):
        self.item["done"] = check.get_active()
        self._apply_done()
        self.refresh_due(dt.datetime.now())
        self.win.changed()

    def _on_changed(self, buf):
        text = self.get_text()
        if "\n" in text or "\r" in text:
            # a pasted line break: a task is one paragraph. Fix it after this signal, not inside it.
            GLib.idle_add(self._flatten)
            return
        self.item["text"] = text
        if self.item["done"]:
            self._apply_done()  # newly typed characters must be struck through too
        self.win.changed()

    def _flatten(self):
        self.buf.set_text(one_paragraph(self.get_text()))
        self.buf.place_cursor(self.buf.get_end_iter())
        return False

    def _cursor_on_edge_line(self, first):
        """True when the cursor is on the first (or last) displayed line of this task."""
        cursor = self.buf.get_iter_at_mark(self.buf.get_insert())
        edge = self.buf.get_start_iter() if first else self.buf.get_end_iter()
        return self.text.get_iter_location(cursor).y == self.text.get_iter_location(edge).y

    def _on_key(self, view, ev):
        key = ev.keyval
        if key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self.win.insert_after(self)  # Enter starts a new task; long text wraps by itself
            return True
        if key == Gdk.KEY_BackSpace and self.buf.get_char_count() == 0:
            self.win.remove_row(self, focus_prev=True)
            return True
        # Up/Down move inside a wrapped task first, and to the neighbouring task from its edge lines
        if key == Gdk.KEY_Up and self._cursor_on_edge_line(first=True):
            self.win.focus_neighbor(self, -1)
            return True
        if key == Gdk.KEY_Down and self._cursor_on_edge_line(first=False):
            self.win.focus_neighbor(self, +1)
            return True
        return False

    def set_due(self, day, tm=None):
        self.item["due"] = day.isoformat() if day else None
        self.item["time"] = tm if day else None
        self.item["notified"] = False
        self.refresh_due(dt.datetime.now())
        self.win.changed()

    def set_color(self, name):
        self.item["color"] = name
        self._apply_color()
        self.win.changed()

    # ---- popover: deadline, colour, delete
    def _open_menu(self, *_):
        if self._pop is None:
            self._pop = self._build_pop()
        self._pop.toggle(self.more, self._sync_pop)

    def close(self):
        if self._pop is not None:
            self._pop.destroy()
            self._pop = None

    def _build_pop(self):
        pop = Panel(self.win)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_border_width(12)

        box.pack_start(section_label("DEADLINE"), False, False, 0)
        quick = Gtk.Box(spacing=4, homogeneous=True)
        today = dt.date.today
        for text, fn in (
            ("Today", lambda: self._quick(today())),
            ("Tomorrow", lambda: self._quick(today() + dt.timedelta(days=1))),
            ("Next week", lambda: self._quick(today() + dt.timedelta(days=7))),
            ("None", lambda: self._quick(None)),
        ):
            b = Gtk.Button(label=text)
            b.get_style_context().add_class("pop-btn")
            b.connect("clicked", lambda _b, f=fn: f())
            quick.pack_start(b, True, True, 0)
        box.pack_start(quick, False, False, 0)

        self.cal = Gtk.Calendar()
        self.cal.connect("day-selected-double-click", lambda *_: self._apply_calendar())
        box.pack_start(self.cal, False, False, 0)

        trow = Gtk.Box(spacing=6)
        self.time_check = Gtk.CheckButton(label="Time")
        self.hour = Gtk.SpinButton.new_with_range(0, 23, 1)
        self.minute = Gtk.SpinButton.new_with_range(0, 59, 5)
        for sp in (self.hour, self.minute):
            sp.set_wrap(True)
            sp.set_orientation(Gtk.Orientation.VERTICAL)
            sp.connect("output", lambda s: (s.set_text("%02d" % s.get_value_as_int()), True)[1])
        trow.pack_start(self.time_check, False, False, 0)
        trow.pack_start(self.hour, False, False, 0)
        trow.pack_start(Gtk.Label(label=":"), False, False, 0)
        trow.pack_start(self.minute, False, False, 0)
        set_btn = Gtk.Button(label="Set deadline")
        set_btn.get_style_context().add_class("pop-btn")
        set_btn.get_style_context().add_class("pop-primary")
        set_btn.connect("clicked", lambda *_: self._apply_calendar())
        trow.pack_end(set_btn, False, False, 0)
        box.pack_start(trow, False, False, 0)

        box.pack_start(section_label("COLOUR"), False, False, 4)
        colors = Gtk.Box(spacing=6)
        self._color_btns = {}
        for name in [None] + list(TASK_COLORS):
            b = Gtk.Button()
            b.set_can_focus(False)
            ctx = b.get_style_context()
            ctx.add_class("swatch")
            if name:
                ctx.add_class("tcs-" + name)
            b.set_tooltip_text(name.capitalize() if name else "No colour")
            b.connect("clicked", lambda _b, n=name: (self.set_color(n), self._sync_pop(), pop.popdown()))
            colors.pack_start(b, False, False, 0)
            self._color_btns[name] = b
        box.pack_start(colors, False, False, 0)

        box.pack_start(Gtk.Separator(), False, False, 4)
        rm = Gtk.ModelButton(text="Delete task")
        # remove after the click is handled: this destroys the very panel being clicked
        rm.connect("clicked", lambda *_: (pop.popdown(), GLib.idle_add(self.win.remove_row, self)))
        box.pack_start(rm, False, False, 0)

        box.show_all()
        pop.add(box)
        return pop

    def _sync_pop(self):
        m = due_moment(self.item) if self.item.get("due") else None
        day = m.date() if m else dt.date.today()
        self.cal.select_month(day.month - 1, day.year)
        self.cal.select_day(day.day)
        has_time = bool(self.item.get("time"))
        t = m.time() if (m and has_time) else dt.time(DEFAULT_REMINDER_HOUR)
        self.time_check.set_active(has_time)
        self.hour.set_value(t.hour)
        self.minute.set_value(t.minute)
        for name, b in self._color_btns.items():
            sc = b.get_style_context()
            if name == self.item.get("color"):
                sc.add_class("selected")
            else:
                sc.remove_class("selected")

    def _quick(self, day):
        self._pop.popdown()
        self.set_due(day, self.item.get("time"))

    def _apply_calendar(self):
        y, m0, d = self.cal.get_date()
        tm = None
        if self.time_check.get_active():
            tm = "%02d:%02d" % (self.hour.get_value_as_int(), self.minute.get_value_as_int())
        self._pop.popdown()
        self.set_due(dt.date(y, m0 + 1, d), tm)


class NoteWindow(Gtk.Window):
    def __init__(self, app, note):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.app, self.note = app, note
        self.rows = []
        self._delete_armed = False
        self._geom_timer = 0
        self._pos = (note["x"], note["y"])  # root position, for the blurred backdrop
        self._tick_id = 0                   # frame-clock callback while the note moves
        self._still_frames = 0
        self._theme_at = 0                  # when the CSS was last regenerated
        self._cls = "n-" + note["id"]
        if note.get("theme") not in THEMES and note.get("theme") != "custom":
            note["theme"] = "midnight"

        self.set_decorated(False)
        self.set_title(note["title"] or "To-do")
        self.set_default_size(note["w"], note["h"])
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_below(True)
        self.stick()
        self.set_resizable(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        visual = self.get_screen().get_rgba_visual()
        if visual is not None:
            self.set_visual(visual)
        # NB: do not set_app_paintable(True): GTK then skips drawing the CSS
        # background and the card would be fully transparent.
        ctx = self.get_style_context()
        ctx.add_class("note-window")
        ctx.add_class(self._cls)
        # one screen-level provider per note: it styles the window *and* its
        # children (a widget-level provider would not reach them)
        self._prov = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self._prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self._build()
        self._apply_theme()
        for item in note["items"]:
            self._add_row(item)
        self.refresh_stats()
        self.move(note["x"], note["y"])
        self.connect("configure-event", self._on_configure)
        self.connect("window-state-event", self._on_state)
        self.connect("draw", self._on_draw)  # runs before GTK paints the tint + content
        self.connect("delete-event", lambda *_: True)  # Alt+F4 must not kill a note
        self.show_all()
        self.set_keep_below(True)

    def cleanup(self):
        Gtk.StyleContext.remove_provider_for_screen(Gdk.Screen.get_default(), self._prov)
        self._popover.destroy()
        for r in self.rows:
            r.close()

    # ---- layout
    def _build(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.set_border_width(14)
        self.add(root)

        header = Gtk.Box(spacing=2)
        handle = Gtk.EventBox()
        grip_icon = icon_widget(["view-grid-symbolic", "list-drag-handle-symbolic"], "⠿")
        grip_icon.get_style_context().add_class("grip")
        handle.add(grip_icon)
        handle.set_tooltip_text("Drag to move")
        handle.set_valign(Gtk.Align.START)
        handle.set_margin_top(7)
        self._make_drag_area(handle)

        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.title = Gtk.Entry(text=self.note["title"], hexpand=True, has_frame=False)
        self.title.get_style_context().add_class("note-title")
        self.title.set_placeholder_text("Untitled")
        self.title.connect("changed", self._on_title)
        counter_box = Gtk.EventBox()
        self.counter = Gtk.Label(xalign=0)
        self.counter.get_style_context().add_class("counter")
        self.counter.get_style_context().add_class("muted")
        counter_box.add(self.counter)
        self._make_drag_area(counter_box)
        titles.pack_start(self.title, False, False, 0)
        titles.pack_start(counter_box, False, False, 0)

        add_btn = icon_button(["list-add-symbolic"], "＋", "New note")
        add_btn.set_valign(Gtk.Align.START)
        add_btn.set_margin_top(4)
        add_btn.connect("clicked", lambda *_: self.app.add_note())

        menu_btn = icon_button(["view-more-symbolic", "open-menu-symbolic"], "⋯", "Note settings")
        menu_btn.set_valign(Gtk.Align.START)
        menu_btn.set_margin_top(4)
        self._build_popover()
        menu_btn.connect("clicked", lambda *_: self._popover.toggle(menu_btn, self._sync_settings))

        header.pack_start(handle, False, False, 2)
        header.pack_start(titles, True, True, 0)
        header.pack_start(add_btn, False, False, 0)
        header.pack_start(menu_btn, False, False, 0)
        root.pack_start(header, False, False, 0)

        self.progress = Gtk.ProgressBar()
        for side in ("top", "bottom"):
            getattr(self.progress, "set_margin_" + side)(8)
        self.progress.set_margin_start(6)
        self.progress.set_margin_end(6)
        root.pack_start(self.progress, False, False, 0)

        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_shadow_type(Gtk.ShadowType.NONE)
        sw.set_overlay_scrolling(True)
        sw.add(self.list_box)
        # moving the keyboard focus to a task scrolls it into view
        self.list_box.set_focus_vadjustment(sw.get_vadjustment())
        root.pack_start(sw, True, True, 0)

        footer = Gtk.Box(spacing=0)
        footer.set_margin_top(6)
        self.add_entry = Gtk.Entry(hexpand=True, has_frame=False)
        self.add_entry.set_placeholder_text("＋  Add a task")
        self.add_entry.get_style_context().add_class("add-entry")
        self.add_entry.connect("activate", self._on_add_entry)
        grip = Gtk.EventBox()
        grip.add(Gtk.Label(label="◢"))
        grip.get_child().get_style_context().add_class("grip")
        grip.set_tooltip_text("Drag to resize")
        grip.set_valign(Gtk.Align.END)
        grip.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        grip.connect("button-press-event", self._start_resize)
        footer.pack_start(self.add_entry, True, True, 0)
        footer.pack_end(grip, False, False, 2)
        root.pack_start(footer, False, False, 0)

    def _make_drag_area(self, widget):
        widget.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        widget.connect("button-press-event", self._start_move)

    def _build_popover(self):
        pop = Panel(self)
        self._popover = pop
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_border_width(12)

        box.pack_start(section_label("THEME"), False, False, 0)
        sw_row = Gtk.Box(spacing=6)
        self._swatches = {}
        for tid, t in THEMES.items():
            b = Gtk.Button()
            ctx = b.get_style_context()
            ctx.add_class("swatch")
            ctx.add_class("sw-" + tid)
            b.set_tooltip_text(t["name"])
            b.set_can_focus(False)
            b.connect("clicked", self._on_theme, tid)
            sw_row.pack_start(b, False, False, 0)
            self._swatches[tid] = b
        custom = Gtk.Button()
        custom.get_style_context().add_class("swatch")
        custom.get_style_context().add_class("swatch-custom")
        custom.set_tooltip_text("Custom background…")
        custom.set_can_focus(False)
        custom.connect("clicked", lambda *_: self._pick_color("Background colour", "color", True))
        sw_row.pack_start(custom, False, False, 0)
        self._swatches["custom"] = custom
        box.pack_start(sw_row, False, False, 0)

        acc = Gtk.ModelButton(text="Custom accent colour…")
        acc.connect("clicked", lambda *_: self._pick_color("Accent colour", "accent", False))
        box.pack_start(acc, False, False, 0)

        box.pack_start(section_label("CARD OPACITY"), False, False, 4)
        op_row = Gtk.Box(spacing=8)
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, MIN_ALPHA, 1.0, 0.01)
        self.scale.set_draw_value(False)
        self.scale.set_value(self.note["alpha"])
        self.scale.set_size_request(170, -1)
        self.scale_label = Gtk.Label(label="%d%%" % round(self.note["alpha"] * 100))
        self.scale_label.set_width_chars(4)
        self.scale.connect("value-changed", self._on_alpha)
        op_row.pack_start(self.scale, True, True, 0)
        op_row.pack_start(self.scale_label, False, False, 0)
        box.pack_start(op_row, False, False, 0)

        self.readable_check = Gtk.CheckButton(label="Keep text readable")
        self.readable_check.set_active(self.note.get("readable", True))
        self.readable_check.set_tooltip_text(
            "Raises the opacity only where the wallpaper behind the note is too bright or busy for the text")
        self.readable_check.connect("toggled", self._on_readable)
        box.pack_start(self.readable_check, False, False, 0)
        self.floor_label = Gtk.Label(xalign=0)
        self.floor_label.set_line_wrap(True)
        self.floor_label.set_max_width_chars(34)
        self.floor_label.get_style_context().add_class("pop-section")
        self.floor_label.set_no_show_all(True)
        box.pack_start(self.floor_label, False, False, 0)

        box.pack_start(Gtk.Separator(), False, False, 4)

        sort_btn = Gtk.ModelButton(text="Sort by deadline")
        sort_btn.connect("clicked", lambda *_: (pop.popdown(), self.sort_by_deadline()))
        box.pack_start(sort_btn, False, False, 0)

        clear = Gtk.ModelButton(text="Delete completed tasks")
        clear.connect("clicked", lambda *_: self.clear_done())
        box.pack_start(clear, False, False, 0)

        quit_btn = Gtk.ModelButton(text="Quit widget (keeps all notes)")
        quit_btn.connect("clicked", lambda *_: self.app.quit_app())
        box.pack_start(quit_btn, False, False, 0)

        self.delete_btn = Gtk.ModelButton(text="Delete this note")
        self.delete_btn.connect("clicked", self._on_delete)
        pop.connect("hide", self._disarm_delete)
        box.pack_start(self.delete_btn, False, False, 0)

        box.show_all()
        pop.add(box)
        return pop

    # ---- items
    def _add_row(self, item, index=None):
        row = ItemRow(self, item)
        self.list_box.pack_start(row, False, False, 0)
        if index is not None:
            self.list_box.reorder_child(row, index)
            self.rows.insert(index, row)
        else:
            self.rows.append(row)
        row.show_all()
        return row

    def rebuild_rows(self):
        for r in self.rows:
            r.close()
            self.list_box.remove(r)
        self.rows = []
        for item in self.note["items"]:
            self._add_row(item)
        self.refresh_stats()

    def sort_by_deadline(self):
        def key(i):
            m = due_moment(i)
            return (bool(i["done"]), m is None, m or dt.datetime.max)
        self.note["items"].sort(key=key)  # stable: undated keep their order
        self.rebuild_rows()
        self.app.store.save_soon()

    def insert_after(self, row):
        i = self.rows.index(row) + 1
        item = new_item()
        self.note["items"].insert(i, item)
        new = self._add_row(item, i)
        new.focus()
        self.changed()

    def remove_row(self, row, focus_prev=False):
        i = self.rows.index(row)
        self.rows.pop(i)
        self.note["items"].remove(row.item)
        row.close()
        self.list_box.remove(row)
        if focus_prev and self.rows:
            self.rows[max(i - 1, 0)].focus()
        self.changed()

    def focus_neighbor(self, row, step):
        i = self.rows.index(row) + step
        if 0 <= i < len(self.rows):
            # coming from below, land on the last line; from above, on the first
            self.rows[i].focus(at_end=step < 0)
        elif i >= len(self.rows):
            self.add_entry.grab_focus()

    def clear_done(self):
        for row in [r for r in self.rows if r.item["done"]]:
            self.remove_row(row)

    def _on_add_entry(self, entry):
        text = entry.get_text().strip()
        if not text:
            return
        text, day, tm = parse_quick(text, dt.date.today())
        item = new_item(text, due=day.isoformat() if day else None, time=tm)
        self.note["items"].append(item)
        self._add_row(item)
        entry.set_text("")
        self.changed()

    def refresh_stats(self):
        now = dt.datetime.now()
        real = [r for r in self.rows if r.item["text"].strip()]
        done = sum(1 for r in real if r.item["done"])
        late = sum(1 for r in real if r.overdue(now))
        if not real:
            text = "No tasks yet"
        elif done == len(real):
            text = "All %d done" % done
        else:
            text = "%d of %d done" % (done, len(real))
        if late:
            text += " · %d overdue" % late
        self.counter.set_text(text)
        self.progress.set_fraction(done / len(real) if real else 0.0)

    def deadline_check(self, now):
        """Called every 30 s: fire reminders, refresh chips after midnight."""
        dirty = False
        for it in self.note["items"]:
            if it.get("due") and not it["done"] and not it.get("notified"):
                m = due_moment(it)
                if m and now >= m:
                    it["notified"] = True
                    dirty = True
                    if now - m < dt.timedelta(hours=24):  # do not replay old backlog
                        when = it["time"] if it.get("time") else "today"
                        self.app.notify(self.note["title"] or "To-do",
                                        "%s  (due %s)" % (it["text"], when))
        for r in self.rows:
            r.refresh_due(now)
        self.refresh_stats()
        if dirty:
            self.app.store.save_soon()

    # ---- appearance
    def _apply_theme(self):
        self._theme_at = GLib.get_monotonic_time()
        bd = self.app.backdrop
        under = self._backdrop_color() if bd.available else None
        self._prov.load_from_data(note_css(self.note, self._cls, bd.available, under).encode())
        # tell the user when the readability floor is overriding their opacity here
        shown = effective_alpha(self.note, bd.available, under)
        if shown > self.note["alpha"] + 0.005:
            self.floor_label.set_text("Shown at %d%% here so the text stays readable" % round(shown * 100))
            self.floor_label.show()
        else:
            self.floor_label.hide()
        for tid, b in self._swatches.items():
            sc = b.get_style_context()
            if tid == self.note["theme"]:
                sc.add_class("selected")
            else:
                sc.remove_class("selected")

    def _on_theme(self, btn, tid):
        self.note["theme"] = tid
        self.note["accent"] = None
        self.note["alpha"] = THEMES[tid]["alpha"]
        self.scale.set_value(self.note["alpha"])  # fires _on_alpha -> re-applies
        self._apply_theme()
        self.changed()

    def _pick_color(self, title, key, makes_custom):
        self._popover.popdown()
        dlg = Gtk.ColorChooserDialog(title=title, transient_for=self)
        dlg.set_use_alpha(False)
        dlg.set_rgba(parse_hex(self.note.get(key) or note_tokens(self.note)["ac"]))

        def done(d, response):
            if response == Gtk.ResponseType.OK:
                self.note[key] = to_hex(d.get_rgba())
                if makes_custom:
                    self.note["theme"] = "custom"
                self._apply_theme()
                self.changed()
            d.destroy()

        dlg.connect("response", done)
        dlg.show()

    def _on_alpha(self, scale):
        self.note["alpha"] = round(scale.get_value(), 2)
        self.scale_label.set_text("%d%%" % round(self.note["alpha"] * 100))
        self._apply_theme()
        self.changed()

    def _on_readable(self, check):
        self.note["readable"] = check.get_active()
        self._apply_theme()
        self.changed()

    def _on_title(self, entry):
        self.note["title"] = entry.get_text()
        self.set_title(self.note["title"] or "To-do")
        self.changed()

    # ---- delete note (two-click confirm; the last note cannot be deleted)
    def _sync_settings(self):
        """Refresh the settings panel each time it opens."""
        allowed = may_delete_note(len(self.app.windows))
        self.delete_btn.set_sensitive(allowed)
        self.delete_btn.set_tooltip_text(None if allowed else "The last note cannot be deleted")

    def _on_delete(self, btn):
        if not may_delete_note(len(self.app.windows)):
            return
        if not self._delete_armed:
            self._delete_armed = True
            btn.set_property("text", "Click again to confirm")
            btn.get_style_context().add_class("danger")
            return
        self.app.remove_note(self)

    def _disarm_delete(self, *_):
        self._delete_armed = False
        self.delete_btn.set_property("text", "Delete this note")
        self.delete_btn.get_style_context().remove_class("danger")

    # ---- window mechanics
    def _start_move(self, widget, ev):
        if ev.button == 1:
            self.begin_move_drag(1, int(ev.x_root), int(ev.y_root), ev.time)
            self._follow_moves()
        return True

    def _follow_moves(self):
        """Track the window position on every frame while it is being dragged.

        The window manager moves the window itself and reports positions only now and then,
        so the glass would lag behind. Polling once per display frame keeps the blurred
        wallpaper exactly under the note; the tracking stops after 1.5 s without movement.
        """
        self._still_frames = 0
        if not self._tick_id:
            self._tick_id = self.add_tick_callback(self._on_tick)

    def _on_tick(self, widget, clock):
        window = self.get_window()
        if window is None:
            self._tick_id = 0
            return GLib.SOURCE_REMOVE
        origin = window.get_origin()
        pos = (origin[-2], origin[-1])
        if pos != self._pos:
            self._moved_to(pos)
            self._still_frames = 0
        else:
            self._still_frames += 1
            if self._still_frames > 90:
                self._tick_id = 0
                return GLib.SOURCE_REMOVE
        return GLib.SOURCE_CONTINUE

    def _moved_to(self, pos):
        self._pos = pos
        self.queue_draw()  # the glass must show the wallpaper behind the new spot
        # adapt the tint to what is behind the note while it moves, at most every 120 ms
        if GLib.get_monotonic_time() - self._theme_at > 120000:
            self._apply_theme()

    def _start_resize(self, widget, ev):
        if ev.button == 1:
            self.begin_resize_drag(
                Gdk.WindowEdge.SOUTH_EAST, 1, int(ev.x_root), int(ev.y_root), ev.time
            )
        return True

    def _on_draw(self, widget, cr):
        """Paint the blurred wallpaper slice that lies behind this note."""
        if not self.app.backdrop.available:
            return False
        x, y = self._pos
        w, h = self.get_allocated_width(), self.get_allocated_height()
        g = self._monitor_geometry(w, h)
        if g is None:
            return False
        surf = self.app.backdrop.surface(g.width, g.height)
        if surf is None:
            return False
        r = RADIUS
        cr.save()
        cr.new_sub_path()  # same rounded rectangle the CSS card uses
        cr.arc(w - r, r, r, -math.pi / 2, 0)
        cr.arc(w - r, h - r, r, 0, math.pi / 2)
        cr.arc(r, h - r, r, math.pi / 2, math.pi)
        cr.arc(r, r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()
        cr.clip()
        cr.set_source_surface(surf, g.x - x, g.y - y)
        cr.paint()
        cr.restore()
        return False

    def _monitor_geometry(self, w, h):
        x, y = self._pos
        mon = self.get_display().get_monitor_at_point(int(x + w / 2), int(y + h / 2))
        return mon.get_geometry() if mon is not None else None

    def _backdrop_color(self):
        """Mean colour of the blurred wallpaper behind this note (None if unknown)."""
        w, h = self.note["w"], self.note["h"]
        g = self._monitor_geometry(w, h)
        if g is None:
            return None
        x, y = self._pos
        return self.app.backdrop.average(g.width, g.height, x - g.x, y - g.y, w, h)

    def refresh_backdrop(self):
        self._apply_theme()  # opacity floor depends on whether a backdrop exists
        self.queue_draw()

    def _on_state(self, widget, ev):
        """If the window manager ever lifts the note off the desktop layer, put it back."""
        if ev.changed_mask & (Gdk.WindowState.ABOVE | Gdk.WindowState.BELOW):
            if not ev.new_window_state & Gdk.WindowState.BELOW:
                GLib.idle_add(lambda: (self.set_keep_below(True), False)[1])
        return False

    def _on_configure(self, widget, ev):
        if (ev.x, ev.y) != self._pos:
            self._moved_to((ev.x, ev.y))
            self._follow_moves()  # moves not started from the handle (keyboard, snapping) too
        if self._geom_timer:
            GLib.source_remove(self._geom_timer)
        self._geom_timer = GLib.timeout_add(500, self._save_geometry)
        return False

    def _save_geometry(self):
        self._geom_timer = 0
        self.note["x"], self.note["y"] = self.get_position()
        self.note["w"], self.note["h"] = self.get_size()
        self._apply_theme()  # re-check legibility over the wallpaper at the new spot
        self.app.store.save_soon()
        return False

    def changed(self):
        self.refresh_stats()
        self.app.store.save_soon()


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.store = Store(DATA_FILE)
        self.backdrop = Backdrop()
        self.windows = []

    def do_startup(self):
        Gtk.Application.do_startup(self)
        # "app.quit" is exported on D-Bus, so `todo-notes --quit` can close a running copy
        quit_action = Gio.SimpleAction.new("quit", None)
        quit_action.connect("activate", lambda *_: self.quit_app())
        self.add_action(quit_action)
        screen = Gdk.Screen.get_default()
        base = Gtk.CssProvider()
        base.load_from_data(build_base_css())
        Gtk.StyleContext.add_provider_for_screen(
            screen, base, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        if os.path.exists(USER_CSS):
            user = Gtk.CssProvider()
            try:
                user.load_from_path(USER_CSS)
                Gtk.StyleContext.add_provider_for_screen(
                    screen, user, Gtk.STYLE_PROVIDER_PRIORITY_USER
                )
            except GLib.Error as e:
                print(f"ignoring {USER_CSS}: {e.message}", file=sys.stderr)

    def do_activate(self):
        if self.windows:  # second launch: nothing to do, notes are already on the desktop
            return
        if not self.store.notes:
            self.store.notes.append(new_note())
        for n in self.store.notes:
            self._open(n)
        self.hold()
        self.backdrop.watch(self._wallpaper_changed)
        if self.store.migrated:
            self.store.save_soon()
        GLib.timeout_add_seconds(30, self._tick)
        GLib.timeout_add_seconds(2, lambda: (self._tick(), False)[1])

    def _wallpaper_changed(self):
        self.backdrop.reload()
        for w in self.windows:
            w.refresh_backdrop()

    def _tick(self):
        now = dt.datetime.now()
        for w in self.windows:
            w.deadline_check(now)
        # KDE and XFCE do not announce wallpaper changes through GSettings: poll them here
        if self.backdrop.refresh():
            for w in self.windows:
                w.refresh_backdrop()
        return True

    def notify(self, title, body):
        try:
            subprocess.Popen(
                ["notify-send", "-a", "ToDo Notes", "-i", "appointment-soon", "--", title, body],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except OSError:
            pass  # libnotify-bin missing: chips still show the deadline

    def _open(self, note):
        w = NoteWindow(self, note)
        self.add_window(w)
        self.windows.append(w)

    def add_note(self):
        note = new_note(len(self.windows))
        self.store.notes.append(note)
        self._open(note)
        self.store.save_soon()
        self.windows[-1].add_entry.grab_focus()

    def remove_note(self, win):
        if not may_delete_note(len(self.windows)):
            return  # the last note stays; the UI disables the button, this is the safety net
        self.store.notes.remove(win.note)
        self.windows.remove(win)
        self.remove_window(win)
        win.cleanup()
        win.destroy()
        self.store.save_soon()

    def quit_app(self):
        self.store.flush()
        self.quit()


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="todo-notes",
        description="Translucent to-do notes on your desktop. Without options it starts the widget "
                    "(or does nothing if it is already running).",
    )
    parser.add_argument("--version", action="version", version="ToDo Notes " + __version__)
    parser.add_argument("--quit", action="store_true", help="close the running widget (notes are kept)")
    return parser.parse_args(argv)


def quit_running():
    """Ask a running copy to quit through D-Bus. Returns True if one was running."""
    remote = Gio.Application(application_id=APP_ID, flags=Gio.ApplicationFlags.FLAGS_NONE)
    try:
        remote.register(None)
    except GLib.Error:
        return False
    if not remote.get_is_remote():
        return False
    remote.activate_action("quit", None)
    connection = remote.get_dbus_connection()
    if connection is not None:
        connection.flush_sync(None)  # make sure the message leaves before this process exits
    return True


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.quit:
        print("ToDo Notes was asked to quit." if quit_running() else "ToDo Notes is not running.")
        return 0
    # a readable name in the top bar and window lists instead of "todo_notes.py"
    GLib.set_prgname("todo-notes")
    GLib.set_application_name("ToDo Notes")
    app = App()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, app.quit_app)
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGINT, app.quit_app)
    return app.run(sys.argv[:1])  # options are handled above, not by GApplication


if __name__ == "__main__":
    sys.exit(main())
