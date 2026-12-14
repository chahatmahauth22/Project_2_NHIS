"""services/tool_history.py - per-tab history for Matrix, Stats, Digital, Dates and Health (kept in tool_history.json)."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Dict, List

MAX_PER_PAGE = 200


def summarize(text: str, limit: int = 60) -> str:
    """One short line that tells what the result was."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    pick = next((ln for ln in lines if re.search(r"[=:≈]", ln) and not ln.endswith(("=", ":")) and len(ln) > 3 and not ln.startswith("[")),
                " ".join(lines[-3:]))                          # e.g. the last rows of a result matrix
    pick = re.sub(r"\s{2,}", " ", pick)
    return pick if len(pick) <= limit else pick[: limit - 1] + "…"


class ToolHistory:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._data: List[Dict] = self._load()

    def _load(self) -> List[Dict]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return [e for e in data if isinstance(e, dict) and {"page", "tool", "inputs", "result", "when"} <= set(e)]
        except Exception:
            return []

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._data, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def add(self, page: str, tool: str, inputs: Dict[str, str], text: str) -> None:
        self._data = [e for e in self._data                    # same calculation again: keep one copy, the newest
                      if not (e["page"] == page and e["tool"] == tool and e["inputs"] == inputs)]
        self._data.append({"page": page, "tool": tool, "inputs": inputs, "result": summarize(text), "text": text,
                           "when": time.strftime("%Y-%m-%d %H:%M")})
        mine = [e for e in self._data if e["page"] == page]
        for old in mine[:-MAX_PER_PAGE]:
            self._data.remove(old)
        self._save()

    def entries(self, page: str) -> List[Dict]:
        """Newest first."""
        return [e for e in reversed(self._data) if e["page"] == page]

    def delete(self, entry: Dict) -> None:
        if entry in self._data:
            self._data.remove(entry)
            self._save()

    def clear(self, page: str) -> int:
        n = len([e for e in self._data if e["page"] == page])
        self._data = [e for e in self._data if e["page"] != page]
        self._save()
        return n
