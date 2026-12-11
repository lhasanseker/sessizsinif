"""SQLModel tabloları — SessizSınıf veri modeli (şartname bölüm 5)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Room(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True)
    name: str
    floor: int  # 0 = zemin, 1, 2
    capacity: int
    room_type: str  # CLASSROOM | LAB_COMPUTER | LAB_ELECTRONICS | AMPHI
    facade: str  # SOUTH | NORTH
    faces_road: bool = False
    grid_x: int = 0  # cephe içindeki sıra (soldan sağa 0..2)
    grid_y: int = 0  # 0 = kuzey sırası, 1 = güney sırası
    is_active: bool = True


class RoomAdjacency(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    room_a_id: int = Field(foreign_key="room.id")
    room_b_id: int = Field(foreign_key="room.id")
    relation: str  # SIDE | OPPOSITE | ABOVE_BELOW


class Equipment(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    room_id: int = Field(foreign_key="room.id", index=True)
    equipment_type: str  # PC | DENEY_SETI | PROJEKTOR
    total_count: int
    working_count: int


class Instructor(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    email: str


class Course(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True)
    name: str
    instructor_id: int = Field(foreign_key="instructor.id")
    student_count: int
    required_room_type: str
    required_equipment_type: Optional[str] = None
    students_per_equipment: int = 1


class CourseSession(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    course_id: int = Field(foreign_key="course.id", index=True)
    session_index: int
    duration: int  # dilim sayısı (1..3)


class Assignment(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    session_id: int = Field(foreign_key="coursesession.id", index=True, unique=True)
    room_id: int = Field(foreign_key="room.id")
    day: int
    start_slot: int
    locked: bool = False
    plan_version: int = 0


class MaintenanceTask(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    description: str = ""
    location_type: str  # ROOM | FACADE
    room_id: Optional[int] = Field(default=None, foreign_key="room.id")
    facade: Optional[str] = None  # SOUTH | NORTH
    noise_level: str  # SILENT | MEDIUM | HIGH
    blocks_room: bool = False
    duration: int = 1
    scheduling_mode: str = "FIXED"  # FIXED | FLEXIBLE
    fixed_day: Optional[int] = None
    fixed_start_slot: Optional[int] = None
    window_days: list[int] = Field(default_factory=list, sa_column=Column(JSON))
    scheduled_day: Optional[int] = None
    scheduled_start_slot: Optional[int] = None
    classification_source: str = "RULES"  # GEMINI | RULES | MANUAL
    classification_reason: str = ""
    status: str = "PLANNED"  # PLANNED | ACTIVE | DONE
    created_at: datetime = Field(default_factory=_now)


class Notification(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    recipient_type: str  # INSTRUCTOR | STUDENTS | FACILITY
    recipient_name: str
    title: str
    message: str
    related_course_id: Optional[int] = None
    created_at: datetime = Field(default_factory=_now)
    read: bool = False


class ChangeLog(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    plan_version: int
    created_at: datetime = Field(default_factory=_now)
    trigger: str
    mode: str = "REPLAN"  # FULL | REPLAN
    changes: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    summary: str = ""


class AppState(SQLModel, table=True):
    """Tek satırlık uygulama durumu: güncel plan versiyonu ve son çözüm özeti."""

    id: Optional[int] = Field(default=1, primary_key=True)
    plan_version: int = 0
    last_status: str = "NONE"
    last_message: str = ""
