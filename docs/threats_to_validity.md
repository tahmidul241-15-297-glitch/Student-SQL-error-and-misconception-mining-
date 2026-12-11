# Threats to validity

**Internal validity**
* *Annotator bias.* Labels come from two students, not SQL instructors. Mitigation: written codebook, independent
  labeling, report kappa before consensus.
* *Rules tuned on the data.* If rules are adjusted after seeing the evaluation submissions, the reported scores are
  optimistic. Mitigation: freeze the rules, then evaluate on a held-out part (for example 30 % of submissions).
* *Single-cause assumption.* Several errors in one query interact; the tool reports all firing rules, but a
  syntax error can hide logic errors behind it.

**Construct validity**
* A wrong query is not always a *misconception*; it can be a typo or a rushed answer. The taxonomy measures mistakes,
  and "misconception" is inferred from category and repetition (Q6 in the analysis queries).
* The tool judges queries by static patterns and by result equality on one small database. Two different queries can
  return the same rows by luck (false "match"); the sample data is designed to reduce but not remove this.

**External validity**
* One course, one semester, one dialect target (PostgreSQL-style SQL checked on SQLite). Results may not transfer
  to other cohorts, schemas or exercise types. The sample size limits any claim about rare categories.
* SQLite accepts some constructs PostgreSQL rejects (double-quoted strings, bare columns with aggregates).
  Static rules cover the known cases, but unknown dialect differences may remain.

**Conclusion validity**
* Small samples make per-category precision and recall unstable; report counts and avoid significance claims.
* Repeated submissions by the same student are not independent. Cluster by `anon_id` when computing any statistics
  beyond simple counts.

**Ethical risks**
* Re-identification through unusual queries or timestamps. Mitigation: pseudonyms, redaction, aggregate reporting,
  manual review before publication (see `docs/ethics_and_consent.md`).
