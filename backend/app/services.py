"""Router'lar ve demo senaryolarının ortak kullandığı iş akışları + serileştirme."""
from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, select

from . import notifications
from .classifier import classify
from .models import (
    Assignment,
    Course,
    CourseSession,
    Equipment,
    Instructor,
    MaintenanceTask,
    Room,
)
from .noise import FACADE_LABEL, NOISE_LABEL, BuildingIndex, affected_rooms
from .seed import seed
from .solver import EQUIPMENT_LABEL, replan, solve_full
from .time_grid import NUM_DAYS, NUM_SLOTS, locative, when


# ---------------------------------------------------------------------------
# Serileştirme
# ---------------------------------------------------------------------------
def room_dict(r: Room) -> dict:
    return {
        "id": r.id,
        "code": r.code,
        "name": r.name,
        "floor": r.floor,
        "capacity": r.capacity,
        "room_type": r.room_type,
        "facade": r.facade,
        "faces_road": r.faces_road,
        "grid_x": r.grid_x,
        "grid_y": r.grid_y,
        "is_active": r.is_active,
    }


def equipment_dict(e: Equipment, room: Optional[Room] = None) -> dict:
    return {
        "id": e.id,
        "room_id": e.room_id,
        "room_code": room.code if room else None,
        "room_name": room.name if room else None,
        "equipment_type": e.equipment_type,
        "total_count": e.total_count,
        "working_count": e.working_count,
    }


def task_dict(t: MaintenanceTask, index: Optional[BuildingIndex] = None) -> dict:
    win = None
    if t.scheduling_mode == "FIXED" and t.fixed_day is not None:
        win = (t.fixed_day, t.fixed_start_slot, t.duration)
    elif t.scheduled_day is not None:
        win = (t.scheduled_day, t.scheduled_start_slot, t.duration)
    d = {
        "id": t.id,
        "title": t.title,
        "description": t.description,
        "location_type": t.location_type,
        "room_id": t.room_id,
        "room_code": index.code(t.room_id) if index and t.room_id else None,
        "facade": t.facade,
        "location_label": (index.code(t.room_id) if index and t.room_id else "") if t.location_type == "ROOM" else FACADE_LABEL.get(t.facade or "", ""),
        "noise_level": t.noise_level,
        "noise_label": NOISE_LABEL.get(t.noise_level, t.noise_level),
        "blocks_room": t.blocks_room,
        "duration": t.duration,
        "scheduling_mode": t.scheduling_mode,
        "fixed_day": t.fixed_day,
        "fixed_start_slot": t.fixed_start_slot,
        "window_days": t.window_days or [],
        "scheduled_day": t.scheduled_day,
        "scheduled_start_slot": t.scheduled_start_slot,
        "effective_day": win[0] if win else None,
        "effective_start_slot": win[1] if win else None,
        "when": when(*win) if win else "Henüz zamanlanmadı",
        "classification_source": t.classification_source,
        "classification_reason": t.classification_reason,
        "status": t.status,
        "created_at": t.created_at.isoformat() if t.created_at else None,
    }
    if index is not None:
        d["affected_rooms"] = [
            {"room_id": rid, "room_code": index.code(rid), "relation": r.relation, "text": r.text}
            for rid, r in sorted(affected_rooms(t, index).items(), key=lambda kv: index.code(kv[0]))
        ]
    return d


def schedule_rows(session: Session) -> list[dict]:
    """Tüm atamalar; ders, hoca, oda bilgisiyle zenginleştirilmiş."""
    rooms = {r.id: r for r in session.exec(select(Room)).all()}
    courses = {c.id: c for c in session.exec(select(Course)).all()}
    instructors = {i.id: i for i in session.exec(select(Instructor)).all()}
    sessions = {s.id: s for s in session.exec(select(CourseSession)).all()}
    rows = []
    for a in session.exec(select(Assignment)).all():
        s = sessions.get(a.session_id)
        if s is None:
            continue
        c = courses[s.course_id]
        r = rooms[a.room_id]
        rows.append(
            {
                "id": a.id,
                "session_id": s.id,
                "session_index": s.session_index,
                "course_id": c.id,
                "course_code": c.code,
                "course_name": c.name,
                "student_count": c.student_count,
                "instructor_id": c.instructor_id,
                "instructor_name": instructors[c.instructor_id].name,
                "room_id": r.id,
                "room_code": r.code,
                "room_floor": r.floor,
                "day": a.day,
                "start_slot": a.start_slot,
                "duration": s.duration,
                "when": when(a.day, a.start_slot, s.duration),
                "locked": a.locked,
                "plan_version": a.plan_version,
            }
        )
    rows.sort(key=lambda x: (x["day"], x["start_slot"], x["room_code"]))
    return rows


# ---------------------------------------------------------------------------
# Tadilat
# ---------------------------------------------------------------------------
def validate_task_fields(session: Session, data: dict) -> None:
    if data["location_type"] == "ROOM":
        if not data.get("room_id") or session.get(Room, data["room_id"]) is None:
            raise HTTPException(422, "Oda tipi işler için geçerli bir oda seçilmelidir.")
    elif data["location_type"] == "FACADE":
        if data.get("facade") not in ("SOUTH", "NORTH"):
            raise HTTPException(422, "Cephe işleri için cephe (Güney/Kuzey) seçilmelidir.")
    dur = data["duration"]
    if not 1 <= dur <= NUM_SLOTS:
        raise HTTPException(422, f"Süre 1 ile {NUM_SLOTS} dilim arasında olmalıdır.")
    if data["scheduling_mode"] == "FIXED":
        d, t = data.get("fixed_day"), data.get("fixed_start_slot")
        if d is None or t is None or not (0 <= d < NUM_DAYS) or not (0 <= t and t + dur <= NUM_SLOTS):
            raise HTTPException(422, "Sabit tadilat için geçerli gün ve başlangıç saati seçilmeli; iş 17:00'yi aşmamalıdır.")
    else:
        days = data.get("window_days") or []
        if not days or any(not (0 <= d < NUM_DAYS) for d in days):
            raise HTTPException(422, "Esnek tadilat için en az bir izin verilen gün seçilmelidir.")


def location_text(session: Session, location_type: str, room_id: Optional[int], facade: Optional[str]) -> str:
    if location_type == "ROOM":
        r = session.get(Room, room_id) if room_id else None
        return f"Oda {r.code} ({r.floor}. kat, {'güney' if r.facade == 'SOUTH' else 'kuzey'} cephe)" if r else "Oda"
    return FACADE_LABEL.get(facade or "", "Cephe")


def create_maintenance(session: Session, data: dict) -> dict:
    """Tadilatı kaydeder ve programı en az değişiklikle günceller.

    Program kurulamıyorsa tadilat geri alınır ve teşhis döner (mevcut plan korunur).
    """
    validate_task_fields(session, data)
    classification = None
    if not data.get("noise_level"):
        classification = classify(
            data["title"], data.get("description", ""), location_text(session, data["location_type"], data.get("room_id"), data.get("facade"))
        )
        data["noise_level"] = classification.noise_level
        data["blocks_room"] = classification.blocks_room
        data["classification_source"] = classification.source
        data["classification_reason"] = classification.reason

    task = MaintenanceTask(
        title=data["title"].strip(),
        description=data.get("description", "").strip(),
        location_type=data["location_type"],
        room_id=data.get("room_id") if data["location_type"] == "ROOM" else None,
        facade=data.get("facade") if data["location_type"] == "FACADE" else None,
        noise_level=data["noise_level"],
        blocks_room=bool(data.get("blocks_room")),
        duration=data["duration"],
        scheduling_mode=data["scheduling_mode"],
        fixed_day=data.get("fixed_day") if data["scheduling_mode"] == "FIXED" else None,
        fixed_start_slot=data.get("fixed_start_slot") if data["scheduling_mode"] == "FIXED" else None,
        window_days=sorted(set(data.get("window_days") or [])) if data["scheduling_mode"] == "FLEXIBLE" else [],
        classification_source=data.get("classification_source") or "MANUAL",
        classification_reason=data.get("classification_reason") or "",
        status="PLANNED",
    )
    session.add(task)
    session.commit()
    session.refresh(task)

    index = BuildingIndex.from_db(session)
    site = index.code(task.room_id) if task.location_type == "ROOM" else FACADE_LABEL.get(task.facade or "", "")
    timing = when(task.fixed_day, task.fixed_start_slot, task.duration) if task.scheduling_mode == "FIXED" else "esnek zamanlı"
    trigger = f"{locative(site) if task.location_type == 'ROOM' else site + ':'} '{task.title}' işi eklendi ({NOISE_LABEL[task.noise_level]}, {timing})"

    result = replan(session, trigger)
    if not result["ok"]:
        session.delete(task)
        session.commit()
        result["message"] = "Tadilat kaydedilmedi: bu iş eklenirse program kurulamıyor. " + (result.get("diagnosis") or {}).get("message", "")
        return {"task": None, "result": result, "classification": classification.model_dump() if classification else None}

    session.refresh(task)
    return {
        "task": task_dict(task, BuildingIndex.from_db(session)),
        "result": result,
        "classification": classification.model_dump() if classification else None,
    }


def delete_maintenance(session: Session, task_id: int) -> dict:
    task = session.get(MaintenanceTask, task_id)
    if task is None:
        raise HTTPException(404, "Tadilat kaydı bulunamadı.")
    title = task.title
    session.delete(task)
    session.commit()
    return {"deleted_id": task_id, "result": replan(session, f"'{title}' tadilatı kaldırıldı")}


# ---------------------------------------------------------------------------
# Ekipman
# ---------------------------------------------------------------------------
def update_equipment(session: Session, equipment_id: int, working_count: int) -> dict:
    """Çalışan ekipman sayısını günceller; yetersizlik varsa en az değişiklikle yeniden planlar."""
    eq = session.get(Equipment, equipment_id)
    if eq is None:
        raise HTTPException(404, "Ekipman kaydı bulunamadı.")
    if not 0 <= working_count <= eq.total_count:
        raise HTTPException(422, f"Çalışan sayısı 0 ile {eq.total_count} arasında olmalıdır.")
    room = session.get(Room, eq.room_id)
    old = eq.working_count
    eq.working_count = working_count
    session.add(eq)
    session.commit()

    unit = EQUIPMENT_LABEL.get(eq.equipment_type, "ekipman")
    insufficient = insufficient_courses_in_room(session, room.id, eq.equipment_type)
    warnings = [
        f"{room.code}: {working_count} çalışan {unit}, {c['course_code']} dersinde {c['students']} öğrenci var."
        for c in insufficient
    ]
    result = None
    created = []
    if insufficient:
        result = replan(session, f"{room.code}: çalışan {unit} sayısı {old} → {working_count}")
        if not result["ok"]:
            for c in insufficient:
                c["outcome"] = "Uygun başka laboratuvar veya saat bulunamadı; mevcut plan korundu, tesis birimi bilgilendirildi."
            created = notifications.for_equipment_warning(session, room.code, unit, working_count, insufficient)
    elif working_count < old:
        created = notifications.for_equipment_warning(session, room.code, unit, working_count, [])
    session.commit()
    return {
        "equipment": equipment_dict(eq, room),
        "warnings": warnings,
        "result": result,
        "notifications": [notifications.to_dict(n) for n in created],
    }


def insufficient_courses_in_room(session: Session, room_id: int, equipment_type: str) -> list[dict]:
    """Bu odaya atanmış ve çalışan ekipmanı yetmeyen dersler."""
    working = sum(
        e.working_count
        for e in session.exec(select(Equipment).where(Equipment.room_id == room_id, Equipment.equipment_type == equipment_type)).all()
    )
    out = []
    seen = set()
    for row in schedule_rows(session):
        if row["room_id"] != room_id or row["course_id"] in seen:
            continue
        c = session.get(Course, row["course_id"])
        if c.required_equipment_type != equipment_type:
            continue
        if working * c.students_per_equipment < c.student_count:
            seen.add(c.id)
            out.append(
                {
                    "course_id": c.id,
                    "course_code": c.code,
                    "students": c.student_count,
                    "instructor": row["instructor_name"],
                    "outcome": "",
                }
            )
    return out


def equipment_issues(session: Session) -> list[dict]:
    """Arızalı ekipmanı olan odalar ve atanmış derslere yetip yetmediği."""
    rooms = {r.id: r for r in session.exec(select(Room)).all()}
    rows = schedule_rows(session)
    out = []
    for e in session.exec(select(Equipment)).all():
        if e.working_count >= e.total_count:
            continue
        r = rooms[e.room_id]
        courses = []
        for row in rows:
            if row["room_id"] != r.id:
                continue
            c = session.get(Course, row["course_id"])
            if c.required_equipment_type == e.equipment_type and c.code not in [x["course_code"] for x in courses]:
                courses.append(
                    {"course_code": c.code, "students": c.student_count, "sufficient": e.working_count * c.students_per_equipment >= c.student_count}
                )
        out.append(
            {
                "equipment_id": e.id,
                "room_id": r.id,
                "room_code": r.code,
                "room_name": r.name,
                "equipment_type": e.equipment_type,
                "total_count": e.total_count,
                "working_count": e.working_count,
                "broken_count": e.total_count - e.working_count,
                "courses": courses,
                "insufficient": any(not c["sufficient"] for c in courses),
            }
        )
    return out


# ---------------------------------------------------------------------------
# Demo verisi
# ---------------------------------------------------------------------------
def reset_demo(session: Session) -> dict:
    seed(session)
    result = solve_full(session, "Demo verisi yüklendi — ilk program oluşturuldu")
    return result
