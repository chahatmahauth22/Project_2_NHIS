"""Engine + parser tests (including the security of the expression parser)."""
import unittest

from core.engine import Engine
from core.errors import CalcError
from core.parser import parse


class Basics(unittest.TestCase):
    def setUp(self):
        self.e = Engine()

    def ev(self, text):
        return self.e.evaluate(text).text

    def test_precedence(self):
        self.assertEqual(self.ev("2+3*4"), "14")
        self.assertEqual(self.ev("(2+3)*4"), "20")
        self.assertEqual(self.ev("2^3^2"), "512")          # right associative
        self.assertEqual(self.ev("-2^2"), "-4")

    def test_symbols_and_percent(self):
        self.assertEqual(self.ev("6×7"), "42")
        self.assertEqual(self.ev("8÷4"), "2")
        self.assertEqual(self.ev("50%"), "0.5")
        self.assertEqual(self.ev("5!"), "120")

    def test_floating_point_noise_is_hidden(self):
        self.assertEqual(self.ev("0.1+0.2"), "0.3")

    def test_errors_are_friendly(self):
        with self.assertRaises(CalcError) as c:
            self.e.evaluate("10/0")
        self.assertIn("zero", c.exception.message.lower())
        with self.assertRaises(CalcError):
            self.e.evaluate("sqrt(-1)")
        with self.assertRaises(CalcError):
            self.e.evaluate("abc")

    def test_incomplete_input_is_flagged_not_shouted(self):
        for text in ("2+", "(2+", "sin(", "3-", "5 mod"):
            with self.subTest(text=text):
                with self.assertRaises(CalcError) as c:
                    self.e.evaluate(text)
                self.assertTrue(c.exception.incomplete)

    def test_auto_close_brackets(self):
        self.assertEqual(self.ev("(2+3"), "5")
        self.assertEqual(self.ev("sqrt(16"), "4")

    def test_variables_and_ans(self):
        self.assertEqual(self.ev("x = 5*3"), "15")
        self.assertEqual(self.ev("x*2"), "30")
        self.assertEqual(self.ev("ans+1"), "31")
        self.e.delete_variable("x")
        with self.assertRaises(CalcError):
            self.e.evaluate("x")

    def test_reserved_names_cannot_be_variables(self):
        for name in ("pi", "sin", "e", "ans"):
            with self.assertRaises(CalcError):
                self.e.evaluate(f"{name} = 3")

    def test_memory(self):
        self.assertFalse(self.e.memory_used)
        self.e.memory_store(10)
        self.e.memory_add(5)
        self.e.memory_subtract(3)
        self.assertEqual(self.e.memory_recall(), 12)
        self.e.memory_clear()
        self.assertFalse(self.e.memory_used)

    def test_formatting_settings(self):
        self.e.decimals = 2
        self.assertEqual(self.ev("1/3"), "0.33")
        self.e.decimals = None
        self.e.sig_digits = 6
        self.assertEqual(self.ev("1/3"), "0.333333")

    def test_preview(self):
        pv = self.e.preview("2+3")
        self.assertTrue(pv.ok)
        self.assertEqual(pv.text, "5")
        self.assertFalse(self.e.preview("2+").ok)

    def test_huge_numbers_do_not_hang(self):
        with self.assertRaises(CalcError):
            self.e.evaluate("9^9^9^9")
        with self.assertRaises(CalcError):
            self.e.evaluate("100000!")


class ParserSecurity(unittest.TestCase):
    """User text must never reach eval/exec - these inputs must all be rejected."""

    EVIL = [
        "__import__('os').system('echo hacked')",
        "open('/etc/passwd')",
        "().__class__.__bases__",
        "exec('print(1)')",
        "eval('1+1')",
        "lambda: 1",
        "[x for x in range(5)]",
        "1; import os",
        "os.system('ls')",
        "'a'*5",
        "a.b",
        "x" * 600,
    ]

    def test_rejected(self):
        e = Engine()
        for text in self.EVIL:
            with self.subTest(text=text[:40]):
                with self.assertRaises(CalcError):
                    e.evaluate(text)

    def test_deep_nesting_is_rejected_cleanly(self):
        with self.assertRaises(CalcError):
            parse("(" * 400 + "1" + ")" * 400)


if __name__ == "__main__":
    unittest.main()
