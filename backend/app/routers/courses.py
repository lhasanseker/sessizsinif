"""Dersler ve hocalar."""
from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..db import get_session
from ..models import Course, CourseSession, Instructor

router = APIRouter(prefix="/api", tags=["courses"])


@router.get("/courses")
def list_courses(session: Session = Depends(get_session)):
    instructors = {i.id: i for i in session.exec(select(Instructor)).all()}
    sessions = session.exec(select(CourseSession)).all()
    out = []
    for c in sorted(session.exec(select(Course)).all(), key=lambda c: c.code):
        out.append(
            {
                "id": c.id,
                "code": c.code,
                "name": c.name,
                "instructor_id": c.instructor_id,
                "instructor_name": instructors[c.instructor_id].name,
                "student_count": c.student_count,
                "required_room_type": c.required_room_type,
                "required_equipment_type": c.required_equipment_type,
                "students_per_equipment": c.students_per_equipment,
                "sessions": [
                    {"id": s.id, "session_index": s.session_index, "duration": s.duration}
                    for s in sorted(sessions, key=lambda s: s.session_index)
                    if s.course_id == c.id
                ],
            }
        )
    return out


@router.get("/instructors")
def list_instructors(session: Session = Depends(get_session)):
    return [
        {"id": i.id, "name": i.name, "email": i.email}
        for i in sorted(session.exec(select(Instructor)).all(), key=lambda i: i.name)
    ]
