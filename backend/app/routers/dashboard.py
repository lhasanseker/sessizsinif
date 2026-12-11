"""Gösterge paneli, sağlık kontrolü ve değişiklik geçmişi."""
from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..classifier import ai_mode, gemini_model
from ..db import get_session
from ..models import AppState, ChangeLog, MaintenanceTask
from ..noise import BuildingIndex, affected_rooms
from ..services import equipment_issues, schedule_rows, task_dict

router = APIRouter(prefix="/api", tags=["dashboard"])


def _log_dict(c: ChangeLog) -> dict:
    return {
        "id": c.id,
        "plan_version": c.plan_version,
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "trigger": c.trigger,
        "mode": c.mode,
        "changes": c.changes or [],
        "summary": c.summary,
    }


@router.get("/health")
def health(session: Session = Depends(get_session)):
    st = session.get(AppState, 1)
    mode = ai_mode()
    return {
        "status": "ok",
        "ai_mode": mode,
        "ai_model": gemini_model() if mode == "GEMINI" else None,
        "plan_version": st.plan_version if st else 0,
        "last_status": st.last_status if st else "NONE",
        "last_message": st.last_message if st else "",
    }


@router.get("/dashboard")
def dashboard(session: Session = Depends(get_session)):
    rows = schedule_rows(session)
    index = BuildingIndex.from_db(session)
    tasks = [t for t in session.exec(select(MaintenanceTask)).all() if t.status != "DONE"]
    affected: set[int] = set()
    for t in tasks:
        affected |= set(affected_rooms(t, index))
    logs = session.exec(select(ChangeLog).order_by(ChangeLog.id.desc())).all()
    moved = sum(len(c.changes or []) for c in logs if c.mode == "REPLAN")
    issues = equipment_issues(session)
    st = session.get(AppState, 1)
    return {
        "plan_version": st.plan_version if st else 0,
        "last_status": st.last_status if st else "NONE",
        "last_message": st.last_message if st else "",
        "kpis": {
            "total_sessions": len(rows),
            "used_rooms": len({r["room_id"] for r in rows}),
            "total_rooms": len(index.rooms),
            "active_maintenance": len(tasks),
            "affected_rooms": len(affected),
            "moved_this_week": moved,
            "equipment_warnings": len(issues),
        },
        "recent_changes": [_log_dict(c) for c in logs[:5]],
        "active_maintenance": [task_dict(t, index) for t in sorted(tasks, key=lambda t: t.id, reverse=True)],
        "equipment_issues": issues,
    }


@router.get("/changelog")
def changelog(session: Session = Depends(get_session)):
    return [_log_dict(c) for c in session.exec(select(ChangeLog).order_by(ChangeLog.id.desc())).all()]
