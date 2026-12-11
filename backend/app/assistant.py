"""AI asistan (şartname bölüm 14).

Asistan yalnızca aşağıdaki veri araçlarının çıktısına dayanır, veri uydurmaz:
  find_free_rooms, best_slot_for_noisy_work, get_course_changes, equipment_issues
Gemini modunda function calling, kural tabanlı modda niyet tespiti + şablon cevap.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Optional

from sqlmodel import Session, select

from .classifier import gemini_client, gemini_model, normalize, run_with_timeout
from .models import ChangeLog, Course, MaintenanceTask, Room
from .noise import BuildingIndex, affected_rooms, blocked_matrix
from .services import equipment_issues as _equipment_issues
from .services import schedule_rows
from .time_grid import NUM_DAYS, NUM_SLOTS, covered_slots, day_name, locative, slot_start, time_range

log = logging.getLogger("sessizsinif.assistant")


# ---------------------------------------------------------------------------
# Araçlar
# ---------------------------------------------------------------------------
def find_free_rooms(session: Session, day: int, slot: int, min_capacity: int = 0) -> dict:
    """Belirli gün/dilimde boş, aktif, gürültüden etkilenmeyen odalar."""
    if not (0 <= day < NUM_DAYS and 0 <= slot < NUM_SLOTS):
        return {"error": "Geçersiz gün veya saat (Pzt–Cum, 09:00–16:00)."}
    index = BuildingIndex.from_db(session)
    tasks = [t for t in session.exec(select(MaintenanceTask)).all() if t.status != "DONE"]
    blocked = blocked_matrix(tasks, index)
    busy = {r["room_id"] for r in schedule_rows(session) if r["day"] == day and slot in covered_slots(r["start_slot"], r["duration"])}
    rooms = []
    for r in sorted(session.exec(select(Room)).all(), key=lambda r: r.code):
        if not r.is_active or r.id in busy or (r.id, day, slot) in blocked or r.capacity < min_capacity:
            continue
        rooms.append({"code": r.code, "name": r.name, "capacity": r.capacity, "room_type": r.room_type, "floor": r.floor})
    return {"day": day_name(day), "time": slot_start(slot), "min_capacity": min_capacity, "rooms": rooms}


def best_slot_for_noisy_work(session: Session, room_code: Optional[str] = None, duration: int = 2, day: Optional[int] = None) -> dict:
    """Gürültülü (yüksek gürültü) bir iş için en az dersi etkileyen zamanlar.

    room_code verilirse o odanın HIGH gürültü etki alanı; verilmezse tüm bina dikkate alınır.
    """
    duration = max(1, min(NUM_SLOTS, int(duration or 2)))
    index = BuildingIndex.from_db(session)
    scope_label = "tüm bina (B Blok)"
    if room_code:
        room = session.exec(select(Room).where(Room.code == room_code.upper())).first()
        if room is None:
            return {"error": f"{room_code} odası bulunamadı."}
        temp = MaintenanceTask(title="Gürültülü iş", location_type="ROOM", room_id=room.id, noise_level="HIGH", duration=duration)
        scope = set(affected_rooms(temp, index))
        scope_label = f"{room.code} ve komşuları ({', '.join(sorted(index.code(r) for r in scope))})"
    else:
        scope = set(index.rooms)
    rows = [r for r in schedule_rows(session) if r["room_id"] in scope]
    days = [day] if day is not None and 0 <= day < NUM_DAYS else list(range(NUM_DAYS))
    options = []
    for d in days:
        for t in range(0, NUM_SLOTS - duration + 1):
            window = set(covered_slots(t, duration))
            hit = [r for r in rows if r["day"] == d and window & set(covered_slots(r["start_slot"], r["duration"]))]
            options.append({"day": day_name(d), "day_index": d, "time": time_range(t, duration), "affected_lessons": len(hit), "lessons": sorted({h["course_code"] for h in hit})})
    options.sort(key=lambda o: (o["affected_lessons"], o["day_index"], o["time"]))
    return {"scope": scope_label, "duration": duration, "best": options[:3]}


def get_course_changes(session: Session, course_code: str) -> dict:
    """Bir dersin güncel atamaları ve değişiklik geçmişindeki taşımaları."""
    code = course_code.upper()
    course = session.exec(select(Course).where(Course.code == code)).first()
    if course is None:
        return {"error": f"{code} dersi bulunamadı."}
    current = [{"room": r["room_code"], "when": r["when"]} for r in schedule_rows(session) if r["course_id"] == course.id]
    history = []
    for log_ in session.exec(select(ChangeLog).order_by(ChangeLog.plan_version.desc())).all():
        for ch in log_.changes or []:
            if ch.get("course_code") == code and log_.mode == "REPLAN":
                history.append(
                    {
                        "plan_version": log_.plan_version,
                        "trigger": log_.trigger,
                        "from": f"{ch['old_room']}, {ch['old_when']}",
                        "to": f"{ch['new_room']}, {ch['new_when']}",
                        "explanation": ch.get("explanation", ""),
                    }
                )
    return {"course": f"{course.code} {course.name}", "current": current, "changes": history}


def equipment_issues(session: Session) -> dict:
    """Arızalı ekipmanı olan laboratuvarlar."""
    return {"issues": _equipment_issues(session)}


# ---------------------------------------------------------------------------
# Kural tabanlı mod
# ---------------------------------------------------------------------------
_DAY_PATTERNS = [(0, r"\bpazartesi|\bpzt"), (1, r"\bsali\b|\bsali(ya|da|nin|ni)"), (2, r"\bcarsamba|\bcar\b"), (3, r"\bpersembe|\bper\b"), (4, r"\bcuma")]


def _parse_day(text: str) -> Optional[int]:
    for d, pat in _DAY_PATTERNS:
        if re.search(pat, text):
            return d
    return None


def _parse_slot(text: str) -> Optional[int]:
    m = re.search(r"\b(\d{1,2})[:.](\d{2})\b", text) or re.search(r"\bsaat\s*(\d{1,2})\b", text)
    if not m:
        return None
    hour = int(m.group(1))
    slot = hour - 9
    return slot if 0 <= slot < NUM_SLOTS else None


def _parse_capacity(text: str) -> int:
    m = re.search(r"(\d{2,3})\s*\+", text) or re.search(r"(\d{2,3})\s*(kisilik|kisi|ogrenci|kapasite)", text)
    return int(m.group(1)) if m else 0


def _rules_answer(session: Session, message: str) -> tuple[str, list]:
    text = normalize(message)
    raw_upper = message.upper()
    course = re.search(r"\b([A-Z]{3}\d{3})\b", raw_upper)
    room = re.search(r"\b(B\d{3})\b", raw_upper)
    day = _parse_day(text)
    slot = _parse_slot(text)
    tools: list = []

    noisy = re.search(r"matkap|gurultu|kirma|kirici|hilti|tadilat|delme|asfalt", text)
    if noisy and re.search(r"saat|zaman|ne zaman|uygun|en iyi", text):
        dur = 2
        m = re.search(r"(\d)\s*saat", text)
        if m:
            dur = int(m.group(1))
        res = best_slot_for_noisy_work(session, room.group(1) if room else None, dur, day)
        tools.append({"tool": "best_slot_for_noisy_work", "result": res})
        if "error" in res:
            return res["error"], tools
        best = res["best"]
        lines = [f"Kapsam: {res['scope']}, {res['duration']} saatlik gürültülü iş."]
        for i, o in enumerate(best, 1):
            les = f" ({', '.join(o['lessons'])})" if o["lessons"] else ""
            lines.append(f"{i}. {o['day']} {o['time']} — etkilenen ders: {o['affected_lessons']}{les}")
        top = best[0]
        head = (
            f"En uygun zaman {top['day']} {top['time']}: bu aralıkta hiç ders etkilenmiyor."
            if top["affected_lessons"] == 0
            else f"En uygun zaman {top['day']} {top['time']}; bu aralıkta {top['affected_lessons']} ders etkileniyor."
        )
        return head + "\n" + "\n".join(lines), tools

    if course and re.search(r"neden|nicin|tasin|degis|nerede|hangi", text):
        res = get_course_changes(session, course.group(1))
        tools.append({"tool": "get_course_changes", "result": res})
        if "error" in res:
            return res["error"], tools
        cur = "; ".join(f"{c['room']} ({c['when']})" for c in res["current"])
        if not res["changes"]:
            return f"{res['course']} dersi henüz taşınmadı. Güncel program: {cur}.", tools
        lines = [f"{res['course']} için kayıtlı taşımalar:"]
        for h in res["changes"][:5]:
            lines.append(f"• v{h['plan_version']} — {h['from']} → {h['to']}. {h['explanation']}")
        lines.append(f"Güncel program: {cur}.")
        return "\n".join(lines), tools

    if re.search(r"ekipman|bozuk|ariza|calismayan|bilgisayar|laboratuvar|\blab", text):
        res = equipment_issues(session)
        tools.append({"tool": "equipment_issues", "result": res})
        issues = res["issues"]
        if not issues:
            return "Şu an hiçbir odada arızalı ekipman kaydı yok; tüm laboratuvarlar tam kapasite çalışıyor. ✅", tools
        lines = ["Ekipman sorunu olan odalar:"]
        for i in issues:
            state = "⚠️ atanmış derse yetmiyor" if i["insufficient"] else "derslere yetiyor"
            cs = ", ".join(f"{c['course_code']} ({c['students']} öğr.)" for c in i["courses"]) or "atanmış ders yok"
            lines.append(f"• {i['room_code']} {i['room_name']}: {i['working_count']}/{i['total_count']} çalışıyor — {state}; dersler: {cs}")
        return "\n".join(lines), tools

    if re.search(r"\bbos\b|bos olan|musait|uygun sinif|bos sinif|bos oda", text):
        if day is None or slot is None:
            return "Boş sınıfları bulabilmem için gün ve saat belirtin. Örnek: \"Salı 10:00'da boş olan 40+ kişilik sınıflar hangileri?\"", tools
        cap = _parse_capacity(text)
        res = find_free_rooms(session, day, slot, cap)
        tools.append({"tool": "find_free_rooms", "result": res})
        if "error" in res:
            return res["error"], tools
        if not res["rooms"]:
            return f"{res['day']} {res['time']} için {cap}+ kişilik boş sınıf bulunamadı.", tools
        lst = ", ".join(f"{r['code']} ({r['capacity']} kişi)" for r in res["rooms"])
        extra = f" {cap}+ kişilik" if cap else ""
        return f"{res['day']} {locative(res['time'])} boş olan{extra} sınıflar: {lst}.", tools

    return (
        "Şu konularda yardımcı olabilirim:\n"
        "• Gürültülü iş için en uygun saat (ör. \"Perşembe B205'te matkap için en uygun saat?\")\n"
        "• Bir dersin neden taşındığı (ör. \"BIL102 dersi neden taşındı?\")\n"
        "• Ekipman sorunları (ör. \"Hangi laboratuvarlarda ekipman sorunu var?\")\n"
        "• Boş sınıflar (ör. \"Salı 10:00'da boş olan 40+ kişilik sınıflar hangileri?\")"
    ), tools


# ---------------------------------------------------------------------------
# Gemini modu (function calling)
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = (
    "Sen SessizSınıf kampüs planlama asistanısın. Mühendislik Fakültesi B Blok'taki ders programı, "
    "tadilatlar ve ekipman hakkında Türkçe, kısa ve net cevap ver. Günler: 0=Pazartesi, 1=Salı, 2=Çarşamba, "
    "3=Perşembe, 4=Cuma. Saat dilimleri: slot 0=09:00, 1=10:00, ..., 7=16:00. Her zaman araçları kullan ve "
    "YALNIZCA araç çıktılarındaki bilgilere dayan; veri uydurma. Araçta olmayan bir bilgi sorulursa bilmediğini söyle."
)


def _gemini_answer(session: Session, message: str) -> tuple[str, list]:
    client = gemini_client()
    if client is None:
        raise RuntimeError("Gemini yok")
    from google.genai import types

    calls: list = []

    def find_free_rooms_tool(day: int, slot: int, min_capacity: int = 0) -> dict:
        """Belirli bir gün (0-4) ve saat dilimi (0-7) için boş, gürültüden etkilenmeyen odaları listeler."""
        res = find_free_rooms(session, day, slot, min_capacity)
        calls.append({"tool": "find_free_rooms", "result": res})
        return res

    def best_slot_for_noisy_work_tool(room_code: str = "", duration: int = 2, day: int = -1) -> dict:
        """Gürültülü bir iş için en az dersi etkileyen zamanları bulur. room_code boşsa tüm bina; day=-1 ise tüm hafta."""
        res = best_slot_for_noisy_work(session, room_code or None, duration, None if day < 0 else day)
        calls.append({"tool": "best_slot_for_noisy_work", "result": res})
        return res

    def get_course_changes_tool(course_code: str) -> dict:
        """Bir dersin (ör. BIL102) güncel yerini ve neden taşındığını döner."""
        res = get_course_changes(session, course_code)
        calls.append({"tool": "get_course_changes", "result": res})
        return res

    def equipment_issues_tool() -> dict:
        """Arızalı ekipmanı olan laboratuvarları ve derslere yetip yetmediğini döner."""
        res = equipment_issues(session)
        calls.append({"tool": "equipment_issues", "result": res})
        return res

    def call():
        return client.models.generate_content(
            model=gemini_model(),
            contents=message,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                tools=[find_free_rooms_tool, best_slot_for_noisy_work_tool, get_course_changes_tool, equipment_issues_tool],
                temperature=0.2,
            ),
        )

    resp = run_with_timeout(call, timeout=15)
    text = (resp.text or "").strip()
    if not text:
        raise RuntimeError("Boş Gemini cevabı")
    if not calls:
        # Araç kullanmadan veri içeren bir cevap üretmesin: kural tabanlı cevaba dön.
        raise RuntimeError("Gemini araç kullanmadı")
    return text, calls


def chat(session: Session, message: str) -> dict:
    message = (message or "").strip()
    if not message:
        return {"answer": "Lütfen bir soru yazın.", "source": "RULES", "tools": []}
    if gemini_client() is not None:
        try:
            answer, tools = _gemini_answer(session, message)
            return {"answer": answer, "source": "GEMINI", "tools": _compact(tools)}
        except Exception as exc:
            log.warning("Gemini asistanı başarısız, kural tabanlı moda geçildi: %s", exc)
    answer, tools = _rules_answer(session, message)
    return {"answer": answer, "source": "RULES", "tools": _compact(tools)}


def _compact(tools: list) -> list:
    return [{"tool": t["tool"], "result": json.loads(json.dumps(t["result"], default=str))} for t in tools]

