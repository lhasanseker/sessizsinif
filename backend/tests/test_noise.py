from app.models import MaintenanceTask
from app.noise import BuildingIndex, affected_rooms, blocked_matrix


def _codes(session, task):
    index = BuildingIndex.from_db(session)
    return {index.code(r) for r in affected_rooms(task, index)}


def test_high_room_affects_side_opposite_and_vertical(session, room_ids):
    t = MaintenanceTask(title="Duvar kırma", location_type="ROOM", room_id=room_ids["B202"], noise_level="HIGH", duration=3)
    assert _codes(session, t) == {"B202", "B201", "B203", "B205", "B102"}


def test_high_middle_floor_affects_above_and_below(session, room_ids):
    t = MaintenanceTask(title="Kırıcı", location_type="ROOM", room_id=room_ids["B105"], noise_level="HIGH", duration=1)
    assert _codes(session, t) == {"B105", "B104", "B106", "B102", "B005", "B205"}


def test_medium_room_affects_only_sides(session, room_ids):
    t = MaintenanceTask(title="Boya", location_type="ROOM", room_id=room_ids["B202"], noise_level="MEDIUM", duration=2)
    assert _codes(session, t) == {"B202", "B201", "B203"}


def test_silent_not_blocking_affects_nothing(session, room_ids):
    t = MaintenanceTask(title="Priz", location_type="ROOM", room_id=room_ids["B204"], noise_level="SILENT", blocks_room=False, duration=2)
    assert _codes(session, t) == set()


def test_silent_blocking_affects_only_site(session, room_ids):
    t = MaintenanceTask(title="Elektrik kesik", location_type="ROOM", room_id=room_ids["B204"], noise_level="SILENT", blocks_room=True, duration=2)
    assert _codes(session, t) == {"B204"}


def test_facade_high_affects_all_south_rooms(session):
    t = MaintenanceTask(title="Asfalt", location_type="FACADE", facade="SOUTH", noise_level="HIGH", duration=3)
    assert _codes(session, t) == {f"B{f}0{p}" for f in range(3) for p in (1, 2, 3)}


def test_facade_medium_affects_ground_and_first_floor(session):
    t = MaintenanceTask(title="Kaldırım", location_type="FACADE", facade="SOUTH", noise_level="MEDIUM", duration=3)
    assert _codes(session, t) == {f"B{f}0{p}" for f in range(2) for p in (1, 2, 3)}


def test_blocked_matrix_covers_time_window(session, room_ids):
    t = MaintenanceTask(
        id=99, title="Duvar kırma", location_type="ROOM", room_id=room_ids["B202"], noise_level="HIGH",
        duration=3, scheduling_mode="FIXED", fixed_day=1, fixed_start_slot=1,
    )
    m = blocked_matrix([t], BuildingIndex.from_db(session))
    assert (room_ids["B203"], 1, 1) in m and (room_ids["B203"], 1, 3) in m
    assert (room_ids["B203"], 1, 4) not in m and (room_ids["B203"], 1, 0) not in m
    assert "yan komşusu" in m[(room_ids["B203"], 1, 2)][0].text
