import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ArrowRight, Building2, CalendarCheck, Cpu, History, MoveRight, PlayCircle, Volume2, Wrench } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { Badge, Card, CardHeader, EmptyState, ErrorCard, NoiseBadge, PageHeader, Skeleton } from "../components/ui";
import { EQUIPMENT_LABEL, formatDate } from "../lib/constants";

function Kpi({ label, value, sub, icon, tone }: { label: string; value: ReactNode; sub?: string; icon: ReactNode; tone: string }) {
  return (
    <Card className="p-5">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
          <p className="mt-2 text-3xl font-bold text-slate-900">{value}</p>
          {sub && <p className="mt-1 text-xs text-slate-400">{sub}</p>}
        </div>
        <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${tone}`}>{icon}</div>
      </div>
    </Card>
  );
}

export default function DashboardPage() {
  const q = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard });

  if (q.isError) return <ErrorCard error={q.error} title="Gösterge paneli yüklenemedi" />;
  const d = q.data;

  return (
    <div>
      <PageHeader
        title="Gösterge Paneli"
        subtitle="Mühendislik Fakültesi B Blok — gürültü ve arıza duyarlı haftalık ders planı"
        actions={
          <Link to="/floor-plan" className="inline-flex items-center gap-2 rounded-xl bg-white px-3.5 py-2 text-sm font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-50">
            Kat planını aç <ArrowRight className="h-4 w-4" />
          </Link>
        }
      />

      <Link
        to="/scenarios"
        className="group mb-6 flex items-center gap-5 overflow-hidden rounded-2xl bg-gradient-to-r from-indigo-600 via-violet-600 to-fuchsia-600 p-6 text-white shadow-lg transition hover:shadow-xl"
      >
        <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-white/15">
          <PlayCircle className="h-8 w-8" />
        </div>
        <div className="flex-1">
          <p className="text-lg font-bold">Demo Senaryoları</p>
          <p className="text-sm text-white/80">
            Duvar kırma, sessiz priz arızası, asfalt çalışması, lab arızası ve esnek tadilat — tek tıkla çalıştırın, değişiklikleri gerekçesiyle görün.
          </p>
        </div>
        <MoveRight className="h-6 w-6 transition group-hover:translate-x-1" />
      </Link>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
        {!d ? (
          Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-32" />)
        ) : (
          <>
            <Kpi label="Toplam oturum" value={d.kpis.total_sessions} sub="haftalık ders oturumu" icon={<CalendarCheck className="h-5 w-5 text-blue-600" />} tone="bg-blue-50" />
            <Kpi label="Kullanılan oda" value={`${d.kpis.used_rooms}/${d.kpis.total_rooms}`} sub="en az bir dersi olan" icon={<Building2 className="h-5 w-5 text-indigo-600" />} tone="bg-indigo-50" />
            <Kpi label="Aktif tadilat" value={d.kpis.active_maintenance} sub="planlı / süren işler" icon={<Wrench className="h-5 w-5 text-orange-600" />} tone="bg-orange-50" />
            <Kpi label="Etkilenen oda" value={d.kpis.affected_rooms} sub="gürültü / kullanım dışı" icon={<Volume2 className="h-5 w-5 text-red-600" />} tone="bg-red-50" />
            <Kpi label="Taşınan ders" value={d.kpis.moved_this_week} sub="bu hafta, gerekçeli" icon={<History className="h-5 w-5 text-violet-600" />} tone="bg-violet-50" />
            <Kpi label="Ekipman uyarısı" value={d.kpis.equipment_warnings} sub="arızalı ekipmanlı oda" icon={<Cpu className="h-5 w-5 text-yellow-600" />} tone="bg-yellow-50" />
          </>
        )}
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader title="Son Değişiklikler" icon={<History className="h-4 w-4 text-indigo-500" />} action={<Link to="/changelog" className="text-xs font-medium text-indigo-600 hover:underline">Tümü</Link>} />
          {!d ? (
            <div className="p-5"><Skeleton className="h-40" /></div>
          ) : d.recent_changes.length === 0 ? (
            <EmptyState title="Henüz değişiklik yok" />
          ) : (
            <ul className="divide-y divide-slate-100">
              {d.recent_changes.map((c) => (
                <li key={c.id} className="flex items-start gap-3 px-5 py-3.5">
                  <Badge className="bg-indigo-100 text-indigo-800 ring-indigo-200">v{c.plan_version}</Badge>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-slate-800">{c.trigger}</p>
                    <p className="text-xs text-slate-500">{c.summary}</p>
                    {c.mode === "REPLAN" && c.changes.length > 0 && (
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {c.changes.slice(0, 6).map((ch) => (
                          <span key={ch.session_id} className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600">
                            {ch.course_code}: {ch.old_room} → <b className="text-emerald-700">{ch.new_room}</b>
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <span className="shrink-0 text-xs text-slate-400">{formatDate(c.created_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader title="Aktif Tadilatlar" icon={<Wrench className="h-4 w-4 text-orange-500" />} action={<Link to="/maintenance" className="text-xs font-medium text-indigo-600 hover:underline">Yönet</Link>} />
            {!d ? (
              <div className="p-5"><Skeleton className="h-24" /></div>
            ) : d.active_maintenance.length === 0 ? (
              <EmptyState title="Aktif tadilat yok" text="Tüm sınıflar ders işlemeye uygun." />
            ) : (
              <ul className="divide-y divide-slate-100">
                {d.active_maintenance.map((t) => (
                  <li key={t.id} className="px-5 py-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-medium text-slate-800">{t.title}</span>
                      <NoiseBadge level={t.noise_level} />
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {t.location_label} · {t.when} {t.scheduling_mode === "FLEXIBLE" && "· esnek"}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <CardHeader title="Ekipman Uyarıları" icon={<AlertTriangle className="h-4 w-4 text-yellow-500" />} action={<Link to="/equipment" className="text-xs font-medium text-indigo-600 hover:underline">Ekipman</Link>} />
            {!d ? (
              <div className="p-5"><Skeleton className="h-20" /></div>
            ) : d.equipment_issues.length === 0 ? (
              <EmptyState title="Ekipman sorunu yok" text="Tüm laboratuvarlar tam kapasite çalışıyor." />
            ) : (
              <ul className="divide-y divide-slate-100">
                {d.equipment_issues.map((i) => (
                  <li key={i.equipment_id} className="px-5 py-3 text-sm">
                    <div className="flex items-center justify-between">
                      <span className="font-medium">{i.room_code} · {i.room_name}</span>
                      <Badge className={i.insufficient ? "bg-red-100 text-red-800 ring-red-200" : "bg-yellow-100 text-yellow-800 ring-yellow-200"}>
                        {i.working_count}/{i.total_count} {EQUIPMENT_LABEL[i.equipment_type]}
                      </Badge>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {i.broken_count} arızalı · {i.courses.length ? i.courses.map((c) => `${c.course_code} (${c.students})`).join(", ") : "atanmış ders yok"}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
