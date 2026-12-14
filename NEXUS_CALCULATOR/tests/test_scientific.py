import math
import unittest

from core import scientific as sci
from core.engine import Engine
from core.errors import CalcError


class Trig(unittest.TestCase):
    def setUp(self):
        self.e = Engine()

    def val(self, text):
        return float(self.e.evaluate(text).value)

    def test_degrees(self):
        self.assertAlmostEqual(self.val("sin(30)"), 0.5)
        self.assertAlmostEqual(self.val("cos(60)"), 0.5)
        self.assertAlmostEqual(self.val("tan(45)"), 1.0)
        self.assertEqual(self.val("sin(180)"), 0)            # no 1.2e-16 noise
        self.assertAlmostEqual(self.val("asin(0.5)"), 30)

    def test_radians(self):
        self.e.angle_mode = "RAD"
        self.assertAlmostEqual(self.val("sin(pi/2)"), 1.0)
        self.assertAlmostEqual(self.val("acos(1)"), 0.0)

    def test_tan_90_is_undefined(self):
        with self.assertRaises(CalcError):
            self.e.evaluate("tan(90)")

    def test_domain_errors(self):
        for text in ("asin(2)", "ln(0)", "log(-5)", "acos(-3)"):
            with self.subTest(text=text):
                with self.assertRaises(CalcError):
                    self.e.evaluate(text)


class Functions(unittest.TestCase):
    def setUp(self):
        self.e = Engine()

    def val(self, text):
        return float(self.e.evaluate(text).value)

    def test_logs_and_roots(self):
        self.assertAlmostEqual(self.val("log(1000)"), 3)
        self.assertAlmostEqual(self.val("ln(e)"), 1)
        self.assertAlmostEqual(self.val("sqrt(144)"), 12)
        self.assertAlmostEqual(self.val("cbrt(-27)"), -3)
        self.assertAlmostEqual(self.val("root(32,5)"), 2)

    def test_combinatorics(self):
        self.assertEqual(self.val("ncr(5,2)"), 10)
        self.assertEqual(self.val("npr(5,2)"), 20)
        self.assertEqual(self.val("gcd(12,18)"), 6)
        self.assertEqual(self.val("lcm(4,6)"), 12)
        self.assertEqual(sci.factorial(10), 3628800)

    def test_bad_arguments(self):
        for text in ("ncr(2,5)", "gcd(1.5,2)", "5.5!", "(-3)!"):
            with self.subTest(text=text):
                with self.assertRaises(CalcError):
                    self.e.evaluate(text)

    def test_rounding(self):
        self.assertEqual(self.val("round(2.567,2)"), 2.57)
        self.assertEqual(self.val("floor(-2.5)"), -3)
        self.assertEqual(self.val("ceil(2.1)"), 3)
        self.assertEqual(sci.round_sig(123456, 2), 120000)

    def test_fractions(self):
        self.assertEqual(sci.fraction_text(0.75), "3/4")
        self.assertEqual(sci.fraction_to_decimal("3/4"), 0.75)
        self.assertIsNone(sci.fraction_text(math.pi))

    def test_mod(self):
        self.assertEqual(self.val("10 mod 3"), 1)
        with self.assertRaises(CalcError):
            self.e.evaluate("5 mod 0")


if __name__ == "__main__":
    unittest.main()
