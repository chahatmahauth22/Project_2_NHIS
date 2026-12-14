"""Units, programmer, database/history, tape, natural language, exports, currency parsing,
equation solver and graphing."""
import csv
import json
import tempfile
import unittest
from pathlib import Path

from core import equation_solver as solver
from core import graphing, programmer, unit_converter
from core.engine import Engine
from core.errors import CalcError
from core.parser import parse
from core.tape import Tape
from database.db_manager import Database
from database.history_manager import HistoryManager
from exports.data_export import export_csv, export_txt
from exports.pdf_export import export_pdf
from services import currency_api as cur
from services.natural_language import NaturalLanguage


class Units(unittest.TestCase):
    def test_conversions(self):
        self.assertAlmostEqual(unit_converter.convert("Temperature", 100, "°C", "°F"), 212)
        self.assertAlmostEqual(unit_converter.convert("Temperature", 0, "°C", "K"), 273.15)
        self.assertAlmostEqual(unit_converter.convert("Length", 1, "km", "m"), 1000)
        self.assertAlmostEqual(unit_converter.convert("Length", 5, "km", "m"), 5000)

    def test_below_absolute_zero_rejected(self):
        with self.assertRaises(CalcError):
            unit_converter.convert("Temperature", -300, "°C", "K")

    def test_unknown_unit(self):
        with self.assertRaises(CalcError):
            unit_converter.convert("Length", 1, "km", "parsec-ish")

    def test_find_unit(self):
        self.assertEqual(unit_converter.find_unit("km"), ("Length", "km"))


class Programmer(unittest.TestCase):
    def test_parse_and_format(self):
        self.assertEqual(programmer.parse_int("ff", 16), 255)
        self.assertEqual(programmer.to_base(255, 2, 8), "11111111")
        self.assertEqual(programmer.to_base(255, 16, 8), "FF")

    def test_bad_digits(self):
        with self.assertRaises(CalcError):
            programmer.parse_int("12", 2)
        with self.assertRaises(CalcError):
            programmer.parse_int("zz", 16)

    def test_bit_ops(self):
        self.assertEqual(programmer.apply("AND", 12, 10), 8)
        self.assertEqual(programmer.apply("OR", 12, 10), 14)
        self.assertEqual(programmer.apply("XOR", 12, 10), 6)
        self.assertEqual(programmer.apply("Left shift", 1, 3), 8)
        self.assertEqual(programmer.apply("NOT", 0, 0, 8), -1)

    def test_wrap_and_limits(self):
        self.assertEqual(programmer.wrap(300, 8), 44)
        with self.assertRaises(CalcError):
            programmer.apply("Left shift", 1, 70)
        with self.assertRaises(CalcError):
            programmer.apply("AND", 10 ** 30, 1, 8)


class DatabaseAndHistory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "h.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_list_delete_clear(self):
        db = Database(self.path)
        h = HistoryManager(db)
        h.add("2+2", "4", "Standard")
        h.add("sin(30)", "0.5", "Scientific")
        self.assertEqual(h.count(), 2)
        self.assertEqual(len(h.list(search="sin")), 1)
        rows = h.list()
        h.delete([rows[0].id])
        self.assertEqual(h.count(), 1)
        h.clear()
        self.assertEqual(h.count(), 0)
        db.close()

    def test_survives_reopen(self):
        db = Database(self.path)
        HistoryManager(db).add("1+1", "2")
        db.close()
        db2 = Database(self.path)
        self.assertEqual(HistoryManager(db2).count(), 1)
        db2.close()

    def test_sql_injection_is_harmless(self):
        db = Database(self.path)
        h = HistoryManager(db)
        h.add("1+1", "2")
        h.list(search="'; DROP TABLE history; --")
        self.assertEqual(h.count(), 1)
        db.close()

    def test_corrupt_file_is_recovered(self):
        self.path.write_bytes(b"this is not a sqlite database at all" * 20)
        db = Database(self.path)
        h = HistoryManager(db)
        h.add("3+3", "6")                      # must still work
        self.assertEqual(h.count(), 1)
        self.assertTrue(db.message)            # user is told what happened
        db.close()

    def test_bad_date_filter_rejected(self):
        db = Database(self.path)
        with self.assertRaises(CalcError):
            HistoryManager(db).list(date_from="not-a-date")
        db.close()


class TapeTests(unittest.TestCase):
    def test_running_total(self):
        t = Tape()
        t.add("2+3", "5", 5)
        t.add("10-4", "6", 6)
        self.assertEqual(t.total, 11)
        t.delete(0)
        self.assertEqual(t.total, 6)
        t.clear()
        self.assertEqual(len(t.entries), 0)
        self.assertEqual(t.total, 0)


class NaturalLanguageTests(unittest.TestCase):
    def setUp(self):
        self.nl = NaturalLanguage(Engine())

    def test_understood(self):
        self.assertEqual(self.nl.interpret("15% of 200").answer, "30")
        self.assertEqual(self.nl.interpret("what is 12 plus 8").answer, "20")
        self.assertIn("3.1068", self.nl.interpret("convert 5 km to miles").answer)
        self.assertIn("8,791.59", self.nl.interpret("emi for 100000 at 10% for 1 year").answer)

    def test_not_understood(self):
        res = self.nl.interpret("tell me a joke")
        self.assertFalse(res.ok)
        self.assertTrue(res.answer)


class Exports(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_csv_formula_injection_is_neutralised(self):
        p = export_csv(self.dir / "a.csv", ["Expr", "Result"], [("=HYPERLINK(\"http://x\")", "5"), ("+cmd", "1")])
        with open(p, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))
        self.assertFalse(rows[1][0].startswith("="))
        self.assertFalse(rows[2][0].startswith("+"))

    def test_txt_and_pdf(self):
        t = export_txt(self.dir / "a.txt", "History", ["A", "B"], [("1", "2")])
        self.assertIn("History", Path(t).read_text(encoding="utf-8"))
        p = export_pdf(self.dir / "a.pdf", "History", ["A", "B"], [("1+1", "2"), ("é ü ∑", "ok")])
        self.assertTrue(Path(p).read_bytes().startswith(b"%PDF"))


class CurrencyParsing(unittest.TestCase):
    RATES = {"USD": 1, "EUR": 0.9, "INR": 83.0, "GBP": 0.8, "JPY": 150.0, "AUD": 1.5, "CAD": 1.35}

    def test_valid_primary(self):
        rates, _ = cur.parse_primary({"result": "success", "rates": self.RATES, "time_last_update_utc": "x"})
        self.assertEqual(rates["INR"], 83.0)

    def test_rejects_garbage(self):
        for payload in ({}, {"result": "error"}, {"result": "success", "rates": {}},
                        {"result": "success", "rates": {"USD": "a", "EUR": -1, "INR": 0}}, None, []):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    cur.parse_primary(payload)

    def test_secondary_needs_usd_base(self):
        with self.assertRaises(ValueError):
            cur.parse_secondary({"base": "EUR", "rates": self.RATES})

    def test_service_offline_fallback_and_convert(self):
        tmp = tempfile.TemporaryDirectory()

        def good(url):
            return {"result": "success", "rates": self.RATES, "time_last_update_utc": "now"}

        svc = cur.CurrencyService(Path(tmp.name) / "c.json", fetch_json=good)
        rs = svc.refresh()
        self.assertTrue(rs.live)
        value, rate = svc.convert(100, "USD", "INR")
        self.assertAlmostEqual(value, 8300)

        def down(url):
            raise OSError("no network")

        svc2 = cur.CurrencyService(Path(tmp.name) / "c.json", fetch_json=down)
        self.assertIsNotNone(svc2.current)           # loaded from the cache
        self.assertFalse(svc2.current.live)
        self.assertIn("OFFLINE", svc2.current.label)
        tmp.cleanup()


class SolverAndGraph(unittest.TestCase):
    def test_solve(self):
        res = solver.solve_equations("x^2 - 5x + 6 = 0")
        self.assertIn("2", res.as_text())
        self.assertIn("3", res.as_text())

    def test_calculus(self):
        self.assertIn("2", solver.differentiate("x^2").as_text())
        self.assertIn("x", solver.integrate_expr("2x").as_text())

    def test_solver_rejects_code(self):
        with self.assertRaises(CalcError):
            solver.solve_equations("__import__('os').system('x')")

    def test_graph_sampling(self):
        _label, node = graphing.parse_equation("y = x^2")
        xs, ys = graphing.sample(node, -2, 2, 50)
        self.assertEqual(len(xs), len(ys))
        self.assertAlmostEqual(float(ys[0]), 4.0)


if __name__ == "__main__":
    unittest.main()
