"""SessizSınıf — FastAPI uygulaması.

Başlangıçta veritabanı boşsa örnek veri yüklenir ve ilk program oluşturulur.
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

# Kök dizindeki ve backend dizinindeki .env dosyaları (varsa) okunur.
_BACKEND = Path(__file__).resolve().parent.parent
load_dotenv(_BACKEND.parent / ".env")
load_dotenv(_BACKEND / ".env")

from . import db  # noqa: E402
from .classifier import ai_mode  # noqa: E402
from .routers import assistant, courses, dashboard, equipment, maintenance, notifications, rooms, scenarios, schedule  # noqa: E402
from .seed import is_empty  # noqa: E402
from .services import reset_demo  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("sessizsinif")


def bootstrap() -> None:
    """Veritabanı boşsa örnek veriyi yükler ve ilk programı oluşturur."""
    db.get_engine()
    with db.new_session() as session:
        if is_empty(session):
            log.info("Veritabanı boş: örnek veri yükleniyor ve ilk program oluşturuluyor...")
            with db.write_lock:
                result = reset_demo(session)
            log.info("İlk program: %s (%s)", result["status"], result["message"])


@asynccontextmanager
async def lifespan(_app: FastAPI):
    bootstrap()
    log.info("AI modu: %s", "Gemini" if ai_mode() == "GEMINI" else "Kural tabanlı")
    yield


app = FastAPI(title="SessizSınıf API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (dashboard, rooms, courses, schedule, maintenance, equipment, notifications, scenarios, assistant):
    app.include_router(r.router)


# ---------------------------------------------------------------------------
# Hata işleyiciler: tüm hatalar anlaşılır Türkçe {detail: "..."} döner.
# ---------------------------------------------------------------------------
_FIELD_TR = {
    "title": "Başlık",
    "description": "Açıklama",
    "duration": "Süre",
    "working_count": "Çalışan sayısı",
    "message": "Mesaj",
    "location_type": "Konum tipi",
    "fixed_day": "Gün",
    "fixed_start_slot": "Başlangıç saati",
    "day": "Gün",
    "slot": "Saat",
}


@app.exception_handler(RequestValidationError)
async def validation_handler(_req: Request, exc: RequestValidationError):
    parts = []
    for err in exc.errors():
        loc = [str(x) for x in err.get("loc", []) if x not in ("body", "query", "path")]
        field = _FIELD_TR.get(loc[-1], loc[-1]) if loc else "İstek"
        typ = err.get("type", "")
        if typ == "missing":
            msg = "zorunlu alan"
        elif typ in ("greater_than_equal", "less_than_equal", "greater_than", "less_than"):
            msg = "izin verilen aralığın dışında"
        elif typ.startswith("string_too_short"):
            msg = "boş olamaz"
        elif typ == "literal_error":
            msg = "geçersiz seçim"
        else:
            msg = "geçersiz değer"
        parts.append(f"{field}: {msg}")
    return JSONResponse(status_code=422, content={"detail": "Geçersiz istek — " + "; ".join(parts)})


@app.exception_handler(StarletteHTTPException)
async def http_handler(_req: Request, exc: StarletteHTTPException):
    detail = exc.detail
    if exc.status_code == 404 and detail == "Not Found":
        detail = "İstenen kaynak bulunamadı."
    elif exc.status_code == 405:
        detail = "Bu işlem bu adreste desteklenmiyor."
    return JSONResponse(status_code=exc.status_code, content={"detail": detail})


@app.exception_handler(Exception)
async def unhandled_handler(_req: Request, exc: Exception):
    log.exception("Beklenmeyen hata")
    return JSONResponse(status_code=500, content={"detail": f"Beklenmeyen bir sunucu hatası oluştu: {type(exc).__name__}"})
