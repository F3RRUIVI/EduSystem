from fastapi import FastAPI, Request, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from jose import JWTError, jwt
from datetime import datetime, timedelta, timezone, date
from typing import Optional
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, field_validator, StrictInt
from sqlalchemy.orm import Session
from models import init_db, SessionLocal, User, Grade, Announcement, Enrollment, ActivityLog
from academic import sync_catalogs, validate_user_fields, build_router, Group
from journal import Assignment, JournalEntry, build_journal_router
from passlib.context import CryptContext
import openpyxl
import io
from fastapi.responses import StreamingResponse
import secrets
import string
import os
from pathlib import Path
from typing import Literal
from sqlalchemy.exc import IntegrityError

# --- НАСТРОЙКИ JWT ---
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_urlsafe(48)
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/token")

app = FastAPI(title="EduSystem API", version="7.1.0")
init_db()
sync_catalogs()

app.mount("/static", StaticFiles(directory=str(Path(__file__).resolve().parent / "static")), name="static")
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))

# --- МОДЕЛИ ДАННЫХ (Pydantic) ---
class LoginData(BaseModel):
    login: str
    password: str

class DatedData(BaseModel):
    date: str

    @field_validator("date")
    @classmethod
    def valid_date(cls, value):
        return date.fromisoformat(value).isoformat()

class GradeData(DatedData):
    student_id: int
    grade: StrictInt = Field(ge=2, le=5)
    date: str

class NewUserData(BaseModel):
    role: Literal["student", "teacher"]
    full_name: str = Field(min_length=1)
    login: str = Field(min_length=1)
    password: str = Field(min_length=3)
    group_name: Optional[str] = None
    subject: Optional[str] = None

class PasswordChangeData(BaseModel):
    old_password: str
    new_password: str = Field(min_length=3)

class AnnouncementData(DatedData):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=5000)
    date: str

class EnrollmentData(DatedData):
    student_id: int
    subject: str
    date: str

# --- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ---
def log_activity(db: Session, action_type: str, text: str):
    log = ActivityLog(
        action_type=action_type,
        text=text,
        date=datetime.now().strftime("%Y-%m-%d %H:%M")
    )
    db.add(log)
    db.commit()

# --- ПОДКЛЮЧЕНИЕ К БАЗЕ (SQLAlchemy) ---
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- ФУНКЦИИ ДЛЯ JWT ---
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=15))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(status_code=401, detail="Не удалось проверить учетные данные", headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        login: str = payload.get("sub")
        if login is None: raise credentials_exception
    except JWTError:
        raise credentials_exception
    user = db.query(User).filter(User.login == login).first()
    if user is None: raise credentials_exception
    return user

def require_role(*roles: str):
    async def checker(current_user=Depends(get_current_user)):
        if current_user.role not in roles:
            raise HTTPException(status_code=403, detail="Недостаточно прав")
        return current_user
    return checker

get_current_admin = require_role("admin")
get_current_teacher = require_role("teacher")
get_current_staff = require_role("teacher", "admin")

# --- СТРАНИЦЫ ---
@app.get("/")
async def login_page(request: Request): return templates.TemplateResponse(request=request, name="index.html")
@app.get("/admin")
async def admin_page(request: Request): return templates.TemplateResponse(request=request, name="admin.html")
@app.get("/teacher")
async def teacher_page(request: Request): return templates.TemplateResponse(request=request, name="teacher.html")
@app.get("/student")
async def student_page(request: Request): return templates.TemplateResponse(request=request, name="student.html")

# --- АВТОРИЗАЦИЯ ---
@app.post("/api/login")
async def login(data: LoginData, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.login == data.login).first()
    if not user or not pwd_context.verify(data.password, user.password):
        raise HTTPException(401, "Неверный логин или пароль", headers={"WWW-Authenticate": "Bearer"})
    
    access_token = create_access_token(
        data={"sub": user.login, "role": user.role}, 
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    return {
        "status": "success", "access_token": access_token, "token_type": "bearer",
        "user": {"id": user.id, "login": user.login, "role": user.role, "full_name": user.full_name, "group_name": user.group_name, "subject": user.subject}
    }

@app.post("/api/token")
async def oauth_token(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    result = await login(LoginData(login=form.username, password=form.password), db)
    return {"access_token": result["access_token"], "token_type": "bearer"}


def assigned_student(db, teacher, student_id):
    return bool(teacher.subject and db.query(Enrollment).filter_by(student_id=student_id, subject=teacher.subject).first())


# --- АДМИНИСТРАТОР ---
@app.get("/api/users")
async def get_all_users(db: Session = Depends(get_db), current_admin=Depends(get_current_admin)):
    users = db.query(User).filter(User.role != 'admin').all()
    return [{"id": u.id, "login": u.login, "role": u.role, "full_name": u.full_name, "group_name": u.group_name, "subject": u.subject} for u in users]

@app.post("/api/users")
async def create_user(data: NewUserData, db: Session = Depends(get_db), current_admin=Depends(get_current_admin)):
    if data.role not in ("student", "teacher"):
        return {"status": "error", "message": "Недопустимая роль"}
    if db.query(User).filter(User.login == data.login).first():
        return {"status": "error", "message": "Логин уже существует"}
    
    validate_user_fields(db, data.role, data.group_name, data.subject)
    new_user = User(
        login=data.login, password=pwd_context.hash(data.password),
        role=data.role, full_name=data.full_name, group_name=data.group_name, subject=data.subject
    )
    db.add(new_user)
    db.commit()
    
    role_ru = "Студент" if data.role == "student" else "Преподаватель"
    text = f"{role_ru} {data.full_name} успешно зачислен(а) в университет."
    log_activity(db, f"{data.role}_added", text)
    
    return {"status": "success", "message": "Пользователь успешно добавлен"}

@app.delete("/api/users/{user_id}")
async def delete_user(user_id: int, db: Session = Depends(get_db), current_admin=Depends(get_current_admin)):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(404, "Пользователь не найден")
    if target.role == "admin":
        raise HTTPException(400, "Нельзя удалить администратора")
    if db.query(Assignment).filter_by(teacher_id=user_id).first() or db.query(JournalEntry).filter_by(student_id=user_id).first():
        raise HTTPException(409, "User has journal records")
    db.query(Grade).filter((Grade.student_id == user_id) | (Grade.teacher_id == user_id)).delete()
    db.query(Enrollment).filter(Enrollment.student_id == user_id).delete()
    db.query(User).filter(User.id == user_id).delete()
    db.commit()
    return {"status": "success"}

@app.post("/api/admin/reset-password/{user_id}")
async def admin_reset_password(user_id: int, db: Session = Depends(get_db), current_admin=Depends(get_current_admin)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user: raise HTTPException(404, "Пользователь не найден")
    
    temp_password = ''.join(secrets.choice(string.digits) for _ in range(6))
    user.password = pwd_context.hash(temp_password)
    db.commit()
    return {"status": "success", "message": f"Новый пароль: {temp_password}"}

@app.get("/api/export/admin")
async def export_admin_excel(db: Session = Depends(get_db), current_admin=Depends(get_current_admin)):
    users = db.query(User).filter(User.role != 'admin').all()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Пользователи"
    headers = ["Роль", "ФИО", "Группа", "Предмет", "Логин"]
    ws.append(headers)
    for cell in ws[1]: cell.font = openpyxl.styles.Font(bold=True)
    
    for u in users:
        role_name = "Студент" if u.role == "student" else "Преподаватель"
        ws.append([role_name, u.full_name, u.group_name or "-", u.subject or "-", u.login])
    
    for row in ws.iter_rows():
        for cell in row:
            if cell.data_type == "f":
                cell.data_type = "s"
    file_stream = io.BytesIO()
    wb.save(file_stream)
    file_stream.seek(0)
    return StreamingResponse(file_stream, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=users.xlsx"})

# --- ПРЕПОДАВАТЕЛЬ ---
@app.get("/api/students")
async def get_students(db: Session = Depends(get_db), current_user=Depends(get_current_staff)):
    query = db.query(User).filter(User.role == 'student')
    if current_user.role == 'teacher':
        assigned_groups = db.query(Group.name).join(Assignment, Assignment.group_id == Group.id).filter(Assignment.teacher_id == current_user.id)
        if db.query(Assignment).filter_by(teacher_id=current_user.id).first():
            query = query.filter(User.group_name.in_(assigned_groups))
        else:
            query = query.join(Enrollment, Enrollment.student_id == User.id).filter(Enrollment.subject == current_user.subject)
    students = query.all()
    return [{"id": s.id, "full_name": s.full_name, "group_name": s.group_name} for s in students]

@app.post("/api/grades")
async def add_grade(data: GradeData, db: Session = Depends(get_db), current_teacher=Depends(get_current_teacher)):
    student = db.query(User).filter((User.id == data.student_id) & (User.role == 'student')).first()
    if not student:
        raise HTTPException(404, "Студент не найден")
    
    if db.query(Assignment).filter_by(teacher_id=current_teacher.id).first():
        raise HTTPException(409, "Use academic journal for assigned groups")
    if not assigned_student(db, current_teacher, student.id):
        raise HTTPException(403, "Студент не записан на вашу дисциплину")
    new_grade = Grade(
        student_id=data.student_id, teacher_id=current_teacher.id,
        subject=current_teacher.subject, grade=data.grade, date=data.date
    )
    db.add(new_grade)
    db.commit()
    
    text = f"Преподаватель {current_teacher.full_name} поставил оценку {data.grade} студенту {student.full_name} по предмету {current_teacher.subject}."
    log_activity(db, "grade_added", text)
    
    return {"status": "success", "message": "Оценка выставлена"}

@app.get("/api/grades/teacher/{teacher_id}")
async def get_teacher_grades(teacher_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_staff)):
    if current_user.role == "teacher" and current_user.id != teacher_id:
        raise HTTPException(403, "Недостаточно прав")
    grades = db.query(Grade, User).join(User, Grade.student_id == User.id).filter(Grade.teacher_id == teacher_id).all()
    linked_ids = {r[0] for r in db.query(JournalEntry.grade_id).filter(JournalEntry.grade_id.isnot(None)).all()}
    return [{"id": g.Grade.id, "subject": g.Grade.subject, "grade": g.Grade.grade, "date": g.Grade.date, "student_name": g.User.full_name, "journal_linked": g.Grade.id in linked_ids} for g in grades]

@app.get("/api/grades/student/{student_id}/subject/{subject}")
async def get_student_grades_by_subject(student_id: int, subject: str, db: Session = Depends(get_db), current_user=Depends(get_current_staff)):
    query = db.query(Grade, User).join(User, Grade.teacher_id == User.id).filter(Grade.student_id == student_id, Grade.subject == subject)
    if current_user.role == "teacher":
        if subject != current_user.subject or not assigned_student(db, current_user, student_id):
            raise HTTPException(403, "Недостаточно прав")
        query = query.filter(Grade.teacher_id == current_user.id)
    grades = query.all()
    return [{"id": g.Grade.id, "grade": g.Grade.grade, "date": g.Grade.date, "teacher_name": g.User.full_name} for g in grades]

# --- ЭКСПОРТ В EXCEL ДЛЯ ПРЕПОДАВАТЕЛЯ ---
@app.get("/api/export/teacher/{teacher_id}")
async def export_teacher_excel(teacher_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_staff)):
    if current_user.role == "teacher" and current_user.id != teacher_id:
        raise HTTPException(403, "Недостаточно прав")
    
    grades = db.query(Grade, User).join(User, Grade.student_id == User.id).filter(Grade.teacher_id == teacher_id).all()
    
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Журнал оценок"
    headers = ["Студент", "Группа", "Оценка", "Дата"]
    ws.append(headers)
    for cell in ws[1]: cell.font = openpyxl.styles.Font(bold=True)
    
    for g in grades:
        ws.append([g.User.full_name, g.User.group_name or "-", g.Grade.grade, g.Grade.date])
    
    for row in ws.iter_rows():
        for cell in row:
            if cell.data_type == "f":
                cell.data_type = "s"
    file_stream = io.BytesIO()
    wb.save(file_stream)
    file_stream.seek(0)
    return StreamingResponse(file_stream, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f"attachment; filename=grades_teacher_{teacher_id}.xlsx"})

# --- СТУДЕНТ ---
@app.get("/api/grades/{student_id}")
async def get_student_grades(student_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    if current_user.role == "student" and current_user.id != student_id:
        raise HTTPException(403, "Недостаточно прав")
    if current_user.role == "teacher":
        raise HTTPException(403, "Используйте журнал своей дисциплины")
    grades = db.query(Grade, User).join(User, Grade.teacher_id == User.id).filter(Grade.student_id == student_id).all()
    return [{"subject": g.Grade.subject, "grade": g.Grade.grade, "date": g.Grade.date, "teacher_name": g.User.full_name} for g in grades]

# --- ЭКСПОРТ В EXCEL ДЛЯ СТУДЕНТА ---
@app.get("/api/export/student/{student_id}")
async def export_student_excel(student_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    if current_user.role == "student" and current_user.id != student_id:
        raise HTTPException(403, "Недостаточно прав")
    
    if current_user.role == "teacher":
        raise HTTPException(403, "Используйте журнал своей дисциплины")
    grades = db.query(Grade, User).join(User, Grade.teacher_id == User.id).filter(Grade.student_id == student_id).all()
    
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Мои оценки"
    headers = ["Предмет", "Оценка", "Дата", "Преподаватель"]
    ws.append(headers)
    for cell in ws[1]: cell.font = openpyxl.styles.Font(bold=True)
    
    for g in grades:
        ws.append([g.Grade.subject, g.Grade.grade, g.Grade.date, g.User.full_name])
    
    for row in ws.iter_rows():
        for cell in row:
            if cell.data_type == "f":
                cell.data_type = "s"
    file_stream = io.BytesIO()
    wb.save(file_stream)
    file_stream.seek(0)
    return StreamingResponse(file_stream, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f"attachment; filename=grades_student_{student_id}.xlsx"})

# --- СМЕНА ПАРОЛЯ ---
@app.post("/api/change-password")
async def change_password(data: PasswordChangeData, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    if not pwd_context.verify(data.old_password, current_user.password):
        return {"status": "error", "message": "Старый пароль неверен"}
    current_user.password = pwd_context.hash(data.new_password)
    db.commit()
    return {"status": "success", "message": "Пароль изменен"}

# --- СТАТИСТИКА ДЛЯ АДМИНА (ДЛЯ ГРАФИКОВ) ---
@app.get("/api/admin/stats")
async def get_admin_stats(db: Session = Depends(get_db), current_admin=Depends(get_current_admin)):
    users = db.query(User).filter(User.role != 'admin').all()
    grades = db.query(Grade).all()
    
    # 1. Средний балл по ГРУППАМ (с нормализацией названий)
    group_stats = {}
    for u in users:
        if u.role == 'student' and u.group_name:
            clean_group = u.group_name.strip().upper()
            if clean_group not in group_stats:
                group_stats[clean_group] = {"sum": 0, "count": 0}
    
    for g in grades:
        student = db.query(User).filter(User.id == g.student_id).first()
        if student and student.group_name:
            clean_group = student.group_name.strip().upper()
            if clean_group in group_stats:
                group_stats[clean_group]["sum"] += g.grade
                group_stats[clean_group]["count"] += 1
    
    avg_groups = {}
    for grp, data in group_stats.items():
        if data["count"] > 0:
            avg_groups[grp] = round(data["sum"] / data["count"], 1)
        else:
            avg_groups[grp] = 0
            
    # 2. Распределение оценок
    distribution = {2: 0, 3: 0, 4: 0, 5: 0}
    for g in grades:
        if g.grade in distribution:
            distribution[g.grade] += 1

    # 3. Общий средний балл
    total_avg = 0
    if grades:
        total_avg = round(sum(g.grade for g in grades) / len(grades), 1)

    return {
        "users": [{"id": u.id, "login": u.login, "role": u.role, "full_name": u.full_name, "group_name": u.group_name, "subject": u.subject} for u in users],
        "avg_groups": avg_groups,
        "distribution": distribution,
        "total_avg": total_avg,
        "total_grades_count": len(grades)
    }

# --- ОБЪЯВЛЕНИЯ ---
@app.get("/api/announcements")
async def get_announcements(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    announcements = db.query(Announcement).order_by(Announcement.id.desc()).all()
    return [{"id": a.id, "title": a.title, "content": a.content, "date": a.date, "author": a.author} for a in announcements]

@app.post("/api/announcements")
async def create_announcement(data: AnnouncementData, db: Session = Depends(get_db), current_admin=Depends(get_current_admin)):
    new_ann = Announcement(
        title=data.title, content=data.content, date=data.date, author=current_admin.full_name
    )
    db.add(new_ann)
    db.commit()
    return {"status": "success", "message": "Объявление опубликовано"}

@app.delete("/api/announcements/{ann_id}")
async def delete_announcement(ann_id: int, db: Session = Depends(get_db), current_admin=Depends(get_current_admin)):
    db.query(Announcement).filter(Announcement.id == ann_id).delete()
    db.commit()
    return {"status": "success"}

# --- ПОЛУЧЕНИЕ ДЕТАЛЕЙ ПОЛЬЗОВАТЕЛЯ (ДЛЯ КАРТОЧКИ) ---
@app.get("/api/users/{user_id}/details")
async def get_user_details(user_id: int, db: Session = Depends(get_db), current_admin=Depends(get_current_admin)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(404, "Пользователь не найден")
    
    result = {
        "id": user.id,
        "full_name": user.full_name,
        "login": user.login,
        "role": user.role,
        "group_name": user.group_name,
        "subject": user.subject,
        "grades": []
    }
    
    if user.role == 'student':
        grades = db.query(Grade).filter(Grade.student_id == user_id).all()
        result["grades"] = [{"subject": g.subject, "grade": g.grade, "date": g.date} for g in grades]
        
    return result

# --- ЗАПИСЬ НА ДИСЦИПЛИНЫ ---
@app.get("/api/subjects")
async def get_available_subjects(db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    teachers = db.query(User).filter(User.role == 'teacher').all()
    subjects = list(set([t.subject for t in teachers if t.subject]))
    return subjects

@app.post("/api/enroll")
async def enroll_subject(data: EnrollmentData, db: Session = Depends(get_db), current_user=Depends(require_role("student"))):
    # Студент может записать на предмет только себя
    if data.student_id != current_user.id:
        raise HTTPException(403, "Недостаточно прав")
    if not db.query(User).filter_by(role="teacher", subject=data.subject).first():
        raise HTTPException(404, "Дисциплина не найдена")
    existing = db.query(Enrollment).filter(
        Enrollment.student_id == data.student_id,
        Enrollment.subject == data.subject
    ).first()
    
    if existing:
        return {"status": "error", "message": "Вы уже записаны на этот предмет"}
    
    new_enroll = Enrollment(
        student_id=data.student_id,
        subject=data.subject,
        date=data.date
    )
    db.add(new_enroll)
    db.commit()
    return {"status": "success", "message": "Вы успешно записаны!"}

@app.get("/api/enrollments/{student_id}")
async def get_student_enrollments(student_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    if current_user.role == "student" and current_user.id != student_id:
        raise HTTPException(403, "Недостаточно прав")
    if current_user.role == "teacher":
        raise HTTPException(403, "Недостаточно прав")
    enrollments = db.query(Enrollment).filter(Enrollment.student_id == student_id).all()
    return [{"id": e.id, "subject": e.subject, "date": e.date} for e in enrollments]

@app.get("/api/admin/enrollments")
async def get_all_enrollments(db: Session = Depends(get_db), current_admin=Depends(get_current_admin)):
    enrollments = db.query(Enrollment, User).join(User, Enrollment.student_id == User.id).all()
    return [
        {
            "id": e.Enrollment.id, 
            "student_name": e.User.full_name, 
            "group_name": e.User.group_name,
            "subject": e.Enrollment.subject, 
            "date": e.Enrollment.date
        } for e in enrollments
    ]

@app.delete("/api/enrollments/{enroll_id}")
async def delete_enrollment(enroll_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    enrollment = db.query(Enrollment).filter(Enrollment.id == enroll_id).first()
    if not enrollment:
        raise HTTPException(404, "Запись не найдена")
    # Студент удаляет только свои записи; преподаватель удалять записи не может
    if current_user.role == "teacher" or (current_user.role == "student" and enrollment.student_id != current_user.id):
        raise HTTPException(403, "Недостаточно прав")
    db.delete(enrollment)
    db.commit()
    return {"status": "success"}

# --- ЛЕНТА АКТИВНОСТИ ---
@app.get("/api/admin/recent-activity")
async def get_recent_activity(db: Session = Depends(get_db), current_admin=Depends(get_current_admin)):
    logs = db.query(ActivityLog).order_by(ActivityLog.id.desc()).limit(7).all()
    return [{"text": l.text, "date": l.date, "type": l.action_type} for l in logs]

class GradeUpdate(DatedData):
    grade: StrictInt = Field(ge=2, le=5)

@app.patch("/api/grades/{grade_id}")
async def update_grade(grade_id: int, data: GradeUpdate, db: Session = Depends(get_db), teacher=Depends(get_current_teacher)):
    grade = db.get(Grade, grade_id)
    if not grade:
        raise HTTPException(404, "Оценка не найдена")
    if grade.teacher_id != teacher.id:
        raise HTTPException(403, "Недостаточно прав")
    if db.query(JournalEntry).filter_by(grade_id=grade_id).first(): raise HTTPException(409, "Edit in academic journal")
    grade.grade, grade.date = data.grade, data.date
    log_activity(db, "grade_updated", f"Оценка №{grade_id} изменена преподавателем {teacher.id}")
    return {"status": "success"}

@app.delete("/api/grades/{grade_id}")
async def remove_grade(grade_id: int, db: Session = Depends(get_db), teacher=Depends(get_current_teacher)):
    grade = db.get(Grade, grade_id)
    if not grade:
        raise HTTPException(404, "Оценка не найдена")
    if grade.teacher_id != teacher.id:
        raise HTTPException(403, "Недостаточно прав")
    if db.query(JournalEntry).filter_by(grade_id=grade_id).first(): raise HTTPException(409, "Edit in academic journal")
    db.delete(grade)
    log_activity(db, "grade_deleted", f"Оценка №{grade_id} удалена преподавателем {teacher.id}")
    return {"status": "success"}


app.include_router(build_router(get_db, get_current_admin, get_current_user))

app.include_router(build_journal_router(get_db, get_current_user, get_current_admin))

from monitoring import build_monitoring_router
app.include_router(build_monitoring_router(get_db, get_current_user))
