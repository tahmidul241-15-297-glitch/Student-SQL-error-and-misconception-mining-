-- Small university database used by the exercises.
-- Portable SQL: runs in SQLite (used by src/semantic.py) and in PostgreSQL.
-- It is deliberately built to expose common mistakes:
--   * some students have NULL emails                (NULL handling)
--   * two students share the highest CGPA           (ties / MAX vs LIMIT 1)
--   * one department ("Law") has no students       (join type, grouping)
--   * three students have no enrollment             (anti-join exercises)
--   * some grade_point values are NULL (in progress)

CREATE TABLE department (
    dept_id   INTEGER PRIMARY KEY,
    dept_name VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE student (
    student_id INTEGER PRIMARY KEY,
    name       VARCHAR(60) NOT NULL,
    dept_id    INTEGER NOT NULL REFERENCES department(dept_id),
    cgpa       NUMERIC(3,2),
    email      VARCHAR(80)
);

CREATE TABLE course (
    course_id INTEGER PRIMARY KEY,
    title     VARCHAR(80) NOT NULL,
    credit    INTEGER NOT NULL,
    dept_id   INTEGER NOT NULL REFERENCES department(dept_id)
);

CREATE TABLE enrollment (
    student_id  INTEGER NOT NULL REFERENCES student(student_id),
    course_id   INTEGER NOT NULL REFERENCES course(course_id),
    semester    VARCHAR(20) NOT NULL,
    grade_point NUMERIC(3,2),
    PRIMARY KEY (student_id, course_id, semester)
);

INSERT INTO department VALUES (1, 'CSE'), (2, 'EEE'), (3, 'BBA'), (4, 'Law');

INSERT INTO student VALUES
 (1,  'Anika Rahman',    1, 3.95, 'anika@example.edu'),
 (2,  'Arif Hossain',    1, 3.60, 'arif@example.edu'),
 (3,  'Abdullah Noor',   1, 3.95, NULL),
 (4,  'Bithi Akter',     1, 3.20, 'bithi@example.edu'),
 (5,  'Chayan Das',      1, 2.80, NULL),
 (6,  'Dipa Roy',        1, 3.75, 'dipa@example.edu'),
 (7,  'Emon Sheikh',     1, 2.40, 'emon@example.edu'),
 (8,  'Farhana Islam',   1, 3.10, 'farhana@example.edu'),
 (9,  'Gazi Karim',      2, 3.40, 'gazi@example.edu'),
 (10, 'Habiba Khatun',   2, 2.90, NULL),
 (11, 'Imran Ali',       2, 3.55, 'imran@example.edu'),
 (12, 'Jui Sarker',      2, 3.05, 'jui@example.edu'),
 (13, 'Kabir Hasan',     2, 2.60, 'kabir@example.edu'),
 (14, 'Lamia Haque',     2, 3.85, 'lamia@example.edu'),
 (15, 'Mim Chowdhury',   3, 3.30, 'mim@example.edu'),
 (16, 'Nabil Ahmed',     3, 3.00, NULL);

INSERT INTO course VALUES
 (1, 'Database Systems',        3, 1),
 (2, 'Algorithms',              3, 1),
 (3, 'Data Structures',         3, 1),
 (4, 'Database Lab',            1, 1),
 (5, 'Circuit Analysis',        3, 2),
 (6, 'Signals and Systems',     4, 2),
 (7, 'Principles of Management',2, 3),
 (8, 'Business Law',            2, 4);

INSERT INTO enrollment VALUES
 (1,  1, 'Spring 2026', 4.00), (1,  2, 'Spring 2026', 3.75), (1,  4, 'Spring 2026', 4.00),
 (2,  1, 'Spring 2026', 3.50), (2,  3, 'Spring 2026', 3.25), (2,  4, 'Spring 2026', 3.75),
 (3,  1, 'Spring 2026', 4.00), (3,  2, 'Spring 2026', 3.75),
 (4,  1, 'Fall 2026',   NULL), (4,  3, 'Spring 2026', 3.00), (4,  4, 'Fall 2026', NULL),
 (5,  2, 'Spring 2026', 2.75), (5,  3, 'Spring 2026', 2.50),
 (6,  1, 'Spring 2026', 3.75), (6,  2, 'Spring 2026', 3.50), (6,  3, 'Fall 2026', NULL),
 (8,  1, 'Spring 2026', 3.00), (8,  4, 'Spring 2026', 3.25),
 (9,  5, 'Spring 2026', 3.50), (9,  6, 'Spring 2026', 3.25),
 (10, 5, 'Spring 2026', 2.75), (10, 7, 'Spring 2026', 3.00),
 (11, 5, 'Spring 2026', 3.75), (11, 6, 'Fall 2026', NULL),
 (12, 5, 'Spring 2026', 3.00), (12, 6, 'Spring 2026', 2.75),
 (14, 5, 'Spring 2026', 4.00), (14, 6, 'Spring 2026', 3.75), (14, 1, 'Fall 2026', NULL),
 (15, 7, 'Spring 2026', 3.25), (15, 8, 'Spring 2026', 3.50);
