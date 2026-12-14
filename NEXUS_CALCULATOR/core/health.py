"""core/health.py - BMI, calories, ideal weight, water.  General information only, not medical advice."""
from __future__ import annotations

from core.errors import CalcError

NOTE = "\nThis is general information, not medical advice. Ask a doctor about your health."


def _n(v: str, name: str, lo: float, hi: float) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise CalcError(f"'{name}' must be a number")
    if not lo <= x <= hi:
        raise CalcError(f"'{name}' should be between {lo:g} and {hi:g}")
    return x


def bmi(units: str, height: str, weight: str, height_in: str = "0") -> str:
    if units == "Imperial (ft, in, lb)":
        h = (_n(height, "height (feet)", 1, 8) * 12 + _n(height_in or "0", "height (inches)", 0, 11.99)) * 0.0254
        w = _n(weight, "weight (lb)", 20, 1500) * 0.45359237
    else:
        h = _n(height, "height (cm)", 50, 260) / 100
        w = _n(weight, "weight (kg)", 10, 700)
    b = w / (h * h)
    who = ("Underweight" if b < 18.5 else "Normal" if b < 25 else "Overweight" if b < 30 else "Obese class I" if b < 35
           else "Obese class II" if b < 40 else "Obese class III")
    asia = ("Underweight" if b < 18.5 else "Normal" if b < 23 else "Overweight (at risk)" if b < 25 else "Obese class I" if b < 30 else "Obese class II")
    lo, hi = 18.5 * h * h, 24.9 * h * h
    return (f"BMI = weight(kg) / height(m)²\n    = {w:.1f} / {h:.2f}²\n    = {b:.1f}\n\nWHO category        : {who}\n"
            f"Asian-Indian cut-offs: {asia}   (normal 18.5-22.9)\n\nHealthy weight for your height (BMI 18.5-24.9):\n"
            f"  {lo:.1f} kg to {hi:.1f} kg  ({lo * 2.20462:.0f} to {hi * 2.20462:.0f} lb)\n" + NOTE)


def calories(sex: str, age: str, height_cm: str, weight_kg: str, activity: str) -> str:
    a, h, w = _n(age, "age", 10, 100), _n(height_cm, "height (cm)", 100, 250), _n(weight_kg, "weight (kg)", 25, 300)
    bmr = 10 * w + 6.25 * h - 5 * a + (5 if sex == "Male" else -161)
    factors = {"Sedentary (little exercise)": 1.2, "Light (1-3 days/week)": 1.375, "Moderate (3-5 days/week)": 1.55,
               "Active (6-7 days/week)": 1.725, "Very active (physical job)": 1.9}
    tdee = bmr * factors.get(activity, 1.2)
    return (f"BMR (Mifflin-St Jeor) : {bmr:.0f} kcal/day  (energy at complete rest)\nActivity factor       : × {factors.get(activity, 1.2)}\n"
            f"Maintenance calories  : {tdee:.0f} kcal/day\n\nTo lose ~0.5 kg/week  : about {tdee - 500:.0f} kcal/day\n"
            f"To gain ~0.5 kg/week  : about {tdee + 500:.0f} kcal/day\n\nWater (rule of thumb) : about {w * 0.035:.1f} litres/day\n" + NOTE)


def ideal_weight(sex: str, height_cm: str) -> str:
    h = _n(height_cm, "height (cm)", 100, 250)
    inch_over = max(0.0, h / 2.54 - 60)
    devine = (50 if sex == "Male" else 45.5) + 2.3 * inch_over
    robinson = (52 if sex == "Male" else 49) + (1.9 if sex == "Male" else 1.7) * inch_over
    miller = (56.2 if sex == "Male" else 53.1) + (1.41 if sex == "Male" else 1.36) * inch_over
    return (f"Height {h:.0f} cm  ({h / 2.54 // 12:.0f} ft {h / 2.54 % 12:.1f} in)\n\nDevine formula    : {devine:.1f} kg\n"
            f"Robinson formula  : {robinson:.1f} kg\nMiller formula    : {miller:.1f} kg\n"
            f"BMI 18.5-24.9 range: {18.5 * (h / 100) ** 2:.1f} - {24.9 * (h / 100) ** 2:.1f} kg\n" + NOTE)
