#!/usr/bin/env python3
"""Generate SYNTHETIC student submissions for testing the pipeline.

IMPORTANT: this data is invented.  Each query variant below was written by hand
(with a known mistake), so the "gold" label is known by construction.  It is only
a smoke test for the tooling.  It must NOT be reported as findings about real
students; the real study must use consented, anonymized submissions.

    python src/make_synthetic.py --n 90 --seed 42 --out data/sample_synthetic.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import random
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# exercise_id -> list of (sql, gold categories).  Empty gold list = a correct answer.
VARIANTS = {
    1: [
        ("SELECT name FROM student WHERE email IS NULL ORDER BY name", []),
        ("SELECT s.name FROM student s WHERE s.email IS NULL ORDER BY s.name", []),
        ("SELECT name FROM student WHERE email = NULL ORDER BY name", ["null_handling"]),
        ("SELECT name FROM student WHERE email = 'NULL' ORDER BY name", ["semantic"]),
        ("SELECT name FORM student WHERE email IS NULL ORDER BY name", ["syntax"]),
        ("SELECT name, FROM student WHERE email IS NULL ORDER BY name", ["syntax"]),
    ],
    2: [
        ("SELECT d.dept_name, COUNT(*) AS n FROM department d JOIN student s ON s.dept_id = d.dept_id GROUP BY d.dept_name HAVING COUNT(*) > 2 ORDER BY d.dept_name", []),
        ("SELECT d.dept_name, COUNT(*) AS n FROM department d JOIN student s ON s.dept_id = d.dept_id WHERE COUNT(*) > 2 GROUP BY d.dept_name ORDER BY d.dept_name", ["where_vs_having"]),
        ("SELECT d.dept_name, COUNT(*) AS n FROM department d JOIN student s ON s.dept_id = d.dept_id HAVING COUNT(*) > 2", ["aggregation"]),
        ("SELECT d.dept_name, COUNT(*) AS n FROM department d JOIN student s ON s.dept_id = d.dept_id GROUP BY d.dept_name HAVING d.dept_name <> 'Law' ORDER BY d.dept_name", ["where_vs_having"]),
        ("SELECT d.dept_name, COUNT(*) AS n FROM department d JOIN student s GROUP BY d.dept_name HAVING COUNT(*) > 2", ["join"]),
        ("SELECT d.dept_name, s.name, COUNT(*) AS n FROM department d JOIN student s ON s.dept_id = d.dept_id GROUP BY d.dept_name HAVING COUNT(*) > 2", ["aggregation"]),
    ],
    3: [
        ("SELECT s.name, c.title FROM student s JOIN enrollment e ON e.student_id = s.student_id JOIN course c ON c.course_id = e.course_id WHERE c.title = 'Database Systems' ORDER BY s.name", []),
        ("SELECT s.name, c.title FROM student s, enrollment e, course c WHERE s.student_id = e.student_id AND e.course_id = c.course_id AND c.title = 'Database Systems' ORDER BY s.name", []),
        ("SELECT s.name, c.title FROM student s, enrollment e, course c WHERE c.title = 'Database Systems' ORDER BY s.name", ["join"]),
        ("SELECT s.name, c.title FROM student s JOIN enrollment e ON e.student_id = s.student_id JOIN course c WHERE c.title = 'Database Systems' ORDER BY s.name", ["join"]),
        ("SELECT s.name, c.title FROM student s JOIN enrollment e ON e.student_id = c.course_id JOIN course c ON c.course_id = e.course_id WHERE c.title = 'Database Systems' ORDER BY s.name", ["join"]),
        ("SELECT s.name, c.title FROM student s JOIN enrollment e ON e.student_id = s.student_id JOIN course c ON c.course_id = e.course_id WHERE c.title = \"Database Systems\" ORDER BY s.name", ["syntax"]),
        ("SELECT s.name c.title FROM student s JOIN enrollment e ON e.student_id = s.student_id JOIN course c ON c.course_id = e.course_id WHERE c.title = 'Database Systems' ORDER BY s.name", ["syntax"]),
    ],
    4: [
        ("SELECT name FROM student WHERE cgpa = (SELECT MAX(cgpa) FROM student) ORDER BY name", []),
        ("SELECT name FROM student ORDER BY cgpa DESC LIMIT 1", ["semantic"]),
        ("SELECT name FROM student WHERE cgpa = (SELECT cgpa FROM student WHERE cgpa > 3.9) ORDER BY name", ["subquery"]),
        ("SELECT name FROM student WHERE cgpa = MAX(cgpa)", ["where_vs_having"]),
        ("SELECT name FROM student WHERE cgpa IN (SELECT MAX(cgpa), MIN(cgpa) FROM student)", ["subquery"]),
        ("SELECT name FROM (SELECT name, cgpa FROM student) WHERE cgpa = (SELECT MAX(cgpa) FROM student) ORDER BY name", ["subquery"]),
        ("SELECT name FROM student WHERE cgpa = (SELECT MAX(cgpa) FROM student ORDER BY name", ["syntax"]),
    ],
    5: [
        ("SELECT s.name FROM student s WHERE NOT EXISTS (SELECT 1 FROM enrollment e WHERE e.student_id = s.student_id) ORDER BY s.name", []),
        ("SELECT s.name FROM student s LEFT JOIN enrollment e ON e.student_id = s.student_id WHERE e.student_id IS NULL ORDER BY s.name", []),
        ("SELECT s.name FROM student s LEFT JOIN enrollment e ON e.student_id = s.student_id WHERE e.student_id = NULL ORDER BY s.name", ["null_handling"]),
        ("SELECT name FROM student WHERE student_id NOT IN (SELECT student_id FROM enrollment) ORDER BY name", []),
        ("SELECT s.name FROM student s JOIN enrollment e ON e.student_id = s.student_id WHERE e.course_id IS NULL ORDER BY s.name", ["join"]),
    ],
    6: [
        ("SELECT d.dept_name, AVG(e.grade_point) AS avg_gp FROM department d JOIN student s ON s.dept_id = d.dept_id JOIN enrollment e ON e.student_id = s.student_id GROUP BY d.dept_name ORDER BY d.dept_name", []),
        ("SELECT dept_name, AVG(grade_point) AS avg_gp FROM department NATURAL JOIN student NATURAL JOIN enrollment GROUP BY dept_name ORDER BY dept_name", []),
        ("SELECT d.dept_name, AVG(e.grade_point) AS avg_gp FROM department d JOIN student s ON s.dept_id = d.dept_id JOIN enrollment e ON e.student_id = s.student_id", ["aggregation"]),
        ("SELECT d.dept_name, s.name, AVG(e.grade_point) AS avg_gp FROM department d JOIN student s ON s.dept_id = d.dept_id JOIN enrollment e ON e.student_id = s.student_id GROUP BY d.dept_name", ["aggregation"]),
        ("SELECT d.dept_name, AVG(e.grade_point) AS avg_gp FROM department d, student s, enrollment e GROUP BY d.dept_name", ["join"]),
    ],
    7: [
        ("SELECT s.name FROM student s JOIN department d ON d.dept_id = s.dept_id WHERE (d.dept_name = 'CSE' OR d.dept_name = 'EEE') AND s.cgpa >= 3.0 ORDER BY s.name", []),
        ("SELECT s.name FROM student s JOIN department d ON d.dept_id = s.dept_id WHERE d.dept_name IN ('CSE', 'EEE') AND s.cgpa >= 3.0 ORDER BY s.name", []),
        ("SELECT s.name FROM student s JOIN department d ON d.dept_id = s.dept_id WHERE d.dept_name = 'CSE' OR d.dept_name = 'EEE' AND s.cgpa >= 3.0 ORDER BY s.name", ["logic"]),
        ("SELECT s.name FROM student s JOIN department d ON d.dept_id = s.dept_id WHERE s.cgpa >= 3.0 AND (d.dept_name <> 'CSE' OR d.dept_name <> 'EEE') ORDER BY s.name", ["logic"]),
        ("SELECT s.name FROM student s JOIN department d ON d.dept_id = s.dept_id WHERE d.dept_name = 'CSE' AND d.dept_name = 'EEE' AND s.cgpa >= 3.0 ORDER BY s.name", ["logic"]),
    ],
    8: [
        ("SELECT title FROM course WHERE credit BETWEEN 2 AND 3 ORDER BY title", []),
        ("SELECT title FROM course WHERE credit >= 2 AND credit <= 3 ORDER BY title", []),
        ("SELECT title FROM course WHERE credit BETWEEN 3 AND 2 ORDER BY title", ["logic"]),
        ("SELECT title FROM course WHERE credit > 2 AND credit < 3 ORDER BY title", ["logic"]),
        ("SELECT title FROM course WHERE credit BETWEEN 2 OR 3 ORDER BY title", ["syntax"]),
    ],
    9: [
        ("SELECT name FROM student WHERE name LIKE 'A%' ORDER BY name", []),
        ("SELECT name FROM student WHERE SUBSTR(name, 1, 1) = 'A' ORDER BY name", []),
        ("SELECT name FROM student WHERE name LIKE 'A' ORDER BY name", ["logic"]),
        ("SELECT name FROM student WHERE name = 'A%' ORDER BY name", ["logic"]),
        ("SELECT name FROM student WHERE name LIKE 'A%", ["syntax"]),
    ],
}


def add_noise(sql: str, rng: random.Random) -> str:
    """Harmless surface changes (never alter string literals)."""
    if rng.random() < 0.3:
        sql = sql.replace(" FROM ", "\nFROM ", 1)
    if rng.random() < 0.5:
        sql += ";"
    return sql


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=90)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--p-correct", type=float, default=0.4)
    ap.add_argument("--out", default=str(ROOT / "data" / "sample_synthetic.csv"))
    args = ap.parse_args(argv)

    rng = random.Random(args.seed)
    anon_ids = [hashlib.sha256(f"synthetic-{i}".encode()).hexdigest()[:12] for i in range(18)]
    start = datetime(2026, 10, 5, 9, 0)
    rows = []
    for k in range(1, args.n + 1):
        ex = rng.choice(sorted(VARIANTS))
        correct = [v for v in VARIANTS[ex] if not v[1]]
        wrong = [v for v in VARIANTS[ex] if v[1]]
        sql, gold = rng.choice(correct) if (rng.random() < args.p_correct or not wrong) else rng.choice(wrong)
        sql = add_noise(sql, rng)
        ts = start + timedelta(minutes=rng.randint(0, 60 * 24 * 20))
        rows.append({
            "submission_id": k,
            "anon_id": rng.choice(anon_ids),
            "exercise_id": ex,
            "submitted_at": ts.strftime("%Y-%m-%d %H:%M:%S"),
            "sql_text": sql,
            "gold_labels": "|".join(gold),
            "annotator": "SYNTHETIC-by-construction",
        })
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} synthetic submissions to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
