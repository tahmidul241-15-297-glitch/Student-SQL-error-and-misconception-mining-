#!/usr/bin/env python3
"""Run the checker pipeline over a CSV of submissions and write tool labels.

Input  CSV columns : submission_id, anon_id, exercise_id, submitted_at, sql_text, ...
Output CSV columns : submission_id, rule_ids, categories, exec_status, exec_note, feedback

Category assignment
-------------------
1. Every static rule that fires contributes its category.
2. The execution check adds a *semantic* label only when no static rule fired
   but the query still returned the wrong result (or failed to run).  A SQLite
   "syntax error" without any static hit is labelled *syntax*.

    python src/analyze.py --submissions data/sample_synthetic.csv --out results/tool_labels.csv
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import checker
import semantic

ROOT = Path(__file__).resolve().parent.parent


def analyze_row(conn, reference_sql: str, sql_text: str) -> dict:
    hits = checker.check(sql_text)
    ex = semantic.compare(conn, reference_sql, sql_text)
    cats = set(h.category for h in hits)
    rule_ids = [h.rule_id for h in hits]
    messages = [h.message for h in hits]
    if not hits:
        if ex["status"] == "error":
            if "syntax error" in ex["note"]:
                cats.add("syntax")
            else:
                cats.add("semantic")
                rule_ids.append("SEM_EXEC_ERROR")
                messages.append(f"The query does not run: {ex['note']}.")
        elif ex["status"] == "mismatch":
            cats.add("semantic")
            rule_ids.append("SEM_RESULT_MISMATCH")
            messages.append("The query runs but its result differs from the expected answer; re-read the question.")
    return {
        "rule_ids": "|".join(rule_ids),
        "categories": "|".join(c for c in checker.CATEGORIES if c in cats),
        "exec_status": ex["status"],
        "exec_note": ex["note"],
        "feedback": " || ".join(messages),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--submissions", default=str(ROOT / "data" / "sample_synthetic.csv"))
    ap.add_argument("--exercises", default=str(ROOT / "data" / "exercises.json"))
    ap.add_argument("--out", default=str(ROOT / "results" / "tool_labels.csv"))
    args = ap.parse_args(argv)

    exercises = {e["exercise_id"]: e for e in json.loads(Path(args.exercises).read_text(encoding="utf-8"))}
    conn = semantic.build_db()
    rows_out = []
    with open(args.submissions, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ref = exercises[int(row["exercise_id"])]["reference_sql"]
            res = analyze_row(conn, ref, row["sql_text"])
            rows_out.append({"submission_id": row["submission_id"], **res})

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["submission_id", "rule_ids", "categories", "exec_status", "exec_note", "feedback"])
        w.writeheader()
        w.writerows(rows_out)
    flagged = sum(1 for r in rows_out if r["categories"])
    print(f"Analyzed {len(rows_out)} submissions; {flagged} flagged. Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
