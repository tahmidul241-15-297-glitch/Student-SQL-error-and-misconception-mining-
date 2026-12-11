"""Unit tests.  Run from the repo root:  python -m unittest discover -s tests -v"""
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import analyze      # noqa: E402
import checker      # noqa: E402
import evaluate     # noqa: E402
import make_synthetic  # noqa: E402
import semantic     # noqa: E402

EXERCISES = {e["exercise_id"]: e for e in json.loads((ROOT / "data" / "exercises.json").read_text(encoding="utf-8"))}


def rules(sql):
    return {h.rule_id for h in checker.check(sql)}


class RuleTests(unittest.TestCase):
    def test_null_eq(self):
        self.assertIn("NULL_EQ_NULL", rules("SELECT name FROM student WHERE email = NULL"))
        self.assertIn("NULL_EQ_NULL", rules("SELECT name FROM student WHERE email <> NULL"))
        self.assertNotIn("NULL_EQ_NULL", rules("SELECT name FROM student WHERE email IS NOT NULL"))

    def test_where_vs_having(self):
        self.assertIn("WH_AGG_IN_WHERE", rules("SELECT dept_id FROM student WHERE COUNT(*) > 2 GROUP BY dept_id"))
        self.assertNotIn("WH_AGG_IN_WHERE", rules("SELECT dept_id FROM student GROUP BY dept_id HAVING COUNT(*) > 2"))
        self.assertIn("WH_HAVING_NO_AGG", rules("SELECT dept_id FROM student GROUP BY dept_id HAVING dept_id > 1"))

    def test_aggregation(self):
        self.assertIn("AGG_MIXED_NO_GROUP", rules("SELECT dept_id, COUNT(*) FROM student"))
        self.assertIn("AGG_GROUPBY_MISSING", rules("SELECT dept_id, name, COUNT(*) FROM student GROUP BY dept_id"))
        self.assertFalse(rules("SELECT dept_id, COUNT(*) FROM student GROUP BY dept_id"))
        self.assertFalse(rules("SELECT COUNT(*) FROM student"))
        self.assertFalse(rules("SELECT d.dept_name AS dn, COUNT(*) FROM department d GROUP BY d.dept_name"))
        # window functions are not plain aggregates
        self.assertNotIn("AGG_MIXED_NO_GROUP", rules("SELECT name, COUNT(*) OVER (PARTITION BY dept_id) FROM student"))

    def test_join(self):
        self.assertIn("JOIN_NO_ON", rules("SELECT * FROM student s JOIN department d WHERE d.dept_id = 1"))
        self.assertNotIn("JOIN_NO_ON", rules("SELECT * FROM student s JOIN department d ON d.dept_id = s.dept_id"))
        self.assertNotIn("JOIN_NO_ON", rules("SELECT * FROM student CROSS JOIN department"))
        self.assertIn("JOIN_CARTESIAN", rules("SELECT * FROM student s, department d WHERE s.cgpa > 3"))
        self.assertNotIn("JOIN_CARTESIAN", rules("SELECT * FROM student s, department d WHERE s.dept_id = d.dept_id"))

    def test_syntax(self):
        self.assertIn("SYN_PAREN", rules("SELECT COUNT(* FROM student"))
        self.assertIn("SYN_QUOTE", rules("SELECT name FROM student WHERE name = 'abc"))
        self.assertIn("SYN_TRAILING_COMMA", rules("SELECT name, FROM student"))
        self.assertIn("SYN_KEYWORD_TYPO", rules("SELECT name FORM student"))
        self.assertIn("SYN_KEYWORD_TYPO", rules("SELCT name FROM student"))
        self.assertIn("SYN_MISSING_COMMA", rules("SELECT s.name s.cgpa FROM student s"))
        self.assertNotIn("SYN_MISSING_COMMA", rules("SELECT name n FROM student"))
        self.assertIn("SYN_DOUBLE_QUOTED_STRING", rules('SELECT name FROM student WHERE name = "Ann"'))
        self.assertIn("SYN_BETWEEN_NO_AND", rules("SELECT * FROM course WHERE credit BETWEEN 2 OR 3"))

    def test_no_false_alarm_on_table_orders(self):
        self.assertFalse(rules("SELECT o.id FROM orders o WHERE o.total > 5"))

    def test_subqueries(self):
        self.assertIn("SUBQ_SCALAR_MULTIROW", rules("SELECT name FROM student WHERE cgpa = (SELECT cgpa FROM student WHERE dept_id = 1)"))
        self.assertNotIn("SUBQ_SCALAR_MULTIROW", rules("SELECT name FROM student WHERE cgpa = (SELECT MAX(cgpa) FROM student)"))
        self.assertIn("SUBQ_IN_MULTICOLUMN", rules("SELECT name FROM student WHERE cgpa IN (SELECT MAX(cgpa), MIN(cgpa) FROM student)"))
        self.assertIn("SUBQ_DERIVED_NO_ALIAS", rules("SELECT name FROM (SELECT name FROM student) WHERE name = 'x'"))
        self.assertNotIn("SUBQ_DERIVED_NO_ALIAS", rules("SELECT t.name FROM (SELECT name FROM student) t"))
        self.assertIn("NULL_NOT_IN_SUBQUERY", rules("SELECT name FROM student WHERE student_id NOT IN (SELECT student_id FROM enrollment)"))

    def test_logic(self):
        self.assertIn("LOGIC_AND_OR_PRECEDENCE", rules("SELECT a FROM t WHERE x = 1 OR y = 2 AND z = 3"))
        self.assertNotIn("LOGIC_AND_OR_PRECEDENCE", rules("SELECT a FROM t WHERE (x = 1 OR y = 2) AND z = 3"))
        self.assertNotIn("LOGIC_AND_OR_PRECEDENCE", rules("SELECT a FROM t WHERE x = 1 OR y BETWEEN 1 AND 3"))
        self.assertIn("LOGIC_LIKE_NO_WILDCARD", rules("SELECT a FROM t WHERE n LIKE 'A'"))
        self.assertNotIn("LOGIC_LIKE_NO_WILDCARD", rules("SELECT a FROM t WHERE n LIKE 'A%'"))
        self.assertIn("LOGIC_EQ_WILDCARD", rules("SELECT a FROM t WHERE n = 'A%'"))
        self.assertIn("LOGIC_BETWEEN_REVERSED", rules("SELECT a FROM t WHERE c BETWEEN 5 AND 1"))
        self.assertIn("LOGIC_ALWAYS_TRUE", rules("SELECT a FROM t WHERE x <> 1 OR x <> 2"))
        self.assertIn("LOGIC_ALWAYS_FALSE", rules("SELECT a FROM t WHERE x = 1 AND x = 2"))

    def test_reference_solutions_are_clean(self):
        for e in EXERCISES.values():
            self.assertEqual(rules(e["reference_sql"]), set(), f"exercise {e['exercise_id']}")


class SemanticTests(unittest.TestCase):
    def setUp(self):
        self.conn = semantic.build_db()

    def test_reference_matches_itself(self):
        for e in EXERCISES.values():
            self.assertEqual(semantic.compare(self.conn, e["reference_sql"], e["reference_sql"])["status"], "match")

    def test_mismatch_and_error(self):
        ref = EXERCISES[1]["reference_sql"]
        self.assertEqual(semantic.compare(self.conn, ref, "SELECT name FROM student")["status"], "mismatch")
        self.assertEqual(semantic.compare(self.conn, ref, "SELEC name FROM student")["status"], "error")

    def test_cannot_modify_data(self):
        ref = EXERCISES[1]["reference_sql"]
        self.assertEqual(semantic.compare(self.conn, ref, "DELETE FROM student")["status"], "error")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM student").fetchone()[0], 16)


class PipelineTests(unittest.TestCase):
    def test_synthetic_variants_behave_as_designed(self):
        """Every variant marked correct must run and match; every other one must be flagged."""
        conn = semantic.build_db()
        for eid, variants in make_synthetic.VARIANTS.items():
            ref = EXERCISES[eid]["reference_sql"]
            for sql, gold in variants:
                res = analyze.analyze_row(conn, ref, sql)
                if not gold:
                    if "NOT IN" not in sql:  # the NOT IN variant documents a known warning-level false positive
                        self.assertEqual(res["categories"], "", sql)
                    self.assertEqual(res["exec_status"], "match", sql)
                else:
                    self.assertNotEqual(res["categories"], "", sql)

    def test_kappa(self):
        a = [True, True, False, False]
        self.assertAlmostEqual(evaluate.cohen_kappa(a, a), 1.0)
        self.assertAlmostEqual(evaluate.cohen_kappa(a, [True, False, True, False]), 0.0)
        self.assertAlmostEqual(evaluate.cohen_kappa(a, [False, False, True, True]), -1.0)

    def test_prf(self):
        p, r, f = evaluate.prf(8, 2, 2)
        self.assertAlmostEqual(p, 0.8)
        self.assertAlmostEqual(r, 0.8)
        self.assertAlmostEqual(f, 0.8)


if __name__ == "__main__":
    unittest.main()
