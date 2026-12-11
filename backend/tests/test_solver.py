from collections import defaultdict

from sqlmodel import select

from app.models import AppState, Assignment, Course, CourseSession, Equipment, Room
from app.solver import solve_full
from app.time_grid import covered_slots
from app.validator import validate


def test_seed_solution_is_valid(session):
    st = session.get(AppState, 1)
    assert st.last_status in ("OPTIMAL", "FEASIBLE")
    assert validate(session) == []
    assert len(session.exec(select(Assignment)).all()) == len(session.exec(select(CourseSession)).all())


def test_constraints_hold(session):
    rooms = {r.id: r for r in session.exec(select(Room)).all()}
    courses = {c.id: c for c in session.exec(select(Course)).all()}
    sessions = {s.id: s for s in session.exec(select(CourseSession)).all()}
    working = defaultdict(int)
    for e in session.exec(select(Equipment)).all():
        working[(e.room_id, e.equipment_type)] += e.working_count
    instr = defaultdict(int)
    room_use = defaultdict(int)
    for a in session.exec(select(Assignment)).all():
        s = sessions[a.session_id]
        c = courses[s.course_id]
        r = rooms[a.room_id]
        assert r.capacity >= c.student_count
        if c.required_room_type == "CLASSROOM":
            assert r.room_type in ("CLASSROOM", "AMPHI")
        else:
            assert r.room_type == c.required_room_type
        if c.required_equipment_type:
            assert working[(r.id, c.required_equipment_type)] * c.students_per_equipment >= c.student_count
        assert a.start_slot + s.duration <= 8
        for u in covered_slots(a.start_slot, s.duration):
            instr[(c.instructor_id, a.day, u)] += 1
            room_use[(r.id, a.day, u)] += 1
    assert max(instr.values()) == 1
    assert max(room_use.values()) == 1


def test_full_solve_increments_version(session):
    v = session.get(AppState, 1).plan_version
    r = solve_full(session)
    assert r["ok"] and r["plan_version"] == v + 1


def test_infeasible_does_not_crash_and_keeps_plan(session, room_ids):
    # B001 tek 110+ kişilik oda: kapatılırsa BIL101 hiçbir yere sığmaz.
    before = {a.session_id: (a.room_id, a.day, a.start_slot) for a in session.exec(select(Assignment)).all()}
    room = session.get(Room, room_ids["B001"])
    room.is_active = False
    session.add(room)
    session.commit()
    r = solve_full(session)
    assert r["ok"] is False
    assert "BIL101" in r["diagnosis"]["message"]
    assert r["diagnosis"]["most_constrained"][0]["course_code"] == "BIL101"
    after = {a.session_id: (a.room_id, a.day, a.start_slot) for a in session.exec(select(Assignment)).all()}
    assert before == after
