"""Academic directories: additive migration, validation and admin API."""
from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import Column, Integer, String, Date, Boolean
from sqlalchemy.exc import IntegrityError
from models import Base, User, Grade, Enrollment, SessionLocal

class Group(Base):
    __tablename__ = 'groups'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)

class Subject(Base):
    __tablename__ = 'subjects'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)

class Semester(Base):
    __tablename__ = 'semesters'
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    starts_on = Column(Date, nullable=False)
    ends_on = Column(Date, nullable=False)
    active = Column(Boolean, nullable=False, default=False)

class NameData(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    @field_validator('name', mode='before')
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value

class SemesterData(NameData):
    starts_on: date
    ends_on: date
    active: bool = False
    @model_validator(mode='after')
    def dates(self):
        if self.ends_on < self.starts_on:
            raise ValueError('Дата окончания раньше даты начала')
        return self

class UserUpdate(BaseModel):
    full_name: str = Field(min_length=1,max_length=200)
    group_name: str | None = None
    subject: str | None = None
    @field_validator('full_name',mode='before')
    @classmethod
    def trim(cls,v): return v.strip() if isinstance(v,str) else v

class EnrollmentAssign(BaseModel):
    student_id: int
    subject: str


def sync_catalogs():
    """Idempotent backfill; does not modify legacy records."""
    with SessionLocal() as db:
        for model, columns in [(Group,[User.group_name]),(Subject,[User.subject,Grade.subject,Enrollment.subject])]:
            known = {x.name for x in db.query(model).all()}
            for column in columns:
                for (name,) in db.query(column).distinct().all():
                    if name and name.strip() and name not in known:
                        db.add(model(name=name)); known.add(name)
        db.commit()


def validate_user_fields(db, role, group, subject):
    if role == 'student' and (not group or not db.query(Group).filter_by(name=group).first()):
        raise HTTPException(422,'Выберите существующую учебную группу')
    if role == 'teacher' and (not subject or not db.query(Subject).filter_by(name=subject).first()):
        raise HTTPException(422,'Выберите существующую дисциплину')


def build_router(get_db, get_admin, get_user):
    router=APIRouter(prefix='/api/academic',tags=['Учебный процесс'])
    models={'groups':Group,'subjects':Subject}
    def commit(db):
        try: db.commit()
        except IntegrityError:
            db.rollback(); raise HTTPException(409,'Запись уже существует или используется')
    def get_record(db,model,id):
        row=db.get(model,id)
        if row is None: raise HTTPException(404,'Запись не найдена')
        return row
    def view(row): return {'id':row.id,'name':row.name}
    def semester_view(row): return {**view(row),'starts_on':row.starts_on,'ends_on':row.ends_on,'active':row.active}
    @router.get('/catalogs')
    def catalogs(db=Depends(get_db),user=Depends(get_user)):
        return {k:[view(r) for r in db.query(m).order_by(m.name).all()] for k,m in models.items()}
    @router.post('/catalogs/{kind}',status_code=201)
    def create(kind:Literal['groups','subjects'],data:NameData,db=Depends(get_db),admin=Depends(get_admin)):
        row=models[kind](name=data.name); db.add(row); commit(db); return view(row)
    @router.patch('/catalogs/{kind}/{id}')
    def rename(kind:Literal['groups','subjects'],id:int,data:NameData,db=Depends(get_db),admin=Depends(get_admin)):
        row=get_record(db,models[kind],id); old=row.name
        if kind=='groups': db.query(User).filter_by(group_name=old).update({'group_name':data.name},synchronize_session=False)
        else:
            for model in (User,Grade,Enrollment): db.query(model).filter_by(subject=old).update({'subject':data.name},synchronize_session=False)
        row.name=data.name; commit(db); return view(row)
    @router.delete('/catalogs/{kind}/{id}')
    def remove(kind:Literal['groups','subjects'],id:int,db=Depends(get_db),admin=Depends(get_admin)):
        row=get_record(db,models[kind],id)
        used=(db.query(User).filter_by(group_name=row.name).first() if kind=='groups' else any(db.query(m).filter_by(subject=row.name).first() for m in (User,Grade,Enrollment)))
        from journal import Assignment
        if db.query(Assignment).filter_by(**({"group_id":id} if kind=="groups" else {"subject_id":id})).first(): used=True
        if used: raise HTTPException(409,'Запись используется в учебных данных')
        db.delete(row); commit(db); return {'status':'success'}
    @router.get('/semesters')
    def semesters(db=Depends(get_db),user=Depends(get_user)):
        return [semester_view(r) for r in db.query(Semester).order_by(Semester.starts_on.desc()).all()]
    @router.post('/semesters',status_code=201)
    def create_semester(data:SemesterData,db=Depends(get_db),admin=Depends(get_admin)):
        if data.active: db.query(Semester).update({'active':False})
        row=Semester(**data.model_dump()); db.add(row); commit(db); return semester_view(row)
    @router.patch('/semesters/{id}')
    def update_semester(id:int,data:SemesterData,db=Depends(get_db),admin=Depends(get_admin)):
        row=get_record(db,Semester,id)
        if data.active: db.query(Semester).filter(Semester.id!=id).update({'active':False})
        for key,value in data.model_dump().items(): setattr(row,key,value)
        commit(db); return semester_view(row)
    @router.delete('/semesters/{id}')
    def delete_semester(id:int,db=Depends(get_db),admin=Depends(get_admin)):
        from journal import Assignment
        if db.query(Assignment).filter_by(semester_id=id).first(): raise HTTPException(409,"Semester is in use")
        row=get_record(db,Semester,id); db.delete(row); commit(db); return {'status':'success'}
    @router.patch('/users/{id}')
    def edit_user(id:int,data:UserUpdate,db=Depends(get_db),admin=Depends(get_admin)):
        row=get_record(db,User,id)
        if row.role not in ('teacher','student'): raise HTTPException(403,'Нельзя изменить администратора')
        validate_user_fields(db,row.role,data.group_name,data.subject)
        from journal import Assignment, JournalEntry
        if row.role=='teacher' and row.subject!=data.subject and db.query(Assignment).filter_by(teacher_id=id).first(): raise HTTPException(409,'Teacher has assignments')
        if row.role=='student' and row.group_name!=data.group_name and db.query(JournalEntry).filter_by(student_id=id).first(): raise HTTPException(409,'Student has journal records')
        row.full_name=data.full_name
        if row.role=='student': row.group_name=data.group_name
        else:
            if row.subject!=data.subject and db.query(Grade).filter_by(teacher_id=id).first(): raise HTTPException(409,'Нельзя сменить предмет преподавателя с историей оценок')
            row.subject=data.subject
        commit(db); return {'status':'success'}
    @router.post('/enrollments',status_code=201)
    def assign(data:EnrollmentAssign,db=Depends(get_db),admin=Depends(get_admin)):
        student=db.get(User,data.student_id)
        if not student or student.role!='student': raise HTTPException(404,'Студент не найден')
        if not db.query(Subject).filter_by(name=data.subject).first(): raise HTTPException(404,'Дисциплина не найдена')
        if not db.query(User).filter_by(role='teacher',subject=data.subject).first(): raise HTTPException(409,'Сначала назначьте преподавателя')
        if db.query(Enrollment).filter_by(student_id=data.student_id,subject=data.subject).first(): raise HTTPException(409,'Студент уже записан')
        row=Enrollment(student_id=data.student_id,subject=data.subject,date=date.today().isoformat()); db.add(row); commit(db); return {'id':row.id}
    return router
