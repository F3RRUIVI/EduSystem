import os
import tempfile
from pathlib import Path
os.environ["DATABASE_URL"] = "sqlite:///" + str(Path(tempfile.mkdtemp()) / "test.db")
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def auth(login):
    r = client.post('/api/login', json={'login': login, 'password': '123'})
    assert r.status_code == 200, r.text
    d = r.json()
    return {'Authorization': 'Bearer ' + d['access_token']}, d['user']['id']

def test_permissions_and_grade_lifecycle():
    student, sid = auth('student1')
    teacher, tid = auth('teacher1')
    other, _ = auth('teacher2')
    assert client.get('/api/users').status_code == 401
    assert client.get('/api/users', headers=student).status_code == 403
    grade = {'student_id':sid,'grade':4,'date':'2026-11-29'}
    assert client.post('/api/grades', headers=teacher,json=grade).status_code == 403
    enrollment = {'student_id':sid,'subject':'missing','date':'2026-11-29'}
    assert client.post('/api/enroll',headers=student,json=enrollment).status_code == 404
    enrollment['subject']='Математика'
    assert client.post('/api/enroll',headers=student,json=enrollment).status_code == 200
    assert client.post('/api/grades',headers=teacher,json={**grade,'date':'invalid'}).status_code == 422
    assert client.post('/api/grades',headers=teacher,json=grade).status_code == 200
    gid=client.get(f'/api/grades/teacher/{tid}',headers=teacher).json()[0]['id']
    change={'grade':5,'date':'2026-11-29'}
    assert client.patch(f'/api/grades/{gid}',headers=other,json=change).status_code == 403
    assert client.patch(f'/api/grades/{gid}',headers=teacher,json=change).status_code == 200
    assert client.get(f'/api/export/student/{sid}',headers=student).status_code == 200
    assert client.delete(f'/api/grades/{gid}',headers=teacher).status_code == 200

def test_oauth():
    assert client.post('/api/token',data={'username':'admin','password':'123'}).status_code == 200
    assert client.post('/api/login',json={'login':'admin','password':'wrong'}).status_code == 401
