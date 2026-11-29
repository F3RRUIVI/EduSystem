# База данных

ER-диаграмма отражает физические внешние ключи 11 таблиц ORM. Поля group_name, subject и author — строки, не FK.

```mermaid
erDiagram
    users {
        Integer id PK
        String login UK
        String password
        String role
        String full_name
        String group_name
        String subject
    }
    grades {
        Integer id PK
        Integer student_id FK
        Integer teacher_id FK
        String subject
        Integer grade
        String date
    }
    enrollments {
        Integer id PK
        Integer student_id FK
        String subject
        String date
    }
    announcements {
        Integer id PK
        String title
        String content
        String date
        String author
    }
    activity_logs {
        Integer id PK
        String action_type
        String text
        String date
    }
    groups {
        Integer id PK
        String name UK
    }
    subjects {
        Integer id PK
        String name UK
    }
    semesters {
        Integer id PK
        String name UK
        Date starts_on
        Date ends_on
        Boolean active
    }
    teaching_assignments {
        Integer id PK
        Integer teacher_id FK
        Integer group_id FK
        Integer subject_id FK
        Integer semester_id FK
    }
    lessons {
        Integer id PK
        Integer assignment_id FK
        Date day
    }
    journal_entries {
        Integer id PK
        Integer lesson_id FK
        Integer student_id FK
        Integer grade_id FK, UK
        String attendance
    }
    users o|--o{ grades : student_id
    users o|--o{ grades : teacher_id
    users o|--o{ enrollments : student_id
    users ||--o{ teaching_assignments : teacher_id
    groups ||--o{ teaching_assignments : group_id
    subjects ||--o{ teaching_assignments : subject_id
    semesters ||--o{ teaching_assignments : semester_id
    teaching_assignments ||--o{ lessons : assignment_id
    lessons ||--o{ journal_entries : lesson_id
    users ||--o{ journal_entries : student_id
    grades o|--o| journal_entries : grade_id
```

Уникальные комбинации: назначение (teacher_id, group_id, subject_id, semester_id); занятие (assignment_id, day); запись журнала (lesson_id, student_id). grade_id уникален и может отсутствовать.

Посещаемость: present, late, absent, excused или NULL. Средний балл — по оценкам нового журнала; посещаемость — (present + late) / (present + late + absent). Уважительные пропуски и пустые отметки не входят в знаменатель. Риск — хотя бы один известный показатель ниже порога; при отсутствии риска и одного показателя — недостаточно данных.
