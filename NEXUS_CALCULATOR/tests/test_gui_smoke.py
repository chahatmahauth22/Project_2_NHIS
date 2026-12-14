"""Opens the real window, visits every page and presses a few buttons.
Skipped automatically when no display is available (e.g. a bare server)."""
import tempfile
import unittest

try:
    import tkinter
    tkinter.Tk().destroy()
    HAVE_DISPLAY = True
except Exception:          # no tkinter or no display
    HAVE_DISPLAY = False


@unittest.skipUnless(HAVE_DISPLAY, "no display available")
class WindowSmoke(unittest.TestCase):
    def test_every_page_opens_and_calculates(self):
        from gui.main_window import MODE_NAMES, MainWindow
        tmp = tempfile.mkdtemp()
        app = MainWindow(settings_path=tmp + "/s.json", db_path=tmp + "/h.db",
                         currency_cache=tmp + "/c.json", show_splash=False)
        errors = []
        app.report_callback_exception = lambda *a: errors.append(a)
        try:
            for name in MODE_NAMES:
                app.show_mode(name)
                app.update()
                self.assertIn(name, app._pages)
            app.show_mode("Calc")
            page = app._pages["Calc"]
            page.display.set_expression("2+3*4")
            page.equals()
            app.update()
            self.assertEqual(page.display.get_expression(), "14")
            self.assertEqual(page.display._result_label.cget("text"), "")   # answer shown once only
            app.toggle_theme()
            app.toggle_theme()
            app.update()
            self.assertEqual(errors, [])
        finally:
            app._on_close()


if __name__ == "__main__":
    unittest.main()
