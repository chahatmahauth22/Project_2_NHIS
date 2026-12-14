"""services/security.py - PIN lock: salted PBKDF2 hash (the PIN itself is never stored)."""
from __future__ import annotations

import hashlib
import hmac
import os
import re

ITER = 150_000


def valid_pin(pin: str) -> bool:
    return bool(re.fullmatch(r"\d{4,8}", pin or ""))


def make_hash(pin: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, ITER)
    return f"{salt.hex()}${dk.hex()}"


def check_pin(pin: str, stored: str) -> bool:
    try:
        salt_hex, hash_hex = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", (pin or "").encode(), bytes.fromhex(salt_hex), ITER)
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False
