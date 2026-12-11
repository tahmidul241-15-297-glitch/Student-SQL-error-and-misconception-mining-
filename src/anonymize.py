#!/usr/bin/env python3
"""Anonymize raw practice-exercise submissions BEFORE they enter the repository.

Input CSV (raw, never commit it): student_id, exercise_id, submitted_at, sql_text
(any other columns such as name or email are dropped).
Output CSV: submission_id, anon_id, exercise_id, submitted_at, sql_text

What it does
  * replaces student_id by a 12-hex-character keyed hash (HMAC-SHA256);
    the key is read from the environment variable SQLMISC_SALT and is never stored in the repo
  * redacts e-mail addresses, long digit strings and university-ID-like patterns inside sql_text
  * drops every column that is not whitelisted

Always skim the output by eye: automatic redaction cannot catch a name typed
inside a string literal, for example WHERE name = 'Rahim'.

    export SQLMISC_SALT="a long random secret kept by the team lead"
    python src/anonymize.py --in data/raw/submissions_raw.csv --out data/submissions_anon.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import hmac
import os
import re
import sys

PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"), "<EMAIL>"),
    (re.compile(r"\b\d{2,3}-\d{2}-\d{3,4}\b"), "<ID>"),   # e.g. 232-15-886
    (re.compile(r"\b\d{9,}\b"), "<ID>"),                  # long numeric IDs
]


def redact(sql: str) -> str:
    for pat, repl in PATTERNS:
        sql = pat.sub(repl, sql)
    return sql


def pseudonym(student_id: str, salt: str) -> str:
    return hmac.new(salt.encode(), student_id.strip().encode(), hashlib.sha256).hexdigest()[:12]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    salt = os.environ.get("SQLMISC_SALT", "")
    if len(salt) < 16:
        print("Set SQLMISC_SALT to a secret of at least 16 characters (see README).", file=sys.stderr)
        return 2

    n = 0
    with open(args.inp, newline="", encoding="utf-8") as fin, \
         open(args.out, "w", newline="", encoding="utf-8") as fout:
        r = csv.DictReader(fin)
        missing = {"student_id", "exercise_id", "submitted_at", "sql_text"} - set(r.fieldnames or [])
        if missing:
            print(f"Missing columns: {sorted(missing)}", file=sys.stderr)
            return 2
        w = csv.DictWriter(fout, fieldnames=["submission_id", "anon_id", "exercise_id", "submitted_at", "sql_text"])
        w.writeheader()
        for n, row in enumerate(r, 1):
            w.writerow({
                "submission_id": n,
                "anon_id": pseudonym(row["student_id"], salt),
                "exercise_id": row["exercise_id"],
                "submitted_at": row["submitted_at"],
                "sql_text": redact(row["sql_text"]),
            })
    print(f"Anonymized {n} submissions -> {args.out}. Review the file manually before committing it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
