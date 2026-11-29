"""Isolated academic router tests, independent of auth libraries."""
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient
from models import Base, User, Grade, Enrollment
from academic import Group, Subject, Semester, build_router
import journal

def test_academic_workflow():
    engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session=sessionmaker(bind=engine)
    with Session() as db:
        db.add_all([Group(name='ИС-21'),Subject(name='Математика'),User(id=1,login='s',password='dummy',role='student',full_name='Студент',group_name='ИС-21'),User(id=2,login='t',password='dummy',role='teacher',full_name='Преподаватель',subject='Математика')]);db.commit()
    def get_db():
        with Session() as db: yield db
    def admin(x_role:str=Header(default='')):
        if x_role!='admin': raise HTTPException(403)
    def user(): return None
    app=FastAPI();app.include_router(build_router(get_db,admin,user)); c=TestClient(app);h={'x-role':'admin'};base='/api/academic'
    assert c.post(base+'/catalogs/groups',json={'name':'ИС-22'}).status_code==403
    r=c.post(base+'/catalogs/groups',headers=h,json={'name':'ИС-22'});assert r.status_code==201,r.text
    gid=r.json()['id'];assert c.post(base+'/catalogs/groups',headers=h,json={'name':'ИС-22'}).status_code==409
    assert c.patch(base+'/users/1',headers=h,json={'full_name':'Новое имя','group_name':'ИС-22'}).status_code==200
    assert c.delete(base+f'/catalogs/groups/{gid}',headers=h).status_code==409
    assert c.patch(base+f'/catalogs/groups/{gid}',headers=h,json={'name':'ИС-23'}).status_code==200
    with Session() as db: assert db.get(User,1).group_name=='ИС-23'
    assert c.post(base+'/enrollments',headers=h,json={'student_id':1,'subject':'Математика'}).status_code==201
    assert c.post(base+'/enrollments',headers=h,json={'student_id':1,'subject':'Математика'}).status_code==409
    sid=c.get(base+'/catalogs').json()['subjects'][0]['id']
    assert c.patch(base+f'/catalogs/subjects/{sid}',headers=h,json={'name':'Алгебра'}).status_code==200
    with Session() as db: assert db.get(User,2).subject=='Алгебра' and db.query(Enrollment).one().subject=='Алгебра'
    s={'name':'Осень','starts_on':'2026-09-01','ends_on':'2026-12-31','active':True}
    assert c.post(base+'/semesters',headers=h,json={**s,'ends_on':'2026-01-01'}).status_code==422
    assert c.post(base+'/semesters',headers=h,json=s).status_code==201
    assert c.post(base+'/semesters',headers=h,json={**s,'name':'Весна','starts_on':'2027-01-01','ends_on':'2027-05-31'}).status_code==201
    assert sum(x['active'] for x in c.get(base+'/semesters').json())==1
