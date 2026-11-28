"""Unit tests for the display-independent logic of ToDo Notes.

They need PyGObject installed (for colour parsing, CSS validation and gdk-pixbuf) but no display.
Run with:  python3 -m unittest discover -s tests -v
"""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import gi  # noqa: E402

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Gtk  # noqa: E402

import todo_notes as app  # noqa: E402

WED = dt.date(2026, 11, 25)  # a Wednesday
NOW = dt.datetime(2026, 11, 25, 12, 0)


def item(**kw):
    return dict(app.new_item("x"), **kw)


class QuickAddTests(unittest.TestCase):
    CASES = [
        ("call mum friday 18:00", ("call mum", dt.date(2026, 11, 27), "18:00")),
        ("buy milk tomorrow", ("buy milk", dt.date(2026, 11, 26), None)),
        ("buy milk tmrw", ("buy milk", dt.date(2026, 11, 26), None)),
        ("report in 3 days", ("report", dt.date(2026, 11, 28), None)),
        ("report in 2 weeks", ("report", dt.date(2026, 12, 9), None)),
        ("dentist 2026-12-02 09:30", ("dentist", dt.date(2026, 12, 2), "09:30")),
        ("gym 07:30", ("gym", WED, "07:30")),
        ("pay rent today", ("pay rent", WED, None)),
        # a weekday that is today means next week
        ("meeting wed", ("meeting", dt.date(2026, 12, 2), None)),
        ("plain task", ("plain task", None, None)),
    ]

    def test_cases(self):
        for text, expected in self.CASES:
            with self.subTest(text=text):
                self.assertEqual(app.parse_quick(text, WED), expected)

    def test_never_swallows_the_whole_task(self):
        for text in ("friday", "tomorrow", "18:00"):
            with self.subTest(text=text):
                self.assertEqual(app.parse_quick(text, WED), (text, None, None))

    def test_invalid_time_is_kept_as_text(self):
        self.assertEqual(app.parse_quick("lunch 25:99", WED), ("lunch 25:99", None, None))

    def test_only_the_end_is_read(self):
        self.assertEqual(app.parse_quick("friday report", WED), ("friday report", None, None))


class DueTests(unittest.TestCase):
    def test_labels_and_states(self):
        cases = [
            (item(due="2026-11-23"), ("2d overdue", "overdue")),
            (item(due="2026-11-25"), ("Today", "today")),
            (item(due="2026-11-25", time="09:00"), ("Today 09:00", "overdue")),  # time already passed
            (item(due="2026-11-25", time="18:00"), ("Today 18:00", "today")),
            (item(due="2026-11-26"), ("Tomorrow", "soon")),
            (item(due="2026-11-27"), ("Fri", "soon")),
            (item(due="2026-11-28", time="08:00"), ("Sat 08:00", "later")),
            (item(due="2026-12-20"), ("20 Dec", "later")),
            (item(due="2027-01-05"), ("5 Jan 2027", "later")),
            (item(due="2026-11-20", done=True), ("20 Nov", "done")),
            (item(due="2026-11-25", time="09:00", done=True), ("Today 09:00", "done")),
        ]
        for it, expected in cases:
            with self.subTest(due=it["due"], time=it["time"], done=it["done"]):
                self.assertEqual(app.due_info(it, NOW), expected)

    def test_no_or_bad_date(self):
        self.assertIsNone(app.due_info(item(), NOW))
        self.assertIsNone(app.due_info(item(due="not-a-date"), NOW))
        self.assertIsNone(app.due_moment(item(due="not-a-date")))

    def test_due_moment_defaults_to_morning(self):
        self.assertEqual(app.due_moment(item(due="2026-11-27")), dt.datetime(2026, 11, 27, 9, 0))
        self.assertEqual(
            app.due_moment(item(due="2026-11-27", time="18:30")), dt.datetime(2026, 11, 27, 18, 30)
        )


class ColourTests(unittest.TestCase):
    def test_mix(self):
        self.assertEqual(app.mix("#ffffff", "#000000", 1), "#ffffff")
        self.assertEqual(app.mix("#ffffff", "#000000", 0), "#000000")
        self.assertEqual(app.mix("#ffffff", "#000000", 0.5), "#808080")

    def test_contrast_bounds(self):
        self.assertAlmostEqual(app.contrast("#000000", "#ffffff"), 21.0, places=1)
        self.assertAlmostEqual(app.contrast("#777777", "#777777"), 1.0, places=3)

    def test_legible_alpha_raises_tint_over_bright_backdrop(self):
        fg, bg, white = "#e6e9f5", "#10121c", "#ffffff"
        a = app.legible_alpha(fg, bg, white, 0.3)
        self.assertGreater(a, 0.3)
        self.assertLessEqual(a, 1.0)
        self.assertGreaterEqual(app.contrast(fg, app.mix(bg, white, a)), app.READABLE_CONTRAST - 0.2)

    def test_legible_alpha_keeps_the_choice_when_already_readable(self):
        self.assertEqual(app.legible_alpha("#e6e9f5", "#10121c", "#202830", 0.5), 0.5)

    def test_effective_alpha_respects_the_readability_switch(self):
        n = app.new_note()
        n["alpha"] = app.MIN_ALPHA
        raised = app.effective_alpha(n, True, "#ffffff")       # bright wallpaper behind
        self.assertGreater(raised, app.MIN_ALPHA)
        n["readable"] = False
        self.assertEqual(app.effective_alpha(n, True, "#ffffff"), app.MIN_ALPHA)
        self.assertEqual(app.effective_alpha(n, False, None), app.MIN_ALPHA)  # even without blur

    def test_effective_alpha_on_a_dark_wallpaper_is_the_users_choice(self):
        n = app.new_note()
        n["alpha"] = 0.2
        self.assertEqual(app.effective_alpha(n, True, "#101418"), 0.2)

    def test_parse_hex_falls_back(self):
        self.assertLess(app.luminance(app.parse_hex("garbage")), 0.2)


class ThemeTests(unittest.TestCase):
    def test_every_theme_has_readable_text(self):
        for tid, t in app.THEMES.items():
            with self.subTest(theme=tid):
                self.assertGreaterEqual(app.contrast(t["fg"], t["bg"]), 7.0)
                self.assertGreaterEqual(app.contrast(t["accent"], t["bg"]), 3.0)
                self.assertTrue(0.3 <= t["alpha"] <= 1.0)

    def test_custom_theme_picks_text_colour_from_background(self):
        dark, light = app.new_note(), app.new_note()
        dark.update(theme="custom", color="#101010", alpha=0.9)
        light.update(theme="custom", color="#f0f0f0", alpha=0.9)
        self.assertGreater(app.luminance(app.parse_hex(app.note_tokens(dark)["fg"])), 0.5)
        self.assertLess(app.luminance(app.parse_hex(app.note_tokens(light)["fg"])), 0.5)

    def test_accent_override(self):
        n = app.new_note()
        n["accent"] = "#ff00aa"
        self.assertEqual(app.note_tokens(n)["ac"], "#ff00aa")


class CssTests(unittest.TestCase):
    @staticmethod
    def parses(css):
        Gtk.CssProvider().load_from_data(css if isinstance(css, bytes) else css.encode())

    def test_base_css(self):
        self.parses(app.build_base_css())

    def test_note_css_for_every_theme_and_backdrop_state(self):
        for tid in list(app.THEMES) + ["custom"]:
            for blurred, under in ((True, "#fcfdfe"), (True, "#203040"), (True, None), (False, None)):
                with self.subTest(theme=tid, blurred=blurred, under=under):
                    n = app.new_note()
                    n["theme"] = tid
                    self.parses(app.note_css(n, "n-test", blurred, under))


class StoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = os.path.join(self._tmp.name, "data", "notes.json")

    def write(self, data):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(data if isinstance(data, str) else json.dumps(data))

    def test_missing_file_is_empty(self):
        s = app.Store(self.path)
        self.assertEqual(s.notes, [])
        self.assertFalse(s.migrated)

    def test_v1_file_is_migrated(self):
        self.write({"notes": [
            {"id": "a", "theme": "midnight", "alpha": 0.5, "items": [{"text": "x", "done": False}]},
            {"id": "b", "color": "#abcdef", "items": []},  # first release: no theme key
        ]})
        s = app.Store(self.path)
        self.assertTrue(s.migrated)
        a, b = s.notes
        self.assertEqual(a["alpha"], app.THEMES["midnight"]["alpha"])
        self.assertEqual(set(a["items"][0]), {"text", "done", "due", "time", "color", "notified"})
        self.assertEqual(b["theme"], "custom")
        self.assertIsNone(b["accent"])

    def test_current_version_keeps_user_choices(self):
        self.write({"version": app.DATA_VERSION,
                    "notes": [{"id": "c", "theme": "nord", "alpha": 0.7, "items": []}]})
        s = app.Store(self.path)
        self.assertFalse(s.migrated)
        self.assertEqual(s.notes[0]["alpha"], 0.7)

    def test_corrupt_file_is_quarantined(self):
        self.write("{ this is not json")
        s = app.Store(self.path)
        self.assertEqual(s.notes, [])
        self.assertTrue(os.path.exists(self.path + ".corrupt"))
        self.assertFalse(os.path.exists(self.path))

    def test_save_round_trip(self):
        s = app.Store(self.path)
        n = app.new_note()
        n["items"] = [app.new_item("Call mum", due="2026-11-27", time="18:00", color="red")]
        s.notes = [n]
        s._write()
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["version"], app.DATA_VERSION)
        again = app.Store(self.path)
        self.assertEqual(again.notes[0]["items"][0]["text"], "Call mum")
        self.assertEqual(again.notes[0]["items"][0]["due"], "2026-11-27")
        self.assertFalse(again.migrated)
        self.assertEqual(os.listdir(os.path.dirname(self.path)), ["notes.json"])  # no temp file left


class BlurTests(unittest.TestCase):
    def make_image(self, w, h, rgb):
        pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, w, h)
        pb.fill((rgb[0] << 24) | (rgb[1] << 16) | (rgb[2] << 8) | 0xFF)
        path = os.path.join(self._tmp.name, "wall.png")
        pb.savev(path, "png", [], [])
        return path

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def test_output_has_the_requested_size(self):
        path = self.make_image(160, 90, (51, 102, 153))
        for w, h in ((80, 45), (200, 100), (64, 128)):  # smaller, wider and taller than the image
            with self.subTest(size=(w, h)):
                pb = app.blur_cover(path, w, h)
                self.assertEqual((pb.get_width(), pb.get_height()), (w, h))

    def test_flat_colour_stays_flat(self):
        path = self.make_image(160, 90, (51, 102, 153))
        px = app.blur_cover(path, 80, 45).get_pixels()
        for i in (0, len(px) // 2, len(px) - 3):
            self.assertLessEqual(abs(px[i] - 51), 2)
            self.assertLessEqual(abs(px[i + 1] - 102), 2)
            self.assertLessEqual(abs(px[i + 2] - 153), 2)

    def test_unreadable_file_returns_none(self):
        bad = os.path.join(self._tmp.name, "bad.png")
        with open(bad, "w") as f:
            f.write("not an image")
        self.assertIsNone(app.blur_cover(bad, 64, 36))


class WallpaperTests(unittest.TestCase):
    KDE_CONFIG = """
[Containments][1][General]
ToolBoxButtonState=topcenter

[Containments][1][Wallpaper][org.kde.color][General]
Color=30,30,30

[Containments][1][Wallpaper][org.kde.image][General]
Image=file:///home/u/Pictures/lake.jpg
SlidePaths=/usr/share/wallpapers/
"""

    def test_kde_config_is_parsed(self):
        self.assertEqual(app.kde_wallpaper(self.KDE_CONFIG), "file:///home/u/Pictures/lake.jpg")
        self.assertIsNone(app.kde_wallpaper("[General]\nImage=/not/a/wallpaper.png\n"))

    def test_image_path(self):
        self.assertEqual(app.image_path("file:///home/u/a%20b.png"), "/home/u/a b.png")
        self.assertEqual(app.image_path("'/usr/share/backgrounds/x.png'"), "/usr/share/backgrounds/x.png")
        self.assertIsNone(app.image_path(""))
        self.assertIsNone(app.image_path("relative.png"))

    def test_kde_package_picks_the_largest_image(self):
        with tempfile.TemporaryDirectory() as d:
            images = os.path.join(d, "contents", "images")
            os.makedirs(images)
            for name in ("1280x800.png", "3840x2160.png", "1920x1080.png"):
                open(os.path.join(images, name), "w").close()
            self.assertEqual(app.kde_package_image(d), os.path.join(images, "3840x2160.png"))
        self.assertIsNone(app.kde_package_image("/nonexistent"))

    def test_missing_schema_does_not_abort(self):
        self.assertIsNone(app.gsettings("org.example.does.not.exist"))


class CommandLineTests(unittest.TestCase):
    def test_quit_flag(self):
        self.assertTrue(app.parse_args(["--quit"]).quit)
        self.assertFalse(app.parse_args([]).quit)

    def test_version_exits(self):
        with self.assertRaises(SystemExit) as cm:
            with open(os.devnull, "w") as null:
                old, sys.stdout = sys.stdout, null
                try:
                    app.parse_args(["--version"])
                finally:
                    sys.stdout = old
        self.assertEqual(cm.exception.code, 0)


class EnvironmentTests(unittest.TestCase):
    def test_xwayland_is_chosen_on_a_wayland_session(self):
        self.assertTrue(app._prefer_xwayland({"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0"}))

    def test_x11_session_is_left_alone(self):
        self.assertFalse(app._prefer_xwayland({"DISPLAY": ":0"}))

    def test_wayland_without_xwayland_is_left_alone(self):
        self.assertFalse(app._prefer_xwayland({"WAYLAND_DISPLAY": "wayland-0"}))

    def test_explicit_backend_wins(self):
        env = {"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":0", "GDK_BACKEND": "wayland"}
        self.assertFalse(app._prefer_xwayland(env))

    def test_time_locale_is_one_the_system_has(self):
        import locale

        before = locale.setlocale(locale.LC_TIME)
        name = app._english_time_locale()
        self.assertEqual(locale.setlocale(locale.LC_TIME), before)  # no side effect
        if name is not None:
            self.assertIn(name, ("en_GB.UTF-8", "en_US.UTF-8", "C.UTF-8"))
            locale.setlocale(locale.LC_TIME, name)  # really available
            locale.setlocale(locale.LC_TIME, before)


class ModelTests(unittest.TestCase):
    def test_new_note_defaults(self):
        n = app.new_note()
        self.assertEqual(n["theme"], "midnight")
        self.assertEqual(n["alpha"], app.THEMES["midnight"]["alpha"])
        self.assertEqual(len(n["items"]), 1)

    def test_new_note_ids_are_unique(self):
        self.assertNotEqual(app.new_note()["id"], app.new_note()["id"])

    def test_pasted_line_breaks_become_spaces(self):
        self.assertEqual(app.one_paragraph("buy milk\nand bread"), "buy milk and bread")
        self.assertEqual(app.one_paragraph("  a \r\n\r\n  b  "), "a b")
        self.assertEqual(app.one_paragraph("no breaks here"), "no breaks here")

    def test_the_last_note_cannot_be_deleted(self):
        self.assertFalse(app.may_delete_note(0))
        self.assertFalse(app.may_delete_note(1))
        self.assertTrue(app.may_delete_note(2))

    def test_version_string(self):
        self.assertRegex(app.__version__, r"^\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
