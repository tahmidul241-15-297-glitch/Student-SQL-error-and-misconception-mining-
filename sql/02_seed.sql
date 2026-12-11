-- Seed data: taxonomy and rule catalogue (generated from src/checker.py RULES).
-- Regenerate with: python src/export_sql.py --seed-only

INSERT INTO error_category (category_id, name) VALUES
  (1, 'syntax'),
  (2, 'join'),
  (3, 'aggregation'),
  (4, 'where_vs_having'),
  (5, 'null_handling'),
  (6, 'subquery'),
  (7, 'logic'),
  (8, 'semantic');

INSERT INTO error_type (category_id, code, severity, description) VALUES
  (1, 'SYN_PAREN', 'error', 'Unbalanced parentheses'),
  (1, 'SYN_QUOTE', 'error', 'Unterminated string literal or quoted identifier'),
  (1, 'SYN_TRAILING_COMMA', 'error', 'Comma directly before a clause keyword or closing bracket'),
  (1, 'SYN_MISSING_COMMA', 'error', 'Two column references in a SELECT list without a comma'),
  (1, 'SYN_KEYWORD_TYPO', 'error', 'Misspelled SQL keyword'),
  (1, 'SYN_DOUBLE_QUOTED_STRING', 'error', 'Double quotes used for a string value'),
  (1, 'SYN_BETWEEN_NO_AND', 'error', 'BETWEEN without a matching AND'),
  (2, 'JOIN_NO_ON', 'error', 'JOIN without ON or USING'),
  (2, 'JOIN_CARTESIAN', 'error', 'Comma-separated tables with no join predicate'),
  (3, 'AGG_MIXED_NO_GROUP', 'error', 'Aggregate and plain column in SELECT without GROUP BY'),
  (3, 'AGG_GROUPBY_MISSING', 'error', 'Selected column is not in GROUP BY'),
  (4, 'WH_AGG_IN_WHERE', 'error', 'Aggregate function used in WHERE'),
  (4, 'WH_HAVING_NO_AGG', 'warning', 'HAVING condition without an aggregate'),
  (5, 'NULL_EQ_NULL', 'error', 'Comparison to NULL with =, <> or !='),
  (5, 'NULL_NOT_IN_SUBQUERY', 'warning', 'NOT IN (subquery) breaks when the subquery returns NULL'),
  (6, 'SUBQ_SCALAR_MULTIROW', 'warning', 'Scalar comparison with a sub-query that may return many rows'),
  (6, 'SUBQ_IN_MULTICOLUMN', 'error', 'IN (subquery) selects more than one column'),
  (6, 'SUBQ_DERIVED_NO_ALIAS', 'error', 'Derived table in FROM has no alias'),
  (7, 'LOGIC_AND_OR_PRECEDENCE', 'warning', 'AND and OR mixed without parentheses'),
  (7, 'LOGIC_LIKE_NO_WILDCARD', 'warning', 'LIKE pattern without % or _'),
  (7, 'LOGIC_EQ_WILDCARD', 'warning', 'Equality comparison with a string containing %'),
  (7, 'LOGIC_BETWEEN_REVERSED', 'error', 'BETWEEN bounds are in the wrong order'),
  (7, 'LOGIC_ALWAYS_TRUE', 'error', 'x <> a OR x <> b is always true'),
  (7, 'LOGIC_ALWAYS_FALSE', 'error', 'x = a AND x = b is never true'),
  (8, 'SEM_RESULT_MISMATCH', 'error', 'Query runs but returns a different result than the reference'),
  (8, 'SEM_EXEC_ERROR', 'error', 'Query fails to execute (no static rule explained it)');

INSERT INTO annotator (label, kind) VALUES
  ('A1', 'human'), ('A2', 'human'), ('TOOL', 'tool'), ('SYNTHETIC-by-construction', 'human');
