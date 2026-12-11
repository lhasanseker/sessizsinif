import { useMutation, useQuery } from "@tanstack/react-query";
import { Bell, CheckCheck } from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import { NotificationItem } from "../components/Results";
import { useToast } from "../components/Toast";
import { Button, Card, EmptyState, ErrorCard, PageHeader, Skeleton } from "../components/ui";
import { formatDate } from "../lib/constants";
import { useInvalidateAll } from "../lib/hooks";

const FILTERS = [
  { key: "", label: "Tümü" },
  { key: "INSTRUCTOR", label: "Hocalar" },
  { key: "STUDENTS", label: "Öğrenciler" },
  { key: "FACILITY", label: "Tesis Birimi" },
];

export default function NotificationsPage() {
  const toast = useToast();
  const invalidate = useInvalidateAll();
  const [filter, setFilter] = useState("");
  const q = useQuery({ queryKey: ["notifications", filter], queryFn: () => api.notifications(filter || undefined) });
  const readOne = useMutation({ mutationFn: api.readNotification, onSuccess: () => invalidate() });
  const readAll = useMutation({
    mutationFn: api.readAll,
    onSuccess: () => {
      invalidate();
      toast("success", "Tüm bildirimler okundu olarak işaretlendi.");
    },
  });

  return (
    <div>
      <PageHeader
        title="Bildirimler"
        subtitle="Taşınan her ders için hocaya ve öğrencilere gerekçeli bildirim üretilir (e-posta gönderilmez, burada tutulur)."
        actions={
          <Button variant="secondary" onClick={() => readAll.mutate()} loading={readAll.isPending} disabled={!q.data?.unread_count}>
            <CheckCheck className="h-4 w-4" /> Tümünü okundu işaretle
          </Button>
        }
      />
      <div className="mb-4 flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button
            key={f.key}
            onClick={() => setFilter(f.key)}
            className={`rounded-full px-4 py-1.5 text-sm font-medium ring-1 ${filter === f.key ? "bg-indigo-600 text-white ring-indigo-600" : "bg-white text-slate-600 ring-slate-300 hover:bg-slate-50"}`}
          >
            {f.label}
          </button>
        ))}
        {q.data && <span className="ml-auto self-center text-sm text-slate-500">{q.data.unread_count} okunmamış</span>}
      </div>
      {q.isError ? (
        <ErrorCard error={q.error} />
      ) : !q.data ? (
        <div className="space-y-3"><Skeleton className="h-20" /><Skeleton className="h-20" /></div>
      ) : q.data.items.length === 0 ? (
        <Card><EmptyState icon={<Bell className="h-10 w-10" />} title="Bildirim yok" text="Bir tadilat eklendiğinde veya ekipman arızalandığında bildirimler burada görünür." /></Card>
      ) : (
        <div className="space-y-2.5">
          {q.data.items.map((n) => (
            <div key={n.id} className="group relative">
              <NotificationItem n={n} />
              <div className="absolute right-3 top-3 flex items-center gap-2">
                <span className="text-[11px] text-slate-400">{formatDate(n.created_at)}</span>
                {!n.read && (
                  <button onClick={() => readOne.mutate(n.id)} className="rounded-lg bg-white px-2 py-0.5 text-xs font-medium text-indigo-600 ring-1 ring-indigo-200 hover:bg-indigo-50">
                    Okundu
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
