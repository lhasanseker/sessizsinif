"""Bildirimler."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, func, select

from ..db import get_session, write_lock
from ..models import Notification
from ..notifications import to_dict

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("")
def list_notifications(recipient_type: Optional[str] = None, unread_only: bool = False, session: Session = Depends(get_session)):
    q = select(Notification).order_by(Notification.id.desc())
    if recipient_type:
        q = q.where(Notification.recipient_type == recipient_type)
    if unread_only:
        q = q.where(Notification.read == False)  # noqa: E712
    items = session.exec(q).all()
    unread = session.exec(select(func.count()).select_from(Notification).where(Notification.read == False)).one()  # noqa: E712
    return {"items": [to_dict(n) for n in items], "unread_count": unread}


@router.post("/read-all")
def read_all(session: Session = Depends(get_session)):
    with write_lock:
        for n in session.exec(select(Notification).where(Notification.read == False)).all():  # noqa: E712
            n.read = True
            session.add(n)
        session.commit()
    return {"ok": True}


@router.post("/{notification_id}/read")
def mark_read(notification_id: int, session: Session = Depends(get_session)):
    n = session.get(Notification, notification_id)
    if n is None:
        raise HTTPException(404, "Bildirim bulunamadı.")
    n.read = True
    session.add(n)
    session.commit()
    return to_dict(n)
