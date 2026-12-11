import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Clock, Construction, Cpu, Lock, Users, X } from "lucide-react";
import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { BuildingPlan } from "../components/BuildingPlan";
import { Badge, Card, ErrorCard, NoiseBadge, PageHeader, Skeleton, Spinner } from "../components/ui";
import { DAYS, DAYS_SHORT, EQUIPMENT_LABEL, ROOM_TYPE_LABEL, STATUS_STYLE, rangeLabel, slotLabel } from "../lib/constants";
import type { GridRoom } from "../types";

function clampInt(v: string | null, min: number, max: number, def: number) {
  const n = v === null ? NaN : parseInt(v, 10);
  return Number.isFinite(n) && n >= min && n <= max ? n : def;
}

export default function FloorPlanPage() {
  const [params, setParams] = useSearchParams();
  const day = clampInt(params.get("day"), 0, 4, 0);
  const slot = clampInt(params.get("slot"), 0, 7, 1);
  const [hover, setHover] = useState<{ id: number; x: number; y: number } | null>(null);
  const [selected, setSelected] = useState<number | null>(null);

  const setTime = (d: number, s: number) => setParams({ day: String(d), slot: String(s) }, { replace: true });

  const grid = useQuery({ queryKey: ["grid", day, slot], queryFn: () => api.grid(day, slot), placeholderData: keepPreviousData });
  const roomQ = useQuery({ queryKey: ["room", selected], queryFn: () => api.room(selected!), enabled: selected !== null });

  const byId = useMemo(() => {
    const m = new Map<number, GridRoom>();
    grid.data?.rooms.forEach((r) => m.set(r.room_id, r));
    return m;
  }, [grid.data]);

  const planRooms = (grid.data?.rooms ?? []).map((r) => ({ id: r.room_id, code: r.room_code, floor: r.floor, grid_x: r.grid_x, grid_y: r.grid_y }));
  const tasks = grid.data?.active_tasks ?? [];
  const ripple = new Set(tasks.filter((t) => t.noise_level !== "SILENT" || t.blocks_room).flatMap((t) => t.site_room_ids));
  const pulse = new Set((grid.data?.rooms ?? []).filter((r) => r.status === "NOISE_BLOCKED").map((r) => r.room_id));
  const road = tasks.some((t) => t.location_type === "FACADE" && t.facade === "SOUTH" && t.noise_level !== "SILENT");
  const hovered = hover ? byId.get(hover.id) : undefined;

  const counts = (grid.data?.rooms ?? []).reduce<Record<string, number>>((acc, r) => ({ ...acc, [r.status]: (acc[r.status] ?? 0) + 1 }), {});

  return (
    <div>
      <PageHeader title="Kat Planı" subtitle="Gün ve saat seçin; odalar o anki duruma göre canlı renklenir. Odaya tıklayınca detay açılır." />

      <Card className="mb-5 p-5">
        <div className="flex flex-wrap items-center gap-6">
          <div className="flex rounded-xl bg-slate-100 p-1">
            {DAYS_SHORT.map((d, i) => (
              <button
                key={d}
                onClick={() => setTime(i, slot)}
                className={`rounded-lg px-4 py-1.5 text-sm font-medium transition ${day === i ? "bg-white text-indigo-700 shadow" : "text-slate-600 hover:text-slate-900"}`}
              >
                {d}
              </button>
            ))}
          </div>
          <div className="flex min-w-[280px] flex-1 items-center gap-4">
            <Clock className="h-5 w-5 text-slate-400" />
            <input type="range" min={0} max={7} value={slot} onChange={(e) => setTime(day, +e.target.value)} className="flex-1" aria-label="Saat" />
            <span className="w-32 rounded-lg bg-indigo-50 px-3 py-1.5 text-center text-sm font-bold text-indigo-700">
              {rangeLabel(slot, 1)}
            </span>
          </div>
          <div className="text-sm font-semibold text-slate-700">{DAYS[day]} {slotLabel(slot)}</div>
        </div>
        <div className="mt-4 flex flex-wrap gap-4 text-xs text-slate-600">
          {Object.entries(STATUS_STYLE).map(([k, s]) => (
            <span key={k} className="flex items-center gap-1.5">
              <span className={`h-3 w-3 rounded ${s.dot}`} /> {s.label} {counts[k] ? <b>({counts[k]})</b> : null}
            </span>
          ))}
        </div>
      </Card>

      {grid.isError && <ErrorCard error={grid.error} />}

      <div className="grid gap-5 xl:grid-cols-[1fr_380px]">
        <Card className="relative p-5">
          {!grid.data ? (
            <Skeleton className="h-[520px]" />
          ) : (
            <BuildingPlan
              rooms={planRooms}
              selectedId={selected}
              rippleIds={ripple}
              pulseIds={pulse}
              roadActive={road}
              onHover={(id, e) => setHover(id === null || !e ? null : { id, x: e.clientX, y: e.clientY })}
              onClick={(id) => setSelected(id)}
              colorFor={(id) => STATUS_STYLE[byId.get(id)?.status ?? "FREE"].box}
              contentFor={(id) => {
                const r = byId.get(id)!;
                return (
                  <>
                    <span className="block text-[11px] opacity-70">{ROOM_TYPE_LABEL[r.room_type]} · {r.capacity} kişi</span>
                    {r.lesson ? (
                      <span className="mt-0.5 block font-semibold">
                        {r.lesson.locked && <Lock className="mr-0.5 inline h-3 w-3" />}
                        {r.lesson.course_code} <span className="font-normal opacity-75">· {r.lesson.student_count} öğr.</span>
                      </span>
                    ) : r.status === "MAINTENANCE" ? (
                      <span className="mt-0.5 block font-semibold">🛠️ Tadilat</span>
                    ) : r.status === "NOISE_BLOCKED" ? (
                      <span className="mt-0.5 block font-semibold">🔊 Gürültü</span>
                    ) : r.status === "CLOSED" ? (
                      <span className="mt-0.5 block">Kapalı</span>
                    ) : (
                      <span className="mt-0.5 block opacity-70">Boş</span>
                    )}
                    {r.equipment_warning && <span className="block text-[10px] font-semibold text-yellow-700">⚠ {r.equipment_warning}</span>}
                  </>
                );
              }}
            />
          )}
          {grid.isFetching && grid.data && <div className="absolute right-4 top-4 text-xs text-slate-400">güncelleniyor…</div>}
        </Card>

        <div className="space-y-5">
          <Card className="p-5">
            <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800">
              <Construction className="h-4 w-4 text-orange-500" /> Bu saatte süren işler
            </h3>
            {tasks.length === 0 ? (
              <p className="text-sm text-slate-500">Bu saatte aktif tadilat yok.</p>
            ) : (
              <ul className="space-y-3">
                {tasks.map((t) => (
                  <li key={t.id} className="rounded-xl border border-orange-200 bg-orange-50/60 p-3 text-sm">
                    <div className="flex items-center justify-between gap-2">
                      <b>{t.title}</b>
                      <NoiseBadge level={t.noise_level} />
                    </div>
                    <p className="mt-0.5 text-xs text-slate-600">{t.location_label} · {t.when}</p>
                    <p className="mt-1 text-xs text-slate-500">
                      Etkilenen: {t.affected_rooms?.map((a) => a.room_code).join(", ") || "hiçbir oda (sessiz iş)"}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {selected !== null && (
            <Card className="p-5">
              <div className="mb-3 flex items-start justify-between">
                <div>
                  <h3 className="text-lg font-bold text-slate-900">{roomQ.data?.code ?? "…"}</h3>
                  <p className="text-xs text-slate-500">{roomQ.data?.name}</p>
                </div>
                <button onClick={() => setSelected(null)} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100" aria-label="Kapat">
                  <X className="h-5 w-5" />
                </button>
              </div>
              {roomQ.isLoading ? (
                <Spinner />
              ) : roomQ.isError ? (
                <ErrorCard error={roomQ.error} />
              ) : roomQ.data ? (
                <div className="space-y-4 text-sm">
                  <div className="flex flex-wrap gap-1.5">
                    <Badge>{ROOM_TYPE_LABEL[roomQ.data.room_type]}</Badge>
                    <Badge><Users className="h-3 w-3" /> {roomQ.data.capacity}</Badge>
                    <Badge>{roomQ.data.facade === "SOUTH" ? "Güney cephe · yola bakar" : "Kuzey cephe"}</Badge>
                    <Badge>{["Zemin", "1.", "2."][roomQ.data.floor]} kat</Badge>
                  </div>
                  <div>
                    <p className="mb-1 text-xs font-semibold uppercase text-slate-500">Ekipman</p>
                    {roomQ.data.equipment.map((e) => (
                      <div key={e.id} className="flex items-center gap-2 text-sm">
                        <Cpu className="h-3.5 w-3.5 text-slate-400" />
                        {EQUIPMENT_LABEL[e.equipment_type]}:
                        <b className={e.working_count < e.total_count ? "text-yellow-700" : "text-emerald-700"}>
                          {e.working_count}/{e.total_count}
                        </b>
                        çalışıyor
                      </div>
                    ))}
                  </div>
                  <div>
                    <p className="mb-1 text-xs font-semibold uppercase text-slate-500">Komşular</p>
                    <div className="flex flex-wrap gap-1.5">
                      {roomQ.data.neighbors.map((n) => (
                        <button key={n.room_id} onClick={() => setSelected(n.room_id)} className="rounded-lg bg-slate-100 px-2 py-0.5 text-xs hover:bg-indigo-100">
                          {n.room_code} <span className="text-slate-400">({n.relation_label})</span>
                        </button>
                      ))}
                    </div>
                  </div>
                  <div>
                    <p className="mb-1 text-xs font-semibold uppercase text-slate-500">{DAYS[day]} programı</p>
                    <div className="space-y-1">
                      {Array.from({ length: 8 }).map((_, s) => {
                        const les = roomQ.data!.schedule.find((x) => x.day === day && s >= x.start_slot && s < x.start_slot + x.duration);
                        return (
                          <button
                            key={s}
                            onClick={() => setTime(day, s)}
                            className={`flex w-full items-center gap-2 rounded-lg px-2 py-1 text-left text-xs ${s === slot ? "ring-2 ring-indigo-300" : ""} ${
                              les ? "bg-blue-50 text-blue-900" : "bg-slate-50 text-slate-400"
                            }`}
                          >
                            <span className="w-11 font-mono">{slotLabel(s)}</span>
                            {les ? <span><b>{les.course_code}</b> · {les.instructor_name}</span> : "boş"}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              ) : null}
            </Card>
          )}
        </div>
      </div>

      {hovered && hover && (
        <div
          className="pointer-events-none fixed z-50 w-72 rounded-xl border border-slate-200 bg-white p-3 text-xs shadow-2xl"
          style={{ left: Math.min(hover.x + 16, window.innerWidth - 300), top: Math.min(hover.y + 16, window.innerHeight - 220) }}
        >
          <div className="flex items-center justify-between">
            <b className="text-sm">{hovered.room_code}</b>
            <span className="flex items-center gap-1">
              <span className={`h-2.5 w-2.5 rounded-full ${STATUS_STYLE[hovered.status].dot}`} />
              {STATUS_STYLE[hovered.status].label}
            </span>
          </div>
          <p className="text-slate-500">{hovered.room_name} · {ROOM_TYPE_LABEL[hovered.room_type]} · {hovered.capacity} kişi</p>
          {hovered.lesson && (
            <p className="mt-2 rounded-lg bg-blue-50 p-2 text-blue-900">
              <b>{hovered.lesson.course_code}</b> {hovered.lesson.course_name}
              <br />
              {hovered.lesson.instructor_name} · {hovered.lesson.when} · {hovered.lesson.student_count} öğrenci
            </p>
          )}
          {hovered.reasons.map((r, i) => (
            <p key={i} className="mt-2 rounded-lg bg-red-50 p-2 text-red-800">🔊 {r.text}<br /><span className="opacity-70">{r.when}</span></p>
          ))}
          {hovered.notes.map((n) => (
            <p key={n} className="mt-2 rounded-lg bg-emerald-50 p-2 text-emerald-800">✓ {n}</p>
          ))}
          {hovered.equipment_warning && <p className="mt-2 rounded-lg bg-yellow-50 p-2 text-yellow-800">⚠ {hovered.equipment_warning}</p>}
        </div>
      )}
    </div>
  );
}
