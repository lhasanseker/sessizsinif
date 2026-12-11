"""Tadilat ve arıza kayıtları."""
from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..classifier import classify
from ..db import get_session, write_lock
from ..models import MaintenanceTask
from ..noise import BuildingIndex, affected_rooms, site_rooms
from ..schemas import ClassifyRequest, MaintenanceCreate
from ..services import create_maintenance, delete_maintenance, schedule_rows, task_dict
from ..time_grid import covered_slots

router = APIRouter(prefix="/api/maintenance", tags=["maintenance"])


@router.post("/classify")
def classify_preview(body: ClassifyRequest):
    """Sınıflandırma önizlemesi — kaydetmez."""
    return classify(body.title, body.description, body.location).model_dump()


@router.post("/preview-impact")
def preview_impact(body: MaintenanceCreate, session: Session = Depends(get_session)):
    """Kaydetmeden: etkilenecek odalar ve (sabit zamanlıysa) o saatte etkilenecek dersler."""
    index = BuildingIndex.from_db(session)
    temp = MaintenanceTask(
        title=body.title,
        location_type=body.location_type,
        room_id=body.room_id if body.location_type == "ROOM" else None,
        facade=body.facade if body.location_type == "FACADE" else None,
        noise_level=body.noise_level or "MEDIUM",
        blocks_room=body.blocks_room,
        duration=body.duration,
    )
    affected = affected_rooms(temp, index)
    lessons = []
    if body.scheduling_mode == "FIXED" and body.fixed_day is not None and body.fixed_start_slot is not None:
        window = set(covered_slots(body.fixed_start_slot, body.duration))
        for r in schedule_rows(session):
            if r["room_id"] in affected and r["day"] == body.fixed_day and window & set(covered_slots(r["start_slot"], r["duration"])):
                lessons.append({"course_code": r["course_code"], "room_code": r["room_code"], "when": r["when"]})
    return {
        "affected_rooms": [
            {"room_id": rid, "room_code": index.code(rid), "relation": r.relation, "text": r.text}
            for rid, r in sorted(affected.items(), key=lambda kv: index.code(kv[0]))
        ],
        "site_room_ids": sorted(site_rooms(temp)),
        "affected_lessons": lessons,
    }


@router.get("")
def list_tasks(session: Session = Depends(get_session)):
    index = BuildingIndex.from_db(session)
    tasks = session.exec(select(MaintenanceTask).order_by(MaintenanceTask.id.desc())).all()
    return [task_dict(t, index) for t in tasks]


@router.post("")
def create_task(body: MaintenanceCreate, session: Session = Depends(get_session)):
    with write_lock:
        return create_maintenance(session, body.model_dump())


@router.delete("/{task_id}")
def remove_task(task_id: int, session: Session = Depends(get_session)):
    with write_lock:
        return delete_maintenance(session, task_id)
