"""Optimizasyon motoru — OR-Tools CP-SAT (şartname bölüm 8).

İki mod:
  solve_full()  : kilitsiz tüm oturumları sıfırdan yerleştirir.
  replan()      : önceki plana göre EN AZ DEĞİŞİKLİKLE yeniden planlar.

Karar değişkenleri:
  x[s, r, d, t] : oturum s, oda r'de, d gününde, t diliminde başlar
  y[m, d, t]    : esnek tadilat m, d gününde, t diliminde başlar
"""
from __future__ import annotations

import logging
import os
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Optional

from ortools.sat.python import cp_model
from sqlmodel import Session, select

from .models import (
    AppState,
    Assignment,
    ChangeLog,
    Course,
    CourseSession,
    Equipment,
    Instructor,
    MaintenanceTask,
    Room,
)
from .noise import NoiseReason, BuildingIndex, affected_rooms, blocked_matrix
from .time_grid import LATE_START_SLOT, NUM_DAYS, NUM_SLOTS, covered_slots, when

log = logging.getLogger("sessizsinif.solver")

# Amaç fonksiyonu ağırlıkları
W_WASTE = 1  # boş koltuk başına
W_LATE = 20  # 15:00 ve sonrası başlangıç
W_INSTR_DAY = 15  # hocanın bir günde 2'den fazla oturumu (fazla oturum başına)
W_ROOM_CHANGE = 1000
W_TIME_CHANGE = 3000
W_FLOOR_CHANGE = 100

EQUIPMENT_LABEL = {"PC": "bilgisayar", "DENEY_SETI": "deney seti", "PROJEKTOR": "projektör"}
ROOM_TYPE_LABEL = {
    "CLASSROOM": "derslik",
    "AMPHI": "amfi",
    "LAB_COMPUTER": "bilgisayar laboratuvarı",
    "LAB_ELECTRONICS": "elektronik laboratuvarı",
}

Placement = tuple[int, int, int]  # (room_id, day, start_slot)


def time_limit() -> float:
    try:
        return float(os.getenv("SOLVER_TIME_LIMIT", "10"))
    except ValueError:
        return 10.0


# ---------------------------------------------------------------------------
# Problem verisi
# ---------------------------------------------------------------------------
@dataclass
class SessionInfo:
    id: int
    index: int
    duration: int
    course_id: int
    course_code: str
    course_name: str
    instructor_id: int
    instructor_name: str
    students: int
    room_type: str
    equipment_type: Optional[str]
    students_per_equipment: int

    @property
    def label(self) -> str:
        return f"{self.course_code} ({self.index + 1}. oturum)"


@dataclass
class Problem:
    rooms: dict[int, Room]
    index: BuildingIndex
    sessions: list[SessionInfo]
    working: dict[tuple[int, str], int]
    total: dict[tuple[int, str], int]
    tasks: list[MaintenanceTask]
    assignments: dict[int, Assignment]
    fixed_blocked: dict[tuple[int, int, int], list[NoiseReason]] = field(default_factory=dict)
    flex_tasks: list[MaintenanceTask] = field(default_factory=list)
    flex_affected: dict[int, dict[int, NoiseReason]] = field(default_factory=dict)

    @property
    def session_by_id(self) -> dict[int, SessionInfo]:
        return {s.id: s for s in self.sessions}

    def room_code(self, rid: int) -> str:
        return self.rooms[rid].code if rid in self.rooms else "?"


def load_problem(session: Session) -> Problem:
    rooms = {r.id: r for r in session.exec(select(Room)).all()}
    courses = {c.id: c for c in session.exec(select(Course)).all()}
    instructors = {i.id: i for i in session.exec(select(Instructor)).all()}
    infos: list[SessionInfo] = []
    for cs in session.exec(select(CourseSession).order_by(CourseSession.id)).all():
        c = courses[cs.course_id]
        infos.append(
            SessionInfo(
                id=cs.id,
                index=cs.session_index,
                duration=cs.duration,
                course_id=c.id,
                course_code=c.code,
                course_name=c.name,
                instructor_id=c.instructor_id,
                instructor_name=instructors[c.instructor_id].name,
                students=c.student_count,
                room_type=c.required_room_type,
                equipment_type=c.required_equipment_type,
                students_per_equipment=c.students_per_equipment,
            )
        )
    working: dict[tuple[int, str], int] = defaultdict(int)
    total: dict[tuple[int, str], int] = defaultdict(int)
    for e in session.exec(select(Equipment)).all():
        working[(e.room_id, e.equipment_type)] += e.working_count
        total[(e.room_id, e.equipment_type)] += e.total_count
    tasks = [t for t in session.exec(select(MaintenanceTask)).all() if t.status != "DONE"]
    index = BuildingIndex.from_db(session)
    assignments = {a.session_id: a for a in session.exec(select(Assignment)).all()}
    fixed = [t for t in tasks if t.scheduling_mode == "FIXED"]
    flex = [t for t in tasks if t.scheduling_mode == "FLEXIBLE"]
    return Problem(
        rooms=rooms,
        index=index,
        sessions=infos,
        working=working,
        total=total,
        tasks=tasks,
        assignments=assignments,
        fixed_blocked=blocked_matrix(fixed, index),
        flex_tasks=flex,
        flex_affected={t.id: affected_rooms(t, index) for t in flex},
    )


def eligibility_problem(s: SessionInfo, room: Room, problem: Problem) -> Optional[str]:
    """Oda bu oturum için (zamandan bağımsız) uygun değilse Türkçe sebep döner."""
    if not room.is_active:
        return "Sınıf kapalı"
    if s.room_type == "CLASSROOM":
        if room.room_type not in ("CLASSROOM", "AMPHI"):
            return f"Tür uyumsuz: {ROOM_TYPE_LABEL[room.room_type]} (derslik/amfi gerekli)"
    elif room.room_type != s.room_type:
        return f"Tür uyumsuz: {ROOM_TYPE_LABEL[room.room_type]} ({ROOM_TYPE_LABEL[s.room_type]} gerekli)"
    if room.capacity < s.students:
        return f"Kapasite yetersiz ({room.capacity} < {s.students})"
    if s.equipment_type:
        w = problem.working.get((room.id, s.equipment_type), 0)
        if w * s.students_per_equipment < s.students:
            unit = "PC" if s.equipment_type == "PC" else EQUIPMENT_LABEL[s.equipment_type]
            need = -(-s.students // s.students_per_equipment)
            return f"Çalışan ekipman yetersiz: {w} {unit} < {need} gerekli ({s.students} öğrenci)"
    return None


def noise_conflicts(problem: Problem, room_id: int, day: int, start: int, duration: int) -> list[NoiseReason]:
    out: list[NoiseReason] = []
    for u in covered_slots(start, duration):
        out.extend(problem.fixed_blocked.get((room_id, day, u), []))
    return out


# ---------------------------------------------------------------------------
# CP-SAT modeli
# ---------------------------------------------------------------------------
@dataclass
class Outcome:
    status: str
    placements: dict[int, Placement] = field(default_factory=dict)
    flex: dict[int, tuple[int, int]] = field(default_factory=dict)
    lock_conflicts: list[str] = field(default_factory=list)
    tolerated: set[int] = field(default_factory=set)
    objective: Optional[float] = None
    wall_time: float = 0.0


def _force_infeasible(model: cp_model.CpModel) -> None:
    b = model.NewBoolVar("impossible")
    model.Add(b == 1)
    model.Add(b == 0)


def _build_and_solve(
    problem: Problem,
    previous: Optional[dict[int, Placement]],
    include_flex: bool = True,
    limit: Optional[float] = None,
) -> Outcome:
    model = cp_model.CpModel()
    x: dict[int, list[tuple[Placement, Any]]] = defaultdict(list)
    room_cover: dict[tuple[int, int, int], list] = defaultdict(list)
    instr_cover: dict[tuple[int, int, int], list] = defaultdict(list)
    course_day: dict[tuple[int, int], list] = defaultdict(list)
    instr_day: dict[tuple[int, int], list] = defaultdict(list)
    objective: list = []
    lock_conflicts: list[str] = []
    tolerated: set[int] = set()

    def register(s: SessionInfo, p: Placement, var) -> None:
        r, d, t = p
        x[s.id].append((p, var))
        for u in covered_slots(t, s.duration):
            room_cover[(r, d, u)].append(var)
            instr_cover[(s.instructor_id, d, u)].append(var)
        course_day[(s.course_id, d)].append(var)
        instr_day[(s.instructor_id, d)].append(var)

    def placement_cost(s: SessionInfo, p: Placement) -> int:
        r, d, t = p
        room = problem.rooms[r]
        cost = W_WASTE * max(0, room.capacity - s.students)
        if t >= LATE_START_SLOT:
            cost += W_LATE
        if previous and s.id in previous:
            pr, pd, pt = previous[s.id]
            if r != pr:
                cost += W_ROOM_CHANGE
            if (d, t) != (pd, pt):
                cost += W_TIME_CHANGE
            if pr in problem.rooms and problem.rooms[pr].floor != room.floor:
                cost += W_FLOOR_CHANGE
        return cost

    for s in problem.sessions:
        a = problem.assignments.get(s.id)
        if a is not None and a.locked:
            # 11. Kilitli atama olduğu gibi korunur. Yeni bir kısıtı ihlal ediyorsa
            # kilit kaldırılmaz; açık bir çakışma uyarısı üretilir.
            p = (a.room_id, a.day, a.start_slot)
            var = model.NewBoolVar(f"x_lock_{s.id}")
            model.Add(var == 1)
            register(s, p, var)
            issues = []
            room = problem.rooms.get(a.room_id)
            if room is not None:
                why = eligibility_problem(s, room, problem)
                if why:
                    issues.append(why)
            nz = noise_conflicts(problem, a.room_id, a.day, a.start_slot, s.duration)
            if nz:
                issues.append(nz[0].text)
            if issues:
                tolerated.add(s.id)
                lock_conflicts.append(
                    f"Kilitli {s.label} ({problem.room_code(a.room_id)}, {when(a.day, a.start_slot, s.duration)}) "
                    f"yeni bir kısıtı ihlal ediyor: {'; '.join(issues)}. Kilit kaldırılmadı — lütfen kontrol edin."
                )
            continue
        for room in problem.rooms.values():
            if eligibility_problem(s, room, problem):
                continue
            for d in range(NUM_DAYS):
                for t in range(0, NUM_SLOTS - s.duration + 1):
                    if any((room.id, d, u) in problem.fixed_blocked for u in covered_slots(t, s.duration)):
                        continue  # 8. sabit tadilatın etkilediği hücre
                    p = (room.id, d, t)
                    var = model.NewBoolVar(f"x_{s.id}_{room.id}_{d}_{t}")
                    register(s, p, var)
                    c = placement_cost(s, p)
                    if c:
                        objective.append(c * var)

    # 1. Her oturum tam olarak bir kez yerleşir.
    for s in problem.sessions:
        if x[s.id]:
            model.AddExactlyOne([v for _, v in x[s.id]])
        else:
            _force_infeasible(model)  # bu oturum için hiç aday yok
    # 2. Oda çakışması yok.
    for vars_ in room_cover.values():
        if len(vars_) > 1:
            model.AddAtMostOne(vars_)
    # 3. Hoca çakışması yok.
    for vars_ in instr_cover.values():
        if len(vars_) > 1:
            model.AddAtMostOne(vars_)
    # 4. Aynı dersin oturumları farklı günlerde.
    for vars_ in course_day.values():
        if len(vars_) > 1:
            model.AddAtMostOne(vars_)
    # Hocanın gününe 2'den fazla oturum yığılmasın (yumuşak).
    for key, vars_ in instr_day.items():
        if len(vars_) > 2:
            excess = model.NewIntVar(0, len(vars_), f"excess_{key[0]}_{key[1]}")
            model.Add(excess >= sum(vars_) - 2)
            objective.append(W_INSTR_DAY * excess)

    # 9. Esnek tadilat kuplajı.
    y: dict[int, list[tuple[tuple[int, int], Any]]] = {}
    if include_flex:
        for m in problem.flex_tasks:
            days = [d for d in (m.window_days or list(range(NUM_DAYS))) if 0 <= d < NUM_DAYS]
            y[m.id] = []
            cover_y: dict[tuple[int, int], list] = defaultdict(list)
            for d in days:
                for t in range(0, NUM_SLOTS - m.duration + 1):
                    var = model.NewBoolVar(f"y_{m.id}_{d}_{t}")
                    y[m.id].append(((d, t), var))
                    for u in covered_slots(t, m.duration):
                        cover_y[(d, u)].append(var)
                    # Küçük eşitlik bozucu: eşdeğer zamanlar arasında haftanın başını tercih et.
                    objective.append((d * NUM_SLOTS + t) * var)
            if not y[m.id]:
                _force_infeasible(model)  # yerleştirilebilecek pencere yok
                continue
            model.AddExactlyOne([v for _, v in y[m.id]])
            for rid in problem.flex_affected.get(m.id, {}):
                for (d, u), ys in cover_y.items():
                    xs = room_cover.get((rid, d, u), [])
                    if xs:
                        model.AddAtMostOne(xs + ys)

    # Önceki planı ipucu olarak ver (yeniden planlamayı hızlandırır).
    if previous:
        for s in problem.sessions:
            if s.id in previous:
                for p, v in x[s.id]:
                    model.AddHint(v, 1 if p == previous[s.id] else 0)

    if objective:
        model.Minimize(sum(objective))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = limit if limit is not None else time_limit()
    solver.parameters.num_workers = 8
    t0 = time.perf_counter()
    status = solver.Solve(model)
    elapsed = time.perf_counter() - t0
    name = solver.StatusName(status)
    out = Outcome(status=name, lock_conflicts=lock_conflicts, tolerated=tolerated, wall_time=elapsed)
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        out.objective = solver.ObjectiveValue() if objective else 0
        for s in problem.sessions:
            for p, v in x[s.id]:
                if solver.Value(v):
                    out.placements[s.id] = p
                    break
        for mid, opts in y.items():
            for dt, v in opts:
                if solver.Value(v):
                    out.flex[mid] = dt
                    break
    return out


# ---------------------------------------------------------------------------
# Teşhis (çözüm yoksa)
# ---------------------------------------------------------------------------
def diagnose(problem: Problem, outcome: Optional[Outcome] = None) -> dict:
    """Çözüm bulunamadığında her oturum için uygun olmayan odaları ve sebeplerini çıkarır."""
    locked_cover: dict[tuple[int, int, int], str] = {}
    sinfo = problem.session_by_id
    for sid, a in problem.assignments.items():
        if a.locked and sid in sinfo:
            for u in covered_slots(a.start_slot, sinfo[sid].duration):
                locked_cover[(a.room_id, a.day, u)] = sinfo[sid].course_code

    items = []
    for s in problem.sessions:
        a = problem.assignments.get(s.id)
        if a is not None and a.locked:
            continue
        options = 0
        room_rows = []
        for room in sorted(problem.rooms.values(), key=lambda r: r.code):
            why = eligibility_problem(s, room, problem)
            if why:
                room_rows.append({"room_code": room.code, "reason": why, "category": _category(why)})
                continue
            noise_blocked = 0
            busy = 0
            free = 0
            for d in range(NUM_DAYS):
                for t in range(0, NUM_SLOTS - s.duration + 1):
                    cells = [(room.id, d, u) for u in covered_slots(t, s.duration)]
                    if any(c in problem.fixed_blocked for c in cells):
                        noise_blocked += 1
                    elif any(c in locked_cover for c in cells):
                        busy += 1
                    else:
                        free += 1
            options += free
            if free == 0:
                reason = "Tüm hafta uygun zaman yok: "
                parts = []
                if noise_blocked:
                    parts.append(f"{noise_blocked} başlangıç gürültü etkisinde")
                if busy:
                    parts.append(f"{busy} başlangıçta oda dolu (kilitli ders)")
                room_rows.append({"room_code": room.code, "reason": reason + ", ".join(parts), "category": "NOISE" if noise_blocked else "BUSY"})
            elif noise_blocked or busy:
                room_rows.append(
                    {
                        "room_code": room.code,
                        "reason": f"Uygun ({free} seçenek); {noise_blocked} başlangıç gürültü etkisinde, {busy} başlangıçta oda dolu",
                        "category": "PARTIAL",
                    }
                )
        items.append(
            {
                "session_id": s.id,
                "course_code": s.course_code,
                "course_name": s.course_name,
                "label": s.label,
                "students": s.students,
                "options": options,
                "rooms": room_rows,
            }
        )
    items.sort(key=lambda i: (i["options"], i["course_code"]))
    zero = [i for i in items if i["options"] == 0]

    flex_issue = None
    if problem.flex_tasks:
        # Esnek işler olmadan çözüm var mı? Varsa sorun esnek tadilatın yerleştirilmesidir.
        probe = _build_and_solve(problem, None, include_flex=False, limit=5)
        if probe.status in ("OPTIMAL", "FEASIBLE"):
            names = ", ".join(f"'{m.title}'" for m in problem.flex_tasks)
            flex_issue = (
                f"Esnek tadilat ({names}) için, etkilediği odalarda ders olmayan bir zaman penceresi bulunamadı. "
                "İzin verilen günleri genişletmeyi veya süreyi kısaltmayı deneyin."
            )

    if zero:
        names = ", ".join(i["label"] for i in zero)
        message = f"{names} için hiçbir uygun oda/zaman kalmadı."
    elif flex_issue:
        message = flex_issue
    else:
        message = (
            "Her oturumun tek başına seçeneği var, ancak tüm kısıtlar birlikte sağlanamıyor "
            "(oda/hoca çakışmaları ve aynı dersin oturumlarının farklı günlerde olması)."
        )
    return {
        "message": message,
        "most_constrained": items[:5],
        "zero_option_sessions": [i["label"] for i in zero],
        "flexible_issue": flex_issue,
        "lock_conflicts": outcome.lock_conflicts if outcome else [],
    }


def _category(reason: str) -> str:
    if reason.startswith("Kapasite"):
        return "CAPACITY"
    if reason.startswith("Tür"):
        return "TYPE"
    if reason.startswith("Çalışan ekipman"):
        return "EQUIPMENT"
    if reason.startswith("Sınıf kapalı"):
        return "CLOSED"
    return "OTHER"


# ---------------------------------------------------------------------------
# Çözümü kaydetme ve diff
# ---------------------------------------------------------------------------
def _state(session: Session) -> AppState:
    st = session.get(AppState, 1)
    if st is None:
        st = AppState(id=1, plan_version=0)
        session.add(st)
        session.flush()
    return st


def current_version(session: Session) -> int:
    st = session.get(AppState, 1)
    return st.plan_version if st else 0


def _run(session: Session, mode: str, trigger: str, notify: bool) -> dict:
    from . import explain, notifications
    from .validator import validate

    problem = load_problem(session)
    previous = {sid: (a.room_id, a.day, a.start_slot) for sid, a in problem.assignments.items()}
    outcome = _build_and_solve(problem, previous if mode == "REPLAN" else None)
    state = _state(session)

    base = {
        "mode": mode,
        "trigger": trigger,
        "status": outcome.status,
        "solve_time": round(outcome.wall_time, 2),
        "lock_conflicts": outcome.lock_conflicts,
    }

    if outcome.status not in ("OPTIMAL", "FEASIBLE"):
        diag = diagnose(problem, outcome)
        state.last_status = "INFEASIBLE"
        state.last_message = diag["message"]
        session.add(state)
        session.commit()
        return {
            **base,
            "ok": False,
            "plan_version": state.plan_version,
            "message": "Çözüm bulunamadı — mevcut plan korundu. " + diag["message"],
            "diagnosis": diag,
            "changes": [],
            "flexible": [],
            "notifications": [],
            "validation": [],
        }

    violations = validate(session, outcome.placements, outcome.flex, outcome.tolerated)
    if violations:
        log.error("Doğrulayıcı ihlal buldu: %s", violations)
        session.rollback()
        return {
            **base,
            "ok": False,
            "status": "VALIDATION_FAILED",
            "plan_version": current_version(session),
            "message": "Çözüm bağımsız doğrulamadan geçemedi; mevcut plan korundu.",
            "diagnosis": {"message": "; ".join(violations[:10]), "most_constrained": [], "zero_option_sessions": [], "flexible_issue": None, "lock_conflicts": []},
            "changes": [],
            "flexible": [],
            "notifications": [],
            "validation": violations,
        }

    new_version = state.plan_version + 1
    sinfo = problem.session_by_id
    changes: list[dict] = []
    for s in problem.sessions:
        new = outcome.placements[s.id]
        old = previous.get(s.id)
        a = problem.assignments.get(s.id)
        if a is None:
            a = Assignment(session_id=s.id, room_id=new[0], day=new[1], start_slot=new[2])
        if old is not None and old != new:
            changes.append(explain.build_change(problem, s, old, new, outcome.flex))
        a.room_id, a.day, a.start_slot = new
        a.plan_version = new_version
        session.add(a)

    flex_out = []
    for m in problem.flex_tasks:
        d, t = outcome.flex[m.id]
        moved = (m.scheduled_day, m.scheduled_start_slot) != (d, t)
        m.scheduled_day, m.scheduled_start_slot = d, t
        session.add(m)
        flex_out.append(
            {
                "task_id": m.id,
                "title": m.title,
                "day": d,
                "start_slot": t,
                "duration": m.duration,
                "when": when(d, t, m.duration),
                "affected_rooms": sorted(problem.room_code(r) for r in problem.flex_affected.get(m.id, {})),
                "newly_scheduled": moved,
            }
        )

    if mode == "FULL":
        summary = f"Program sıfırdan oluşturuldu: {len(problem.sessions)} oturum yerleşti, {len(changes)} oturumun yeri değişti."
    elif changes:
        rc = sum(1 for c in changes if c["room_changed"] and not c["time_changed"])
        summary = f"{len(changes)} oturum taşındı ({rc} tanesi aynı saatte başka sınıfa)."
    else:
        summary = "Hiçbir ders taşınmadı."
    for f in flex_out:
        summary += f" '{f['title']}' {f['when']} için planlandı."

    state.plan_version = new_version
    state.last_status = outcome.status
    state.last_message = summary
    session.add(state)
    session.add(ChangeLog(plan_version=new_version, trigger=trigger, mode=mode, changes=changes, summary=summary))
    session.flush()

    created = []
    if notify:
        created = notifications.for_changes(session, problem, changes)
        created += notifications.for_flexible(session, [f for f in flex_out if f["newly_scheduled"]])
        if outcome.lock_conflicts:
            created += notifications.for_lock_conflicts(session, outcome.lock_conflicts)
    session.commit()

    return {
        **base,
        "ok": True,
        "plan_version": new_version,
        "message": summary,
        "diagnosis": None,
        "changes": changes,
        "flexible": flex_out,
        "notifications": [notifications.to_dict(n) for n in created],
        "validation": [],
        "objective": outcome.objective,
    }


def solve_full(session: Session, trigger: str = "Program sıfırdan oluşturuldu") -> dict:
    """Kilitsiz tüm atamaları sıfırdan üretir. Her çözüm plan_version'ı 1 artırır."""
    return _run(session, "FULL", trigger, notify=False)


def replan(session: Session, trigger_description: str) -> dict:
    """Önceki plana göre en az değişiklikle yeniden planlar; ChangeLog ve bildirim üretir."""
    return _run(session, "REPLAN", trigger_description, notify=True)
