"""services/chat_store.py - keeps the AI chat between sessions in ~/.nexus/chat.json."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

MAX_LINES = 300


def _path() -> Path:
    return Path.home() / ".nexus" / "chat.json"


def load(path: Path = None) -> Tuple[List[Dict[str, str]], List[Dict[str, str]]]:
    """(transcript lines, model history).  Empty lists if nothing valid is stored."""
    try:
        data = json.loads((path or _path()).read_text(encoding="utf-8"))
        lines = [l for l in data.get("lines", []) if isinstance(l, dict) and "tag" in l and "text" in l]
        hist = [h for h in data.get("history", []) if isinstance(h, dict) and h.get("role") in ("user", "assistant")]
        return lines[-MAX_LINES:], hist
    except Exception:
        return [], []


def save(lines: List[Dict[str, str]], history: List[Dict[str, str]], path: Path = None) -> None:
    p = path or _path()
    try:
        p.parent.mkdir(exist_ok=True)
        p.write_text(json.dumps({"lines": lines[-MAX_LINES:], "history": history[-30:]}, ensure_ascii=False),
                     encoding="utf-8")
    except OSError:
        pass


def clear(path: Path = None) -> None:
    try:
        (path or _path()).unlink()
    except OSError:
        pass
