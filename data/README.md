# data/

| File | What it is | Commit it? |
|---|---|---|
| `sample_university.sql` | Small university database that the exercises query | yes |
| `exercises.json` | Exercise texts and reference solutions | yes |
| `sample_synthetic.csv` | **Invented** submissions with by-construction labels, for testing the tools | yes, but never cite it as real data |
| `raw/` | Raw exports from the course platform | **never** (ignored by git) |
| `submissions_anon.csv` | Output of `src/anonymize.py` (the real study data) | only after consent and a manual review |

Submissions CSV columns: `submission_id, anon_id, exercise_id, submitted_at, sql_text, gold_labels[, gold_labels_2, annotator]`.
`gold_labels` holds categories joined with `|` (empty cell = correct answer).
