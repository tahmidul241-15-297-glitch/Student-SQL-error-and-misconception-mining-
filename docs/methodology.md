# Methodology

## Research question
Which error types are most frequent in student SQL, and how well does a rule-based tool agree with
manual labeling when it classifies those errors and gives feedback?

Sub-questions: (RQ1) category frequencies; (RQ2) which exercises provoke which categories;
(RQ3) per-category agreement (precision, recall, F1, Cohen's kappa) between tool and human; (RQ4) which
misconceptions the tool cannot see statically and only detects by wrong output.

## Taxonomy
| Category | Misconception | Example |
|---|---|---|
| syntax | Query is malformed or uses the wrong quoting | `FORM`, missing/extra comma, `"text"` for strings, unbalanced `(` |
| join | Wrong or missing join condition | `JOIN` without `ON`, `FROM a, b` with no linking predicate |
| aggregation | Aggregates and plain columns mixed incorrectly | `SELECT dept, COUNT(*)` without `GROUP BY` |
| where_vs_having | Filtering before vs after grouping confused | `WHERE COUNT(*) > 2` |
| null_handling | Three-valued logic misunderstood | `= NULL`, `NOT IN` over a nullable column |
| subquery | Wrong shape or use of a sub-query | `= (SELECT ...)` returning many rows, `IN (SELECT a, b ...)`, derived table without alias |
| logic | Condition is valid but does not say what was meant | `A OR B AND C`, `LIKE 'A'`, `BETWEEN 5 AND 1`, `x <> 1 OR x <> 2` |
| semantic | Query runs but returns the wrong answer for a reason no rule explains | wrong key in a join, `LIMIT 1` where ties exist |

A submission may carry several categories. A correct submission carries none. The rule-to-category mapping
is in `docs/rules.md`. Before finalizing the taxonomy, compare it with the error classifications in the
SQL-education literature (the proposal's 10-20 related papers) and cite where each category comes from.

## Data
* **Exercises:** `data/exercises.json`, nine questions over the university database in
  `data/sample_university.sql`, each with a reference solution. The database is built so that classic
  mistakes change the result (NULL emails, tied maximum CGPA, a department without students, ...).
* **Submissions:** anonymized practice-exercise answers collected with consent (see `docs/ethics_and_consent.md`).
  Target: at least 100 submissions from at least 15 students. Until that data exists, the repository ships
  an invented sample (`data/sample_synthetic.csv`) for testing the tooling only.

## Procedure
1. **Collect and anonymize** raw submissions: `src/anonymize.py`.
2. **Manual labeling.** Two annotators label each submission independently with zero or more categories,
   using a written codebook (taxonomy table plus 2 examples per category). Store the labels in the columns
   `gold_labels` (annotator A1) and `gold_labels_2` (annotator A2) of the submissions CSV. Resolve
   disagreements by discussion, record the final consensus, and report the agreement *before* resolving.
3. **Run the tool:** `src/analyze.py` applies the static rules, then executes student and reference queries on
   the sample database and compares result sets.
4. **Evaluate:** `src/evaluate.py` reports per-category precision, recall, F1 and Cohen's kappa
   (tool vs annotator, and annotator vs annotator), plus any-error detection and exact label-set agreement.
5. **Load into PostgreSQL** (`sql/`) and answer RQ1-RQ2 with `sql/03_analysis_queries.sql`.
6. **Feedback quality (optional extension).** Show 20 feedback messages to course instructors and ask whether each
   is correct and helpful (1-5 Likert).

## Metrics
Submission-level binary decision per category. Precision = TP/(TP+FP), recall = TP/(TP+FN),
F1 = harmonic mean, kappa = (po - pe)/(1 - pe). With roughly 100 submissions, report counts next to every
percentage and avoid claims about categories with a support below about 10.

## What the bundled synthetic run does and does not show
The synthetic variants were written by the same people who wrote the rules, so high scores there are
expected and are *not* evidence of how the tool performs on real students. The run does demonstrate that
the pipeline works end to end and exposes known limitations: wrong join keys and off-by-boundary
comparisons are only caught as "semantic" (detected, not explained), and the `NOT IN` warning is a
deliberate false positive on queries that happen to be correct.
