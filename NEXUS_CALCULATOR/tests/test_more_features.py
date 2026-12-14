import os
import tempfile
import unittest
from datetime import datetime

from core import date_tools, digital, formulas, health, matrix_tools, statistics_tools as stats
from core.errors import CalcError
from exports.chart_data import pick_series
from services import reminders, security, web_search


class MatrixTests(unittest.TestCase):
    def test_inverse_and_det(self):
        self.assertIn("det(A) = 5", matrix_tools.one_matrix("2 1\n1 3", "Determinant").replace("det(A) = 5", "det(A) = 5"))
        self.assertIn("3/5", matrix_tools.one_matrix("2 1\n1 3", "Inverse"))

    def test_singular_and_shape_errors(self):
        with self.assertRaises(CalcError):
            matrix_tools.one_matrix("1 2\n2 4", "Inverse")
        with self.assertRaises(CalcError):
            matrix_tools.two_matrices("1 2", "1 2 3", "A + B")

    def test_linear_system(self):
        out = matrix_tools.linear_system("1 1\n1 -1", "5\n1")
        self.assertIn("x1 = 3", out)
        self.assertIn("x2 = 2", out)


class StatsTests(unittest.TestCase):
    def test_describe(self):
        text, header, rows = stats.describe("2 4 4 4 5 5 7 9")
        self.assertIn("Mean                 : 5", text)
        self.assertIn("Std dev  (population): 2", text)
        self.assertEqual(header[0], "Value")

    def test_regression_and_probability(self):
        self.assertIn("Slope (b)            : 0.6", stats.regression("1 2 3 4 5", "2 4 5 4 5")[0])
        self.assertIn("P(X = 3)   = 0.1171875", stats.binomial("10", "0.5", "3"))
        self.assertIn("120", stats.counting("10", "3"))
        with self.assertRaises(CalcError):
            stats.parse_numbers("1 two 3")


class DigitalTests(unittest.TestCase):
    def test_conversion(self):
        out = digital.convert("45.625", "Decimal (10)", "8")
        self.assertIn("101101.101", out)
        self.assertIn("11010011", digital.convert("-45", "Decimal (10)", "8"))        # two's complement of -45

    def test_truth_table(self):
        text, header, rows = digital.truth_table("A AND (B OR NOT C)")
        self.assertIn("Σm(4, 6, 7)", text)
        self.assertEqual(len(rows), 8)
        self.assertIn("B·C", digital.truth_table("(A+B)(A+C)")[0].replace(" ", ""))   # implicit AND works
        with self.assertRaises(CalcError):
            digital.truth_table("A AND")


class DateHealthTests(unittest.TestCase):
    def test_age_and_difference(self):
        self.assertIn("23 years, 3 months, 26 days", date_tools.age("15-08-2003", "11-12-2026"))
        self.assertIn("Total days   : 344", date_tools.difference("01-01-2026", "11-12-2026"))
        self.assertIn("28 February 2026", date_tools.add_sub("31-01-2026", "0", "1", "0", "Add"))
        with self.assertRaises(CalcError):
            date_tools.parse_date("32-13-2026")

    def test_bmi(self):
        self.assertIn("BMI = ", health.bmi("Metric (cm, kg)", "170", "65"))
        with self.assertRaises(CalcError):
            health.bmi("Metric (cm, kg)", "17", "65")


class ReminderTests(unittest.TestCase):
    def test_parse_times(self):
        self.assertEqual(reminders.parse_hhmm("7.05 pm"), "19:05")
        self.assertIsNone(reminders.parse_hhmm("25:00"))

    def test_alarm_rings_once(self):
        al = [{"time": "07:30", "label": "x", "repeat": "Once", "enabled": True}]
        due, changed = reminders.alarms_due(al, datetime(2026, 12, 11, 7, 30, 5))
        self.assertEqual(len(due), 1)
        self.assertFalse(al[0]["enabled"])
        self.assertEqual(reminders.alarms_due(al, datetime(2026, 12, 11, 7, 30, 40))[0], [])

    def test_weekday_repeat_skips_weekend(self):
        al = [{"time": "07:30", "repeat": "Weekdays", "enabled": True}]
        self.assertEqual(reminders.alarms_due(al, datetime(2026, 12, 12, 7, 30))[0], [])        # Saturday

    def test_pomodoro_cycle(self):
        t = [0.0]
        p = reminders.Pomodoro(reminders.PomodoroConfig(1, 1, 2, 2), clock=lambda: t[0])
        p.start()
        seen = []
        for s in range(0, 400):
            t[0] = float(s)
            if p.tick():
                seen.append(p.phase)
        self.assertEqual(seen[:4], ["short", "focus", "long", "focus"])


class MiscTests(unittest.TestCase):
    def test_pin(self):
        h = security.make_hash("1234")
        self.assertTrue(security.check_pin("1234", h))
        self.assertFalse(security.check_pin("0000", h))
        self.assertFalse(security.valid_pin("12ab"))

    def test_formulas_searchable(self):
        self.assertGreater(len(formulas.F), 100)
        self.assertTrue(formulas.search("sine rule"))

    def test_web_parsing(self):
        page = '<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fa.org%2F">T</a><a class="result__snippet">S</a>'
        self.assertEqual(web_search.parse_ddg(page)[0]["url"], "https://a.org/")
        self.assertTrue(web_search.looks_current("latest news"))

    def test_chart_pick(self):
        labels, series, _ = pick_series(("Month", "Balance"), [(1, "100"), (2, "90"), (3, "80")])
        self.assertEqual(series[0][1], [100.0, 90.0, 80.0])
        self.assertIsNone(pick_series(("Name",), [("a",), ("b",)]))

    def test_exports_write_files(self):
        from exports.pdf_export import export_pdf
        from exports.xlsx_export import export_xlsx
        header, rows = ("Month", "Balance"), [(i, f"{1000 - i * 10:,.2f}") for i in range(1, 15)]
        with tempfile.TemporaryDirectory() as d:
            export_xlsx(os.path.join(d, "a.xlsx"), "T", header, rows)
            export_pdf(os.path.join(d, "a.pdf"), "T", header, rows)
            self.assertGreater(os.path.getsize(os.path.join(d, "a.xlsx")), 2000)
            self.assertGreater(os.path.getsize(os.path.join(d, "a.pdf")), 2000)


class PagesSmoke(unittest.TestCase):
    def test_every_tool_runs_with_defaults(self):
        from gui.main_window import MODES, MainWindow
        from gui.pages.tool_page import ToolPage
        with tempfile.TemporaryDirectory() as d:
            app = MainWindow(settings_path=d + "/s.json", db_path=d + "/h.db", currency_cache=d + "/c.json", show_splash=False)
            try:
                for name, _l, _c in MODES:
                    app.show_mode(name)
                    page = app._pages[name]
                    if isinstance(page, ToolPage):
                        for tool in page.TOOLS:
                            page.tool_menu.set(tool.name)
                            page._build_fields(tool.name)
                            page.calculate()
                            self.assertEqual(page.msg.cget("text"), "", f"{name}/{tool.name}")
            finally:
                app._on_close()


if __name__ == "__main__":
    unittest.main()


class ToolHistoryTests(unittest.TestCase):
    def test_add_list_delete_clear(self):
        from services.tool_history import ToolHistory
        with tempfile.TemporaryDirectory() as d:
            h = ToolHistory(os.path.join(d, "t.json"))
            h.add("Matrix", "Inverse", {"a": "2 1\n1 3"}, "det(A) = 5\nmore")
            h.add("Matrix", "Inverse", {"a": "2 1\n1 3"}, "det(A) = 5\nmore")          # same again: kept once
            h.add("Stats", "Descriptive", {"data": "1 2 3"}, "Mean : 2")
            self.assertEqual(len(h.entries("Matrix")), 1)
            self.assertEqual(h.entries("Matrix")[0]["result"], "det(A) = 5")
            self.assertEqual(len(ToolHistory(os.path.join(d, "t.json")).entries("Stats")), 1)   # survives restart
            self.assertEqual(h.clear("Matrix"), 1)
            self.assertEqual((len(h.entries("Matrix")), len(h.entries("Stats"))), (0, 1))
