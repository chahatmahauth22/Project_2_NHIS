"""gui/pages/more_pages.py - Matrix, Statistics, Digital (number systems + logic), Dates and Health pages."""
from __future__ import annotations

from core import date_tools, digital, health, matrix_tools, statistics_tools as stats
from gui.pages.tool_page import FieldDef as F, ToolDef as T, ToolPage


def _gate(gate: str):
    note, header, rows = digital.gate_table(gate)
    lines = [note, "", "  ".join(header)] + ["-" * (3 * len(header))] + ["  ".join(str(v) for v in r) for r in rows]
    return "\n".join(lines), header, rows


# ============================================================================== Matrix
class MatrixPage(ToolPage):
    TITLE = "Matrix"
    SUBTITLE = "Exact matrix maths with fractions. One row per line, numbers separated by spaces (up to 8 x 8)."
    TOOLS = [
        T("Add, subtract, multiply (A, B)",
          [F("a", "Matrix A", "1 2\n3 4", "text", height=96), F("b", "Matrix B", "5 6\n7 8", "text", height=96),
           F("op", "Operation", "A × B", "choice", ("A + B", "A − B", "A × B", "A ⊙ B (element by element)"))],
          lambda a, b, op: matrix_tools.two_matrices(a, b, "A ⊙ B" if op.startswith("A ⊙") else op),
          "Sizes must match for + and −; for A × B the columns of A must equal the rows of B."),
        T("One matrix (det, inverse, rank …)",
          [F("a", "Matrix A", "2 1\n1 3", "text", height=110),
           F("op", "Operation", "Determinant", "choice",
             ("Determinant", "Inverse", "Transpose", "Rank", "Trace", "Power (Aⁿ)", "Eigenvalues",
              "Row-reduced (RREF)", "Adjoint (adjugate)", "Characteristic polynomial")),
           F("power", "Power n (for Aⁿ only)", "2")],
          lambda a, op, power: matrix_tools.one_matrix(a, op, power)),
        T("Solve equations  A·x = b",
          [F("a", "Coefficients A", "1 1\n1 -1", "text", height=96), F("b", "Constants b (one per line)", "5\n1", "text", height=70)],
          matrix_tools.linear_system,
          "Example: x + y = 5 and x − y = 1 → A = [1 1; 1 −1], b = [5; 1]."),
    ]


# ============================================================================== Statistics
class StatsPage(ToolPage):
    TITLE = "Statistics"
    SUBTITLE = "Descriptive statistics, regression, probability distributions, permutations and combinations."
    TOOLS = [
        T("Descriptive statistics", [F("data", "Numbers (spaces, commas or new lines)", "2 4 4 4 5 5 7 9", "text", height=110)],
          stats.describe, "Mean, median, mode, quartiles, variance, SD, skewness and more."),
        T("Regression & correlation",
          [F("x", "x values", "1 2 3 4 5", "text", height=60), F("y", "y values", "2 4 5 4 5", "text", height=60),
           F("predict", "Predict y for x = (optional)", "6")],
          stats.regression, "Least-squares line, correlation r and R²."),
        T("Binomial distribution", [F("n", "n (trials)", "10"), F("p", "p (success probability)", "0.5"), F("k", "k (successes)", "3")],
          stats.binomial),
        T("Poisson distribution", [F("lam", "λ (average rate)", "2"), F("k", "k (events)", "3")], stats.poisson),
        T("Normal distribution",
          [F("mu", "Mean μ", "50"), F("sigma", "Standard deviation σ", "10"), F("x1", "x", "60"), F("x2", "Second x (optional, for a range)", "70")],
          stats.normal),
        T("Permutations & combinations", [F("n", "n", "10"), F("r", "r", "3")], stats.counting),
    ]


# ============================================================================== Digital
class DigitalPage(ToolPage):
    TITLE = "Digital"
    SUBTITLE = "Number systems (binary, octal, decimal, hex), two's complement and logic gates for MCA."
    TOOLS = [
        T("Number system converter",
          [F("text", "Number", "45.625"), F("from_base", "Number is in", "Decimal (10)", "choice", tuple(digital.BASES)),
           F("bits", "Word size for two's complement", "8", "choice", ("8", "16", "32", "64"))],
          digital.convert, "Handles negatives and fractions, e.g. 101.101 in binary."),
        T("Binary / hex arithmetic",
          [F("a", "First number", "1011"), F("b", "Second number", "110"),
           F("base_name", "Both numbers are in", "Binary (2)", "choice", tuple(digital.BASES)),
           F("op", "Operation", "+", "choice", ("+", "−", "×", "÷"))],
          digital.arithmetic),
        T("Logic gate truth table",
          [F("gate", "Gate", "AND", "choice", ("AND", "OR", "NOT", "NAND", "NOR", "XOR", "XNOR"))], _gate),
        T("Boolean expression → truth table",
          [F("expr", "Expression", "A AND (B OR NOT C)")], digital.truth_table,
          "Use AND OR NOT XOR NAND NOR XNOR, or symbols  · + ' ⊕ ! & |.  A'B means (NOT A) AND B. "
          "Shows minterms, maxterms and the simplified form."),
    ]


# ============================================================================== Dates
class DatesPage(ToolPage):
    TITLE = "Dates"
    SUBTITLE = "Age, days between dates, add or subtract time, and day-of-week. Dates as DD-MM-YYYY or YYYY-MM-DD."
    TOOLS = [
        T("Age calculator", [F("dob", "Date of birth", "15-08-2003"), F("asof", "Age as on (or 'today')", "today")], date_tools.age),
        T("Days between two dates", [F("a", "From date", "01-01-2026"), F("b", "To date", "today")], date_tools.difference),
        T("Add / subtract time",
          [F("date_text", "Start date", "today"), F("mode", "Action", "Add", "choice", ("Add", "Subtract")),
           F("years", "Years", "0"), F("months", "Months", "0"), F("days", "Days", "90")],
          lambda date_text, mode, years, months, days: date_tools.add_sub(date_text, years, months, days, mode)),
        T("Day of the week & date facts", [F("date_text", "Date", "today")], date_tools.day_info),
    ]


# ============================================================================== Health
class HealthPage(ToolPage):
    TITLE = "Health"
    SUBTITLE = "BMI, daily calories and ideal weight. General information only, not medical advice."
    TOOLS = [
        T("BMI calculator",
          [F("units", "Units", "Metric (cm, kg)", "choice", ("Metric (cm, kg)", "Imperial (ft, in, lb)")),
           F("height", "Height (cm, or feet if imperial)", "170"), F("height_in", "Extra inches (imperial only)", "0"),
           F("weight", "Weight (kg, or lb if imperial)", "65")],
          lambda units, height, height_in, weight: health.bmi(units, height, weight, height_in)),
        T("Calories & water (BMR)",
          [F("sex", "Sex", "Male", "choice", ("Male", "Female")), F("age", "Age (years)", "22"),
           F("height_cm", "Height (cm)", "170"), F("weight_kg", "Weight (kg)", "65"),
           F("activity", "Activity", "Light (1-3 days/week)", "choice",
             ("Sedentary (little exercise)", "Light (1-3 days/week)", "Moderate (3-5 days/week)",
              "Active (6-7 days/week)", "Very active (physical job)"))],
          health.calories),
        T("Ideal body weight", [F("sex", "Sex", "Male", "choice", ("Male", "Female")), F("height_cm", "Height (cm)", "170")],
          health.ideal_weight),
    ]
