"""core/date_tools.py - age, date differences, add/subtract, weekday."""
from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta
from typing import Tuple

from core.errors import CalcError

FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y/%m/%d", "%d %b %Y", "%d %B %Y")


def parse_date(text: str, name: str = "date") -> date:
    t = (text or "").strip()
    if t.lower() == "today":
        return date.today()
    for f in FORMATS:
        try:
            return datetime.strptime(t, f).date()
        except ValueError:
            pass
    raise CalcError(f"Could not read the {name} '{t}'. Use DD-MM-YYYY or YYYY-MM-DD, e.g. 15-08-2003")


def ymd_between(a: date, b: date) -> Tuple[int, int, int]:
    """Whole years, months, days from a to b (a <= b)."""
    y, m, d = b.year - a.year, b.month - a.month, b.day - a.day
    if d < 0:
        m -= 1
        pm, py = (b.month - 1 or 12), (b.year if b.month > 1 else b.year - 1)
        d += calendar.monthrange(py, pm)[1]
    if m < 0:
        y -= 1
        m += 12
    return y, m, d


def add_months(d: date, months: int) -> date:
    total = d.year * 12 + d.month - 1 + months
    y, m = divmod(total, 12)
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def working_days(a: date, b: date) -> int:
    days = (b - a).days
    full, extra = divmod(days, 7)
    count = full * 5
    for i in range(extra):
        if (a + timedelta(days=full * 7 + i)).weekday() < 5:
            count += 1
    return count


def age(dob_text: str, asof_text: str = "today") -> str:
    dob, today = parse_date(dob_text, "date of birth"), parse_date(asof_text or "today", "'as on' date")
    if dob > today:
        raise CalcError("The date of birth is after the 'as on' date")
    y, m, d = ymd_between(dob, today)
    days = (today - dob).days
    nxt = date(today.year, dob.month, min(dob.day, calendar.monthrange(today.year, dob.month)[1])) if not (dob.month == 2 and dob.day == 29) else date(today.year, 2, 28)
    if nxt < today:
        yy = today.year + 1
        nxt = date(yy, dob.month, min(dob.day, calendar.monthrange(yy, dob.month)[1]))
    to_bd = (nxt - today).days
    return (f"Born        : {dob:%A, %d %B %Y}\nAs on       : {today:%d %B %Y}\n\n"
            f"Age         : {y} years, {m} months, {d} days\n\n"
            f"In months   : {y * 12 + m}\nIn weeks    : {days // 7} weeks {days % 7} days\nIn days     : {days:,}\n"
            f"In hours    : {days * 24:,}\nIn minutes  : {days * 1440:,}\n\n"
            + ("Happy birthday today! 🎂" if to_bd == 0 else f"Next birthday: {nxt:%A, %d %B %Y}  (in {to_bd} days)"))


def difference(a_text: str, b_text: str):
    a, b = parse_date(a_text, "start date"), parse_date(b_text, "end date")
    sign = ""
    if a > b:
        a, b, sign = b, a, " (the second date is earlier)"
    y, m, d = ymd_between(a, b)
    days = (b - a).days
    text = (f"From {a:%a %d %b %Y} to {b:%a %d %b %Y}{sign}\n\nDifference   : {y} years, {m} months, {d} days\n"
            f"Total days   : {days:,}\nTotal weeks  : {days // 7} weeks {days % 7} days\nTotal months : {y * 12 + m} months {d} days\n"
            f"Working days : {working_days(a, b):,}  (Mon-Fri, end date excluded)\nWeekends     : {days - working_days(a, b):,} days")
    return text


def add_sub(date_text: str, years: str, months: str, days: str, mode: str) -> str:
    d = parse_date(date_text)
    try:
        yy, mm, dd = (int(float(v or 0)) for v in (years, months, days))
    except ValueError:
        raise CalcError("Years, months and days must be whole numbers")
    sgn = 1 if mode == "Add" else -1
    try:
        r = add_months(d, sgn * (yy * 12 + mm)) + timedelta(days=sgn * dd)
    except (OverflowError, ValueError):
        raise CalcError("That date is out of range")
    return (f"{d:%A, %d %B %Y}  {'+' if sgn > 0 else '−'}  {yy} years, {mm} months, {dd} days\n\n"
            f"Result: {r:%A, %d %B %Y}\n        {r:%d-%m-%Y}  |  {r:%Y-%m-%d}")


def day_info(date_text: str) -> str:
    d = parse_date(date_text)
    iso = d.isocalendar()
    return (f"{d:%A, %d %B %Y}\n\nDay of week   : {d:%A}\nDay of year   : {d.timetuple().tm_yday} of {366 if calendar.isleap(d.year) else 365}\n"
            f"ISO week      : week {iso[1]} of {iso[0]}\nQuarter       : Q{(d.month - 1) // 3 + 1}\n"
            f"Leap year     : {'yes' if calendar.isleap(d.year) else 'no'}\nDays in month : {calendar.monthrange(d.year, d.month)[1]}\n"
            f"Days from today: {(d - date.today()).days:+,}\n\n" + calendar.month(d.year, d.month))
