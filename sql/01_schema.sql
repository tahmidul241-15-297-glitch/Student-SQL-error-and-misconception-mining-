-- =====================================================================
-- Schema for the "Mining Misconceptions in Student SQL Submissions" study
-- Target: PostgreSQL 14+
-- Run order: 01_schema.sql -> 02_seed.sql -> 04_load_sample.sql -> 03_analysis_queries.sql
-- =====================================================================

DROP TABLE IF EXISTS rule_hit, error_label, submission, student_anon,
                     exercise, error_type, error_category, annotator CASCADE;

-- Top-level taxonomy (syntax, join, aggregation, ...)
CREATE TABLE error_category (
    category_id SERIAL PRIMARY KEY,
    name        VARCHAR(30) NOT NULL UNIQUE
);

-- Fine-grained error types; each static rule of the checker is one error_type.
CREATE TABLE error_type (
    error_type_id SERIAL PRIMARY KEY,
    category_id   INT          NOT NULL REFERENCES error_category(category_id),
    code          VARCHAR(40)  NOT NULL UNIQUE,      -- e.g. NULL_EQ_NULL
    severity      VARCHAR(10)  NOT NULL CHECK (severity IN ('error', 'warning')),
    description   TEXT         NOT NULL
);

-- A labeller: a human annotator or the automatic tool.
CREATE TABLE annotator (
    annotator_id SERIAL PRIMARY KEY,
    label        VARCHAR(40) NOT NULL UNIQUE,        -- 'A1', 'A2', 'TOOL'
    kind         VARCHAR(10) NOT NULL CHECK (kind IN ('human', 'tool'))
);

CREATE TABLE exercise (
    exercise_id   INT PRIMARY KEY,
    title         VARCHAR(120) NOT NULL,
    prompt        TEXT         NOT NULL,
    reference_sql TEXT         NOT NULL
);

-- Pseudonymous student. Only a salted hash is stored: no names, no student IDs.
CREATE TABLE student_anon (
    anon_id CHAR(12) PRIMARY KEY
);

CREATE TABLE submission (
    submission_id INT PRIMARY KEY,
    anon_id       CHAR(12)  NOT NULL REFERENCES student_anon(anon_id) ON DELETE CASCADE,
    exercise_id   INT       NOT NULL REFERENCES exercise(exercise_id),
    sql_text      TEXT      NOT NULL,
    submitted_at  TIMESTAMP NOT NULL,
    exec_status   VARCHAR(10) CHECK (exec_status IN ('match', 'mismatch', 'error'))
);

-- Category-level label given by one annotator to one submission.
-- A correct submission simply has no rows here.
CREATE TABLE error_label (
    submission_id INT NOT NULL REFERENCES submission(submission_id) ON DELETE CASCADE,
    category_id   INT NOT NULL REFERENCES error_category(category_id),
    annotator_id  INT NOT NULL REFERENCES annotator(annotator_id),
    PRIMARY KEY (submission_id, category_id, annotator_id)
);

-- Which static rule fired on which submission (tool output, fine-grained).
CREATE TABLE rule_hit (
    hit_id        SERIAL PRIMARY KEY,
    submission_id INT NOT NULL REFERENCES submission(submission_id) ON DELETE CASCADE,
    error_type_id INT NOT NULL REFERENCES error_type(error_type_id),
    message       TEXT NOT NULL,
    UNIQUE (submission_id, error_type_id)
);

CREATE INDEX idx_submission_exercise ON submission(exercise_id);
CREATE INDEX idx_submission_student  ON submission(anon_id);
CREATE INDEX idx_label_category      ON error_label(category_id);
CREATE INDEX idx_hit_type            ON rule_hit(error_type_id);
