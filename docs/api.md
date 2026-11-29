# REST API

Автоматическая документация: `/docs`, `/redoc`. Для защищённых маршрутов используйте Bearer JWT (Swagger Authorize, `/api/token`). Роли и принадлежность записей проверяются сервером; таблица перечисляет фактические маршруты, а не обещает одинаковые права для всех.

| Метод | Путь | Обработчик |
|---|---|---|
| GET | `/` | `login_page` |
| GET | `/admin` | `admin_page` |
| GET | `/teacher` | `teacher_page` |
| GET | `/student` | `student_page` |
| POST | `/api/login` | `login` |
| POST | `/api/token` | `oauth_token` |
| GET | `/api/users` | `get_all_users` |
| POST | `/api/users` | `create_user` |
| DELETE | `/api/users/{user_id}` | `delete_user` |
| POST | `/api/admin/reset-password/{user_id}` | `admin_reset_password` |
| GET | `/api/export/admin` | `export_admin_excel` |
| GET | `/api/students` | `get_students` |
| POST | `/api/grades` | `add_grade` |
| GET | `/api/grades/teacher/{teacher_id}` | `get_teacher_grades` |
| GET | `/api/grades/student/{student_id}/subject/{subject}` | `get_student_grades_by_subject` |
| GET | `/api/export/teacher/{teacher_id}` | `export_teacher_excel` |
| GET | `/api/grades/{student_id}` | `get_student_grades` |
| GET | `/api/export/student/{student_id}` | `export_student_excel` |
| POST | `/api/change-password` | `change_password` |
| GET | `/api/admin/stats` | `get_admin_stats` |
| GET | `/api/announcements` | `get_announcements` |
| POST | `/api/announcements` | `create_announcement` |
| DELETE | `/api/announcements/{ann_id}` | `delete_announcement` |
| GET | `/api/users/{user_id}/details` | `get_user_details` |
| GET | `/api/subjects` | `get_available_subjects` |
| POST | `/api/enroll` | `enroll_subject` |
| GET | `/api/enrollments/{student_id}` | `get_student_enrollments` |
| GET | `/api/admin/enrollments` | `get_all_enrollments` |
| DELETE | `/api/enrollments/{enroll_id}` | `delete_enrollment` |
| GET | `/api/admin/recent-activity` | `get_recent_activity` |
| PATCH | `/api/grades/{grade_id}` | `update_grade` |
| DELETE | `/api/grades/{grade_id}` | `remove_grade` |
| GET | `/api/academic/catalogs` | `catalogs` |
| POST | `/api/academic/catalogs/{kind}` | `create` |
| PATCH | `/api/academic/catalogs/{kind}/{id}` | `rename` |
| DELETE | `/api/academic/catalogs/{kind}/{id}` | `remove` |
| GET | `/api/academic/semesters` | `semesters` |
| POST | `/api/academic/semesters` | `create_semester` |
| PATCH | `/api/academic/semesters/{id}` | `update_semester` |
| DELETE | `/api/academic/semesters/{id}` | `delete_semester` |
| PATCH | `/api/academic/users/{id}` | `edit_user` |
| POST | `/api/academic/enrollments` | `assign` |
| GET | `/api/journal/assignments` | `assignments` |
| POST | `/api/journal/assignments` | `create` |
| GET | `/api/journal/assignments/{id}` | `read` |
| PUT | `/api/journal/assignments/{id}/entry` | `save` |
| GET | `/api/journal/assignments/{id}/export` | `export` |
| GET | `/api/monitoring` | `report` |
| GET | `/api/monitoring/export` | `export` |

## Пример проверки валидации
В Swagger авторизуйтесь преподавателем, выберите действительное назначение, затем отправьте PUT `/api/journal/assignments/{id}/entry` с телом `{"student_id": 1, "day": "2026-11-10", "grade": 6, "attendance": "present"}`. Pydantic требует целое значение от 2 до 5; ожидается 422. Это сценарий проверки, не фактически полученный результат. Для успешной записи используйте ID студента из выбранной группы и допустимую дату.
