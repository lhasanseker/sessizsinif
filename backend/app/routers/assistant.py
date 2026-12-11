"""AI asistan sohbeti."""
from fastapi import APIRouter, Depends
from sqlmodel import Session

from .. import assistant
from ..db import get_session
from ..schemas import ChatRequest

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.post("/chat")
def chat(body: ChatRequest, session: Session = Depends(get_session)):
    return assistant.chat(session, body.message)
