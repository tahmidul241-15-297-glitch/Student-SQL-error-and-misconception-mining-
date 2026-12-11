-- =====================================================================
-- Analysis queries (portable SQL; tested in PostgreSQL syntax and SQLite)
-- Change the annotator in the `params` CTE to the human annotator whose
-- labels you treat as gold ('A1' for the real study,
-- 'SYNTHETIC-by-construction' for the bundled synthetic sample).
-- =====================================================================

-- Q1. Error frequency by category (human labels): how many submissions carry each category?
WITH params AS (SELECT 'SYNTHETIC-by-construction' AS gold),
total AS (SELECT COUNT(*) AS n FROM submission)
SELECT c.name AS category,
       COUNT(DISTINCT l.submission_id) AS submissions,
       ROUND(100.0 * COUNT(DISTINCT l.submission_id) / (SELECT n FROM total), 1) AS pct_of_all
FROM error_label l
JOIN annotator a        ON a.annotator_id = l.annotator_id
JOIN error_category c   ON c.category_id = l.category_id
WHERE a.label = (SELECT gold FROM params)
GROUP BY c.name
ORDER BY submissions DESC;

-- Q2. Category by exercise: which exercise triggers which misconception?
WITH params AS (SELECT 'SYNTHETIC-by-construction' AS gold)
SELECT e.exercise_id, e.title, c.name AS category, COUNT(DISTINCT s.submission_id) AS submissions
FROM submission s
JOIN exercise e        ON e.exercise_id = s.exercise_id
JOIN error_label l     ON l.submission_id = s.submission_id
JOIN annotator a       ON a.annotator_id = l.annotator_id
JOIN error_category c  ON c.category_id = l.category_id
WHERE a.label = (SELECT gold FROM params)
GROUP BY e.exercise_id, e.title, c.name
ORDER BY e.exercise_id, submissions DESC;

-- Q3. Error rate per exercise according to the tool (share of submissions with at least one label).
SELECT e.exercise_id, e.title,
       COUNT(*) AS submissions,
       SUM(CASE WHEN EXISTS (
             SELECT 1 FROM error_label l
             JOIN annotator a ON a.annotator_id = l.annotator_id
             WHERE l.submission_id = s.submission_id AND a.label = 'TOOL') THEN 1 ELSE 0 END) AS flagged,
       ROUND(100.0 * SUM(CASE WHEN EXISTS (
             SELECT 1 FROM error_label l
             JOIN annotator a ON a.annotator_id = l.annotator_id
             WHERE l.submission_id = s.submission_id AND a.label = 'TOOL') THEN 1 ELSE 0 END) / COUNT(*), 1) AS pct_flagged
FROM submission s
JOIN exercise e ON e.exercise_id = s.exercise_id
GROUP BY e.exercise_id, e.title
ORDER BY e.exercise_id;

-- Q4. Most frequent fine-grained rules fired by the tool.
SELECT t.code, c.name AS category, t.severity, COUNT(*) AS hits
FROM rule_hit h
JOIN error_type t     ON t.error_type_id = h.error_type_id
JOIN error_category c ON c.category_id = t.category_id
GROUP BY t.code, c.name, t.severity
ORDER BY hits DESC, t.code;

-- Q5. Tool vs human agreement per category: true positives, false positives, false negatives.
WITH params AS (SELECT 'SYNTHETIC-by-construction' AS gold),
human AS (
    SELECT l.submission_id, l.category_id
    FROM error_label l JOIN annotator a ON a.annotator_id = l.annotator_id
    WHERE a.label = (SELECT gold FROM params)
),
auto AS (
    SELECT l.submission_id, l.category_id
    FROM error_label l JOIN annotator a ON a.annotator_id = l.annotator_id
    WHERE a.label = 'TOOL'
)
SELECT c.name AS category,
       (SELECT COUNT(*) FROM human h JOIN auto t ON t.submission_id = h.submission_id AND t.category_id = h.category_id
         WHERE h.category_id = c.category_id) AS tp,
       (SELECT COUNT(*) FROM auto t WHERE t.category_id = c.category_id
           AND NOT EXISTS (SELECT 1 FROM human h WHERE h.submission_id = t.submission_id AND h.category_id = t.category_id)) AS fp,
       (SELECT COUNT(*) FROM human h WHERE h.category_id = c.category_id
           AND NOT EXISTS (SELECT 1 FROM auto t WHERE t.submission_id = h.submission_id AND t.category_id = h.category_id)) AS fn
FROM error_category c
ORDER BY c.category_id;

-- Q6. Students (pseudonyms) who repeat the same kind of mistake: 3 or more submissions with one tool category.
SELECT s.anon_id, c.name AS category, COUNT(DISTINCT s.submission_id) AS submissions
FROM submission s
JOIN error_label l    ON l.submission_id = s.submission_id
JOIN annotator a      ON a.annotator_id = l.annotator_id AND a.label = 'TOOL'
JOIN error_category c ON c.category_id = l.category_id
GROUP BY s.anon_id, c.name
HAVING COUNT(DISTINCT s.submission_id) >= 3
ORDER BY submissions DESC, s.anon_id;

-- Q7. Execution outcome vs tool flag: does a wrong result always get a label? (should be 0 unlabeled mismatches)
SELECT s.exec_status,
       COUNT(*) AS submissions,
       SUM(CASE WHEN EXISTS (
             SELECT 1 FROM error_label l JOIN annotator a ON a.annotator_id = l.annotator_id
             WHERE l.submission_id = s.submission_id AND a.label = 'TOOL') THEN 0 ELSE 1 END) AS without_tool_label
FROM submission s
GROUP BY s.exec_status
ORDER BY s.exec_status;
