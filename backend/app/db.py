"""Veritabanı motoru ve oturum yönetimi.

Varsayılan dosya: backend/sessizsinif.db. Testler `configure(url)` ile geçici
bir SQLite dosyasına geçer; asıl veritabanına dokunulmaz.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Iterator

from sqlmodel import Session, SQLModel, create_engine

BACKEND_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_URL = f"sqlite:///{(BACKEND_DIR / 'sessizsinif.db').as_posix()}"

engine = None  # configure() ile ayarlanır

# Programı değiştiren işlemler (çözüm, tadilat, ekipman, senaryo) sırayla çalışsın.
write_lock = threading.RLock()


def configure(url: str | None = None):
    """Motoru (yeniden) oluşturur ve tabloları hazırlar."""
    global engine
    from . import models  # noqa: F401  (tabloların kaydı için)

    url = url or os.getenv("SESSIZSINIF_DB_URL") or DEFAULT_DB_URL
    if engine is not None:
        engine.dispose()
    engine = create_engine(url, connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(engine)
    return engine


def get_engine():
    if engine is None:
        configure()
    return engine


def new_session() -> Session:
    return Session(get_engine(), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI bağımlılığı."""
    with new_session() as session:
        yield session
