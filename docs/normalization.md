# Relational schema and normalization

Primary keys are underlined in the original notation; here they are marked **PK**.

| Relation | Attributes | Functional dependencies |
|---|---|---|
| `error_category` | **category_id**, name | category_id -> name; name -> category_id |
| `error_type` | **error_type_id**, category_id, code, severity, description | error_type_id -> all; code -> all |
| `annotator` | **annotator_id**, label, kind | annotator_id -> label, kind; label -> annotator_id |
| `exercise` | **exercise_id**, title, prompt, reference_sql | exercise_id -> all |
| `student_anon` | **anon_id** | (key only) |
| `submission` | **submission_id**, anon_id, exercise_id, sql_text, submitted_at, exec_status | submission_id -> all |
| `error_label` | **(submission_id, category_id, annotator_id)** | no non-key attribute |
| `rule_hit` | **hit_id**, submission_id, error_type_id, message; UNIQUE(submission_id, error_type_id) | hit_id -> all; (submission_id, error_type_id) -> hit_id, message |

## Why the schema is in 3NF (and mostly BCNF)

* **1NF.** Every attribute is atomic. Multi-valued facts (several categories on one submission) are not
  stored as a comma list; they are rows of `error_label`.
* **2NF.** Every table with a single-attribute key is trivially in 2NF. `error_label` has a composite key
  but no non-key attribute, so no partial dependency can exist.
* **3NF.** The category name is *not* repeated in `error_type` or `error_label`; both store `category_id`.
  If `error_type` stored the category name, then `code -> category_id -> name` would be a transitive
  dependency. Likewise, student identity is not copied into `submission`; only the pseudonym `anon_id` is.
* **BCNF.** In every relation the determinants listed above are candidate keys (for example `code` and
  `error_type_id` are both keys of `error_type`), so there is no determinant that is not a key.

## Deliberate design decisions

* **`error_label` is a ternary relationship.** Putting the annotator into the key lets one table hold labels
  from annotator A1, annotator A2 and the tool, which is what the agreement (kappa) analysis needs.
* **`exec_status` is derived data.** It could be recomputed by running the query again, so it is a controlled
  denormalization. It is stored because the analysis queries use it constantly and re-execution needs the sample
  database. It never contradicts other columns because it is only written by `analyze.py`.
* **No names, no student IDs.** `student_anon.anon_id` is a keyed hash. This is part of the ethics approach,
  not only a design choice (see `docs/ethics_and_consent.md`).
