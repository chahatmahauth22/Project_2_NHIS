"""
core/unit_converter.py - unit conversion (Phase 7)

Each category stores a factor that converts one unit into the category's base
unit (metre, kilogram, ...). Temperature is handled separately because it is
not a simple multiplication.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from core.errors import CalcError

# unit -> factor to base unit
_FACTORS: Dict[str, Dict[str, float]] = {
    "Length": {  # base: metre
        "mm": 0.001, "cm": 0.01, "m": 1.0, "km": 1000.0,
        "in": 0.0254, "ft": 0.3048, "yd": 0.9144, "mi": 1609.344, "nmi": 1852.0,
    },
    "Weight": {  # base: kilogram
        "mg": 1e-6, "g": 0.001, "kg": 1.0, "tonne": 1000.0,
        "oz": 0.028349523125, "lb": 0.45359237, "stone": 6.35029318,
    },
    "Speed": {  # base: metre/second
        "m/s": 1.0, "km/h": 1000 / 3600, "mph": 0.44704, "knot": 1852 / 3600, "ft/s": 0.3048,
    },
    "Area": {  # base: square metre
        "mm²": 1e-6, "cm²": 1e-4, "m²": 1.0, "ha": 10000.0, "km²": 1e6,
        "in²": 0.00064516, "ft²": 0.09290304, "yd²": 0.83612736,
        "acre": 4046.8564224, "mi²": 2589988.110336,
    },
    "Volume": {  # base: litre
        "mL": 0.001, "L": 1.0, "m³": 1000.0,
        "tsp (US)": 0.00492892159375, "tbsp (US)": 0.01478676478125,
        "fl oz (US)": 0.0295735295625, "cup (US)": 0.2365882365,
        "pint (US)": 0.473176473, "gallon (US)": 3.785411784,
    },
    "Time": {  # base: second
        "ms": 0.001, "s": 1.0, "min": 60.0, "h": 3600.0, "day": 86400.0,
        "week": 604800.0, "year (365 d)": 31536000.0,
    },
    "Data storage": {  # base: byte
        "bit": 0.125, "byte": 1.0,
        "KB": 1e3, "MB": 1e6, "GB": 1e9, "TB": 1e12,
        "KiB": 1024.0, "MiB": 1024.0 ** 2, "GiB": 1024.0 ** 3, "TiB": 1024.0 ** 4,
    },
    "Energy": {  # base: joule
        "J": 1.0, "kJ": 1000.0, "cal": 4.184, "kcal": 4184.0,
        "Wh": 3600.0, "kWh": 3.6e6, "BTU": 1055.05585262,
    },
    "Pressure": {  # base: pascal
        "Pa": 1.0, "kPa": 1000.0, "bar": 100000.0, "atm": 101325.0,
        "psi": 6894.757293168, "mmHg": 133.322387415,
    },
}
TEMPERATURE_UNITS = ["°C", "°F", "K"]

CATEGORIES: List[str] = ["Length", "Weight", "Temperature", "Speed", "Area",
                         "Volume", "Time", "Data storage", "Energy", "Pressure"]


def units_for(category: str) -> List[str]:
    if category == "Temperature":
        return list(TEMPERATURE_UNITS)
    if category not in _FACTORS:
        raise CalcError(f"Unknown category '{category}'")
    return list(_FACTORS[category])


def _to_celsius(v: float, unit: str) -> float:
    if unit == "°C":
        return v
    if unit == "°F":
        return (v - 32) * 5 / 9
    return v - 273.15


def _from_celsius(c: float, unit: str) -> float:
    if unit == "°C":
        return c
    if unit == "°F":
        return c * 9 / 5 + 32
    return c + 273.15


def convert(category: str, value: float, from_unit: str, to_unit: str) -> float:
    if category == "Temperature":
        if from_unit not in TEMPERATURE_UNITS or to_unit not in TEMPERATURE_UNITS:
            raise CalcError("Unknown temperature unit")
        c = _to_celsius(value, from_unit)
        if c < -273.15 - 1e-9:
            raise CalcError("Temperature is below absolute zero")
        return _from_celsius(c, to_unit)
    table = _FACTORS.get(category)
    if table is None:
        raise CalcError(f"Unknown category '{category}'")
    if from_unit not in table or to_unit not in table:
        raise CalcError("Unknown unit")
    return value * table[from_unit] / table[to_unit]


# ---------------------------------------------------------------- aliases (for natural language)
_ALIASES = {
    "millimetre": "mm", "millimeter": "mm", "millimetres": "mm", "millimeters": "mm",
    "centimetre": "cm", "centimeter": "cm", "centimetres": "cm", "centimeters": "cm",
    "metre": "m", "meter": "m", "metres": "m", "meters": "m",
    "kilometre": "km", "kilometer": "km", "kilometres": "km", "kilometers": "km", "kms": "km",
    "inch": "in", "inches": "in", "foot": "ft", "feet": "ft", "yard": "yd", "yards": "yd",
    "mile": "mi", "miles": "mi", "nautical mile": "nmi", "nautical miles": "nmi",
    "milligram": "mg", "milligrams": "mg", "gram": "g", "grams": "g",
    "kilogram": "kg", "kilograms": "kg", "kgs": "kg", "kilo": "kg", "kilos": "kg",
    "tonne": "tonne", "tonnes": "tonne", "ton": "tonne", "tons": "tonne",
    "ounce": "oz", "ounces": "oz", "pound": "lb", "pounds": "lb", "lbs": "lb",
    "kmph": "km/h", "kph": "km/h", "kmh": "km/h", "km/hr": "km/h",
    "miles per hour": "mph", "knots": "knot",
    "litre": "L", "liter": "L", "litres": "L", "liters": "L", "l": "L",
    "millilitre": "mL", "milliliter": "mL", "millilitres": "mL", "milliliters": "mL", "ml": "mL",
    "gallon": "gallon (US)", "gallons": "gallon (US)", "cup": "cup (US)", "cups": "cup (US)",
    "second": "s", "seconds": "s", "sec": "s", "minute": "min", "minutes": "min",
    "hour": "h", "hours": "h", "hr": "h", "hrs": "h", "days": "day", "weeks": "week",
    "years": "year (365 d)", "year": "year (365 d)",
    "kilobyte": "KB", "kilobytes": "KB", "megabyte": "MB", "megabytes": "MB",
    "gigabyte": "GB", "gigabytes": "GB", "terabyte": "TB", "terabytes": "TB", "bytes": "byte",
    "joule": "J", "joules": "J", "calorie": "cal", "calories": "cal", "kilocalories": "kcal",
    "kilowatt hour": "kWh", "kilowatt hours": "kWh", "kwh": "kWh", "wh": "Wh",
    "pascal": "Pa", "pascals": "Pa", "atmosphere": "atm", "atmospheres": "atm",
    "celsius": "°C", "centigrade": "°C", "c": "°C", "fahrenheit": "°F", "f": "°F",
    "kelvin": "K", "k": "K", "degrees celsius": "°C", "degrees fahrenheit": "°F",
    "acres": "acre", "hectare": "ha", "hectares": "ha",
}


def find_unit(word: str) -> Optional[Tuple[str, str]]:
    """Return (category, unit) for a unit name or alias, or None."""
    w = word.strip().lower().rstrip(".")
    if not w:
        return None
    canonical = _ALIASES.get(w)
    candidates = [canonical] if canonical else []
    candidates.append(word.strip())
    for cand in candidates:
        if cand is None:
            continue
        if cand in TEMPERATURE_UNITS:
            return "Temperature", cand
        for cat, table in _FACTORS.items():
            for unit in table:
                if unit == cand or unit.lower() == cand.lower():
                    return cat, unit
    return None
