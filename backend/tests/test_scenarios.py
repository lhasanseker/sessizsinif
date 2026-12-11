from sqlmodel import select

from app.models import Equipment, MaintenanceTask, Room
from app.noise import BuildingIndex, affected_rooms
from app.scenarios import list_scenarios, reset, run_scenario
from app.services import schedule_rows
from app.time_grid import covered_slots
from app.validator import validate


def test_list_has_five_cards(session):
    cards = list_scenarios(session)
    assert [c["number"] for c in cards] == [1, 2, 3, 4, 5]
    assert all(c.get("preview") for c in cards)


def test_wall_breaking(session):
    r = run_scenario(session, "wall_breaking")
    assert r["ok"], r["headline"]
    assert r["classification"]["noise_level"] == "HIGH"
    assert {a["room_code"] for a in r["affected_rooms"]} == {"B202", "B201", "B203", "B205", "B102"}
    assert len(r["changes"]) >= 1
    assert validate(session) == []


def test_silent_socket_moves_nothing(session):
    r = run_scenario(session, "silent_socket")
    assert r["ok"]
    assert r["classification"]["noise_level"] == "SILENT"
    assert r["classification"]["blocks_room"] is False
    assert r["changes"] == []
    assert "ders taşımaya gerek yok" in r["headline"]


def test_facade_asphalt_moves_to_north(session):
    r = run_scenario(session, "facade_asphalt")
    assert r["ok"], r["headline"]
    assert r["classification"]["noise_level"] == "HIGH"
    assert len(r["affected_rooms"]) == 9
    for c in r["changes"]:
        if not c["time_changed"]:
            assert c["new_room"][3] in "456"  # aynı saatte kalanlar kuzey cepheye gitti
    assert validate(session) == []


def test_lab_pc_failure_moves_to_lab_with_enough_pcs(session):
    r = run_scenario(session, "lab_pc_failure")
    assert r["ok"], r["headline"]
    moved = next(c for c in r["changes"] if c["course_code"] == "BIL102")
    room = session.exec(select(Room).where(Room.code == moved["new_room"])).first()
    pcs = sum(e.working_count for e in session.exec(select(Equipment).where(Equipment.room_id == room.id, Equipment.equipment_type == "PC")).all())
    assert pcs >= 30
    assert r["equipment"]["after"] < 30
    assert moved["reason_code"] == "EQUIPMENT"
    assert validate(session) == []


def test_flexible_task_avoids_lessons(session):
    r = run_scenario(session, "flexible_floor")
    assert r["ok"], r["headline"]
    assert r["classification"]["noise_level"] == "HIGH"
    assert r["changes"] == []
    task = session.exec(select(MaintenanceTask).where(MaintenanceTask.scheduling_mode == "FLEXIBLE")).first()
    assert task.scheduled_day is not None
    index = BuildingIndex.from_db(session)
    affected = set(affected_rooms(task, index))
    assert {index.code(x) for x in affected} == {"B205", "B204", "B206", "B202", "B105"}
    window = set(covered_slots(task.scheduled_start_slot, task.duration))
    for row in schedule_rows(session):
        if row["room_id"] in affected and row["day"] == task.scheduled_day:
            assert not window & set(covered_slots(row["start_slot"], row["duration"]))
    assert validate(session) == []


def test_all_scenarios_in_sequence_then_reset(session):
    for key in ["wall_breaking", "silent_socket", "facade_asphalt", "lab_pc_failure", "flexible_floor"]:
        r = run_scenario(session, key)
        assert r["ok"], (key, r["headline"])
        assert validate(session) == []
    res = reset(session)
    assert res["ok"]
    assert session.exec(select(MaintenanceTask)).first() is None
