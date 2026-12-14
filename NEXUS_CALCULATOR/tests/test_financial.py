import unittest

from core import financial as fin
from core.errors import CalcError


def out(res):
    return dict(res.outputs)


class Financial(unittest.TestCase):
    def test_simple_interest(self):
        o = out(fin.simple_interest(1000, 5, 2))
        self.assertEqual(o["Interest"], "100.00")
        self.assertEqual(o["Total amount"], "1,100.00")

    def test_emi(self):
        o = out(fin.emi(100000, 10, 1))
        self.assertEqual(o["Monthly EMI"], "8,791.59")
        self.assertEqual(o["Total payment"], "105,499.06")

    def test_emi_zero_rate(self):
        o = out(fin.emi(12000, 0, 1))
        self.assertEqual(o["Monthly EMI"], "1,000.00")

    def test_profit_loss(self):
        self.assertIn("Profit", " ".join(k for k, _ in fin.profit_loss(100, 120).outputs))
        self.assertIn("Loss", " ".join(k for k, _ in fin.profit_loss(100, 80).outputs))

    def test_discount_and_gst(self):
        self.assertEqual(out(fin.discount(200, 25))["Final price"], "150.00")
        self.assertEqual(out(fin.gst(1000, 18, "Add GST"))["Total incl. GST"], "1,180.00")

    def test_percent_change(self):
        self.assertIn("50", " ".join(v for _, v in fin.percent_change(100, 150).outputs))

    def test_invalid_input(self):
        with self.assertRaises(CalcError):
            fin.emi(-5, 10, 1)
        with self.assertRaises(CalcError):
            fin.emi("abc", 10, 1)
        with self.assertRaises(CalcError):
            fin.cagr(0, 100, 5)
        with self.assertRaises(CalcError):
            fin.discount(100, 150)

    def test_as_text_is_complete(self):
        text = fin.compound_interest(1000, 10, 2, "Yearly").as_text()
        self.assertIn("Formula", text)
        self.assertIn("Result", text)

    def test_no_binary_float_drift(self):
        # Decimal arithmetic: 0.1 + 0.2 style errors must not leak into money
        o = out(fin.simple_interest("0.1", 10, 3))
        self.assertEqual(o["Interest"], "0.03")


if __name__ == "__main__":
    unittest.main()
