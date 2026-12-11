from sqlmodel import select

from app.models import Assignment, Notification
from app.noise import BuildingIndex, affected_rooms
from app.services import create_maintenance, schedule_rows
from app.solver import load_problem
from app.time_grid import covered_slots
from app.validator import validate


def _plan(session):
    return {a.session_id: (a.room_id, a.day, a.start_slot) for a in session.exec(select(Assignment)).all()}


def _busiest_window(session, room_ids_set, duration):
    rows = schedule_rows(session)
    best = (0, 0, -1)
    for d in range(5):
        for t in range(0, 8 - duration + 1):
            w = set(covered_slots(t, duration))
            n = sum(1 for r in rows if r["room_id"] in room_ids_set and r["day"] == d and w & set(covered_slots(r["start_slot"], r["duration"])))
            if n > best[2]:
                best = (d, t, n)
    return best


def _task(room_id, level, day, slot, duration=3, title="Duvar kırma"):
    return {
        "title": title, "description": "", "location_type": "ROOM", "room_id": room_id, "facade": None,
        "noise_level": level, "blocks_room": False, "duration": duration, "scheduling_mode": "FIXED",
        "fixed_day": day, "fixed_start_slot": slot, "window_days": [], "classification_source": "MANUAL",
        "classification_reason": "",
    }


def test_high_task_moves_only_affected_sessions(session, room_ids):
    from app.models import MaintenanceTask

    temp = MaintenanceTask(title="x", location_type="ROOM", room_id=room_ids["B202"], noise_level="HIGH", duration=3)
    affected = set(affected_rooms(temp, BuildingIndex.from_db(session)))
    d, t, n = _busiest_window(session, affected, 3)
    assert n > 0
    before = _plan(session)
    out = create_maintenance(session, _task(room_ids["B202"], "HIGH", d, t))
    res = out["result"]
    assert res["ok"], res
    after = _plan(session)
    problem = load_problem(session)
    dur = {s.id: s.duration for s in problem.sessions}
    hit = {
        sid for sid, (r, dd, tt) in before.items()
        if r in affected and dd == d and set(covered_slots(tt, dur[sid])) & set(covered_slots(t, 3))
    }
    changed = {sid for sid in before if before[sid] != after[sid]}
    assert hit <= changed  # etkilenenlerin hepsi taşındı
    assert changed == hit  # başka hiçbir ders değişmedi
    assert validate(session) == []
    assert len(res["changes"]) == len(hit)
    assert all(c["explanation"] for c in res["changes"])
    notes = session.exec(select(Notification)).all()
    assert len(notes) == 2 * len(hit)  # hoca + öğrenci


def test_silent_task_changes_nothing(session, room_ids):
    rows = [r for r in schedule_rows(session) if r["room_code"] == "B204"] or schedule_rows(session)
    r0 = rows[0]
    before = _plan(session)
    out = create_maintenance(session, _task(r0["room_id"], "SILENT", r0["day"], r0["start_slot"], 2, "Priz arızası"))
    assert out["result"]["ok"]
    assert out["result"]["changes"] == []
    assert _plan(session) == before


def test_locked_assignment_is_preserved(session, room_ids):
    from app.models import MaintenanceTask

    temp = MaintenanceTask(title="x", location_type="ROOM", room_id=room_ids["B202"], noise_level="HIGH", duration=3)
    affected = set(affected_rooms(temp, BuildingIndex.from_db(session)))
    d, t, n = _busiest_window(session, affected, 3)
    # O penceredeki etkilenen bir dersi kilitle.
    problem = load_problem(session)
    dur = {s.id: s.duration for s in problem.sessions}
    victim = next(
        a for a in session.exec(select(Assignment)).all()
        if a.room_id in affected and a.day == d and set(covered_slots(a.start_slot, dur[a.session_id])) & set(covered_slots(t, 3))
    )
    victim.locked = True
    session.add(victim)
    session.commit()
    keep = (victim.room_id, victim.day, victim.start_slot)
    out = create_maintenance(session, _task(room_ids["B202"], "HIGH", d, t))
    res = out["result"]
    assert res["ok"], res
    session.refresh(victim)
    assert (victim.room_id, victim.day, victim.start_slot) == keep
    assert res["lock_conflicts"], "kilitli ders çakışması uyarısı bekleniyordu"
    assert all(c["session_id"] != victim.session_id for c in res["changes"])


def test_unlocked_unaffected_lessons_keep_place_on_replan(session):
    from app.solver import replan

    before = _plan(session)
    r = replan(session, "Değişiklik yok")
    assert r["ok"] and r["changes"] == []
    assert _plan(session) == before
