import { useMutation, useQuery } from "@tanstack/react-query";
import { Save, Trash2, Wrench } from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import { MiniPlan } from "../components/BuildingPlan";
import { NotificationPreview, SolveSummary } from "../components/Results";
import { useToast } from "../components/Toast";
import { Badge, Button, Card, CardHeader, EmptyState, ErrorCard, Modal, NoiseBadge, PageHeader, Skeleton } from "../components/ui";
import { DAYS, DAYS_SHORT, NOISE_LABEL, SLOTS, SOURCE_LABEL, rangeLabel, siteStatus, slotLabel } from "../lib/constants";
import { useInvalidateAll } from "../lib/hooks";
import type { Classification, MaintenanceInput, NoiseLevel, SolveResult } from "../types";

const EMPTY: MaintenanceInput = {
  title: "",
  description: "",
  location_type: "ROOM",
  room_id: null,
  facade: "SOUTH",
  noise_level: null,
  blocks_room: false,
  duration: 2,
  scheduling_mode: "FIXED",
  fixed_day: 1,
  fixed_start_slot: 1,
  window_days: [0, 1, 2, 3, 4],
  classification_source: null,
  classification_reason: "",
};

const input = "w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-200";
const label = "mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500";

export default function MaintenancePage() {
  const toast = useToast();
  const invalidate = useInvalidateAll();
  const [form, setForm] = useState<MaintenanceInput>(EMPTY);
  const [cls, setCls] = useState<Classification | null>(null);
  const [result, setResult] = useState<{ title: string; result: SolveResult } | null>(null);
  const [toDelete, setToDelete] = useState<number | null>(null);

  const rooms = useQuery({ queryKey: ["rooms"], queryFn: api.rooms });
  const tasks = useQuery({ queryKey: ["maintenance"], queryFn: api.maintenance });
  const set = (patch: Partial<MaintenanceInput>) => setForm((f) => ({ ...f, ...patch }));
  const setManual = (patch: Partial<MaintenanceInput>) => set({ ...patch, classification_source: "MANUAL" });

  const locationText = () => {
    if (form.location_type === "FACADE") return form.facade === "SOUTH" ? "Güney cephe (Kampüs Caddesi)" : "Kuzey cephe";
    const r = rooms.data?.find((x) => x.id === form.room_id);
    return r ? `Oda ${r.code} (${r.floor}. kat)` : "";
  };

  const impact = useQuery({
    queryKey: ["impact", form.location_type, form.room_id, form.facade, form.noise_level, form.blocks_room, form.duration, form.scheduling_mode, form.fixed_day, form.fixed_start_slot],
    queryFn: () => api.previewImpact({ ...form, title: form.title || "Önizleme" }),
    enabled: !!form.noise_level && (form.location_type === "FACADE" || !!form.room_id),
  });

  const classify = useMutation({
    mutationFn: () => api.classify({ title: form.title, description: form.description, location: locationText() }),
    onSuccess: (c) => {
      setCls(c);
      set({
        noise_level: c.noise_level,
        blocks_room: c.blocks_room,
        duration: c.estimated_duration_slots,
        classification_source: c.source,
        classification_reason: c.reason,
        fixed_start_slot: Math.min(form.fixed_start_slot ?? 0, 8 - c.estimated_duration_slots),
      });
    },
    onError: (e: Error) => toast("error", e.message),
  });

  const save = useMutation({
    mutationFn: () => api.createMaintenance(form),
    onSuccess: (r) => {
      invalidate();
      setResult({ title: r.task ? `“${r.task.title}” kaydedildi` : "Tadilat kaydedilemedi", result: r.result });
      if (r.task) {
        toast("success", r.result.message);
        setForm(EMPTY);
        setCls(null);
      } else toast("error", r.result.message);
    },
    onError: (e: Error) => toast("error", e.message),
  });

  const del = useMutation({
    mutationFn: (id: number) => api.deleteMaintenance(id),
    onSuccess: (r) => {
      invalidate();
      toast("success", "Tadilat kaldırıldı ve program güncellendi.");
      setResult({ title: "Tadilat kaldırıldı", result: r.result });
    },
    onError: (e: Error) => toast("error", e.message),
  });

  const formValid =
    form.title.trim().length > 0 &&
    (form.location_type === "FACADE" ? !!form.facade : !!form.room_id) &&
    (form.scheduling_mode === "FIXED"
      ? form.fixed_day !== null && form.fixed_start_slot !== null && form.fixed_start_slot + form.duration <= 8
      : form.window_days.length > 0);

  const planRooms = (rooms.data ?? []).map((r) => ({ id: r.id, code: r.code, floor: r.floor, grid_x: r.grid_x, grid_y: r.grid_y }));

  return (
    <div>
      <PageHeader title="Tadilat ve Arıza" subtitle="Serbest metinle iş tanımlayın; yapay zeka gürültü seviyesini sınıflandırsın, sistem programı en az değişiklikle güncellesin." />
      <div className="grid gap-6 xl:grid-cols-[1.1fr_1fr]">
        <Card>
          <CardHeader title="Yeni tadilat / arıza kaydı" icon={<Wrench className="h-4 w-4 text-orange-500" />} />
          <div className="space-y-4 p-5">
            <div>
              <label className={label}>Başlık</label>
              <input className={input} value={form.title} onChange={(e) => set({ title: e.target.value })} placeholder="Ör. Duvar kırma" maxLength={200} />
            </div>
            <div>
              <label className={label}>Açıklama</label>
              <textarea className={`${input} min-h-[80px]`} value={form.description} onChange={(e) => set({ description: e.target.value })} placeholder="Ör. Duvar kırılacak, hilti ve kırıcı kullanılacak." maxLength={2000} />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className={label}>Konum tipi</label>
                <div className="flex rounded-xl bg-slate-100 p-1">
                  {(["ROOM", "FACADE"] as const).map((k) => (
                    <button key={k} type="button" onClick={() => set({ location_type: k })} className={`flex-1 rounded-lg py-1.5 text-sm font-medium ${form.location_type === k ? "bg-white text-indigo-700 shadow" : "text-slate-600"}`}>
                      {k === "ROOM" ? "Oda" : "Cephe / Yol"}
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <label className={label}>{form.location_type === "ROOM" ? "Oda" : "Cephe"}</label>
                {form.location_type === "ROOM" ? (
                  <select className={input} value={form.room_id ?? ""} onChange={(e) => set({ room_id: e.target.value ? +e.target.value : null })}>
                    <option value="">Oda seçin…</option>
                    {rooms.data?.map((r) => (
                      <option key={r.id} value={r.id}>{r.code} — {r.name}</option>
                    ))}
                  </select>
                ) : (
                  <select className={input} value={form.facade ?? "SOUTH"} onChange={(e) => set({ facade: e.target.value as "SOUTH" | "NORTH" })}>
                    <option value="SOUTH">Güney cephe (Kampüs Caddesi)</option>
                    <option value="NORTH">Kuzey cephe</option>
                  </select>
                )}
              </div>
            </div>

            <div>
              <label className={label}>Zamanlama</label>
              <div className="mb-3 flex rounded-xl bg-slate-100 p-1">
                {(["FIXED", "FLEXIBLE"] as const).map((k) => (
                  <button key={k} type="button" onClick={() => set({ scheduling_mode: k })} className={`flex-1 rounded-lg py-1.5 text-sm font-medium ${form.scheduling_mode === k ? "bg-white text-indigo-700 shadow" : "text-slate-600"}`}>
                    {k === "FIXED" ? "Sabit (gün + saat)" : "Esnek (sistem seçsin)"}
                  </button>
                ))}
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                {form.scheduling_mode === "FIXED" ? (
                  <>
                    <select className={input} value={form.fixed_day ?? 0} onChange={(e) => set({ fixed_day: +e.target.value })} aria-label="Gün">
                      {DAYS.map((d, i) => <option key={d} value={i}>{d}</option>)}
                    </select>
                    <select className={input} value={form.fixed_start_slot ?? 0} onChange={(e) => set({ fixed_start_slot: +e.target.value })} aria-label="Başlangıç">
                      {SLOTS.filter((s) => s + form.duration <= 8).map((s) => <option key={s} value={s}>{slotLabel(s)}</option>)}
                    </select>
                  </>
                ) : (
                  <div className="flex flex-wrap gap-1.5 sm:col-span-2">
                    {DAYS_SHORT.map((d, i) => {
                      const on = form.window_days.includes(i);
                      return (
                        <button
                          key={d}
                          type="button"
                          onClick={() => set({ window_days: on ? form.window_days.filter((x) => x !== i) : [...form.window_days, i].sort() })}
                          className={`rounded-lg px-3 py-2 text-sm font-medium ring-1 ${on ? "bg-indigo-600 text-white ring-indigo-600" : "bg-white text-slate-600 ring-slate-300"}`}
                        >
                          {d}
                        </button>
                      );
                    })}
                  </div>
                )}
                <select
                  className={input}
                  value={form.duration}
                  onChange={(e) => {
                    const dur = +e.target.value;
                    set({ duration: dur, fixed_start_slot: Math.min(form.fixed_start_slot ?? 0, 8 - dur) });
                  }}
                  aria-label="Süre"
                >
                  {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => <option key={n} value={n}>{n} saat</option>)}
                </select>
              </div>
              {form.scheduling_mode === "FIXED" && form.fixed_day !== null && form.fixed_start_slot !== null && (
                <p className="mt-1.5 text-xs text-slate-500">{DAYS[form.fixed_day]} {rangeLabel(form.fixed_start_slot, form.duration)}</p>
              )}
            </div>

            <Button variant="secondary" className="w-full border-violet-200 bg-violet-50 text-violet-800 ring-violet-200 hover:bg-violet-100" onClick={() => classify.mutate()} loading={classify.isPending} disabled={!form.title.trim()}>
              🤖 AI ile Analiz Et
            </Button>

            {form.noise_level && (
              <div className="animate-fadeIn space-y-4 rounded-2xl border border-violet-200 bg-violet-50/40 p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-semibold text-slate-800">Sınıflandırma</span>
                  <NoiseBadge level={form.noise_level} />
                  <Badge className={siteStatus(form.noise_level, form.blocks_room).blocked ? "bg-red-100 text-red-800 ring-red-200" : "bg-emerald-100 text-emerald-800 ring-emerald-200"}>
                    {siteStatus(form.noise_level, form.blocks_room).label}
                  </Badge>
                  <Badge className="bg-violet-100 text-violet-800 ring-violet-200">Kaynak: {SOURCE_LABEL[form.classification_source ?? "MANUAL"]}</Badge>
                </div>
                {cls && <p className="text-sm text-slate-600">{cls.reason}</p>}
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className={label}>Gürültü seviyesi (düzenlenebilir)</label>
                    <select className={input} value={form.noise_level} onChange={(e) => setManual({ noise_level: e.target.value as NoiseLevel })}>
                      {(["SILENT", "MEDIUM", "HIGH"] as NoiseLevel[]).map((n) => <option key={n} value={n}>{NOISE_LABEL[n]}</option>)}
                    </select>
                  </div>
                  <label className="mt-5 flex items-center gap-2 text-sm text-slate-700">
                    <input type="checkbox" checked={form.blocks_room} onChange={(e) => setManual({ blocks_room: e.target.checked })} className="h-4 w-4 accent-indigo-600" />
                    Arıza nedeniyle sınıf kullanılamaz (sessiz işlerde de)
                  </label>
                </div>
                <div>
                  <p className={label}>Etkilenecek odalar</p>
                  {impact.isError ? (
                    <ErrorCard error={impact.error} />
                  ) : (
                    <>
                      <MiniPlan
                        rooms={planRooms}
                        siteIds={impact.data?.site_room_ids.filter((id) => impact.data?.affected_rooms.some((a) => a.room_id === id)) ?? []}
                        affectedIds={impact.data?.affected_rooms.map((a) => a.room_id) ?? []}
                        road={form.location_type === "FACADE" && form.facade === "SOUTH" && form.noise_level !== "SILENT"}
                      />
                      <p className="mt-2 text-xs text-slate-600">
                        {impact.data?.affected_rooms.length
                          ? `${impact.data.affected_rooms.length} oda: ${impact.data.affected_rooms.map((a) => a.room_code).join(", ")}`
                          : "Hiçbir oda etkilenmiyor — dersler yerinde kalır."}
                      </p>
                      {form.scheduling_mode === "FIXED" && impact.data && (
                        <p className="mt-1 text-xs font-medium text-slate-700">
                          Bu saatte etkilenecek ders: {impact.data.affected_lessons.length ? impact.data.affected_lessons.map((l) => `${l.course_code} (${l.room_code})`).join(", ") : "yok"}
                        </p>
                      )}
                    </>
                  )}
                </div>
              </div>
            )}

            <Button className="w-full py-2.5" onClick={() => save.mutate()} loading={save.isPending} disabled={!formValid}>
              <Save className="h-4 w-4" /> Kaydet ve Programı Güncelle
            </Button>
            {!form.noise_level && form.title && <p className="text-center text-xs text-slate-400">Analiz yapmadan kaydederseniz sınıflandırma sunucuda otomatik yapılır.</p>}
          </div>
        </Card>

        <Card>
          <CardHeader title="Mevcut tadilatlar" icon={<Wrench className="h-4 w-4 text-slate-400" />} action={<span className="text-xs text-slate-400">{tasks.data?.length ?? 0} kayıt</span>} />
          {tasks.isError ? (
            <div className="p-5"><ErrorCard error={tasks.error} /></div>
          ) : !tasks.data ? (
            <div className="space-y-3 p-5"><Skeleton className="h-20" /><Skeleton className="h-20" /></div>
          ) : tasks.data.length === 0 ? (
            <EmptyState icon={<Wrench className="h-10 w-10" />} title="Kayıtlı tadilat yok" text="Soldaki formdan yeni bir iş ekleyin veya Demo Senaryolarını çalıştırın." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {tasks.data.map((t) => (
                <li key={t.id} className="flex items-start gap-3 px-5 py-4">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-slate-800">{t.title}</span>
                      <NoiseBadge level={t.noise_level} />
                      {t.blocks_room && <Badge className="bg-red-100 text-red-800 ring-red-200">Sınıf kapalı</Badge>}
                      <Badge>{t.scheduling_mode === "FIXED" ? "Sabit" : "Esnek"}</Badge>
                    </div>
                    <p className="mt-1 text-sm text-slate-600">{t.location_label} · <b>{t.when}</b></p>
                    {t.description && <p className="mt-0.5 text-xs text-slate-500">{t.description}</p>}
                    <p className="mt-1 text-xs text-slate-400">
                      Etkilenen: {t.affected_rooms?.map((a) => a.room_code).join(", ") || "yok"} · Sınıflandırma: {SOURCE_LABEL[t.classification_source]}
                    </p>
                  </div>
                  <Button variant="ghost" className="text-red-600 hover:bg-red-50" onClick={() => setToDelete(t.id)} aria-label="Sil">
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Modal open={toDelete !== null} onClose={() => setToDelete(null)} title="Tadilat silinsin mi?">
        <p className="text-sm text-slate-600">Kayıt silinecek ve program en az değişiklikle yeniden planlanacak.</p>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setToDelete(null)}>Vazgeç</Button>
          <Button
            variant="danger"
            loading={del.isPending}
            onClick={() => {
              if (toDelete !== null) del.mutate(toDelete);
              setToDelete(null);
            }}
          >
            <Trash2 className="h-4 w-4" /> Sil
          </Button>
        </div>
      </Modal>

      <Modal open={!!result} onClose={() => setResult(null)} title={result?.title ?? ""} wide>
        {result && (
          <div className="space-y-5">
            <SolveSummary result={result.result} />
            {result.result.notifications.length > 0 && (
              <div>
                <p className="mb-2 text-sm font-semibold text-slate-700">Üretilen bildirimler</p>
                <NotificationPreview items={result.result.notifications} />
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
