# ER diagram

GitHub renders the Mermaid block below directly. For the report, export it as an image
(for example with <https://mermaid.live>) or redraw it in draw.io / dbdiagram.io.

```mermaid
erDiagram
    STUDENT_ANON ||--o{ SUBMISSION : submits
    EXERCISE ||--o{ SUBMISSION : "is answered by"
    SUBMISSION ||--o{ ERROR_LABEL : "receives"
    ANNOTATOR ||--o{ ERROR_LABEL : "assigns"
    ERROR_CATEGORY ||--o{ ERROR_LABEL : "classifies"
    ERROR_CATEGORY ||--o{ ERROR_TYPE : "groups"
    SUBMISSION ||--o{ RULE_HIT : "triggers"
    ERROR_TYPE ||--o{ RULE_HIT : "is recorded as"

    STUDENT_ANON {
        char12 anon_id PK
    }
    EXERCISE {
        int exercise_id PK
        varchar title
        text prompt
        text reference_sql
    }
    SUBMISSION {
        int submission_id PK
        char12 anon_id FK
        int exercise_id FK
        text sql_text
        timestamp submitted_at
        varchar exec_status
    }
    ANNOTATOR {
        int annotator_id PK
        varchar label UK
        varchar kind
    }
    ERROR_CATEGORY {
        int category_id PK
        varchar name UK
    }
    ERROR_TYPE {
        int error_type_id PK
        int category_id FK
        varchar code UK
        varchar severity
        text description
    }
    ERROR_LABEL {
        int submission_id PK,FK
        int category_id PK,FK
        int annotator_id PK,FK
    }
    RULE_HIT {
        int hit_id PK
        int submission_id FK
        int error_type_id FK
        text message
    }
```

## Relationship summary

| Relationship | Cardinality | Meaning |
|---|---|---|
| STUDENT_ANON - SUBMISSION | 1 : N | A pseudonymous student submits many queries |
| EXERCISE - SUBMISSION | 1 : N | Each submission answers exactly one exercise |
| SUBMISSION - ERROR_LABEL - ANNOTATOR - ERROR_CATEGORY | M : N (ternary) | A submission can carry several categories, from several annotators (humans and the tool) |
| ERROR_CATEGORY - ERROR_TYPE | 1 : N | A category contains several fine-grained rules |
| SUBMISSION - RULE_HIT - ERROR_TYPE | M : N | Which static rules fired on which submission |

The sample university database used by the exercises (`department`, `student`, `course`, `enrollment`)
lives in `data/sample_university.sql`. It is the *subject* of the exercises, not part of the research schema.
