"""Testler geçici bir SQLite veritabanı kullanır; asıl veritabanına dokunmaz."""
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

_TMP = Path(tempfile.mkdtemp(prefix="sessizsinif_test_"))
os.environ["SESSIZSINIF_DB_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ.pop("GEMINI_API_KEY", None)  # testler kural tabanlı modda çalışır

from app import db  # noqa: E402

db.configure(os.environ["SESSIZSINIF_DB_URL"])


@pytest.fixture()
def session():
    """Her test için temiz örnek veri + ilk program."""
    from app.services import reset_demo

    with db.new_session() as s:
        result = reset_demo(s)
        assert result["ok"], result
        yield s


@pytest.fixture()
def room_ids(session):
    from sqlmodel import select

    from app.models import Room

    return {r.code: r.id for r in session.exec(select(Room)).all()}
