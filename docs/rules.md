# Rule catalogue

Generated with `python src/checker.py --list-rules`. Every rule is a *heuristic*: it can miss errors
and it can raise false alarms. Severity `warning` marks rules that flag code which is often, but not
always, wrong (for example `NOT IN (subquery)` is fine when the sub-query column is declared NOT NULL).

| Rule | Category | Severity | What it detects |
|---|---|---|---|
| `SYN_PAREN` | syntax | error | Unbalanced parentheses |
| `SYN_QUOTE` | syntax | error | Unterminated string literal or quoted identifier |
| `SYN_TRAILING_COMMA` | syntax | error | Comma directly before a clause keyword or closing bracket |
| `SYN_MISSING_COMMA` | syntax | error | Two column references in a SELECT list without a comma |
| `SYN_KEYWORD_TYPO` | syntax | error | Misspelled SQL keyword |
| `SYN_DOUBLE_QUOTED_STRING` | syntax | error | Double quotes used for a string value |
| `SYN_BETWEEN_NO_AND` | syntax | error | BETWEEN without a matching AND |
| `JOIN_NO_ON` | join | error | JOIN without ON or USING |
| `JOIN_CARTESIAN` | join | error | Comma-separated tables with no join predicate |
| `AGG_MIXED_NO_GROUP` | aggregation | error | Aggregate and plain column in SELECT without GROUP BY |
| `AGG_GROUPBY_MISSING` | aggregation | error | Selected column is not in GROUP BY |
| `WH_AGG_IN_WHERE` | where_vs_having | error | Aggregate function used in WHERE |
| `WH_HAVING_NO_AGG` | where_vs_having | warning | HAVING condition without an aggregate |
| `NULL_EQ_NULL` | null_handling | error | Comparison to NULL with =, <> or != |
| `NULL_NOT_IN_SUBQUERY` | null_handling | warning | NOT IN (subquery) breaks when the subquery returns NULL |
| `SUBQ_SCALAR_MULTIROW` | subquery | warning | Scalar comparison with a sub-query that may return many rows |
| `SUBQ_IN_MULTICOLUMN` | subquery | error | IN (subquery) selects more than one column |
| `SUBQ_DERIVED_NO_ALIAS` | subquery | error | Derived table in FROM has no alias |
| `LOGIC_AND_OR_PRECEDENCE` | logic | warning | AND and OR mixed without parentheses |
| `LOGIC_LIKE_NO_WILDCARD` | logic | warning | LIKE pattern without % or _ |
| `LOGIC_EQ_WILDCARD` | logic | warning | Equality comparison with a string containing % |
| `LOGIC_BETWEEN_REVERSED` | logic | error | BETWEEN bounds are in the wrong order |
| `LOGIC_ALWAYS_TRUE` | logic | error | x <> a OR x <> b is always true |
| `LOGIC_ALWAYS_FALSE` | logic | error | x = a AND x = b is never true |
| `SEM_RESULT_MISMATCH` | semantic | error | Query runs but returns a different result than the reference |
| `SEM_EXEC_ERROR` | semantic | error | Query fails to execute (no static rule explained it) |

The two `SEM_*` rules are not static. They come from `src/semantic.py`, which runs the student query and
the reference query on the sample database and compares the result sets. They are only reported when no
static rule explained the problem, so one root cause is not counted twice.
