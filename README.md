# Веб-система контроля успеваемости учащихся

Курсовая работа по дисциплине «Веб программирование» (вариант № 27).

## Технологии
Python 3.11, FastAPI, Pydantic, Uvicorn, SQLAlchemy (ORM) + SQLite, Jinja2 (отдача HTML-страниц),
JWT (python-jose), хеширование паролей bcrypt (passlib), openpyxl (экспорт в Excel),
клиентская часть: HTML, CSS, JavaScript (fetch).

## Запуск
```bash
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
uvicorn main:app --reload
```
Приложение: http://127.0.0.1:8000  
Документация API: http://127.0.0.1:8000/docs и http://127.0.0.1:8000/redoc

При первом запуске создаётся файл `database.db` и тестовые пользователи (пароль у всех `123`):
`admin`, `teacher1` (Математика), `teacher2` (Физика), `student1`, `student2`.

## Структура проекта
```
main.py            — приложение FastAPI: маршруты, JWT, Pydantic-схемы
models.py          — ORM-модели SQLAlchemy (User, Grade, Enrollment, Announcement, ActivityLog), создание БД
templates/         — HTML-страницы (вход, администратор, преподаватель, студент)
static/css/        — стили (светлая и тёмная тема)
static/js/         — ui.js (тема и уведомления), translations.js (переводы страницы входа)
requirements.txt   — зависимости
```

## Роли и доступ
- admin — управление пользователями, сброс паролей, выгрузка в Excel;
- teacher — выставление оценок и просмотр своих оценок;
- student — просмотр своих оценок, запись на дисциплины, уведомления.

Доступ к защищённым маршрутам требует заголовка `Authorization: Bearer <токен>`
(токен выдаёт `POST /api/login`, срок действия 30 минут).
Секретный ключ можно задать переменной окружения `SECRET_KEY`.
