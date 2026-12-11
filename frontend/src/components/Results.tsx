// Çözüm sonuçlarını gösteren ortak parçalar: değişiklik tablosu, bildirimler, teşhis kartı.
import { AlertOctagon, ArrowRight, Bell, CheckCircle2, GraduationCap, Lock, User, Wrench } from "lucide-react";
import { RECIPIENT_LABEL } from "../lib/constants";
import type { Change, Diagnosis, Notification, SolveResult } from "../types";
import { Badge } from "./ui";

const REASON_BADGE: Record<string, { label: string; cls: string }> = {
  NOISE: { label: "Gürültü", cls: "bg-red-100 text-red-800 ring-red-200" },
  FLEX_NOISE: { label: "Esnek tadilat", cls: "bg-orange-100 text-orange-800 ring-orange-200" },
  EQUIPMENT: { label: "Ekipman", cls: "bg-yellow-100 text-yellow-800 ring-yellow-200" },
  CLOSED: { label: "Oda kapalı", cls: "bg-slate-100 text-slate-700 ring-slate-200" },
  ROOM_UNSUITABLE: { label: "Oda uygun değil", cls: "bg-slate-100 text-slate-700 ring-slate-200" },
  CASCADE: { label: "Zincirleme", cls: "bg-indigo-100 text-indigo-800 ring-indigo-200" },
};

export function ChangeTable({ changes }: { changes: Change[] }) {
  if (!changes.length) {
    return (
      <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
        <CheckCircle2 className="h-4 w-4" /> Hiçbir ders taşınmadı.
      </div>
    );
  }
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200">
      <table className="w-full text-sm">
        <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
          <tr>
            <th className="px-3 py-2">Ders</th>
            <th className="px-3 py-2">Önce</th>
            <th className="px-3 py-2" />
            <th className="px-3 py-2">Sonra</th>
            <th className="px-3 py-2">Gerekçe</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {changes.map((c) => {
            const rb = REASON_BADGE[c.reason_code] ?? REASON_BADGE.CASCADE;
            return (
              <tr key={`${c.session_id}-${c.new_room}-${c.new_slot}`} className="align-top">
                <td className="px-3 py-2.5">
                  <div className="font-semibold text-slate-800">{c.course_code}</div>
                  <div className="text-xs text-slate-500">{c.course_name}</div>
                </td>
                <td className="px-3 py-2.5 text-slate-400">
                  <div className="line-through decoration-red-400">{c.old_room}</div>
                  <div className={`text-xs ${c.time_changed ? "line-through decoration-red-400" : ""}`}>{c.old_when}</div>
                </td>
                <td className="px-1 py-2.5 text-slate-300">
                  <ArrowRight className="h-4 w-4" />
                </td>
                <td className="px-3 py-2.5">
                  <div className={`font-semibold ${c.room_changed ? "rounded bg-emerald-100 px-1 text-emerald-800" : "text-slate-700"} inline-block`}>
                    {c.new_room}
                  </div>
                  <div className={`text-xs ${c.time_changed ? "font-semibold text-amber-700" : "text-slate-500"}`}>
                    {c.new_when} {!c.time_changed && <span className="text-emerald-600">(aynı saat)</span>}
                  </div>
                </td>
                <td className="max-w-sm px-3 py-2.5 text-xs text-slate-600">
                  <Badge className={rb.cls}>{rb.label}</Badge>
                  <p className="mt-1 leading-relaxed">{c.explanation}</p>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

const RECIPIENT_ICON = { INSTRUCTOR: User, STUDENTS: GraduationCap, FACILITY: Wrench };

export function NotificationItem({ n, compact = false }: { n: Notification; compact?: boolean }) {
  const Icon = RECIPIENT_ICON[n.recipient_type] ?? Bell;
  return (
    <div className={`flex gap-3 rounded-xl border p-3 ${n.read ? "border-slate-200 bg-white" : "border-indigo-200 bg-indigo-50/50"}`}>
      <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white ring-1 ring-slate-200">
        <Icon className="h-4 w-4 text-indigo-600" />
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-semibold text-slate-800">{n.title}</span>
          <Badge>{RECIPIENT_LABEL[n.recipient_type]}</Badge>
          <span className="text-xs text-slate-400">{n.recipient_name}</span>
        </div>
        <p className={`mt-1 whitespace-pre-line text-sm text-slate-600 ${compact ? "line-clamp-3" : ""}`}>{n.message}</p>
      </div>
    </div>
  );
}

export function NotificationPreview({ items }: { items: Notification[] }) {
  if (!items.length) return <p className="text-sm text-slate-500">Bildirim üretilmedi.</p>;
  return (
    <div className="max-h-72 space-y-2 overflow-y-auto pr-1">
      {items.map((n) => (
        <NotificationItem key={n.id} n={n} compact />
      ))}
    </div>
  );
}

export function DiagnosisCard({ diagnosis, message }: { diagnosis: Diagnosis; message?: string }) {
  return (
    <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">
      <div className="flex items-start gap-2">
        <AlertOctagon className="mt-0.5 h-5 w-5 shrink-0 text-red-500" />
        <div>
          <p className="font-semibold">Çözüm bulunamadı — mevcut plan korundu</p>
          <p className="mt-1">{message ?? diagnosis.message}</p>
        </div>
      </div>
      {diagnosis.lock_conflicts?.length > 0 && (
        <ul className="mt-3 space-y-1">
          {diagnosis.lock_conflicts.map((c) => (
            <li key={c} className="flex gap-1.5 text-xs"><Lock className="h-3.5 w-3.5 shrink-0" />{c}</li>
          ))}
        </ul>
      )}
      {diagnosis.most_constrained?.length > 0 && (
        <div className="mt-4 space-y-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-red-700">En kısıtlı oturumlar</p>
          {diagnosis.most_constrained.map((s) => (
            <div key={s.session_id} className="rounded-xl bg-white/70 p-3">
              <div className="flex items-center justify-between">
                <span className="font-semibold">{s.label} — {s.course_name}</span>
                <Badge className={s.options === 0 ? "bg-red-600 text-white ring-red-600" : "bg-amber-100 text-amber-800 ring-amber-200"}>
                  {s.options} seçenek
                </Badge>
              </div>
              <ul className="mt-2 grid gap-1 text-xs text-slate-700 sm:grid-cols-2">
                {s.rooms.slice(0, 8).map((r) => (
                  <li key={r.room_code}>
                    <span className="font-semibold">{r.room_code}:</span> {r.reason}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/** Bir çözüm/yeniden planlama sonucunun özet görünümü. */
export function SolveSummary({ result }: { result: SolveResult }) {
  if (!result.ok && result.diagnosis) return <DiagnosisCard diagnosis={result.diagnosis} message={result.message} />;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <Badge className="bg-indigo-100 text-indigo-800 ring-indigo-200">Plan v{result.plan_version}</Badge>
        <Badge>{result.status}</Badge>
        {result.solve_time !== undefined && <Badge>{result.solve_time} sn</Badge>}
        <span className="text-slate-600">{result.message}</span>
      </div>
      {result.lock_conflicts?.length > 0 && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          {result.lock_conflicts.map((c) => (
            <p key={c} className="flex gap-1.5"><Lock className="mt-0.5 h-4 w-4 shrink-0" />{c}</p>
          ))}
        </div>
      )}
      {result.flexible?.length > 0 && (
        <div className="rounded-xl border border-orange-200 bg-orange-50 p-3 text-sm text-orange-900">
          {result.flexible.map((f) => (
            <p key={f.task_id}>
              🛠️ <b>{f.title}</b> → <b>{f.when}</b> (etkilenen odalar: {f.affected_rooms.join(", ") || "yok"})
            </p>
          ))}
        </div>
      )}
      <ChangeTable changes={result.changes} />
    </div>
  );
}
