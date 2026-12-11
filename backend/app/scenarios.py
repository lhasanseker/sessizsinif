"""5 demo senaryosu (şartname bölüm 12).

Değişikliğin görünür olması için sabit zamanlı senaryolar, hedef odalarda ve
komşularında EN ÇOK dersin bulunduğu zaman penceresini otomatik seçer.
"""
from __future__ import annotations

from typing import Optional

from fastapi import HTTPException
from sqlmodel import Session, select

from .classifier import Classification, classify, classify_rules
from .models import Course, Equipment, MaintenanceTask, Room
from .noise import BuildingIndex, affected_rooms
from .services import create_maintenance, location_text, reset_demo, schedule_rows, update_equipment
from .time_grid import NUM_DAYS, NUM_SLOTS, ablative, covered_slots, dative, locative, when

SCENARIOS = [
    {
        "key": "wall_breaking",
        "number": 1,
        "title": "Yan sınıfta duvar kırma",
        "icon": "hammer",
        "description": "B202'de duvar kırılacak; hilti ve kırıcı kullanılacak. Sabit zamanlı, 3 saat.",
        "expected": "Yüksek gürültü. B202 ile yan (B201, B203), karşı (B205) ve alt kat (B102) odaları etkilenir; o saatteki dersler tercihen aynı saatte başka sınıflara taşınır.",
        "task": {
            "title": "Duvar kırma",
            "description": "Duvar kırılacak, hilti ve kırıcı kullanılacak.",
            "location_type": "ROOM",
            "room_code": "B202",
            "duration": 3,
        },
    },
    {
        "key": "silent_socket",
        "number": 2,
        "title": "Sessiz iş: elektrik prizi",
        "icon": "plug",
        "description": "B204'te sıra prizleri çalışmıyor, elektrikçi kontrol edecek. Sabit zamanlı, 2 saat.",
        "expected": "Sessiz iş, sınıf kullanılabilir → hiçbir ders taşınmaz.",
        "task": {
            "title": "Priz arızası kontrolü",
            "description": "Sıra prizleri çalışmıyor, elektrikçi kontrol edecek.",
            "location_type": "ROOM",
            "room_code": "B204",
            "duration": 2,
        },
    },
    {
        "key": "facade_asphalt",
        "number": 3,
        "title": "Cephede asfalt çalışması",
        "icon": "construction",
        "description": "Kampüs Caddesi'nde iş makineleriyle asfalt yenileme. Güney cephe, sabit zamanlı, 3 saat.",
        "expected": "Yüksek gürültü. Güney cepheye bakan tüm odalar (x01–x03, tüm katlar) etkilenir; dersler kuzey cepheye taşınır.",
        "task": {
            "title": "Asfalt yenileme",
            "description": "Kampüs Caddesi'nde iş makineleriyle asfalt yenileme.",
            "location_type": "FACADE",
            "facade": "SOUTH",
            "duration": 3,
        },
    },
    {
        "key": "lab_pc_failure",
        "number": 4,
        "title": "Lab'da bilgisayar arızası",
        "icon": "monitor-x",
        "description": "BIL102 (30 öğrenci) dersinin şu an bulunduğu bilgisayar labında 8 bilgisayar arızalanıyor.",
        "expected": "Ekipman uyarısı; ders, yeterli çalışan bilgisayarı olan başka bir laba (gerekirse başka saatte) taşınır.",
        "task": None,
    },
    {
        "key": "flexible_floor",
        "number": 5,
        "title": "Esnek tadilat planla",
        "icon": "calendar-clock",
        "description": "B205'te zemin kırılıp yeniden döşenecek, matkap kullanılacak. Esnek, 3 saat, tüm hafta.",
        "expected": "Yüksek gürültü. Çözücü işi, etkilenen odalarda (B205, B204, B206, B202, B105) ders olmayan bir zamana yerleştirir; mümkünse hiçbir ders taşınmaz.",
        "task": {
            "title": "Zemin kırma ve döşeme",
            "description": "Zemin kırılıp yeniden döşenecek, matkap kullanılacak.",
            "location_type": "ROOM",
            "room_code": "B205",
            "duration": 3,
            "flexible": True,
        },
    },
]

BY_KEY = {s["key"]: s for s in SCENARIOS}


def _room_by_code(session: Session, code: str) -> Room:
    r = session.exec(select(Room).where(Room.code == code)).first()
    if r is None:
        raise HTTPException(404, f"{code} odası bulunamadı.")
    return r


def _temp_task(session: Session, spec: dict, cls: Classification) -> MaintenanceTask:
    room_id = _room_by_code(session, spec["room_code"]).id if spec["location_type"] == "ROOM" else None
    return MaintenanceTask(
        id=None,
        title=spec["title"],
        location_type=spec["location_type"],
        room_id=room_id,
        facade=spec.get("facade"),
        noise_level=cls.noise_level,
        blocks_room=cls.blocks_room,
        duration=spec["duration"],
    )


def choose_window(session: Session, room_ids: set[int], duration: int) -> tuple[int, int, int]:
    """Verilen odalarda en çok dersi kapsayan (gün, başlangıç) penceresi ve ders sayısı."""
    rows = schedule_rows(session)
    best = (0, 0, -1)
    for d in range(NUM_DAYS):
        for t in range(0, NUM_SLOTS - duration + 1):
            window = set(covered_slots(t, duration))
            count = sum(
                1
                for r in rows
                if r["room_id"] in room_ids and r["day"] == d and window & set(covered_slots(r["start_slot"], r["duration"]))
            )
            if count > best[2]:
                best = (d, t, count)
    return best


def _target_rooms(session: Session, spec: dict, cls: Classification) -> set[int]:
    index = BuildingIndex.from_db(session)
    temp = _temp_task(session, spec, cls)
    rooms = set(affected_rooms(temp, index))
    if not rooms and spec["location_type"] == "ROOM":
        rooms = {temp.room_id}  # sessiz iş: dersi olan zamanı seç ki "taşınmıyor" görünsün
    return rooms


def _lab_case(session: Session) -> Optional[dict]:
    course = session.exec(select(Course).where(Course.code == "BIL102")).first()
    if course is None:
        return None
    row = next((r for r in schedule_rows(session) if r["course_id"] == course.id), None)
    if row is None:
        return None
    eq = session.exec(select(Equipment).where(Equipment.room_id == row["room_id"], Equipment.equipment_type == "PC")).first()
    if eq is None:
        return None
    new = max(0, min(eq.working_count, course.student_count) - 8)
    return {"course": course, "row": row, "equipment": eq, "new_working": new}


def list_scenarios(session: Session) -> list[dict]:
    out = []
    for s in SCENARIOS:
        card = {k: v for k, v in s.items() if k != "task"}
        if s["key"] == "lab_pc_failure":
            case = _lab_case(session)
            if case:
                card["preview"] = (
                    f"BIL102 şu an {case['row']['room_code']} ({case['row']['when']}). "
                    f"Çalışan PC: {case['equipment'].working_count} → {case['new_working']}"
                )
                card["highlight"] = {"day": case["row"]["day"], "slot": case["row"]["start_slot"]}
            else:
                card["preview"] = "BIL102 için atama bulunamadı"
        elif s["task"].get("flexible"):
            card["preview"] = "Zamanı çözücü seçecek (tüm hafta, 3 saat)"
        else:
            spec = s["task"]
            cls = classify_rules(spec["title"], spec["description"])
            rooms = _target_rooms(session, spec, cls)
            d, t, n = choose_window(session, rooms, spec["duration"])
            card["preview"] = f"Seçilen zaman: {when(d, t, spec['duration'])} — bu pencerede hedef odalarda {n} ders var"
            card["highlight"] = {"day": d, "slot": t}
        out.append(card)
    return out


def run_scenario(session: Session, key: str) -> dict:
    s = BY_KEY.get(key)
    if s is None:
        raise HTTPException(404, "Senaryo bulunamadı.")

    if key == "lab_pc_failure":
        return _run_lab(session, s)

    spec = s["task"]
    loc = location_text(
        session,
        spec["location_type"],
        _room_by_code(session, spec["room_code"]).id if spec["location_type"] == "ROOM" else None,
        spec.get("facade"),
    )
    cls = classify(spec["title"], spec["description"], loc)
    data = {
        "title": spec["title"],
        "description": spec["description"],
        "location_type": spec["location_type"],
        "room_id": _room_by_code(session, spec["room_code"]).id if spec["location_type"] == "ROOM" else None,
        "facade": spec.get("facade"),
        "noise_level": cls.noise_level,
        "blocks_room": cls.blocks_room,
        "duration": spec["duration"],
        "classification_source": cls.source,
        "classification_reason": cls.reason,
    }
    highlight = None
    if spec.get("flexible"):
        data.update(scheduling_mode="FLEXIBLE", window_days=list(range(NUM_DAYS)))
    else:
        rooms = _target_rooms(session, spec, cls)
        d, t, _n = choose_window(session, rooms, spec["duration"])
        data.update(scheduling_mode="FIXED", fixed_day=d, fixed_start_slot=t)
        highlight = {"day": d, "slot": t}

    out = create_maintenance(session, data)
    result = out["result"]
    task = out["task"]
    changes = result.get("changes", [])

    if task and spec.get("flexible") and task.get("effective_day") is not None:
        highlight = {"day": task["effective_day"], "slot": task["effective_start_slot"]}

    if not result["ok"]:
        headline = result["message"]
    elif key == "silent_socket":
        headline = (
            "Sessiz iş tespit edildi — ders taşımaya gerek yok ✅"
            if not changes
            else f"Sessiz iş, ancak {len(changes)} ders taşındı (sınıf kullanılamaz olarak işaretlendi)"
        )
    elif key == "facade_asphalt":
        north = sum(1 for c in changes if not c["time_changed"] and c["new_room"][3] in "456")
        retimed = sum(1 for c in changes if c["time_changed"])
        headline = f"{len(changes)} ders taşındı: {north} tanesi aynı saatte kuzey cepheye alındı"
        headline += f", {retimed} tanesi (uygun kuzey odası olmadığı için) başka saate kaydırıldı." if retimed else "."
    elif spec.get("flexible"):
        headline = f"Tadilat {task['when']} için planlandı, {len(changes)} ders etkilendi."
    else:
        same = sum(1 for c in changes if not c["time_changed"])
        headline = f"{len(changes)} ders taşındı ({same} tanesi aynı saatte başka sınıfa)." if changes else "Bu pencerede etkilenen ders yoktu."

    return {
        "key": key,
        "title": s["title"],
        "ok": result["ok"],
        "headline": headline,
        "silent": cls.noise_level == "SILENT" and not cls.blocks_room,
        "classification": cls.model_dump(),
        "task": task,
        "affected_rooms": task["affected_rooms"] if task else [],
        "result": result,
        "changes": changes,
        "notifications": result.get("notifications", []),
        "highlight": highlight,
        "equipment": None,
    }


def _run_lab(session: Session, s: dict) -> dict:
    case = _lab_case(session)
    if case is None:
        raise HTTPException(409, "BIL102 dersinin atandığı bilgisayar labı bulunamadı.")
    eq, row = case["equipment"], case["row"]
    before = eq.working_count
    out = update_equipment(session, eq.id, case["new_working"])
    result = out["result"] or {"ok": True, "changes": [], "notifications": [], "message": "Değişiklik gerekmedi", "plan_version": None}
    changes = result.get("changes", [])
    moved = next((c for c in changes if c["course_code"] == "BIL102"), None)
    room = row["room_code"]
    if not result["ok"]:
        headline = result["message"]
    elif moved:
        new_room = session.exec(select(Room).where(Room.code == moved["new_room"])).first()
        pcs = sum(e.working_count for e in session.exec(select(Equipment).where(Equipment.room_id == new_room.id, Equipment.equipment_type == "PC")).all())
        headline = f"BIL102, {ablative(room)} {dative(moved['new_room'])} taşındı ({pcs} çalışan PC ≥ 30 öğrenci)."
    else:
        headline = "BIL102 için değişiklik gerekmedi."
    hl = {"day": moved["new_day"], "slot": moved["new_slot"]} if moved else {"day": row["day"], "slot": row["start_slot"]}
    return {
        "key": s["key"],
        "title": s["title"],
        "ok": result["ok"],
        "headline": headline,
        "silent": False,
        "classification": None,
        "task": None,
        "affected_rooms": [{"room_id": row["room_id"], "room_code": room, "relation": "EQUIPMENT", "text": f"{locative(room)} çalışan PC {before} → {case['new_working']}"}],
        "result": result,
        "changes": changes,
        "notifications": result.get("notifications", []) + out["notifications"],
        "highlight": hl,
        "equipment": {
            "room_code": room,
            "before": before,
            "after": case["new_working"],
            "total": eq.total_count,
            "students": case["course"].student_count,
            "warnings": out["warnings"],
        },
    }


def reset(session: Session) -> dict:
    return reset_demo(session)
