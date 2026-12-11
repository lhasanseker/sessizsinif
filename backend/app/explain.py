"""Açıklanabilirlik (şartname bölüm 9).

"Neden bu sınıf?" ve "Neden taşındı?" açıklamaları kural tabanlı ve
deterministik üretilir; Gemini yalnızca isteğe bağlı olarak metni güzelleştirir.
"""
from __future__ import annotations

from typing import Optional

from sqlmodel import Session

from .models import Assignment
from .noise import NOISE_LABEL, RELATION_LABEL, NoiseReason
from .solver import (
    EQUIPMENT_LABEL,
    ROOM_TYPE_LABEL,
    Placement,
    Problem,
    SessionInfo,
    eligibility_problem,
    load_problem,
    noise_conflicts,
)
from .time_grid import covered_slots, dative, locative, when


def _site_phrase(reason: NoiseReason) -> str:
    """'B202'de' veya 'Kampüs Caddesi'nde (güney cephe)'."""
    if reason.relation == "FACADE":
        return "Kampüs Caddesi'nde (güney cephe)" if "Güney" in reason.site else "kuzey cephede"
    return locative(reason.site)


def _flex_reason(problem: Problem, room_id: int, day: int, start: int, duration: int, flex: dict) -> Optional[NoiseReason]:
    slots = set(covered_slots(start, duration))
    for m in problem.flex_tasks:
        if m.id not in flex:
            continue
        d, t = flex[m.id]
        if d != day or not slots & set(covered_slots(t, m.duration)):
            continue
        r = problem.flex_affected.get(m.id, {}).get(room_id)
        if r:
            return NoiseReason(r.task_id, r.task_title, r.site, r.relation, r.noise_level, when(d, t, m.duration))
    return None


def _destination(old: Placement, new: Placement, new_room: str, duration: int) -> str:
    same_time = old[1:] == new[1:]
    same_room = old[0] == new[0]
    if same_time and not same_room:
        return f"aynı saatte {dative(new_room)} taşındı"
    if same_room:
        return f"aynı sınıfta {when(new[1], new[2], duration)} saatine alındı"
    return f"{when(new[1], new[2], duration)} saatine, {dative(new_room)} taşındı"


def build_change(problem: Problem, s: SessionInfo, old: Placement, new: Placement, flex: dict) -> dict:
    """Bir taşımanın önce/sonra bilgisini ve gerekçesini üretir."""
    old_room = problem.room_code(old[0])
    new_room = problem.room_code(new[0])
    dest = _destination(old, new, new_room, s.duration)
    room_obj = problem.rooms.get(old[0])
    why = eligibility_problem(s, room_obj, problem) if room_obj else "Oda bulunamadı"
    noise = noise_conflicts(problem, old[0], old[1], old[2], s.duration)
    flex_r = _flex_reason(problem, old[0], old[1], old[2], s.duration, flex)

    if why and why.startswith("Çalışan ekipman"):
        w = problem.working.get((old[0], s.equipment_type), 0)
        unit = EQUIPMENT_LABEL.get(s.equipment_type or "", "ekipman")
        code = "EQUIPMENT"
        reason = f"{old_room}: çalışan {unit} sayısı yetersiz ({w} {unit}, {s.students} öğrenci)"
        explanation = (
            f"Laboratuvarda {w} çalışan {unit} var, dersinizde {s.students} öğrenci kayıtlı. "
            f"Ders {dest}."
        )
    elif why:
        code = "CLOSED" if why.startswith("Sınıf kapalı") else "ROOM_UNSUITABLE"
        reason = f"{old_room}: {why}"
        explanation = f"{locative(old_room)}ki dersiniz için oda artık uygun değil ({why.lower()}); ders {dest}."
    elif noise or flex_r:
        r = noise[0] if noise else flex_r
        code = "NOISE" if noise else "FLEX_NOISE"
        lvl = NOISE_LABEL.get(r.noise_level, r.noise_level)
        rel = RELATION_LABEL[r.relation]
        reason = f"'{r.task_title}' ({lvl}, {rel})"
        if r.relation == "SITE":
            explanation = (
                f"{locative(old_room)}ki dersiniz, bu sınıfta {r.when} arasında yapılacak "
                f"'{r.task_title}' işi ({lvl}) nedeniyle {dest}."
            )
        else:
            explanation = (
                f"{locative(old_room)}ki dersiniz, {_site_phrase(r)} {r.when} arasında yapılacak "
                f"'{r.task_title}' işinden ({lvl}, {rel}) etkilendiği için {dest}."
            )
    else:
        code = "CASCADE"
        reason = "Etkilenen derslere yer açmak için zincirleme düzenleme"
        explanation = (
            f"{locative(old_room)}ki dersiniz, etkilenen başka bir derse yer açmak için yapılan "
            f"zincirleme düzenleme kapsamında {dest}."
        )

    return {
        "session_id": s.id,
        "course_id": s.course_id,
        "course_code": s.course_code,
        "course_name": s.course_name,
        "instructor": s.instructor_name,
        "duration": s.duration,
        "old_room": old_room,
        "old_day": old[1],
        "old_slot": old[2],
        "new_room": new_room,
        "new_day": new[1],
        "new_slot": new[2],
        "old_when": when(old[1], old[2], s.duration),
        "new_when": when(new[1], new[2], s.duration),
        "room_changed": old[0] != new[0],
        "time_changed": old[1:] != new[1:],
        "floor_changed": problem.rooms[old[0]].floor != problem.rooms[new[0]].floor
        if old[0] in problem.rooms and new[0] in problem.rooms
        else False,
        "reason_code": code,
        "reason": reason,
        "explanation": explanation,
    }


def explain_change(change: dict) -> str:
    """Kayıtlı bir değişikliğin "Neden taşındı?" metni."""
    return change.get("explanation") or change.get("reason", "")


def explain_assignment(session: Session, assignment_id: int) -> Optional[dict]:
    """"Neden bu sınıf?" — uygunluk kontrolleri ve seçilmeyen aday odalar."""
    a = session.get(Assignment, assignment_id)
    if a is None:
        return None
    problem = load_problem(session)
    s = problem.session_by_id.get(a.session_id)
    room = problem.rooms.get(a.room_id)
    if s is None or room is None:
        return None
    flex = {m.id: (m.scheduled_day, m.scheduled_start_slot) for m in problem.flex_tasks if m.scheduled_day is not None}

    checks = []
    checks.append({"label": "Kapasite", "ok": room.capacity >= s.students, "detail": f"Kapasite uyumu: {s.students}/{room.capacity} ({room.capacity - s.students} boş koltuk)"})
    type_ok = room.room_type in (("CLASSROOM", "AMPHI") if s.room_type == "CLASSROOM" else (s.room_type,))
    need_type = "derslik veya amfi" if s.room_type == "CLASSROOM" else ROOM_TYPE_LABEL[s.room_type]
    checks.append({"label": "Sınıf türü", "ok": type_ok, "detail": f"Tür uyumu: oda {ROOM_TYPE_LABEL[room.room_type]}, ders {need_type} istiyor"})
    if s.equipment_type:
        w = problem.working.get((room.id, s.equipment_type), 0)
        tot = problem.total.get((room.id, s.equipment_type), 0)
        need = -(-s.students // s.students_per_equipment)
        unit = "PC" if s.equipment_type == "PC" else EQUIPMENT_LABEL[s.equipment_type]
        checks.append({"label": "Ekipman", "ok": w * s.students_per_equipment >= s.students, "detail": f"Çalışan ekipman: {w}/{tot} {unit} (gereken {need})"})
    nz = noise_conflicts(problem, room.id, a.day, a.start_slot, s.duration)
    fr = _flex_reason(problem, room.id, a.day, a.start_slot, s.duration, flex)
    if nz or fr:
        checks.append({"label": "Gürültü", "ok": False, "detail": (nz[0] if nz else fr).text})
    else:
        checks.append({"label": "Gürültü", "ok": True, "detail": "Bu saatte gürültü etkisi yok"})

    # Hoca ve oda doluluğu
    sinfo = problem.session_by_id
    slots = set(covered_slots(a.start_slot, s.duration))
    occupied: dict[int, str] = {}
    instructor_clash = False
    for sid, other in problem.assignments.items():
        if sid == s.id or sid not in sinfo:
            continue
        o = sinfo[sid]
        if other.day == a.day and slots & set(covered_slots(other.start_slot, o.duration)):
            occupied[other.room_id] = o.course_code
            if o.instructor_id == s.instructor_id:
                instructor_clash = True
    checks.append({"label": "Hoca", "ok": not instructor_clash, "detail": f"{s.instructor_name} bu saatte başka derste değil" if not instructor_clash else "Hoca çakışması var"})
    if a.locked:
        checks.append({"label": "Kilit", "ok": True, "detail": "Bu atama kilitli; yeniden planlamada değiştirilmez"})

    alternatives = []
    for r in problem.rooms.values():
        if r.id == room.id:
            continue
        why = eligibility_problem(s, r, problem)
        compatible = why is None or not why.startswith("Tür")
        if why:
            reason = why
        elif r.id in occupied:
            reason = f"Bu saatte dolu: {occupied[r.id]}"
        else:
            rn = noise_conflicts(problem, r.id, a.day, a.start_slot, s.duration)
            rf = _flex_reason(problem, r.id, a.day, a.start_slot, s.duration, flex)
            if rn or rf:
                reason = f"Gürültü etkisi: {(rn[0] if rn else rf).text}"
            elif r.capacity - s.students > room.capacity - s.students:
                reason = f"Uygun ama daha fazla boş koltuk bırakıyor ({r.capacity - s.students} boş)"
            else:
                reason = "Uygun alternatif; mevcut plan en az değişiklik ilkesiyle korunuyor"
        alternatives.append((0 if compatible else 1, abs(r.capacity - s.students), r.code, reason))
    alternatives.sort()
    alts = [{"room_code": code, "reason": reason} for _, _, code, reason in alternatives[:5]]

    ok_all = all(c["ok"] for c in checks)
    summary = (
        f"{s.course_code} {s.course_name} ({s.index + 1}. oturum) için {room.code} seçildi: "
        f"{s.students} öğrenci, {room.capacity} kişilik {dative(room.code)} sığıyor"
        + (", gerekli ekipman çalışır durumda" if s.equipment_type else "")
        + (", bu saatte gürültü etkisi yok ve hoca uygun." if ok_all else ". Bazı kontroller uyarı veriyor.")
    )
    return {
        "assignment_id": a.id,
        "course_code": s.course_code,
        "course_name": s.course_name,
        "room_code": room.code,
        "when": when(a.day, a.start_slot, s.duration),
        "summary": summary,
        "checks": checks,
        "alternatives": alts,
    }
