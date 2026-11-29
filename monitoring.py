from typing import Literal
from reports import monitoring_excel
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_
from models import User, Grade
from academic import Group, Subject, Semester
from journal import Assignment, Lesson, JournalEntry


def build_monitoring_router(get_db, get_user):
    router = APIRouter(prefix='/api/monitoring', tags=['Monitoring'])

    @router.get('')
    def report(semester_id: int | None = None, group_id: int | None = None,
               subject_id: int | None = None,
               min_grade: float = Query(3.0, ge=2, le=5),
               min_attendance: float = Query(75, ge=0, le=100),
               db=Depends(get_db), user=Depends(get_user)):
        if user.role not in ('admin', 'teacher', 'student'):
            raise HTTPException(403, 'Forbidden')
        q = db.query(Assignment, Group, Subject, Semester).join(Group, Assignment.group_id == Group.id).join(Subject, Assignment.subject_id == Subject.id).join(Semester, Assignment.semester_id == Semester.id)
        if user.role == 'teacher': q = q.filter(Assignment.teacher_id == user.id)
        if user.role == 'student': q = q.filter(Group.name == user.group_name)
        available = q.all()
        filters = {key: [{'id': i, 'name': n} for i,n in sorted({(getattr(row[idx], 'id'), getattr(row[idx], 'name')) for row in available}, key=lambda x:x[1])] for key,idx in [('groups',1),('subjects',2),('semesters',3)]}
        selected = [r for r in available if (semester_id is None or r[0].semester_id == semester_id) and (group_id is None or r[0].group_id == group_id) and (subject_id is None or r[0].subject_id == subject_id)]
        groups = {r[1].name for r in selected}
        students = db.query(User).filter(User.role == 'student', User.group_name.in_(groups))
        if user.role == 'student': students = students.filter(User.id == user.id)
        rows = {s.id: dict(student_id=s.id, name=s.full_name, group=s.group_name, scores=[], present=0, late=0, absent=0, excused=0) for s in students.all()}
        assignment_groups = {r[0].id:r[1].name for r in selected}
        entries = db.query(JournalEntry, Lesson, Grade).join(Lesson, JournalEntry.lesson_id == Lesson.id).outerjoin(Grade, JournalEntry.grade_id == Grade.id).filter(Lesson.assignment_id.in_(assignment_groups), JournalEntry.student_id.in_(rows)).all()
        months = {}
        for e,l,g in entries:
            row = rows[e.student_id]
            if row['group'] != assignment_groups[l.assignment_id]: continue
            if g is not None and g.student_id == e.student_id:
                row['scores'].append(g.grade)
                months.setdefault(l.day.strftime('%Y-%m'), []).append(g.grade)
            if e.attendance in ('present','late','absent','excused'): row[e.attendance] += 1
        result=[]; all_scores=[]; attended=marked=0
        for r in rows.values():
            scores=r.pop('scores'); all_scores.extend(scores)
            count=r['present']+r['late']+r['absent']
            hits=r['present']+r['late']; attended+=hits; marked+=count
            avg=sum(scores)/len(scores) if scores else None
            attendance=100*hits/count if count else None
            reasons=[]
            if avg is not None and avg < min_grade: reasons.append('grade')
            if attendance is not None and attendance < min_attendance: reasons.append('attendance')
            status='risk' if reasons else 'insufficient' if avg is None or attendance is None else 'normal'
            result.append(dict(**r, grade_count=len(scores), average=round(avg,2) if avg is not None else None, attendance=round(attendance,2) if attendance is not None else None, status=status, reasons=reasons))
        result.sort(key=lambda r: (r['status']!='risk',r['name'],r['student_id']))
        return dict(filters=filters, students=result, summary=dict(total=len(result), risk=sum(r['status']=='risk' for r in result), insufficient=sum(r['status']=='insufficient' for r in result), average=round(sum(all_scores)/len(all_scores),2) if all_scores else None, attendance=round(100*attended/marked,2) if marked else None), trend=[dict(month=m,average=round(sum(v)/len(v),2),count=len(v)) for m,v in sorted(months.items())])
    @router.get('/export')
    def export(semester_id: int | None = None, group_id: int | None = None,
               subject_id: int | None = None, min_grade: float = Query(3.0, ge=2, le=5),
               min_attendance: float = Query(75, ge=0, le=100), risk_only: bool = False,
               lang: Literal['ru','kz','en'] = 'ru', db=Depends(get_db), user=Depends(get_user)):
        data = report(semester_id, group_id, subject_id, min_grade, min_attendance, db, user)
        return monitoring_excel(data, lang, (semester_id,group_id,subject_id), min_grade,min_attendance,risk_only)
    return router
