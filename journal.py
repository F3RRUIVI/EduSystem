from reports import journal_excel
from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, StrictInt
from sqlalchemy import Column, Integer, String, Date, ForeignKey, UniqueConstraint
from models import Base, User, Grade, ActivityLog
from academic import Group, Subject, Semester

class Assignment(Base):
    __tablename__ = 'teaching_assignments'
    id = Column(Integer, primary_key=True)
    teacher_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    group_id = Column(Integer, ForeignKey('groups.id'), nullable=False)
    subject_id = Column(Integer, ForeignKey('subjects.id'), nullable=False)
    semester_id = Column(Integer, ForeignKey('semesters.id'), nullable=False)
    __table_args__ = (UniqueConstraint('teacher_id','group_id','subject_id','semester_id'),)

class Lesson(Base):
    __tablename__ = 'lessons'
    id = Column(Integer, primary_key=True)
    assignment_id = Column(Integer, ForeignKey('teaching_assignments.id'), nullable=False)
    day = Column(Date, nullable=False)
    __table_args__ = (UniqueConstraint('assignment_id','day'),)

class JournalEntry(Base):
    __tablename__ = 'journal_entries'
    id = Column(Integer, primary_key=True)
    lesson_id = Column(Integer, ForeignKey('lessons.id'), nullable=False)
    student_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    grade_id = Column(Integer, ForeignKey('grades.id'), unique=True, nullable=True)
    attendance = Column(String, nullable=True)
    __table_args__ = (UniqueConstraint('lesson_id','student_id'),)

class AssignmentData(BaseModel):
    teacher_id: int
    group_id: int
    subject_id: int
    semester_id: int

class EntryData(BaseModel):
    student_id: int
    day: date
    grade: StrictInt | None = Field(default=None, ge=2, le=5)
    attendance: Literal['present','absent','late','excused'] | None = None


def build_journal_router(get_db, get_user, get_admin):
    router = APIRouter(prefix='/api/journal', tags=['Journal'])
    def get(db, model, id):
        row = db.get(model,id)
        if row is None: raise HTTPException(404,'Record not found')
        return row
    def view(db,a):
        return dict(id=a.id, teacher=get(db,User,a.teacher_id).full_name, group=get(db,Group,a.group_id).name, subject=get(db,Subject,a.subject_id).name, semester=get(db,Semester,a.semester_id).name)
    @router.get('/assignments')
    def assignments(db=Depends(get_db), user=Depends(get_user)):
        q=db.query(Assignment)
        if user.role=='teacher': q=q.filter_by(teacher_id=user.id)
        elif user.role=='student': q=q.join(Group,Group.id==Assignment.group_id).filter(Group.name==user.group_name)
        elif user.role!='admin': raise HTTPException(403,'Forbidden')
        return [view(db,a) for a in q.all()]
    @router.post('/assignments',status_code=201)
    def create(data:AssignmentData,db=Depends(get_db),user=Depends(get_admin)):
        t=get(db,User,data.teacher_id); s=get(db,Subject,data.subject_id)
        get(db,Group,data.group_id); get(db,Semester,data.semester_id)
        if t.role!='teacher' or t.subject!=s.name: raise HTTPException(422,'Teacher must teach this subject')
        if db.query(Assignment).filter_by(**data.model_dump()).first(): raise HTTPException(409,'Assignment already exists')
        a=Assignment(**data.model_dump()); db.add(a); db.commit(); return view(db,a)
    @router.get('/assignments/{id}')
    def read(id:int,db=Depends(get_db),user=Depends(get_user)):
        a=get(db,Assignment,id); group=get(db,Group,a.group_id)
        if user.role=='teacher' and a.teacher_id!=user.id or user.role=='student' and group.name!=user.group_name: raise HTTPException(403,'Forbidden')
        if user.role not in ('admin','teacher','student'): raise HTTPException(403,'Forbidden')
        q=db.query(User).filter_by(role='student',group_name=group.name)
        if user.role=='student': q=q.filter_by(id=user.id)
        students=q.order_by(User.full_name).all(); ids=[s.id for s in students]
        lessons=db.query(Lesson).filter_by(assignment_id=id).order_by(Lesson.day).all()
        entries=[]
        for l in lessons:
            for e in db.query(JournalEntry).filter(JournalEntry.lesson_id==l.id,JournalEntry.student_id.in_(ids)).all():
                g=db.get(Grade,e.grade_id) if e.grade_id else None
                entries.append(dict(student_id=e.student_id,day=l.day,grade=g.grade if g else None,attendance=e.attendance))
        sem=get(db,Semester,a.semester_id)
        return dict(students=[dict(id=s.id,name=s.full_name) for s in students],days=[l.day for l in lessons],entries=entries,starts_on=sem.starts_on,ends_on=sem.ends_on,active=sem.active)
    @router.put('/assignments/{id}/entry')
    def save(id:int,data:EntryData,db=Depends(get_db),user=Depends(get_user)):
        a=get(db,Assignment,id)
        if user.role!='teacher' or a.teacher_id!=user.id: raise HTTPException(403,'Forbidden')
        sem=get(db,Semester,a.semester_id); s=get(db,User,data.student_id)
        if not sem.active or not sem.starts_on<=data.day<=sem.ends_on: raise HTTPException(422,'Date outside active semester')
        if s.role!='student' or s.group_name!=get(db,Group,a.group_id).name: raise HTTPException(403,'Student outside group')
        l=db.query(Lesson).filter_by(assignment_id=id,day=data.day).first()
        if not l: l=Lesson(assignment_id=id,day=data.day); db.add(l); db.flush()
        e=db.query(JournalEntry).filter_by(lesson_id=l.id,student_id=s.id).first()
        if not e: e=JournalEntry(lesson_id=l.id,student_id=s.id); db.add(e)
        g=db.get(Grade,e.grade_id) if e.grade_id else None
        old=g.grade if g else None
        if data.grade is None:
            if g: e.grade_id=None; db.flush(); db.delete(g)
        else:
            if not g:
                g=Grade(student_id=s.id,teacher_id=user.id,subject=get(db,Subject,a.subject_id).name,date=data.day.isoformat(),grade=data.grade); db.add(g); db.flush(); e.grade_id=g.id
            else: g.grade=data.grade
        e.attendance=data.attendance
        db.add(ActivityLog(action_type='journal_updated',text=f'Journal {id}: teacher {user.id}, student {s.id}, {data.day}, grade {old} -> {data.grade}, attendance {data.attendance}',date=date.today().isoformat()))
        db.commit(); return {'status':'success'}
    @router.get('/assignments/{id}/export')
    def export(id: int, lang: Literal['ru','kz','en'] = 'ru', db=Depends(get_db), user=Depends(get_user)):
        data = read(id,db,user)
        return journal_excel(data,view(db,get(db,Assignment,id)),lang)
    return router
