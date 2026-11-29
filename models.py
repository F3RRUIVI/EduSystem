from pathlib import Path
import os
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

# Создаем движок SQLite
SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///" + str(Path(__file__).resolve().parent / "database.db"))
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})

# Базовый класс для моделей
Base = declarative_base()

# --- МОДЕЛИ (ТАБЛИЦЫ) ---
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    login = Column(String, unique=True, index=True, nullable=False)
    password = Column(String, nullable=False) # Здесь хранится ХЕШ
    role = Column(String, nullable=False)     # admin, teacher, student
    full_name = Column(String, nullable=False)
    group_name = Column(String, nullable=True)
    subject = Column(String, nullable=True)

    # Связь с оценками (студент -> его оценки)
    grades_as_student = relationship("Grade", foreign_keys="[Grade.student_id]", back_populates="student")


class Grade(Base):
    __tablename__ = "grades"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id"))
    teacher_id = Column(Integer, ForeignKey("users.id"))
    subject = Column(String, nullable=False)
    grade = Column(Integer, nullable=False)
    date = Column(String, nullable=False)

    # Связи
    student = relationship("User", foreign_keys=[student_id], back_populates="grades_as_student")
    teacher = relationship("User", foreign_keys=[teacher_id])

class Enrollment(Base):
    __tablename__ = "enrollments"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id"))
    subject = Column(String, nullable=False)
    date = Column(String, nullable=False) # Дата записи
    
    # Связь со студентом
    student = relationship("User", foreign_keys=[student_id])


# Создаем таблицы, если их нет
def init_db():
    Base.metadata.create_all(bind=engine)
    
    # Добавляем тестовых пользователей, если база пуста
    from passlib.context import CryptContext
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    
    db = SessionLocal()
    if db.query(User).filter(User.login == 'admin').first() is None:
        hashed_pass = pwd_context.hash("123")
        users = [
            User(login='admin', password=hashed_pass, role='admin', full_name='Администратор Системы'),
            User(login='teacher1', password=hashed_pass, role='teacher', full_name='Иванов Иван Иванович', subject='Математика'),
            User(login='teacher2', password=hashed_pass, role='teacher', full_name='Петров Петр Петрович', subject='Физика'),
            User(login='student1', password=hashed_pass, role='student', full_name='Сидоров Алексей', group_name='ИС-21'),
            User(login='student2', password=hashed_pass, role='student', full_name='Смирнова Анна', group_name='ИС-21'),
        ]
        db.add_all(users)
        db.commit()
        print("База данных инициализирована, пароли захешированы.")
    db.close()

# Создаем сессию для работы с БД
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Announcement(Base):
    __tablename__ = "announcements"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    content = Column(String, nullable=False)
    date = Column(String, nullable=False) # Формат YYYY-MM-DD
    author = Column(String, nullable=False)

class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    action_type = Column(String, nullable=False) # student_added, teacher_added, grade_added
    text = Column(String, nullable=False)        # Готовый текст события
    date = Column(String, nullable=False)