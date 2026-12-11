#!/usr/bin/env python3
"""Execution-based check: run the student query and the reference query on the
sample database (SQLite, in memory) and compare result sets.

Why SQLite?  It ships with Python, so the pipeline needs no server.  The price is
that SQLite is more lenient than PostgreSQL (it accepts "double-quoted strings",
bare columns next to aggregates, JOIN without ON ...).  Those mistakes are
caught by the static rules in checker.py instead.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DB_SQL = ROOT / "data" / "sample_university.sql"


def build_db() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.executescript(SAMPLE_DB_SQL.read_text(encoding="utf-8"))
    conn.execute("PRAGMA query_only = ON")  # students' SQL can never modify the data
    return conn


def _run(conn: sqlite3.Connection, sql: str):
    stripped = sql.strip().rstrip(";").strip()
    if not stripped.upper().startswith(("SELECT", "WITH")):
        return None, "only SELECT queries are executed"
    try:
        return conn.execute(stripped).fetchall(), None
    except sqlite3.Error as exc:
        return None, str(exc)


def _norm(rows, ordered: bool):
    cleaned = [tuple(round(c, 6) if isinstance(c, float) else c for c in r) for r in rows]
    return cleaned if ordered else sorted(cleaned, key=repr)


def compare(conn: sqlite3.Connection, reference_sql: str, student_sql: str) -> dict:
    """Return {'status': 'match'|'mismatch'|'error', 'note': str}."""
    ref_rows, ref_err = _run(conn, reference_sql)
    if ref_err:
        raise ValueError(f"reference query failed: {ref_err}")
    got, err = _run(conn, student_sql)
    if err:
        return {"status": "error", "note": err}
    ordered = "ORDER BY" in reference_sql.upper()
    if _norm(ref_rows, ordered) == _norm(got, ordered):
        return {"status": "match", "note": ""}
    return {"status": "mismatch", "note": f"expected {len(ref_rows)} row(s), got {len(got)}"}
