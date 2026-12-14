"""
database/history_manager.py - calculation HISTORY (Phase 5)

Persistent (SQLite), searchable, filterable by date, sortable. Completely
independent of the in-memory calculation tape. All SQL uses bound parameters.
"""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional, Sequence

from core.errors import CalcError
from database.db_manager import Database

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_ROWS = 2000


@dataclass
class HistoryRow:
    id: int
    expression: str
    result: str
    mode: str
    created_at: str


def _check_date(value: Optional[str], label: str) -> Optional[str]:
    if value is None or not value.strip():
        return None
    value = value.strip()
    if not _DATE_RE.match(value):
        raise CalcError(f"{label} must look like 2026-12-31")
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise CalcError(f"{label} is not a real date")
    return value


class HistoryManager:
    def __init__(self, db: Database):
        self.db = db

    def add(self, expression: str, result: str, mode: str = "Standard") -> Optional[int]:
        try:
            cur = self.db.execute(
                "INSERT INTO history (expression, result, mode, created_at) VALUES (?, ?, ?, ?)",
                (expression, result, mode, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            )
            return cur.lastrowid
        except sqlite3.Error:
            return None

    def list(self, search: str = "", date_from: Optional[str] = None,
             date_to: Optional[str] = None, newest_first: bool = True,
             limit: int = MAX_ROWS) -> List[HistoryRow]:
        date_from = _check_date(date_from, "'From' date")
        date_to = _check_date(date_to, "'To' date")
        where, params = [], []
        if search and search.strip():
            like = "%" + search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
            where.append("(expression LIKE ? ESCAPE '\\' OR result LIKE ? ESCAPE '\\')")
            params += [like, like]
        if date_from:
            where.append("created_at >= ?")
            params.append(date_from + " 00:00:00")
        if date_to:
            where.append("created_at <= ?")
            params.append(date_to + " 23:59:59")
        sql = "SELECT id, expression, result, mode, created_at FROM history"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY created_at %s, id %s LIMIT ?" % (("DESC", "DESC") if newest_first else ("ASC", "ASC"))
        params.append(int(limit))
        try:
            rows = self.db.query(sql, params)
        except sqlite3.Error:
            return []
        return [HistoryRow(r["id"], r["expression"], r["result"], r["mode"], r["created_at"]) for r in rows]

    def delete(self, ids: Sequence[int]) -> int:
        ids = [int(i) for i in ids]
        if not ids:
            return 0
        marks = ",".join("?" * len(ids))
        try:
            return self.db.execute(f"DELETE FROM history WHERE id IN ({marks})", ids).rowcount
        except sqlite3.Error:
            return 0

    def clear(self) -> None:
        try:
            self.db.execute("DELETE FROM history")
        except sqlite3.Error:
            pass

    def count(self) -> int:
        try:
            return self.db.query("SELECT COUNT(*) AS n FROM history")[0]["n"]
        except sqlite3.Error:
            return 0
