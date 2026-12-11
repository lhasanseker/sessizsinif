"""Demo senaryoları."""
from fastapi import APIRouter, Depends
from sqlmodel import Session

from .. import scenarios
from ..db import get_session, write_lock

router = APIRouter(prefix="/api/scenarios", tags=["scenarios"])


@router.get("")
def list_scenarios(session: Session = Depends(get_session)):
    return scenarios.list_scenarios(session)


@router.post("/reset")
def reset(session: Session = Depends(get_session)):
    with write_lock:
        return scenarios.reset(session)


@router.post("/{key}/run")
def run(key: str, session: Session = Depends(get_session)):
    with write_lock:
        return scenarios.run_scenario(session, key)
