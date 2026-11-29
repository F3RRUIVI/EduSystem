"""Create a NEW fictional SQLite database. Never overwrites an existing file."""
import os, sys, random
from pathlib import Path
from datetime import date, timedelta

def seed(path, password_hash=None):
    path=Path(path).resolve()
    if path.exists(): raise FileExistsError(f'Already exists: {path}')
    os.environ['DATABASE_URL']='sqlite:///'+str(path)
    from models import Base, engine, SessionLocal, User, Grade, Enrollment, Announcement, ActivityLog
    from academic import Group, Subject, Semester
    from journal import Assignment, Lesson, JournalEntry
    if password_hash is None:
        from passlib.context import CryptContext
        password_hash=CryptContext(schemes=['bcrypt']).hash('EduDemo2026!')
    Base.metadata.create_all(engine)
    rng=random.Random(27)
    with SessionLocal() as db:
        groups=[Group(name=n) for n in ['DSR-242','IS-241','VT-243']]; subjects=[Subject(name=n) for n in ['Веб-программирование','Компьютерные сети','Информационная безопасность','Базы данных']]
        sem=Semester(name='2026–2027 · 1',starts_on=date(2026,9,1),ends_on=date(2026,12,31),active=True)
        db.add_all(groups+subjects+[sem]); db.flush()
        db.add(User(login='admin',password=password_hash,role='admin',full_name='Демо Администратор'))
        teachers=[]
        for i,s in enumerate(subjects,1):
            t=User(login=f'teacher{i}',password=password_hash,role='teacher',full_name=['Анна Соколова','Марат Алимов','Елена Орлова','Арман Касымов'][i-1],subject=s.name); teachers.append(t); db.add(t)
        names=['Алихан','Алина','Дмитрий','Анна','Максим','Айдана','Артём','София','Данияр','Мария','Андрей','Аружан']; surnames=['Садыков','Ким','Орлов','Серикова','Волков','Исаева','Миронов','Ахметова','Тлеубаев','Попова','Ли','Нуржанова']
        roster=[]
        for gi,g in enumerate(groups):
            students=[]
            for j in range(12):
                idx=gi*12+j+1; u=User(login=f'student{idx}',password=password_hash,role='student',full_name=f'{names[j]} {surnames[(j+gi*4)%12]}',group_name=g.name); students.append(u); db.add(u)
            roster.append(students)
        db.flush()
        for gi,g in enumerate(groups):
            for si,(s,t) in enumerate(zip(subjects,teachers)):
                a=Assignment(teacher_id=t.id,group_id=g.id,subject_id=s.id,semester_id=sem.id); db.add(a); db.flush()
                for u in roster[gi]: db.add(Enrollment(student_id=u.id,subject=s.name,date='2026-09-01'))
                for week in range(12):
                    day=date(2026,9,1)+timedelta(days=week*7+si); l=Lesson(assignment_id=a.id,day=day); db.add(l); db.flush()
                    for j,u in enumerate(roster[gi]):
                        if j==11: continue # no data example
                        risk=j in (2,8); attendance=rng.choices(['present','absent','late','excused'],[55,32,10,3] if risk else [87,5,6,2])[0]
                        grade=None
                        if attendance in ('present','late') and rng.random()<.85:
                            grade=Grade(student_id=u.id,teacher_id=t.id,subject=s.name,date=day.isoformat(),grade=rng.choices([2,3,4,5],[55,35,8,2] if j==2 else [3,15,45,37])[0]); db.add(grade); db.flush()
                        db.add(JournalEntry(lesson_id=l.id,student_id=u.id,grade_id=grade.id if grade else None,attendance=attendance))
        for title,content,day in [('Промежуточный контроль','Проверьте оценки и посещаемость в учебном журнале.','2026-11-20'),('Учебный семестр','В разделе мониторинга доступны результаты за первый семестр.','2026-11-23'),('Отчётность','Выгрузка учебных результатов доступна в формате Excel.','2026-11-26')]: db.add(Announcement(title=title,content=content,date=day,author='Демо Администратор'))
        for text in ['Созданы демонстрационные учебные группы','Назначены преподаватели','Заполнен учебный журнал']: db.add(ActivityLog(action_type='journal_updated',text=text,date='2026-11-26 10:00'))
        db.commit()
    engine.dispose()
if __name__=='__main__': seed(sys.argv[1] if len(sys.argv)>1 else 'demo.db')
