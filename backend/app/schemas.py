"""API istek modelleri (Pydantic v2 doğrulaması)."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator


class ClassifyRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    location: str = Field(default="", max_length=200)


class MaintenanceCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    location_type: Literal["ROOM", "FACADE"]
    room_id: Optional[int] = None
    facade: Optional[Literal["SOUTH", "NORTH"]] = None
    # Boş bırakılırsa sunucu sınıflandırıcıyı çalıştırır.
    noise_level: Optional[Literal["SILENT", "MEDIUM", "HIGH"]] = None
    blocks_room: bool = False
    duration: int = Field(ge=1, le=8)
    scheduling_mode: Literal["FIXED", "FLEXIBLE"] = "FIXED"
    fixed_day: Optional[int] = Field(default=None, ge=0, le=4)
    fixed_start_slot: Optional[int] = Field(default=None, ge=0, le=7)
    window_days: list[int] = Field(default_factory=list)
    classification_source: Optional[Literal["GEMINI", "RULES", "MANUAL"]] = None
    classification_reason: str = ""

    @model_validator(mode="after")
    def _check(self):
        if self.title.strip() == "":
            raise ValueError("Başlık boş olamaz")
        return self


class EquipmentPatch(BaseModel):
    working_count: int = Field(ge=0)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


class ReplanRequest(BaseModel):
    trigger: str = Field(default="Kullanıcı yeniden planlama istedi", max_length=300)
