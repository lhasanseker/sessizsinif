"""Odalar ve komşuluklar."""
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from ..db import get_session
from ..models import Equipment, Room
from ..noise import BuildingIndex
from ..services import equipment_dict, room_dict, schedule_rows

router = APIRouter(prefix="/api/rooms", tags=["rooms"])

RELATION_TR = {"SIDE": "Yan", "OPPOSITE": "Karşı", "ABOVE_BELOW": "Üst/Alt"}


@router.get("")
def list_rooms(session: Session = Depends(get_session)):
    eq = session.exec(select(Equipment)).all()
    out = []
    for r in sorted(session.exec(select(Room)).all(), key=lambda r: r.code):
        d = room_dict(r)
        d["equipment"] = [equipment_dict(e, r) for e in eq if e.room_id == r.id]
        out.append(d)
    return out


@router.get("/{room_id}")
def get_room(room_id: int, session: Session = Depends(get_session)):
    r = session.get(Room, room_id)
    if r is None:
        raise HTTPException(404, "Oda bulunamadı.")
    index = BuildingIndex.from_db(session)
    d = room_dict(r)
    d["equipment"] = [equipment_dict(e, r) for e in session.exec(select(Equipment).where(Equipment.room_id == r.id)).all()]
    neighbors = []
    for nb, rel in index.neighbors.get(r.id, []):
        label = RELATION_TR[rel]
        if rel == "ABOVE_BELOW":
            label = "Üst kat" if index.rooms[nb].floor > r.floor else "Alt kat"
        neighbors.append({"room_id": nb, "room_code": index.code(nb), "relation": rel, "relation_label": label})
    d["neighbors"] = sorted(neighbors, key=lambda n: n["room_code"])
    d["schedule"] = [row for row in schedule_rows(session) if row["room_id"] == r.id]
    return d
