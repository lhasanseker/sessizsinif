import { useMutation, useQuery } from "@tanstack/react-query";
import { CalendarClock, CheckCircle2, Construction, Hammer, Map, MonitorX, Play, Plug, RotateCcw, XCircle } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { MiniPlan } from "../components/BuildingPlan";
import { ChangeTable, DiagnosisCard, NotificationPreview } from "../components/Results";
import { useToast } from "../components/Toast";
import { Badge, Button, Card, ErrorCard, Modal, NoiseBadge, PageHeader, Skeleton } from "../components/ui";
import { SOURCE_LABEL, siteStatus } from "../lib/constants";
import { useInvalidateAll } from "../lib/hooks";
import type { ScenarioResult } from "../types";

const ICONS: Record<string, typeof Hammer> = {
  hammer: Hammer,
  plug: Plug,
  construction: Construction,
  "monitor-x": MonitorX,
  "calendar-clock": CalendarClock,
};
const TONES = ["from-red-500 to-orange-500", "from-emerald-500 to-teal-500", "from-amber-500 to-red-500", "from-yellow-500 to-amber-500", "from-indigo-500 to-violet-500"];

function Section({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <section>
      <h4 className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-800">
        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-indigo-100 text-xs font-bold text-indigo-700">{n}</span>
        {title}
      </h4>
      {children}
    </section>
  );
}

export default function ScenariosPage() {
  const toast = useToast();
  const invalidate = useInvalidateAll();
  const navigate = useNavigate();
  const [result, setResult] = useState<ScenarioResult | null>(null);
  const [running, setRunning] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);

  const cards = useQuery({ queryKey: ["scenarios"], queryFn: api.scenarios });
  const rooms = useQuery({ queryKey: ["rooms"], queryFn: api.rooms });

  const run = useMutation({
    mutationFn: (key: string) => api.runScenario(key),
    onMutate: (key) => setRunning(key),
    onSettled: () => setRunning(null),
    onSuccess: (r) => {
      invalidate();
      setResult(r);
    },
    onError: (e: Error) => toast("error", e.message),
  });
  const reset = useMutation({
    mutationFn: api.resetScenarios,
    onSuccess: () => {
      invalidate();
      toast("success", "Demo verisi başlangıç haline getirildi ve program yeniden oluşturuldu.");
    },
    onError: (e: Error) => toast("error", e.message),
  });

  const planRooms = (rooms.data ?? []).map((r) => ({ id: r.id, code: r.code, floor: r.floor, grid_x: r.grid_x, grid_y: r.grid_y }));
  const r = result;
  const siteIds = r?.task?.room_id && r.affected_rooms.some((a) => a.room_id === r.task?.room_id) ? [r.task.room_id] : [];
  const equipmentSite = r?.equipment ? r.affected_rooms.map((a) => a.room_id) : [];

  return (
    <div>
      <PageHeader
        title="Demo Senaryoları"
        subtitle="Her senaryo, değişikliğin görünür olması için hedef odalarda en çok dersin olduğu zaman penceresini otomatik seçer. Senaryolar sırayla üst üste çalıştırılabilir."
        actions={
          <Button variant="secondary" onClick={() => setConfirmReset(true)} loading={reset.isPending}>
            <RotateCcw className="h-4 w-4" /> Tüm senaryoları sıfırla
          </Button>
        }
      />

      {cards.isError && <ErrorCard error={cards.error} />}
      <div className="grid gap-5 md:grid-cols-2 2xl:grid-cols-3">
        {!cards.data
          ? Array.from({ length: 5 }).map((_, i) => <Skeleton key={i} className="h-64" />)
          : cards.data.map((c, i) => {
              const Icon = ICONS[c.icon] ?? Play;
              return (
                <Card key={c.key} className="flex flex-col overflow-hidden">
                  <div className={`flex items-center gap-3 bg-gradient-to-r ${TONES[i % TONES.length]} px-5 py-4 text-white`}>
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/20">
                      <Icon className="h-5 w-5" />
                    </div>
                    <div>
                      <div className="text-xs font-semibold uppercase tracking-wider opacity-80">Senaryo {c.number}</div>
                      <div className="text-base font-bold">{c.title}</div>
                    </div>
                  </div>
                  <div className="flex flex-1 flex-col gap-3 p-5 text-sm">
                    <p className="text-slate-700">{c.description}</p>
                    <p className="rounded-xl bg-slate-50 p-3 text-xs text-slate-600"><b>Beklenen:</b> {c.expected}</p>
                    <p className="rounded-xl bg-indigo-50 p-3 text-xs font-medium text-indigo-800">🕒 {c.preview}</p>
                    <div className="mt-auto pt-1">
                      <Button className="w-full" onClick={() => run.mutate(c.key)} loading={running === c.key} disabled={running !== null && running !== c.key}>
                        <Play className="h-4 w-4" /> Çalıştır
                      </Button>
                    </div>
                  </div>
                </Card>
              );
            })}
      </div>

      <Modal open={confirmReset} onClose={() => setConfirmReset(false)} title="Demo verisi sıfırlansın mı?">
        <p className="text-sm text-slate-600">Tüm tadilatlar, ekipman değişiklikleri, bildirimler ve değişiklik geçmişi silinecek; örnek veri yeniden yüklenip ilk program oluşturulacak.</p>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setConfirmReset(false)}>Vazgeç</Button>
          <Button
            variant="danger"
            onClick={() => {
              setConfirmReset(false);
              reset.mutate();
            }}
          >
            <RotateCcw className="h-4 w-4" /> Sıfırla
          </Button>
        </div>
      </Modal>

      <Modal open={!!r} onClose={() => setResult(null)} title={r ? `Sonuç — ${r.title}` : ""} wide>
        {r && (
          <div className="space-y-6">
            {r.silent && r.changes.length === 0 ? (
              <div className="flex items-center gap-4 rounded-2xl border-2 border-emerald-300 bg-emerald-50 p-6 text-emerald-800">
                <CheckCircle2 className="h-12 w-12 shrink-0 text-emerald-500" />
                <div>
                  <p className="text-xl font-bold">Sessiz iş tespit edildi — ders taşımaya gerek yok ✅</p>
                  <p className="mt-1 text-sm">Elektrik prizi kontrolü gürültü yapmıyor ve sınıfı kullanılamaz hale getirmiyor; tüm dersler yerinde kaldı.</p>
                </div>
              </div>
            ) : (
              <div className={`flex items-center gap-3 rounded-2xl border p-4 ${r.ok ? "border-indigo-200 bg-indigo-50 text-indigo-900" : "border-red-200 bg-red-50 text-red-900"}`}>
                {r.ok ? <CheckCircle2 className="h-6 w-6 shrink-0 text-indigo-500" /> : <XCircle className="h-6 w-6 shrink-0 text-red-500" />}
                <p className="text-base font-semibold">{r.headline}</p>
              </div>
            )}

            <div className="grid gap-6 lg:grid-cols-2">
              <Section n={1} title={r.equipment ? "Ekipman durumu" : "AI sınıflandırması"}>
                {r.classification ? (
                  <div className="space-y-2 rounded-xl border border-violet-200 bg-violet-50/50 p-4 text-sm">
                    <div className="flex flex-wrap gap-2">
                      <NoiseBadge level={r.classification.noise_level} />
                      <Badge className={siteStatus(r.classification.noise_level, r.classification.blocks_room).blocked ? "bg-red-100 text-red-800 ring-red-200" : "bg-emerald-100 text-emerald-800 ring-emerald-200"}>
                        {siteStatus(r.classification.noise_level, r.classification.blocks_room).label}
                      </Badge>
                      <Badge className="bg-violet-100 text-violet-800 ring-violet-200">Kaynak: {SOURCE_LABEL[r.classification.source]}</Badge>
                    </div>
                    <p className="text-slate-700">{r.classification.reason}</p>
                    {r.task && <p className="text-xs text-slate-500">📍 {r.task.location_label} · 🕒 <b>{r.task.when}</b> {r.task.scheduling_mode === "FLEXIBLE" && "(çözücü seçti)"}</p>}
                  </div>
                ) : r.equipment ? (
                  <div className="space-y-2 rounded-xl border border-yellow-300 bg-yellow-50 p-4 text-sm text-yellow-900">
                    <p>
                      <b>{r.equipment.room_code}</b>: çalışan bilgisayar <b>{r.equipment.before}</b> → <b className="text-red-700">{r.equipment.after}</b> / {r.equipment.total}
                    </p>
                    {r.equipment.warnings.map((w) => <p key={w} className="text-xs">⚠️ {w}</p>)}
                  </div>
                ) : null}
              </Section>
              <Section n={2} title="Etkilenen odalar">
                <MiniPlan
                  rooms={planRooms}
                  siteIds={r.equipment ? equipmentSite : siteIds}
                  affectedIds={r.affected_rooms.map((a) => a.room_id)}
                  road={r.task?.location_type === "FACADE" && r.task.facade === "SOUTH"}
                />
                <p className="mt-2 text-xs text-slate-600">
                  {r.affected_rooms.length ? r.affected_rooms.map((a) => a.room_code).join(", ") : "Hiçbir oda etkilenmedi."}
                </p>
              </Section>
            </div>

            <Section n={3} title={`Değişiklikler (${r.changes.length})`}>
              {!r.ok && r.result.diagnosis ? <DiagnosisCard diagnosis={r.result.diagnosis} message={r.result.message} /> : <ChangeTable changes={r.changes} />}
            </Section>

            <Section n={4} title={`Üretilen bildirimler (${r.notifications.length})`}>
              <NotificationPreview items={r.notifications} />
            </Section>

            <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
              <Button variant="secondary" onClick={() => setResult(null)}>Kapat</Button>
              {r.highlight && (
                <Button onClick={() => navigate(`/floor-plan?day=${r.highlight!.day}&slot=${r.highlight!.slot}`)}>
                  <Map className="h-4 w-4" /> Kat planında göster
                </Button>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
