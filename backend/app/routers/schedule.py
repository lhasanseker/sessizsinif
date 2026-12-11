"""Ders programı: listeleme, kat planı ızgarası, çözüm, kilit, açıklama."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from ..classifier import beautify
from ..db import get_session, write_lock
from ..explain import explain_assignment
from ..models import Assignment, Course, Equipment, MaintenanceTask, Room
from ..noise import BuildingIndex, active_tasks_at, affected_rooms, blocked_matrix, site_rooms
from ..schemas import ReplanRequest
from ..services import schedule_rows, task_dict
from ..solver import EQUIPMENT_LABEL, replan, solve_full
from ..time_grid import covered_slots, day_name, slot_start

router = APIRouter(prefix="/api/schedule", tags=["schedule"])


@router.get("")
def list_schedule(
    room_id: Optional[int] = None,
    instructor_id: Optional[int] = None,
    course_id: Optional[int] = None,
    day: Optional[int] = Query(default=None, ge=0, le=4),
    session: Session = Depends(get_session),
):
    rows = schedule_rows(session)
    if room_id is not None:
        rows = [r for r in rows if r["room_id"] == room_id]
    if instructor_id is not None:
        rows = [r for r in rows if r["instructor_id"] == instructor_id]
    if course_id is not None:
        rows = [r for r in rows if r["course_id"] == course_id]
    if day is not None:
        rows = [r for r in rows if r["day"] == day]
    return rows


@router.get("/grid")
def grid(day: int = Query(ge=0, le=4), slot: int = Query(ge=0, le=7), session: Session = Depends(get_session)):
    """Kat planı için her odanın (gün, dilim) anındaki durumu."""
    index = BuildingIndex.from_db(session)
    rooms = sorted(session.exec(select(Room)).all(), key=lambda r: r.code)
    tasks = [t for t in session.exec(select(MaintenanceTask)).all() if t.status != "DONE"]
    blocked = blocked_matrix(tasks, index)
    active = active_tasks_at(tasks, day, slot)
    courses = {c.id: c for c in session.exec(select(Course)).all()}
    working: dict[tuple[int, str], int] = {}
    total: dict[tuple[int, str], int] = {}
    for e in session.exec(select(Equipment)).all():
        working[(e.room_id, e.equipment_type)] = working.get((e.room_id, e.equipment_type), 0) + e.working_count
        total[(e.room_id, e.equipment_type)] = total.get((e.room_id, e.equipment_type), 0) + e.total_count

    now_rows = {r["room_id"]: r for r in schedule_rows(session) if r["day"] == day and slot in covered_slots(r["start_slot"], r["duration"])}

    out = []
    for r in rooms:
        lesson = now_rows.get(r.id)
        reasons = [x.to_dict() for x in blocked.get((r.id, day, slot), [])]
        notes = []
        maintenance_here = False
        for t in active:
            if r.id in site_rooms(t):
                if t.blocks_room or t.noise_level in ("MEDIUM", "HIGH"):
                    maintenance_here = True
                else:
                    notes.append(f"Sessiz iş sürüyor: {t.title} — sınıf kullanılabilir")
        eq_warn = None
        for (rid, etype), tot in total.items():
            if rid != r.id or etype == "PROJEKTOR":
                continue
            w = working.get((rid, etype), 0)
            if w < tot:
                eq_warn = f"{tot - w} arızalı {EQUIPMENT_LABEL[etype]} ({w}/{tot} çalışıyor)"
                if lesson:
                    c = courses[lesson["course_id"]]
                    if c.required_equipment_type == etype and w * c.students_per_equipment < c.student_count:
                        eq_warn += f" — {c.code} için yetersiz!"
        if not r.is_active:
            status = "CLOSED"
        elif maintenance_here:
            status = "MAINTENANCE"
        elif reasons:
            status = "NOISE_BLOCKED"
        elif eq_warn:
            status = "EQUIPMENT_WARNING"
        elif lesson:
            status = "OCCUPIED"
        else:
            status = "FREE"
        out.append(
            {
                "room_id": r.id,
                "room_code": r.code,
                "room_name": r.name,
                "floor": r.floor,
                "facade": r.facade,
                "grid_x": r.grid_x,
                "grid_y": r.grid_y,
                "capacity": r.capacity,
                "room_type": r.room_type,
                "status": status,
                "lesson": lesson,
                "reasons": reasons,
                "notes": notes,
                "equipment_warning": eq_warn,
            }
        )
    return {
        "day": day,
        "slot": slot,
        "label": f"{day_name(day)} {slot_start(slot)}",
        "rooms": out,
        "active_tasks": [
            {
                **task_dict(t, index),
                "site_room_ids": sorted(site_rooms(t)),
                "affected_room_ids": sorted(affected_rooms(t, index)),
            }
            for t in active
        ],
    }


@router.post("/solve")
def solve(session: Session = Depends(get_session)):
    with write_lock:
        return solve_full(session, "Program sıfırdan oluşturuldu (kullanıcı isteği)")


@router.post("/replan")
def do_replan(body: Optional[ReplanRequest] = None, session: Session = Depends(get_session)):
    with write_lock:
        return replan(session, (body.trigger if body else None) or "Kullanıcı yeniden planlama istedi")


def _set_lock(session: Session, assignment_id: int, locked: bool) -> dict:
    a = session.get(Assignment, assignment_id)
    if a is None:
        raise HTTPException(404, "Atama bulunamadı.")
    a.locked = locked
    session.add(a)
    session.commit()
    return {"id": a.id, "locked": a.locked}


@router.post("/assignments/{assignment_id}/lock")
def lock(assignment_id: int, session: Session = Depends(get_session)):
    with write_lock:
        return _set_lock(session, assignment_id, True)


@router.post("/assignments/{assignment_id}/unlock")
def unlock(assignment_id: int, session: Session = Depends(get_session)):
    with write_lock:
        return _set_lock(session, assignment_id, False)


@router.get("/assignments/{assignment_id}/explain")
def explain(assignment_id: int, natural: bool = False, session: Session = Depends(get_session)):
    data = explain_assignment(session, assignment_id)
    if data is None:
        raise HTTPException(404, "Atama bulunamadı.")
    data["natural_text"] = None
    data["natural_source"] = None
    if natural:
        facts = data["summary"] + " " + " ".join(c["detail"] + "." for c in data["checks"])
        text, src = beautify(facts)
        data["natural_text"], data["natural_source"] = text, src
    return data
