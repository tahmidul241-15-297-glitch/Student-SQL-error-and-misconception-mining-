# Mining Misconceptions in Student SQL Submissions

CSE311 Database Management System, Section RE_A, Semester 263. Team 21.
Team members: Udit Saha, Md. Tahmidul Islam.

**Research question.** What are the most frequent error types in student SQL, and can automated rules give
useful feedback that agrees with manual labeling?

This repository contains the database design, a rule-based SQL feedback tool, the evaluation scripts and
the documentation for the study. It needs only **Python 3.9+** (standard library) and, optionally,
PostgreSQL 14+ for the analysis database.

> **About the data.** `data/sample_synthetic.csv` is *invented* test data written to exercise the tools.
> Results computed from it show that the pipeline works, not how real students behave. The study itself
> must use anonymized submissions collected with consent. See [docs/ethics_and_consent.md](docs/ethics_and_consent.md).

## What is in the repo

```
sql/        PostgreSQL schema, seed data, sample load, analysis queries
src/        checker.py (static rules), semantic.py (execution check), analyze.py (pipeline),
            evaluate.py (metrics), anonymize.py, export_sql.py, make_synthetic.py
data/       sample university DB, exercises with reference solutions, synthetic submissions
docs/       methodology, ER diagram, normalization, rule catalogue, threats to validity, ethics
tests/      unit tests (python -m unittest)
results/    outputs of the pipeline (from the synthetic sample)
```

## Quick start (about two minutes)

```bash
git clone <your-repo-url>
cd sql-misconceptions

python -m unittest discover -s tests -v          # 15 tests should pass
python src/checker.py --sql "SELECT name FROM student WHERE email = NULL"
python src/analyze.py                            # -> results/tool_labels.csv
python src/evaluate.py                           # -> results/metrics.csv, frequency.csv, frequency.png
```

Example output of the checker:

```
[ERROR  ] null_handling   NULL_EQ_NULL: Nothing equals NULL, not even NULL; use IS NULL or IS NOT NULL.
```

Optional chart: `pip install -r requirements.txt` (matplotlib).

## Load the database in PostgreSQL

```bash
createdb sqlmisc
psql sqlmisc -f sql/01_schema.sql
psql sqlmisc -f sql/02_seed.sql
psql sqlmisc -f sql/04_load_sample.sql          # synthetic sample; regenerate with src/export_sql.py
psql sqlmisc -f sql/03_analysis_queries.sql     # frequency tables, tool-vs-human agreement, ...
```

`04_load_sample.sql` is generated: `python src/export_sql.py --submissions <csv> --tool results/tool_labels.csv`.
In `03_analysis_queries.sql`, change `'SYNTHETIC-by-construction'` to `'A1'` once real labels are loaded.

## Running the study on real data

1. Get instructor approval and student consent.
2. Export raw submissions to `data/raw/submissions_raw.csv` (this folder is git-ignored). Columns:
   `student_id, exercise_id, submitted_at, sql_text`.
3. Anonymize (the secret stays out of the repo):
   ```bash
   export SQLMISC_SALT="a long random secret"
   python src/anonymize.py --in data/raw/submissions_raw.csv --out data/submissions_anon.csv
   ```
   Open the output and check by eye that no names remain inside string literals.
4. Two annotators add their labels to the CSV: columns `gold_labels` and `gold_labels_2`
   (categories separated by `|`, empty cell = correct).
5. Run the pipeline on it:
   ```bash
   python src/analyze.py  --submissions data/submissions_anon.csv --out results/tool_labels.csv
   python src/evaluate.py --submissions data/submissions_anon.csv --tool results/tool_labels.csv
   ```
6. Load into PostgreSQL and run the analysis queries; write up the report using `docs/`.

Adding your own exercise: append an entry to `data/exercises.json` (the reference query must run on
`data/sample_university.sql`). The reference decides what counts as the correct result set.

## How the tool works

1. **Static rules** (`src/checker.py`): a small tokenizer splits the query into SELECT scopes (main query and
   sub-queries) and 24 heuristic rules look for known misconceptions. Catalogue: [docs/rules.md](docs/rules.md).
2. **Execution check** (`src/semantic.py`): runs the student's query and the reference query on the sample
   database in SQLite and compares the result sets. This adds a `semantic` label only when no static rule
   explained a wrong result.
3. **Evaluation** (`src/evaluate.py`): compares tool labels with human labels per category.

## Results on the synthetic sample (pipeline check only)

Error categories: syntax, join, aggregation, where_vs_having, null_handling, subquery, logic, semantic.

```
Submissions evaluated: 90  (with an error by gold labels: 58)
category         support    prec  recall      F1   kappa
syntax                17   1.000   1.000   1.000   1.000
join                  10   1.000   0.400   0.571   0.542
aggregation            6   1.000   1.000   1.000   1.000
where_vs_having        6   1.000   1.000   1.000   1.000
null_handling          3   0.600   1.000   0.750   0.739
subquery               2   1.000   1.000   1.000   1.000
logic                 12   1.000   0.833   0.909   0.897
semantic               2   0.200   1.000   0.333   0.308

Any-error detection: precision=0.967 recall=1.000 F1=0.983
Exact label-set agreement: 0.889
```

Reading this honestly: the synthetic mistakes were written by the same people who wrote the rules, so high
scores are expected. The informative parts are the known limits. A wrong join key or `credit > 2 AND credit < 3`
are only detected as "semantic" (the result is wrong, but no rule can say why), and the `NOT IN` warning
flags one query that is actually correct. Such cases are what the real study should count and discuss.

## Documentation

* [docs/methodology.md](docs/methodology.md): taxonomy, procedure, metrics
* [docs/er_diagram.md](docs/er_diagram.md): ER diagram (Mermaid)
* [docs/normalization.md](docs/normalization.md): relational schema, functional dependencies, 3NF/BCNF argument
* [docs/rules.md](docs/rules.md): every rule with category and severity
* [docs/threats_to_validity.md](docs/threats_to_validity.md)
* [docs/ethics_and_consent.md](docs/ethics_and_consent.md)

## Known limitations

* The rules are heuristics on tokens, not a full SQL parser. Unusual formatting or very deep nesting can
  cause misses or false alarms.
* Execution checking uses SQLite, which is more permissive than PostgreSQL. PostgreSQL-only syntax in a student
  query is reported as an execution error.
* The PostgreSQL scripts (`sql/`) were validated by running them in SQLite with `SERIAL` adapted; run
  them once in your own PostgreSQL before the demo.
* No LLM is used. Feedback messages are fixed templates.

## License

MIT, see [LICENSE](LICENSE).
