"""
services/currency_api.py - currency rates (Phase 7)

Rules this module follows:
  * Rates fetched successfully in THIS session are labelled LIVE.
  * If the network is unavailable, the last saved rates are used and are
    clearly labelled OFFLINE with the date they were fetched - never LIVE.
  * With no network and no saved rates, conversion is unavailable (the app
    does not invent numbers).
  * Every API response is validated before it is trusted.

Only the standard library is used (urllib), so no extra package is required.
Network calls are blocking: the GUI runs them in a background thread.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from core.errors import CalcError

log = logging.getLogger(__name__)

# (code, name) - shown in the drop-downs; any other code in the feed also works
COMMON_CURRENCIES: List[Tuple[str, str]] = [
    ("INR", "Indian Rupee"), ("USD", "US Dollar"), ("EUR", "Euro"), ("GBP", "British Pound"),
    ("JPY", "Japanese Yen"), ("CAD", "Canadian Dollar"), ("AUD", "Australian Dollar"),
    ("CHF", "Swiss Franc"), ("CNY", "Chinese Yuan"), ("SGD", "Singapore Dollar"),
    ("AED", "UAE Dirham"), ("NZD", "New Zealand Dollar"), ("ZAR", "South African Rand"),
    ("SEK", "Swedish Krona"), ("HKD", "Hong Kong Dollar"), ("KRW", "South Korean Won"),
    ("SAR", "Saudi Riyal"), ("MYR", "Malaysian Ringgit"), ("THB", "Thai Baht"),
    ("BDT", "Bangladeshi Taka"), ("LKR", "Sri Lankan Rupee"), ("NPR", "Nepalese Rupee"),
]
REQUIRED = {"USD", "EUR", "GBP", "INR", "JPY", "CAD", "AUD"}

PRIMARY_URL = "https://open.er-api.com/v6/latest/USD"
SECONDARY_URL = "https://api.frankfurter.app/latest?from=USD"
TIMEOUT = 8


@dataclass
class RateSet:
    rates: Dict[str, float]            # units of currency per 1 USD
    fetched_at: datetime               # when WE downloaded it (UTC)
    source: str
    live: bool                         # True only if fetched in this session
    provider_time: Optional[str] = None

    @property
    def label(self) -> str:
        when = self.fetched_at.astimezone().strftime("%d %b %Y, %H:%M")
        if self.live:
            return f"LIVE - fetched {when} from {self.source}"
        return f"OFFLINE - saved rates from {when} (not live)"


def default_cache_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home())
        return base / "NEXUS" / "rates_cache.json"
    return Path.home() / ".nexus" / "rates_cache.json"


# ------------------------------------------------------------------ validation
def validate_rates(rates) -> Dict[str, float]:
    """Return a clean {code: rate} dict or raise ValueError."""
    if not isinstance(rates, dict) or len(rates) < 5:
        raise ValueError("rates missing")
    clean: Dict[str, float] = {}
    for code, val in rates.items():
        if (isinstance(code, str) and len(code) == 3 and code.isalpha()
                and isinstance(val, (int, float)) and not isinstance(val, bool)
                and 0 < val < 1e12):
            clean[code.upper()] = float(val)
    clean.setdefault("USD", 1.0)
    if not REQUIRED.issubset(clean):
        raise ValueError("required currencies missing")
    return clean


def parse_primary(payload: dict) -> Tuple[Dict[str, float], Optional[str]]:
    if not isinstance(payload, dict) or payload.get("result") != "success":
        raise ValueError("provider reported failure")
    rates = validate_rates(payload.get("rates"))
    return rates, payload.get("time_last_update_utc")


def parse_secondary(payload: dict) -> Tuple[Dict[str, float], Optional[str]]:
    if not isinstance(payload, dict) or payload.get("base") != "USD":
        raise ValueError("unexpected base currency")
    rates = validate_rates(payload.get("rates"))
    return rates, payload.get("date")


def _http_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "NEXUS-Calculator/1.0"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:      # nosec - fixed https URLs
        if resp.status != 200:
            raise ValueError(f"HTTP {resp.status}")
        raw = resp.read(2_000_000)
    return json.loads(raw.decode("utf-8"))


# ------------------------------------------------------------------ service
class CurrencyService:
    def __init__(self, cache_path: Optional[os.PathLike] = None,
                 fetch_json: Callable[[str], dict] = _http_json):
        self.cache_path = Path(cache_path) if cache_path else default_cache_path()
        self._fetch_json = fetch_json
        self.current: Optional[RateSet] = self._load_cache()
        self.last_error = ""

    # ---- cache ----
    def _load_cache(self) -> Optional[RateSet]:
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
            rates = validate_rates(data["rates"])
            fetched = datetime.fromisoformat(data["fetched_at"])
            return RateSet(rates, fetched, data.get("source", "saved copy"), live=False)
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _save_cache(self, rs: RateSet) -> None:
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"rates": rs.rates, "fetched_at": rs.fetched_at.isoformat(),
                                       "source": rs.source}), encoding="utf-8")
            os.replace(tmp, self.cache_path)
        except OSError as exc:
            log.warning("Could not save rate cache (%s)", exc)

    # ---- network ----
    def refresh(self) -> RateSet:
        """Try to download fresh rates. Always returns usable rates or raises CalcError."""
        errors = []
        for name, url, parser in (("open.er-api.com", PRIMARY_URL, parse_primary),
                                  ("frankfurter.app", SECONDARY_URL, parse_secondary)):
            try:
                rates, provider_time = parser(self._fetch_json(url))
                rs = RateSet(rates, datetime.now(timezone.utc), name, True, provider_time)
                self.current, self.last_error = rs, ""
                self._save_cache(rs)
                return rs
            except (urllib.error.URLError, OSError, TimeoutError) as exc:
                errors.append(f"{name}: no connection")
            except (ValueError, KeyError, TypeError) as exc:
                errors.append(f"{name}: invalid response")
        self.last_error = "; ".join(errors)
        if self.current is not None:
            self.current = RateSet(self.current.rates, self.current.fetched_at,
                                   self.current.source, live=False, provider_time=self.current.provider_time)
            return self.current
        raise CalcError("No internet connection and no saved exchange rates are available")

    # ---- conversion ----
    def convert(self, amount: float, from_code: str, to_code: str) -> Tuple[float, float]:
        """Returns (converted amount, rate for 1 unit)."""
        if self.current is None:
            raise CalcError("Exchange rates are not available yet - connect to the internet and refresh")
        r = self.current.rates
        f, t = from_code.upper(), to_code.upper()
        if f not in r or t not in r:
            raise CalcError("That currency is not available in the rate feed")
        rate = r[t] / r[f]
        return amount * rate, rate
