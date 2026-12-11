import { useMutation, useQuery } from "@tanstack/react-query";
import { AlertTriangle, Cpu, Minus, Plus, Save } from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import { NotificationPreview, SolveSummary } from "../components/Results";
import { useToast } from "../components/Toast";
import { Badge, Button, Card, ErrorCard, Modal, PageHeader, Skeleton } from "../components/ui";
import { EQUIPMENT_LABEL } from "../lib/constants";
import { useInvalidateAll } from "../lib/hooks";
import type { Equipment, EquipmentPatchResponse } from "../types";

function Row({ e, onSaved }: { e: Equipment; onSaved: (r: EquipmentPatchResponse) => void }) {
  const toast = useToast();
  const [val, setVal] = useState(e.working_count);
  const [synced, setSynced] = useState(e.working_count);
  if (synced !== e.working_count) {
    setSynced(e.working_count);
    setVal(e.working_count);
  }
  const save = useMutation({
    mutationFn: () => api.patchEquipment(e.id, val),
    onSuccess: onSaved,
    onError: (err: Error) => toast("error", err.message),
  });
  const pct = e.total_count ? (val / e.total_count) * 100 : 0;
  const bar = pct >= 100 ? "bg-emerald-500" : pct >= 75 ? "bg-yellow-400" : "bg-red-500";
  const dirty = val !== e.working_count;
  return (
    <tr className="align-middle">
      <td className="px-4 py-3">
        <div className="font-semibold text-slate-800">{e.room_code}</div>
        <div className="text-xs text-slate-500">{e.room_name}</div>
      </td>
      <td className="px-4 py-3 text-sm">{EQUIPMENT_LABEL[e.equipment_type]}</td>
      <td className="px-4 py-3 text-sm font-medium">{e.total_count}</td>
      <td className="px-4 py-3">
        <div className="flex items-center gap-1">
          <button className="rounded-lg p-1.5 ring-1 ring-slate-300 hover:bg-slate-50 disabled:opacity-40" onClick={() => setVal((v) => Math.max(0, v - 1))} disabled={val <= 0} aria-label="Azalt">
            <Minus className="h-3.5 w-3.5" />
          </button>
          <input
            type="number"
            min={0}
            max={e.total_count}
            value={val}
            onChange={(ev) => setVal(Math.max(0, Math.min(e.total_count, Number(ev.target.value) || 0)))}
            className="w-16 rounded-lg border border-slate-300 px-2 py-1 text-center text-sm"
          />
          <button className="rounded-lg p-1.5 ring-1 ring-slate-300 hover:bg-slate-50 disabled:opacity-40" onClick={() => setVal((v) => Math.min(e.total_count, v + 1))} disabled={val >= e.total_count} aria-label="Artır">
            <Plus className="h-3.5 w-3.5" />
          </button>
        </div>
      </td>
      <td className="w-56 px-4 py-3">
        <div className="h-2.5 overflow-hidden rounded-full bg-slate-100">
          <div className={`h-full rounded-full transition-all ${bar}`} style={{ width: `${pct}%` }} />
        </div>
        <div className="mt-1 text-xs text-slate-500">%{Math.round(pct)} çalışıyor · {e.total_count - val} arızalı</div>
      </td>
      <td className="px-4 py-3 text-right">
        <Button variant={dirty ? "primary" : "secondary"} disabled={!dirty} loading={save.isPending} onClick={() => save.mutate()}>
          <Save className="h-4 w-4" /> Kaydet
        </Button>
      </td>
    </tr>
  );
}

export default function EquipmentPage() {
  const toast = useToast();
  const invalidate = useInvalidateAll();
  const q = useQuery({ queryKey: ["equipment"], queryFn: api.equipment });
  const [res, setRes] = useState<EquipmentPatchResponse | null>(null);
  const [showProj, setShowProj] = useState(false);

  const onSaved = (r: EquipmentPatchResponse) => {
    invalidate();
    if (r.result || r.warnings.length) setRes(r);
    toast(r.warnings.length ? "info" : "success", r.warnings.length ? "Ekipman yetersizliği tespit edildi; program güncellendi." : "Ekipman sayısı kaydedildi.");
  };

  const items = (q.data?.items ?? []).filter((e) => showProj || e.equipment_type !== "PROJEKTOR");

  return (
    <div>
      <PageHeader
        title="Ekipman"
        subtitle="Çalışan ekipman sayısını güncelleyin. Derse yetmeyen bir laboratuvar varsa ders otomatik olarak uygun laba taşınır."
        actions={
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input type="checkbox" className="h-4 w-4 accent-indigo-600" checked={showProj} onChange={(e) => setShowProj(e.target.checked)} />
            Projektörleri de göster
          </label>
        }
      />
      {q.data && q.data.issues.length > 0 && (
        <div className="mb-5 grid gap-3 md:grid-cols-2">
          {q.data.issues.map((i) => (
            <div key={i.equipment_id} className={`flex items-start gap-3 rounded-2xl border p-4 text-sm ${i.insufficient ? "border-red-200 bg-red-50 text-red-900" : "border-yellow-200 bg-yellow-50 text-yellow-900"}`}>
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
              <div>
                <b>{i.room_code} {i.room_name}</b>: {i.working_count}/{i.total_count} {EQUIPMENT_LABEL[i.equipment_type]} çalışıyor.
                <div className="mt-0.5 text-xs opacity-80">
                  {i.courses.length ? i.courses.map((c) => `${c.course_code} (${c.students} öğr.) ${c.sufficient ? "✓ yetiyor" : "✗ yetmiyor"}`).join(" · ") : "Bu odada ilgili ekipmanı kullanan ders yok."}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
      {q.isError ? (
        <ErrorCard error={q.error} />
      ) : !q.data ? (
        <Skeleton className="h-80" />
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Oda</th>
                <th className="px-4 py-3">Tür</th>
                <th className="px-4 py-3">Toplam</th>
                <th className="px-4 py-3">Çalışan</th>
                <th className="px-4 py-3">Durum</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((e) => <Row key={e.id} e={e} onSaved={onSaved} />)}
            </tbody>
          </table>
        </Card>
      )}

      <Modal open={!!res} onClose={() => setRes(null)} title={<span className="flex items-center gap-2"><Cpu className="h-5 w-5 text-yellow-500" /> Ekipman güncellemesi</span>} wide>
        {res && (
          <div className="space-y-4">
            {res.warnings.map((w) => (
              <div key={w} className="flex items-center gap-2 rounded-xl border border-yellow-300 bg-yellow-50 px-3 py-2 text-sm text-yellow-900">
                <AlertTriangle className="h-4 w-4" /> {w}
              </div>
            ))}
            {res.result ? <SolveSummary result={res.result} /> : <Badge>Yeniden planlama gerekmedi</Badge>}
            <div>
              <p className="mb-2 text-sm font-semibold text-slate-700">Bildirimler</p>
              <NotificationPreview items={[...(res.result?.notifications ?? []), ...res.notifications]} />
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
