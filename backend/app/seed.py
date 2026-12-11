"""Örnek veri: Mühendislik Fakültesi B Blok (şartname bölüm 11).

`seed(session)` idempotenttir: tüm tabloları temizleyip aynı başlangıç
verisini yeniden yükler. "Demo verisini sıfırla" butonu da bunu çağırır.
"""
from __future__ import annotations

from sqlmodel import Session, delete

from .models import (
    AppState,
    Assignment,
    ChangeLog,
    Course,
    CourseSession,
    Equipment,
    Instructor,
    MaintenanceTask,
    Notification,
    Room,
    RoomAdjacency,
)

BUILDING_NAME = "Mühendislik Fakültesi B Blok"

# code: (room_type, capacity, name, ekipman listesi [(tür, adet)])
ROOMS: dict[str, tuple[str, int, str | None, list[tuple[str, int]]]] = {
    "B001": ("AMPHI", 120, None, []),
    "B002": ("CLASSROOM", 50, None, []),
    "B003": ("CLASSROOM", 40, None, []),
    "B004": ("LAB_COMPUTER", 30, "Bilgisayar Lab 1", [("PC", 30)]),
    "B005": ("CLASSROOM", 40, None, []),
    "B006": ("CLASSROOM", 60, None, []),
    "B101": ("LAB_COMPUTER", 32, "Bilgisayar Lab 2", [("PC", 32)]),
    "B102": ("CLASSROOM", 45, None, []),
    "B103": ("CLASSROOM", 45, None, []),
    "B104": ("LAB_ELECTRONICS", 32, "Elektronik Lab", [("DENEY_SETI", 16)]),
    "B105": ("CLASSROOM", 40, None, []),
    "B106": ("CLASSROOM", 50, None, []),
    "B201": ("LAB_COMPUTER", 40, "Bilgisayar Lab 3", [("PC", 40)]),
    "B202": ("CLASSROOM", 50, None, []),
    "B203": ("CLASSROOM", 40, None, []),
    "B204": ("CLASSROOM", 40, None, []),
    "B205": ("CLASSROOM", 45, None, []),
    "B206": ("AMPHI", 90, None, []),
}

INSTRUCTORS = [
    ("Dr. Ayşe Yılmaz", "ayse.yilmaz"),
    ("Dr. Mehmet Kaya", "mehmet.kaya"),
    ("Dr. Zeynep Demir", "zeynep.demir"),
    ("Dr. Can Öztürk", "can.ozturk"),
    ("Dr. Elif Şahin", "elif.sahin"),
    ("Dr. Burak Arslan", "burak.arslan"),
    ("Dr. Selin Koç", "selin.koc"),
    ("Dr. Emre Aydın", "emre.aydin"),
]

# (code, name, instructor, students, room_type, equipment, students_per_eq, sessions)
COURSES = [
    ("BIL101", "Programlamaya Giriş", "Dr. Ayşe Yılmaz", 110, "CLASSROOM", None, 1, [2, 2]),
    ("BIL102", "Algoritma ve Programlama Lab", "Dr. Ayşe Yılmaz", 30, "LAB_COMPUTER", "PC", 1, [3]),
    ("BIL201", "Veri Yapıları", "Dr. Mehmet Kaya", 55, "CLASSROOM", None, 1, [2, 1]),
    ("BIL202", "Veritabanı Lab", "Dr. Mehmet Kaya", 28, "LAB_COMPUTER", "PC", 1, [2]),
    ("BIL301", "İşletim Sistemleri", "Dr. Zeynep Demir", 45, "CLASSROOM", None, 1, [2, 1]),
    ("BIL302", "Yazılım Mühendisliği", "Dr. Zeynep Demir", 40, "CLASSROOM", None, 1, [3]),
    ("BIL303", "Yapay Zekaya Giriş", "Dr. Can Öztürk", 60, "CLASSROOM", None, 1, [2, 1]),
    ("BIL304", "Makine Öğrenmesi Lab", "Dr. Can Öztürk", 35, "LAB_COMPUTER", "PC", 1, [2]),
    ("ELK201", "Elektronik Devreler", "Dr. Elif Şahin", 50, "CLASSROOM", None, 1, [2, 1]),
    ("ELK202", "Elektronik Devreler Lab", "Dr. Elif Şahin", 28, "LAB_ELECTRONICS", "DENEY_SETI", 2, [3]),
    ("MAT101", "Matematik I", "Dr. Burak Arslan", 85, "CLASSROOM", None, 1, [2, 2]),
    ("MAT201", "Lineer Cebir", "Dr. Burak Arslan", 48, "CLASSROOM", None, 1, [2, 1]),
    ("FIZ101", "Fizik I", "Dr. Selin Koç", 75, "CLASSROOM", None, 1, [2, 2]),
    ("IST201", "Olasılık ve İstatistik", "Dr. Selin Koç", 42, "CLASSROOM", None, 1, [2, 1]),
    ("BIL401", "Bilgisayar Ağları", "Dr. Emre Aydın", 38, "CLASSROOM", None, 1, [2, 1]),
    ("BIL402", "Siber Güvenlik", "Dr. Emre Aydın", 36, "CLASSROOM", None, 1, [2]),
]

TABLES_IN_DELETE_ORDER = [
    Notification,
    ChangeLog,
    Assignment,
    MaintenanceTask,
    CourseSession,
    Course,
    Instructor,
    Equipment,
    RoomAdjacency,
    Room,
    AppState,
]


def clear_all(session: Session) -> None:
    for table in TABLES_IN_DELETE_ORDER:
        session.exec(delete(table))
    session.commit()


def seed(session: Session) -> None:
    """Tüm veriyi silip başlangıç verisini yükler (idempotent)."""
    clear_all(session)

    rooms: dict[str, Room] = {}
    for code, (rtype, cap, name, _eq) in ROOMS.items():
        floor = int(code[1])
        pos = int(code[3])  # 1..6
        south = pos <= 3
        room = Room(
            code=code,
            name=name or ("Amfi " + code if rtype == "AMPHI" else "Derslik " + code),
            floor=floor,
            capacity=cap,
            room_type=rtype,
            facade="SOUTH" if south else "NORTH",
            faces_road=south,
            grid_x=(pos - 1) if south else (pos - 4),
            grid_y=1 if south else 0,
            is_active=True,
        )
        session.add(room)
        rooms[code] = room
    session.flush()

    # Ekipman: lablar kendi ekipmanını, derslik ve amfiler 1 projektör alır.
    for code, (rtype, _cap, _name, eq) in ROOMS.items():
        items = eq if eq else [("PROJEKTOR", 1)]
        for etype, count in items:
            session.add(Equipment(room_id=rooms[code].id, equipment_type=etype, total_count=count, working_count=count))

    # Komşuluklar (her katta) + katlar arası dikey komşuluk.
    for floor in range(3):
        p = f"B{floor}0"
        pairs = [
            (f"{p}1", f"{p}2", "SIDE"),
            (f"{p}2", f"{p}3", "SIDE"),
            (f"{p}4", f"{p}5", "SIDE"),
            (f"{p}5", f"{p}6", "SIDE"),
            (f"{p}1", f"{p}4", "OPPOSITE"),
            (f"{p}2", f"{p}5", "OPPOSITE"),
            (f"{p}3", f"{p}6", "OPPOSITE"),
        ]
        if floor < 2:
            for pos in range(1, 7):
                pairs.append((f"{p}{pos}", f"B{floor + 1}0{pos}", "ABOVE_BELOW"))
        for a, b, rel in pairs:
            session.add(RoomAdjacency(room_a_id=rooms[a].id, room_b_id=rooms[b].id, relation=rel))

    instructors: dict[str, Instructor] = {}
    for name, mail in INSTRUCTORS:
        ins = Instructor(name=name, email=f"{mail}@universite.edu.tr")
        session.add(ins)
        instructors[name] = ins
    session.flush()

    for code, cname, ins, students, rtype, eq, spe, sessions in COURSES:
        course = Course(
            code=code,
            name=cname,
            instructor_id=instructors[ins].id,
            student_count=students,
            required_room_type=rtype,
            required_equipment_type=eq,
            students_per_equipment=spe,
        )
        session.add(course)
        session.flush()
        for idx, dur in enumerate(sessions):
            session.add(CourseSession(course_id=course.id, session_index=idx, duration=dur))

    session.add(AppState(id=1, plan_version=0, last_status="NONE", last_message="Henüz plan yok"))
    session.commit()


def is_empty(session: Session) -> bool:
    from sqlmodel import select

    return session.exec(select(Room)).first() is None
