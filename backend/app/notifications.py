"""Bildirim üretimi (şartname bölüm 10). Bildirimler veritabanında tutulur."""
from __future__ import annotations

from sqlmodel import Session

from .models import Notification

FACILITY_NAME = "Yapı İşleri ve Teknik Daire"


def to_dict(n: Notification) -> dict:
    return {
        "id": n.id,
        "recipient_type": n.recipient_type,
        "recipient_name": n.recipient_name,
        "title": n.title,
        "message": n.message,
        "related_course_id": n.related_course_id,
        "created_at": n.created_at.isoformat() if n.created_at else None,
        "read": n.read,
    }


def _add(session: Session, **kw) -> Notification:
    n = Notification(**kw)
    session.add(n)
    return n


def for_changes(session: Session, problem, changes: list[dict]) -> list[Notification]:
    """Taşınan her oturum için hocaya ve öğrencilere bildirim."""
    created: list[Notification] = []
    for ch in changes:
        before = f"{ch['old_room']}, {ch['old_when']}"
        after = f"{ch['new_room']}, {ch['new_when']}"
        created.append(
            _add(
                session,
                recipient_type="INSTRUCTOR",
                recipient_name=ch["instructor"],
                title=f"📢 {ch['course_code']} dersiniz taşındı",
                message=(
                    f"Sayın {ch['instructor']}, {ch['course_code']} {ch['course_name']} dersiniz taşındı.\n"
                    f"Eski: {before}\nYeni: {after}\nGerekçe: {ch['explanation']}"
                ),
                related_course_id=ch["course_id"],
            )
        )
        student_why = ch["explanation"].replace("dersiniz", "dersimiz").replace("Dersiniz", "Dersimiz")
        if ch["reason_code"] == "EQUIPMENT":
            student_why = f"Laboratuvardaki çalışan ekipman sayısı sınıf mevcuduna yetmediği için ders {ch['new_room']} sınıfına alındı."
        created.append(
            _add(
                session,
                recipient_type="STUDENTS",
                recipient_name=f"{ch['course_code']} öğrencileri",
                title=f"📢 {ch['course_code']} dersinin yeri/saati değişti",
                message=(
                    f"Sevgili {ch['course_code']} öğrencileri, {ch['old_when']} saatindeki dersimiz "
                    f"{ch['old_room']} yerine {ch['new_room']} sınıfında, {ch['new_when']} saatinde yapılacak. "
                    f"Neden? {student_why}"
                ),
                related_course_id=ch["course_id"],
            )
        )
    session.flush()
    return created


def for_flexible(session: Session, flex_items: list[dict]) -> list[Notification]:
    """Esnek tadilat planlandığında tesis birimine bildirim."""
    created = []
    for f in flex_items:
        rooms = ", ".join(f["affected_rooms"]) or "yok"
        created.append(
            _add(
                session,
                recipient_type="FACILITY",
                recipient_name=FACILITY_NAME,
                title=f"🛠️ '{f['title']}' planlandı",
                message=(
                    f"'{f['title']}' işi {f['when']} için planlandı; bu saatte etkilenen sınıflarda "
                    f"({rooms}) ders yok."
                ),
            )
        )
    session.flush()
    return created


def for_lock_conflicts(session: Session, conflicts: list[str]) -> list[Notification]:
    created = [
        _add(session, recipient_type="FACILITY", recipient_name=FACILITY_NAME, title="⚠️ Kilitli ders çakışması", message=c)
        for c in conflicts
    ]
    session.flush()
    return created


def for_equipment_warning(session: Session, room_code: str, unit: str, working: int, affected: list[dict]) -> list[Notification]:
    """Ekipman yetersiz kaldığında (ders taşınamasa bile) hocalara ve tesis birimine uyarı."""
    created = []
    for c in affected:
        created.append(
            _add(
                session,
                recipient_type="INSTRUCTOR",
                recipient_name=c["instructor"],
                title=f"⚠️ {c['course_code']}: ekipman yetersizliği",
                message=(
                    f"{room_code} laboratuvarında {working} çalışan {unit} var, dersinizde "
                    f"{c['students']} öğrenci kayıtlı. {c['outcome']}"
                ),
                related_course_id=c["course_id"],
            )
        )
    created.append(
        _add(
            session,
            recipient_type="FACILITY",
            recipient_name=FACILITY_NAME,
            title=f"🔧 {room_code}: arızalı ekipman",
            message=f"{room_code} laboratuvarında çalışan {unit} sayısı {working} olarak güncellendi. Onarım talebi oluşturuldu.",
        )
    )
    session.flush()
    return created
