# Database Design — Student Record Management System (SRMS)

## 1. Design Principles

- **Database Engine**: MySQL 8.0+ (`InnoDB`, `utf8mb4` character set, `STRICT_TRANS_TABLES`).
- **Normalization**: Department, Programme, AcademicYear, Semester, and Subject entities are normalized and referenced via ForeignKeys rather than duplicated plain-text columns.
- **Data Integrity**: Unique constraints prevent duplicate register numbers, email addresses, duplicate attendance records `(student, subject, date)`, duplicate curriculum allocations, and duplicate marks entries.
- **Soft Deletion & History**: Departments, Programmes, Subjects, Faculty, and Students use `is_deleted` soft-delete flags so historical enrolments, attendance, and examination transcripts are preserved.
- **Transactions**: Multi-step academic operations (student admission + guardian + enrolment, semester promotion, examination result publication) run inside `django.db.transaction.atomic()`.

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    DEPARTMENT ||--o{ PROGRAMME : offers
    DEPARTMENT ||--o{ SUBJECT : owns
    DEPARTMENT ||--o{ FACULTY : employs
    DEPARTMENT ||--o{ STUDENT : enrolls
    USER ||--o| FACULTY : links
    USER ||--o| STUDENT : links
    USER ||--o{ AUDIT_LOG : generates
    PROGRAMME ||--o{ CURRICULUM : defines
    SUBJECT ||--o{ CURRICULUM : included_in
    ACADEMIC_YEAR ||--o{ SEMESTER : contains
    ACADEMIC_YEAR ||--o{ CURRICULUM : scopes
    ACADEMIC_YEAR ||--o{ STUDENT : admits
    STUDENT ||--|| GUARDIAN : has
    STUDENT ||--o{ STUDENT_ENROLLMENT : has
    PROGRAMME ||--o{ STUDENT_ENROLLMENT : tracks
    ACADEMIC_YEAR ||--o{ STUDENT_ENROLLMENT : spans
    STUDENT_ENROLLMENT ||--o{ SUBJECT_ENROLLMENT : registers
    CURRICULUM ||--o{ SUBJECT_ENROLLMENT : maps
    FACULTY ||--o{ FACULTY_SUBJECT_ASSIGNMENT : teaches
    CURRICULUM ||--o{ FACULTY_SUBJECT_ASSIGNMENT : assigned_to
    STUDENT ||--o{ ATTENDANCE : records
    SUBJECT ||--o{ ATTENDANCE : tracks
    PROGRAMME ||--o{ EXAMINATION : conducts
    ACADEMIC_YEAR ||--o{ EXAMINATION : schedules
    EXAMINATION ||--o{ MARKS : records
    STUDENT ||--o{ MARKS : scores
    SUBJECT ||--o{ MARKS : assessed_in
    EXAMINATION ||--o{ RESULT : summarizes
    STUDENT ||--o{ RESULT : achieves
```
