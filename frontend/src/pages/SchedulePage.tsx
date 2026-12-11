import { useMutation, useQuery } from "@tanstack/react-query";
import { CheckCircle2, HelpCircle, Lock, RefreshCw, Sparkles, Unlock, Wand2, XCircle } from "lucide-react";
import { useMemo, useState } from "react";
import { api } from "../api/client";
import { SolveSummary } from "../components/Results";
import { useToast } from "../components/Toast";
import { Badge, Button, Card, EmptyState, ErrorCard, Modal, PageHeader, Skeleton, Spinner } from "../components/ui";
import { DAYS, SLOTS, courseColor, slotLabel } from "../lib/constants";
import { useInvalidateAll } from "../lib/hooks";
import type { ScheduleRow, SolveResult } from "../types";

const ROW_H = 68;
type FilterKind = "all" | "room" | "instructor" | "course";

/** Aynı günde çakışan blokları yan yana şeritlere yerleştirir. */
function layoutLanes(rows: ScheduleRow[]) {
  const sorted = [...rows].sort((a, b) => a.start_slot - b.start_slot || b.duration - a.duration);
  const laneEnds: number[] = [];
  const lane = new Map<number, number>();
  for (const r of sorted) {
    let l = laneEnds.findIndex((end) => end <= r.start_slot);
    if (l === -1) {
      l = laneEnds.length;
      laneEnds.push(0);
    }
    laneEnds[l] = r.start_slot + r.duration;
    lane.set(r.id, l);
  }
  return { lane, lanes: Math.max(1, laneEnds.length) };
}

export default function SchedulePage() {
  const toast = useToast();
  const invalidate = useInvalidateAll();
  const [kind, setKind] = useState<FilterKind>("all");
  const [value, setValue] = useState<number | null>(null);
  const [selected, setSelected] = useState<ScheduleRow | null>(null);
  const [natural, setNatural] = useState(false);
  const [result, setResult] = useState<SolveResult | null>(null);
  const [confirmFull, setConfirmFull] = useState(false);

  const schedule = useQuery({ queryKey: ["schedule"], queryFn: () => api.schedule() });
  const rooms = useQuery({ queryKey: ["rooms"], queryFn: api.rooms });
  const instructors = useQuery({ queryKey: ["instructors"], queryFn: api.instructors });
  const courses = useQuery({ queryKey: ["courses"], queryFn: api.courses });
  const health = useQuery({ queryKey: ["health"], queryFn: api.health });

  const explain = useQuery({
    queryKey: ["explain", selected?.id, natural],
    queryFn: () => api.explain(selected!.id, natural),
    enabled: !!selected,
  });

  const onResult = (r: SolveResult) => {
    invalidate();
    setResult(r);
    toast(r.ok ? "success" : "error", r.ok ? r.message : "Çözüm bulunamadı — mevcut plan korundu.");
  };
  const solve = useMutation({ mutationFn: api.solve, onSuccess: onResult, onError: (e: Error) => toast("error", e.message) });
  const replan = useMutation({ mutationFn: api.replan, onSuccess: onResult, onError: (e: Error) => toast("error", e.message) });
  const lock = useMutation({
    mutationFn: (row: ScheduleRow) => (row.locked ? api.unlock(row.id) : api.lock(row.id)),
    onSuccess: (r) => {
      invalidate();
      setSelected((s) => (s ? { ...s, locked: r.locked } : s));
      toast("success", r.locked ? "Atama kilitlendi; yeniden planlamada değiştirilmeyecek." : "Kilit kaldırıldı.");
    },
    onError: (e: Error) => toast("error", e.message),
  });

  const rows = useMemo(() => {
    const all = schedule.data ?? [];
    if (kind === "all" || value === null) return all;
    return all.filter((r) => (kind === "room" ? r.room_id : kind === "instructor" ? r.instructor_id : r.course_id) === value);
  }, [schedule.data, kind, value]);

  const options =
    kind === "room"
      ? (rooms.data ?? []).map((r) => ({ id: r.id, label: `${r.code} — ${r.name}` }))
      : kind === "instructor"
        ? (instructors.data ?? []).map((i) => ({ id: i.id, label: i.name }))
        : kind === "course"
          ? (courses.data ?? []).map((c) => ({ id: c.id, label: `${c.code} — ${c.name}` }))
          : [];

  return (
    <div>
      <PageHeader
        title="Haftalık Program"
        subtitle="Ders blokları oturum süresi kadar uzundur. Bir bloğa tıklayarak “Neden bu sınıf?” açıklamasını görün."
        actions={
          <>
            <Button variant="secondary" onClick={() => replan.mutate()} loading={replan.isPending}>
              <RefreshCw className="h-4 w-4" /> Yeniden Planla
            </Button>
            <Button onClick={() => setConfirmFull(true)} loading={solve.isPending}>
              <Wand2 className="h-4 w-4" /> Programı Sıfırdan Oluştur
            </Button>
          </>
        }
      />

      <Card className="mb-5 flex flex-wrap items-center gap-3 p-4">
        <span className="text-sm font-medium text-slate-600">Filtre:</span>
        <div className="flex rounded-xl bg-slate-100 p-1">
          {(
            [
              ["all", "Tümü"],
              ["room", "Oda"],
              ["instructor", "Hoca"],
              ["course", "Ders"],
            ] as [FilterKind, string][]
          ).map(([k, l]) => (
            <button
              key={k}
              onClick={() => {
                setKind(k);
                setValue(null);
              }}
              className={`rounded-lg px-3 py-1.5 text-sm font-medium ${kind === k ? "bg-white text-indigo-700 shadow" : "text-slate-600"}`}
            >
              {l}
            </button>
          ))}
        </div>
        {kind !== "all" && (
          <select
            value={value ?? ""}
            onChange={(e) => setValue(e.target.value ? +e.target.value : null)}
            className="min-w-[260px] rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">Seçiniz…</option>
            {options.map((o) => (
              <option key={o.id} value={o.id}>{o.label}</option>
            ))}
          </select>
        )}
        <span className="ml-auto text-xs text-slate-500">{rows.length} oturum gösteriliyor</span>
      </Card>

      {schedule.isError ? (
        <ErrorCard error={schedule.error} />
      ) : !schedule.data ? (
        <Skeleton className="h-[600px]" />
      ) : rows.length === 0 ? (
        <Card><EmptyState title="Bu filtreyle eşleşen ders yok" /></Card>
      ) : (
        <Card className="overflow-x-auto p-4">
          <div className="grid min-w-[1000px] grid-cols-[64px_repeat(5,1fr)] gap-2">
            <div />
            {DAYS.map((d) => (
              <div key={d} className="pb-1 text-center text-sm font-semibold text-slate-700">{d}</div>
            ))}
            <div className="relative" style={{ height: ROW_H * 8 }}>
              {SLOTS.map((s) => (
                <div key={s} className="absolute right-2 text-xs text-slate-400" style={{ top: s * ROW_H - 6 }}>{slotLabel(s)}</div>
              ))}
            </div>
            {DAYS.map((_, d) => {
              const dayRows = rows.filter((r) => r.day === d);
              const { lane, lanes } = layoutLanes(dayRows);
              return (
                <div key={d} className="relative rounded-xl bg-slate-50" style={{ height: ROW_H * 8 }}>
                  {SLOTS.map((s) => (
                    <div key={s} className="absolute inset-x-0 border-t border-dashed border-slate-200" style={{ top: s * ROW_H }} />
                  ))}
                  {dayRows.map((r) => {
                    const l = lane.get(r.id) ?? 0;
                    return (
                      <button
                        key={r.id}
                        onClick={() => {
                          setNatural(false);
                          setSelected(r);
                        }}
                        className={`absolute overflow-hidden rounded-lg border px-1.5 py-1 text-left text-[11px] leading-tight shadow-sm transition hover:z-10 hover:shadow-md ${courseColor(r.course_code)}`}
                        style={{
                          top: r.start_slot * ROW_H + 2,
                          height: r.duration * ROW_H - 4,
                          left: `calc(${(l / lanes) * 100}% + 2px)`,
                          width: `calc(${100 / lanes}% - 4px)`,
                        }}
                        title={`${r.course_code} ${r.course_name} — ${r.room_code} — ${r.when}`}
                      >
                        <div className="flex items-center gap-0.5 font-bold">
                          {r.locked && <Lock className="h-3 w-3 shrink-0" />}
                          <span className="truncate">{r.course_code}</span>
                        </div>
                        <div className="truncate font-semibold">{r.room_code}</div>
                        {r.duration > 1 && <div className="truncate opacity-70">{r.instructor_name.replace("Dr. ", "")}</div>}
                      </button>
                    );
                  })}
                </div>
              );
            })}
          </div>
        </Card>
      )}

      <Modal open={!!selected} onClose={() => setSelected(null)} title={selected ? `${selected.course_code} — ${selected.course_name}` : ""}>
        {selected && (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2 text-sm">
              <Badge className="bg-blue-100 text-blue-800 ring-blue-200">{selected.room_code}</Badge>
              <Badge>{selected.when}</Badge>
              <Badge>{selected.instructor_name}</Badge>
              <Badge>{selected.student_count} öğrenci</Badge>
              <Badge>{selected.session_index + 1}. oturum</Badge>
              {selected.locked && <Badge className="bg-amber-100 text-amber-800 ring-amber-200"><Lock className="h-3 w-3" /> Kilitli</Badge>}
            </div>
            <div className="rounded-xl border border-indigo-100 bg-indigo-50/50 p-4">
              <p className="mb-2 flex items-center gap-2 text-sm font-semibold text-indigo-900">
                <HelpCircle className="h-4 w-4" /> Neden bu sınıf?
              </p>
              {explain.isLoading ? (
                <Spinner label="Açıklama hazırlanıyor..." />
              ) : explain.isError ? (
                <ErrorCard error={explain.error} />
              ) : explain.data ? (
                <div className="space-y-3 text-sm">
                  <p className="text-slate-700">{explain.data.natural_text ?? explain.data.summary}</p>
                  {explain.data.natural_text && <p className="text-[11px] text-violet-600">Gemini ile doğal dile çevrildi; bilgiler kural tabanlı açıklamadan alındı.</p>}
                  <ul className="space-y-1">
                    {explain.data.checks.map((c) => (
                      <li key={c.label} className="flex items-start gap-2">
                        {c.ok ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" /> : <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-500" />}
                        <span><b>{c.label}:</b> {c.detail}</span>
                      </li>
                    ))}
                  </ul>
                  <div>
                    <p className="mb-1 text-xs font-semibold uppercase text-slate-500">Neden diğer odalar seçilmedi?</p>
                    <ul className="space-y-1 text-xs">
                      {explain.data.alternatives.map((a) => (
                        <li key={a.room_code} className="rounded-lg bg-white px-2 py-1 ring-1 ring-slate-200">
                          <b>{a.room_code}:</b> {a.reason}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              ) : null}
            </div>
            <div className="flex flex-wrap justify-end gap-2">
              {health.data?.ai_mode === "GEMINI" && !natural && (
                <Button variant="secondary" onClick={() => setNatural(true)}>
                  <Sparkles className="h-4 w-4" /> Daha doğal anlat
                </Button>
              )}
              <Button variant={selected.locked ? "secondary" : "primary"} loading={lock.isPending} onClick={() => lock.mutate(selected)}>
                {selected.locked ? <><Unlock className="h-4 w-4" /> Kilidi Aç</> : <><Lock className="h-4 w-4" /> Kilitle</>}
              </Button>
            </div>
          </div>
        )}
      </Modal>

      <Modal open={confirmFull} onClose={() => setConfirmFull(false)} title="Program sıfırdan oluşturulsun mu?">
        <p className="text-sm text-slate-600">
          Kilitli olmayan tüm dersler sıfırdan optimize edilecek; dersler önceki yerlerinden bağımsız olarak yeniden yerleşebilir.
          Yalnızca etkilenen dersleri taşımak için “Yeniden Planla”yı kullanın.
        </p>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConfirmFull(false)}>Vazgeç</Button>
          <Button
            onClick={() => {
              setConfirmFull(false);
              solve.mutate();
            }}
          >
            <Wand2 className="h-4 w-4" /> Sıfırdan Oluştur
          </Button>
        </div>
      </Modal>

      <Modal open={!!result} onClose={() => setResult(null)} title={result?.mode === "FULL" ? "Program oluşturuldu" : "Yeniden planlama sonucu"} wide>
        {result && <SolveSummary result={result} />}
      </Modal>
    </div>
  );
}
