# EduSystem

**Веб-система контроля успеваемости учащихся**  
Курсовая работа по дисциплине «Веб-программирование» · вариант №27 · версия 7.1

![Python](https://img.shields.io/badge/Python-3.11-3776AB) ![FastAPI](https://img.shields.io/badge/FastAPI-009688) ![SQLite](https://img.shields.io/badge/SQLite-003B57) ![Version](https://img.shields.io/badge/version-7.1-blue)

## Возможности

| Администратор | Преподаватель | Студент |
|---|---|---|
| Пользователи, группы, дисциплины, семестры, назначения | Оценки, посещаемость, журнал назначенных групп | Собственные оценки, журнал и дисциплины |
| Общий мониторинг, объявления, отчёты | Мониторинг своих назначений, Excel | Индивидуальный мониторинг и Excel |

Интерфейс: русский, казахский, английский; светлая и тёмная темы. Сервер: FastAPI, Pydantic, SQLAlchemy, SQLite, JWT/OAuth2, bcrypt, openpyxl. Клиент: Jinja2, HTML, CSS, JavaScript, Chart.js.

## Запуск на Windows (PowerShell)

```powershell
git clone https://github.com/F3RRUIVI/EduSystem.git
cd EduSystem
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Если проект уже открыт в VS Code, первые две команды не нужны. Для приватного репозитория потребуется доступ GitHub.

### Демонстрация

```powershell
if (-not (Test-Path demo.db)) { .\.venv\Scripts\python.exe seed_demo.py demo.db }
cmd /c start-demo.cmd
```

Демо-база не включена в Git; генератор создаёт новую базу с вымышленными данными и не перезаписывает существующую. 36 студентов, 4 преподавателя, 3 группы, 4 дисциплины. Пароль всех демо-аккаунтов: `EduDemo2026!`.

| Роль | Логин |
|---|---|
| Администратор | `admin` |
| Преподаватель | `teacher1`–`teacher4` |
| Студент | `student1`–`student36` |
| Пример группы риска | `student3` |
| Нет данных | `student12` |

### Обычная база

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --reload
```

По умолчанию используется `database.db`. Начальные аккаунты новой базы: `admin`, `teacher1`, `teacher2`, `student1`, `student2`; пароль `123`. Это исключительно локальные учебные аккаунты. Не используйте их при публичном развёртывании. Остановка сервера — Ctrl+C.

- [Приложение](http://127.0.0.1:8000)
- [Swagger UI](http://127.0.0.1:8000/docs)
- [ReDoc](http://127.0.0.1:8000/redoc)

## Структура

```text
main.py          # FastAPI, авторизация, базовые API и Pydantic
models.py        # ORM и подключение SQLite
academic.py      # группы, дисциплины, семестры
journal.py       # назначения, занятия, журнал
monitoring.py    # вычисление показателей и риска
reports.py       # формирование Excel
seed_demo.py     # генерация демонстрационной БД
templates/       # HTML-страницы
static/          # CSS и JavaScript
tests/           # автоматические проверки
docs/            # техническая документация
```

## Документация

- [Архитектура](docs/architecture.md)
- [База данных и ER-диаграмма](docs/database.md)
- [REST API](docs/api.md)
- [Тестирование](docs/testing.md)
- [История версий](CHANGELOG.md)
- [Финальная приёмка](FINAL_CHECK.md)

## Тестирование

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

В среде предыдущей сборки четыре изолированных теста прошли; полный JWT и интерактивные браузерные сценарии не подтверждены. Ограничения и порядок приёмки описаны в документации. Для графиков и иконок требуется доступ к CDN. `SECRET_KEY` можно задать через переменную окружения; иначе ключ генерируется при запуске. Базы и секреты не публикуются в Git.
