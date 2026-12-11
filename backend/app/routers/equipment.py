"""Ekipman."""
from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..db import get_session, write_lock
from ..models import Equipment, Room
from ..schemas import EquipmentPatch
from ..services import equipment_dict, equipment_issues, update_equipment

router = APIRouter(prefix="/api/equipment", tags=["equipment"])


@router.get("")
def list_equipment(session: Session = Depends(get_session)):
    rooms = {r.id: r for r in session.exec(select(Room)).all()}
    items = [equipment_dict(e, rooms.get(e.room_id)) for e in session.exec(select(Equipment)).all()]
    items.sort(key=lambda e: (e["equipment_type"] == "PROJEKTOR", e["room_code"]))
    return {"items": items, "issues": equipment_issues(session)}


@router.patch("/{equipment_id}")
def patch_equipment(equipment_id: int, body: EquipmentPatch, session: Session = Depends(get_session)):
    with write_lock:
        return update_equipment(session, equipment_id, body.working_count)
