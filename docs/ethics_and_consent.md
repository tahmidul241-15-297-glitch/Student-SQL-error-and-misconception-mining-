# Ethics, consent and data handling

This study analyzes work written by students, so the following rules apply to every team member.

1. **Permission first.** Collect submissions only with the instructor's approval and the students' informed
   consent. Tell students what is collected, why, and that taking part has no effect on grades.
2. **Anonymize before storing.** Run `src/anonymize.py` on the raw export. Names, student IDs and e-mails are
   removed or hashed. The hashing secret (`SQLMISC_SALT`) is never committed.
3. **Raw data never goes to GitHub.** `data/raw/` is in `.gitignore`. Only the anonymized CSV may be
   published, and only after a manual read-through for names inside string literals.
4. **Report in aggregate.** Findings are reported as category frequencies, never as "student X makes
   mistake Y". Query Q6 in `sql/03_analysis_queries.sql` works on pseudonyms for feedback design only; do not
   publish its output.
5. **Withdrawal.** A student who withdraws consent has all their rows removed with
   `DELETE FROM student_anon WHERE anon_id = '<their pseudonym>';`. The foreign keys are declared with
   `ON DELETE CASCADE`, so the submissions, labels and rule hits disappear with it. The team lead keeps
   the (private) mapping from student to pseudonym only as long as withdrawal must remain possible.
6. **Synthetic data is labelled.** `data/sample_synthetic.csv` is invented, flagged in its `annotator`
   column, and must not be cited as evidence about real students.
