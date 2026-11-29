from datetime import date
from types import SimpleNamespace
from fastapi import FastAPI, Header
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from models import Base, User, Grade
from academic import Group, Subject, Semester
from journal import Assignment, Lesson, JournalEntry
from monitoring import build_monitoring_router


def test_monitoring():
    engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine); Session=sessionmaker(bind=engine)
    with Session() as db:
        db.add_all([Group(id=1,name='A'),Group(id=2,name='B'),Subject(id=1,name='Math'),Semester(id=1,name='Fall',starts_on=date(2026,9,1),ends_on=date(2026,12,31),active=True)])
        for i,role,group in [(1,'teacher',None),(2,'student','A'),(3,'student','A'),(4,'teacher',None),(5,'student','B'),(6,'student','A')]:
            db.add(User(id=i,login=str(i),password='x',role=role,full_name=str(i),group_name=group))
        db.add_all([Assignment(id=1,teacher_id=1,group_id=1,subject_id=1,semester_id=1),Assignment(id=2,teacher_id=4,group_id=2,subject_id=1,semester_id=1)])
        for i in range(1,5):db.add(Lesson(id=i,assignment_id=1 if i<4 else 2,day=date(2026,9,i)))
        for i,s,g in [(1,2,2),(2,3,5),(3,5,4)]:db.add(Grade(id=i,student_id=s,teacher_id=1 if s!=5 else 4,subject='Math',grade=g,date='2026-09-01'))
        db.add_all([JournalEntry(lesson_id=1,student_id=2,grade_id=1,attendance='absent'),JournalEntry(lesson_id=2,student_id=2,attendance='late'),JournalEntry(lesson_id=3,student_id=2,attendance='excused'),JournalEntry(lesson_id=1,student_id=3,grade_id=2,attendance='present'),JournalEntry(lesson_id=4,student_id=5,grade_id=3,attendance='present')]);db.commit()
    def get_db():
        with Session() as db:yield db
    def user(x_id:int=Header()):
        if x_id==99:return SimpleNamespace(id=99,role='admin')
        with Session() as db:return db.get(User,x_id)
    app=FastAPI();app.include_router(build_monitoring_router(get_db,user));c=TestClient(app)
    def get(i,query=''):return c.get('/api/monitoring'+query,headers={'x-id':str(i)})
    d=get(99).json(); assert d['summary']==dict(total=4,risk=1,insufficient=1,average=3.67,attendance=75)
    assert d['students'][0]['reasons']==['grade','attendance'] and d['students'][0]['attendance']==50
    assert {s['student_id'] for s in get(1).json()['students']}=={2,3,6}
    assert [s['student_id'] for s in get(2).json()['students']]==[2]
    assert get(2,'?group_id=2').json()['students']==[]
    assert get(99,'?group_id=2').json()['summary']['total']==1
    assert get(99,'?semester_id=999').json()['summary']['total']==0
    assert get(99,'?min_grade=2&min_attendance=50').json()['summary']['risk']==0
    assert get(99,'?min_grade=6').status_code==422
    assert get(99,'?min_attendance=-1').status_code==422

    from io import BytesIO
    from openpyxl import load_workbook
    for lang, names in [('ru',['Сводка','Студенты','Динамика']),('kz',['Жиынтық','Студенттер','Динамика']),('en',['Summary','Students','Trend'])]:
        r=c.get('/api/monitoring/export',params={'lang':lang,'risk_only':True},headers={'x-id':'99'})
        assert r.status_code==200
        wb=load_workbook(BytesIO(r.content));assert wb.sheetnames==names
        assert wb[names[1]].max_row==2 and wb[names[1]]['E2'].value==0.5
        assert wb[names[1]]['E2'].number_format=='0.0%'
    r=c.get('/api/monitoring/export?lang=en',headers={'x-id':'2'})
    wb=load_workbook(BytesIO(r.content));assert wb['Students'].max_row==2 and wb['Students']['A2'].value=='2'
    assert c.get('/api/monitoring/export?min_grade=6',headers={'x-id':'99'}).status_code==422
    r=c.get('/api/monitoring/export?group_id=2&lang=en',headers={'x-id':'2'})
    assert load_workbook(BytesIO(r.content))['Students'].max_row==1
