"""
Phase 2 tests - pure logic only (no window needed).

Run from the project folder:
    python -m unittest discover -s tests -t . -v
"""
import json
import tempfile
import unittest
from pathlib import Path

from config.settings_store import DEFAULTS, SettingsStore
from gui import themes


class ColourHelpers(unittest.TestCase):
    def test_hex_roundtrip(self):
        self.assertEqual(themes.rgb_to_hex(themes.hex_to_rgb("#3ba7ff")), "#3ba7ff")

    def test_lerp_endpoints_and_middle(self):
        self.assertEqual(themes.lerp_color("#000000", "#ffffff", 0), "#000000")
        self.assertEqual(themes.lerp_color("#000000", "#ffffff", 1), "#ffffff")
        self.assertEqual(themes.lerp_color("#000000", "#ffffff", 0.5), "#808080")

    def test_lerp_clamps(self):
        self.assertEqual(themes.lerp_color("#102030", "#ffffff", 5), "#ffffff")

    def test_validation(self):
        self.assertTrue(themes.is_valid_hex("#A1b2C3"))
        for bad in ("red", "#12345", "#12345g", "123456", None, 5):
            self.assertFalse(themes.is_valid_hex(bad))

    def test_contrast_text_choice(self):
        self.assertEqual(themes.contrast_text("#FFFFFF"), "#0B0D10")
        self.assertEqual(themes.contrast_text("#000000"), "#FFFFFF")


class Palettes(unittest.TestCase):
    def test_both_palettes_have_same_keys(self):
        self.assertEqual(set(themes.build_palette("dark")), set(themes.build_palette("light")))

    def test_custom_accent_applies_to_equals(self):
        p = themes.build_palette("dark", "#ff8800")
        self.assertEqual(p["accent"], "#ff8800")
        self.assertEqual(p["eq"], "#ff8800")

    def test_invalid_accent_falls_back(self):
        p = themes.build_palette("light", "not-a-colour")
        self.assertEqual(p["accent"], themes.DEFAULT_ACCENT["light"])

    def test_unknown_mode_rejected(self):
        with self.assertRaises(ValueError):
            themes.build_palette("neon")

    def test_all_text_has_readable_contrast(self):
        for mode in themes.MODES:
            p = themes.build_palette(mode)
            self.assertGreater(themes.contrast_ratio(p["text"], p["bg"]), 7)
            self.assertGreater(themes.contrast_ratio(p["eq_fg"], p["eq"]), 4.5)


class Manager(unittest.TestCase):
    def test_toggle_changes_mode_and_notifies(self):
        calls = []
        tm = themes.ThemeManager("dark")
        tm.subscribe(lambda: calls.append(1))
        self.assertEqual(tm.toggle(animate=False), "light")
        self.assertEqual(tm.palette["bg"], themes.build_palette("light")["bg"])
        self.assertEqual(len(calls), 1)

    def test_accent_set_and_reset(self):
        tm = themes.ThemeManager("dark")
        tm.set_accent("#aa00ff", animate=False)
        self.assertEqual(tm.accent_override, "#aa00ff")
        tm.set_accent(None, animate=False)
        self.assertIsNone(tm.accent_override)
        self.assertEqual(tm.accent, themes.DEFAULT_ACCENT["dark"])

    def test_styles_for_every_category(self):
        tm = themes.ThemeManager("light")
        for cat in themes.CATEGORIES:
            st = tm.button_style(cat)
            for value in (st.face, st.hover, st.pressed, st.edge, st.shadow, st.highlight, st.glow, st.text):
                self.assertTrue(themes.is_valid_hex(value), (cat, value))
        with self.assertRaises(ValueError):
            tm.button_style("nonsense")


class Settings(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "sub" / "settings.json"

    def tearDown(self):
        self.dir.cleanup()

    def test_missing_file_gives_defaults(self):
        self.assertEqual(SettingsStore(self.path).data, DEFAULTS)

    def test_corrupted_file_gives_defaults(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{ this is not json", encoding="utf-8")
        self.assertEqual(SettingsStore(self.path).data, DEFAULTS)

    def test_bad_values_are_replaced(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps(
            {"theme": "neon", "accent": "red", "width": 10, "height": "tall"}), encoding="utf-8")
        self.assertEqual(SettingsStore(self.path).data, DEFAULTS)

    def test_save_and_reload(self):
        s = SettingsStore(self.path)
        s.data.update(theme="light", accent="#112233", width=500, height=800)
        self.assertTrue(s.save())
        again = SettingsStore(self.path)
        self.assertEqual(again.data["theme"], "light")
        self.assertEqual(again.data["accent"], "#112233")
        self.assertEqual((again.data["width"], again.data["height"]), (500, 800))


if __name__ == "__main__":
    unittest.main()
