from datetime import date
from types import SimpleNamespace
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from models import Base, User, Grade
from academic import Group, Subject, Semester
from journal import build_journal_router

def test_journal():
    engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine); Session=sessionmaker(bind=engine)
    with Session() as db:
        db.add_all([Group(id=1,name='A'),Subject(id=1,name='Math'),Semester(id=1,name='Fall',starts_on=date(2026,9,1),ends_on=date(2026,12,31),active=True),User(id=1,login='t',password='x',role='teacher',full_name='Teacher',subject='Math'),User(id=2,login='s',password='x',role='student',full_name='Student',group_name='A'),User(id=3,login='s2',password='x',role='student',full_name='Other',group_name='A'),User(id=4,login='t2',password='x',role='teacher',full_name='Other teacher',subject='Math'),User(id=5,login='s3',password='x',role='student',full_name='Other group',group_name='B')]);db.commit()
    def get_db():
        with Session() as db: yield db
    def user(x_id:int=Header()):
        if x_id==99:return SimpleNamespace(id=99,role='admin')
        with Session() as db:return db.get(User,x_id)
    def admin(x_id:int=Header()):
        if x_id!=99:raise HTTPException(403)
    app=FastAPI();app.include_router(build_journal_router(get_db,user,admin));c=TestClient(app)
    base='/api/journal/assignments'; data=dict(teacher_id=1,group_id=1,subject_id=1,semester_id=1)
    def h(i):return {'x-id':str(i)}
    assert c.post(base,json=data,headers=h(1)).status_code==403
    assert c.post(base,json=data,headers=h(99)).status_code==201
    assert c.post(base,json=data,headers=h(99)).status_code==409
    entry=dict(student_id=2,day='2026-11-29',grade=5,attendance='present');url=base+'/1/entry'
    assert c.put(url,json=entry,headers=h(4)).status_code==403
    assert c.put(url,json=entry,headers=h(2)).status_code==403
    assert c.put(url,json={**entry,'student_id':5},headers=h(1)).status_code==403
    assert c.put(url,json={**entry,'day':'2027-01-01'},headers=h(1)).status_code==422
    assert c.put(url,json={**entry,'grade':6},headers=h(1)).status_code==422
    assert c.put(url,json=entry,headers=h(1)).status_code==200
    assert c.put(url,json={**entry,'grade':4},headers=h(1)).status_code==200
    with Session() as db: assert db.query(Grade).one().grade==4
    result=c.get(base+'/1',headers=h(2)).json();assert len(result['students'])==1 and result['entries'][0]['attendance']=='present'
    assert c.get(base+'/1',headers=h(4)).status_code==403
    assert c.get(base+'/1',headers=h(5)).status_code==403
    from io import BytesIO
    from openpyxl import load_workbook
    export=base+'/1/export?lang=en'
    for i in (1,2,99):
        r=c.get(export,headers=h(i));assert r.status_code==200
        wb=load_workbook(BytesIO(r.content));assert wb.sheetnames==['Summary','Grades','Attendance']
        assert wb['Grades']['C2'].value==4 and wb['Attendance']['C2'].value=='Present'
    assert c.get(export,headers=h(4)).status_code==403
    assert c.get(export,headers=h(5)).status_code==403
    assert c.put(url,json={**entry,'grade':None},headers=h(1)).status_code==200
    with Session() as db: assert db.query(Grade).count()==0
