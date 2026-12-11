"""Gürültü yayılım kuralları (şartname bölüm 6).

Bu modül tek doğruluk kaynağıdır: çözücü, bağımsız doğrulayıcı, kat planı ve
açıklama üretimi aynı fonksiyonları kullanır.

ROOM işleri:
  SILENT  -> yalnızca blocks_room=true ise işin yapıldığı oda
  MEDIUM  -> işin yapıldığı oda + SIDE komşuları
  HIGH    -> işin yapıldığı oda + SIDE + OPPOSITE + ABOVE_BELOW komşuları
FACADE işleri:
  HIGH    -> o cepheye bakan tüm odalar
  MEDIUM  -> o cepheye bakan zemin ve 1. kat odaları
  SILENT  -> hiçbiri
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional

from sqlmodel import Session, select

from .models import MaintenanceTask, Room, RoomAdjacency
from .time_grid import covered_slots, locative, when

NOISE_LABEL = {"SILENT": "sessiz", "MEDIUM": "orta gürültü", "HIGH": "yüksek gürültü"}
FACADE_LABEL = {"SOUTH": "Güney cephe (Kampüs Caddesi)", "NORTH": "Kuzey cephe"}
RELATION_LABEL = {
    "SITE": "tadilatın yapıldığı oda",
    "SIDE": "yan komşu",
    "OPPOSITE": "karşı komşu",
    "ABOVE": "üst kat komşusu",
    "BELOW": "alt kat komşusu",
    "FACADE": "yola bakan cephe",
}
RELATION_POSSESSIVE = {
    "SIDE": "yan komşusu",
    "OPPOSITE": "karşı komşusu",
    "ABOVE": "üst kat komşusu",
    "BELOW": "alt kat komşusu",
}


@dataclass
class RoomInfo:
    id: int
    code: str
    floor: int
    facade: str
    is_active: bool = True


@dataclass
class BuildingIndex:
    """Odalar ve simetrik komşuluk listesi."""

    rooms: dict[int, RoomInfo]
    neighbors: dict[int, list[tuple[int, str]]] = field(default_factory=dict)

    @classmethod
    def build(cls, rooms: Iterable, adjacencies: Iterable) -> "BuildingIndex":
        idx = cls(rooms={r.id: RoomInfo(r.id, r.code, r.floor, r.facade, getattr(r, "is_active", True)) for r in rooms})
        for rid in idx.rooms:
            idx.neighbors[rid] = []
        for a in adjacencies:
            idx.neighbors.setdefault(a.room_a_id, []).append((a.room_b_id, a.relation))
            idx.neighbors.setdefault(a.room_b_id, []).append((a.room_a_id, a.relation))
        return idx

    @classmethod
    def from_db(cls, session: Session) -> "BuildingIndex":
        return cls.build(session.exec(select(Room)).all(), session.exec(select(RoomAdjacency)).all())

    def code(self, room_id: Optional[int]) -> str:
        return self.rooms[room_id].code if room_id in self.rooms else "?"


@dataclass
class NoiseReason:
    """Bir odanın neden etkilendiğinin yapılandırılmış hâli."""

    task_id: Optional[int]
    task_title: str
    site: str  # oda kodu veya cephe etiketi
    relation: str  # SITE | SIDE | OPPOSITE | ABOVE | BELOW | FACADE
    noise_level: str
    when: str = ""  # "Salı 10:00–13:00"

    @property
    def text(self) -> str:
        rel = RELATION_LABEL[self.relation]
        lvl = NOISE_LABEL.get(self.noise_level, self.noise_level)
        if self.relation == "SITE":
            return f"{locative(self.site)} tadilat yapılıyor: {self.task_title} ({lvl})"
        if self.relation == "FACADE":
            return f"{self.site} üzerindeki '{self.task_title}' işinden etkileniyor ({lvl}, {rel})"
        return f"{locative(self.site)}ki '{self.task_title}' işinin {RELATION_POSSESSIVE[self.relation]} ({lvl})"

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "task_title": self.task_title,
            "site": self.site,
            "relation": self.relation,
            "relation_label": RELATION_LABEL[self.relation],
            "noise_level": self.noise_level,
            "when": self.when,
            "text": self.text,
        }


def affected_rooms(task: MaintenanceTask, index: BuildingIndex) -> dict[int, NoiseReason]:
    """İşin aktif olduğu her dilimde ders için kullanılamayan odalar ve sebepleri."""
    out: dict[int, NoiseReason] = {}
    level = task.noise_level
    title = task.title

    def add(room_id: int, relation: str, site: str) -> None:
        if room_id in index.rooms and room_id not in out:
            out[room_id] = NoiseReason(task.id, title, site, relation, level)

    if task.location_type == "ROOM":
        site_id = task.room_id
        if site_id not in index.rooms:
            return out
        site_code = index.code(site_id)
        if task.blocks_room or level in ("MEDIUM", "HIGH"):
            add(site_id, "SITE", site_code)
        if level == "SILENT":
            return out
        site_floor = index.rooms[site_id].floor
        for nb, rel in index.neighbors.get(site_id, []):
            if rel == "SIDE":
                add(nb, "SIDE", site_code)
            elif level == "HIGH" and rel == "OPPOSITE":
                add(nb, "OPPOSITE", site_code)
            elif level == "HIGH" and rel == "ABOVE_BELOW":
                add(nb, "ABOVE" if index.rooms[nb].floor > site_floor else "BELOW", site_code)
    elif task.location_type == "FACADE":
        label = FACADE_LABEL.get(task.facade or "", task.facade or "")
        if level == "SILENT":
            return out
        for rid, info in sorted(index.rooms.items(), key=lambda kv: kv[1].code):
            if info.facade != task.facade:
                continue
            if level == "HIGH" or (level == "MEDIUM" and info.floor <= 1):
                add(rid, "FACADE", label)
    return out


def site_rooms(task: MaintenanceTask) -> set[int]:
    """İşin fiziksel olarak yapıldığı oda(lar) — kat planında turuncu gösterilir."""
    return {task.room_id} if task.location_type == "ROOM" and task.room_id is not None else set()


def task_window(task: MaintenanceTask, flexible_schedule: Optional[dict[int, tuple[int, int]]] = None):
    """(gün, başlangıç dilimi, süre) ya da henüz zamanlanmamışsa None."""
    if task.scheduling_mode == "FIXED":
        if task.fixed_day is None or task.fixed_start_slot is None:
            return None
        return task.fixed_day, task.fixed_start_slot, task.duration
    if flexible_schedule and task.id in flexible_schedule:
        d, t = flexible_schedule[task.id]
        return d, t, task.duration
    if task.scheduled_day is None or task.scheduled_start_slot is None:
        return None
    return task.scheduled_day, task.scheduled_start_slot, task.duration


def blocked_matrix(
    tasks: Iterable[MaintenanceTask],
    index: BuildingIndex,
    flexible_schedule: Optional[dict[int, tuple[int, int]]] = None,
) -> dict[tuple[int, int, int], list[NoiseReason]]:
    """(oda, gün, dilim) -> o hücreyi ders için kullanılamaz yapan sebepler."""
    matrix: dict[tuple[int, int, int], list[NoiseReason]] = {}
    for task in tasks:
        if task.status == "DONE":
            continue
        win = task_window(task, flexible_schedule)
        if win is None:
            continue
        d, start, dur = win
        label = when(d, start, dur)
        for rid, reason in affected_rooms(task, index).items():
            r = NoiseReason(reason.task_id, reason.task_title, reason.site, reason.relation, reason.noise_level, label)
            for u in covered_slots(start, dur):
                matrix.setdefault((rid, d, u), []).append(r)
    return matrix


def active_tasks_at(tasks: Iterable[MaintenanceTask], day: int, slot: int):
    """Belirli (gün, dilim) anında süren işler."""
    out = []
    for t in tasks:
        if t.status == "DONE":
            continue
        win = task_window(t)
        if win and win[0] == day and win[1] <= slot < win[1] + win[2]:
            out.append(t)
    return out
