"""Çözümden BAĞIMSIZ kısıt doğrulayıcı (güvenlik ağı).

Çözücünün değişkenlerine veya ön filtrelerine güvenmez; kısıtları ham veriden
yeniden hesaplar. Gürültü kuralları için ortak `noise.py` kullanılır.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Iterable, Optional

from sqlmodel import Session, select

from .models import Assignment, Course, CourseSession, Equipment, MaintenanceTask, Room
from .noise import BuildingIndex, blocked_matrix, task_window
from .time_grid import NUM_DAYS, NUM_SLOTS, covered_slots

Placement = tuple[int, int, int]  # (room_id, day, start_slot)


def validate(
    session: Session,
    placements: Optional[dict[int, Placement]] = None,
    flexible_schedule: Optional[dict[int, tuple[int, int]]] = None,
    tolerated_sessions: Iterable[int] = (),
) -> list[str]:
    """İhlal listesini döner (boş liste = geçerli plan).

    placements verilmezse veritabanındaki atamalar doğrulanır.
    tolerated_sessions: kullanıcı tarafından kilitlenmiş ve bilerek korunan
    oturumlar; bunların oda/gürültü uygunluk ihlalleri uyarı sayılır.
    """
    tolerated = set(tolerated_sessions)
    rooms = {r.id: r for r in session.exec(select(Room)).all()}
    courses = {c.id: c for c in session.exec(select(Course)).all()}
    sessions = {s.id: s for s in session.exec(select(CourseSession)).all()}
    equipment = session.exec(select(Equipment)).all()
    tasks = [t for t in session.exec(select(MaintenanceTask)).all() if t.status != "DONE"]
    index = BuildingIndex.from_db(session)

    if placements is None:
        placements = {a.session_id: (a.room_id, a.day, a.start_slot) for a in session.exec(select(Assignment)).all()}

    working: dict[tuple[int, str], int] = defaultdict(int)
    for e in equipment:
        working[(e.room_id, e.equipment_type)] += e.working_count

    violations: list[str] = []

    # 1. Her oturum tam bir kez yerleşmiş olmalı.
    for sid, s in sessions.items():
        if sid not in placements:
            violations.append(f"Oturum yerleştirilmemiş: {courses[s.course_id].code} #{s.session_index + 1}")
    for sid in placements:
        if sid not in sessions:
            violations.append(f"Bilinmeyen oturum atanmış: {sid}")

    room_use: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    instr_use: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    course_days: dict[tuple[int, int], list[int]] = defaultdict(list)

    for sid, (rid, d, t) in placements.items():
        s = sessions.get(sid)
        if s is None:
            continue
        c = courses[s.course_id]
        label = f"{c.code} #{s.session_index + 1}"
        room = rooms.get(rid)
        if room is None:
            violations.append(f"{label}: geçersiz oda")
            continue
        if not (0 <= d < NUM_DAYS) or not (0 <= t and t + s.duration <= NUM_SLOTS):
            violations.append(f"{label}: gün/saat sınırı dışında")
        soft = sid in tolerated
        problems = []
        if not room.is_active:
            problems.append(f"{room.code} kapalı")
        if c.required_room_type == "CLASSROOM":
            if room.room_type not in ("CLASSROOM", "AMPHI"):
                problems.append(f"{room.code} türü uygun değil")
        elif room.room_type != c.required_room_type:
            problems.append(f"{room.code} türü uygun değil")
        if room.capacity < c.student_count:
            problems.append(f"{room.code} kapasitesi yetersiz")
        if c.required_equipment_type:
            if working[(rid, c.required_equipment_type)] * c.students_per_equipment < c.student_count:
                problems.append(f"{room.code} çalışan ekipman yetersiz")
        if problems and not soft:
            violations.extend(f"{label}: {p}" for p in problems)

        for u in covered_slots(t, s.duration):
            room_use[(rid, d, u)].append(sid)
            instr_use[(c.instructor_id, d, u)].append(sid)
        course_days[(c.id, d)].append(sid)

    for (rid, d, u), sids in room_use.items():
        if len(sids) > 1:
            violations.append(f"Oda çakışması: {rooms[rid].code}, gün {d}, dilim {u}")
    for (iid, d, u), sids in instr_use.items():
        if len(sids) > 1:
            violations.append(f"Hoca çakışması: hoca {iid}, gün {d}, dilim {u}")
    for (cid, d), sids in course_days.items():
        if len(sids) > 1:
            violations.append(f"{courses[cid].code}: aynı gün birden fazla oturum")

    # Gürültü: sabit + esnek işlerin etkilediği hücrelerde ders olmamalı.
    blocked = blocked_matrix(tasks, index, flexible_schedule)
    for (rid, d, u), sids in room_use.items():
        if (rid, d, u) in blocked:
            for sid in sids:
                if sid in tolerated:
                    continue
                c = courses[sessions[sid].course_id]
                violations.append(f"{c.code}: {rooms[rid].code} gün {d} dilim {u} gürültüden etkileniyor")

    # Esnek işler zamanlanmış ve pencere içinde olmalı.
    for t in tasks:
        if t.scheduling_mode != "FLEXIBLE":
            continue
        win = task_window(t, flexible_schedule)
        if win is None:
            violations.append(f"Esnek tadilat zamanlanmamış: {t.title}")
            continue
        d, start, dur = win
        if t.window_days and d not in t.window_days:
            violations.append(f"Esnek tadilat izin verilmeyen güne yerleşmiş: {t.title}")
        if start + dur > NUM_SLOTS:
            violations.append(f"Esnek tadilat gün sınırını aşıyor: {t.title}")

    return violations
