import { useQuery } from "@tanstack/react-query";
import { History, Wand2 } from "lucide-react";
import { api } from "../api/client";
import { ChangeTable } from "../components/Results";
import { Badge, Card, EmptyState, ErrorCard, PageHeader, Skeleton } from "../components/ui";
import { formatDate } from "../lib/constants";

export default function ChangeLogPage() {
  const q = useQuery({ queryKey: ["changelog"], queryFn: api.changelog });
  return (
    <div>
      <PageHeader title="Değişiklik Geçmişi" subtitle="Her plan versiyonu, onu tetikleyen olay ve önce → sonra karşılaştırmasıyla." />
      {q.isError ? (
        <ErrorCard error={q.error} />
      ) : !q.data ? (
        <div className="space-y-4"><Skeleton className="h-32" /><Skeleton className="h-32" /></div>
      ) : q.data.length === 0 ? (
        <Card><EmptyState icon={<History className="h-10 w-10" />} title="Henüz kayıt yok" /></Card>
      ) : (
        <ol className="relative space-y-5 border-l-2 border-indigo-100 pl-6">
          {q.data.map((c) => (
            <li key={c.id} className="relative">
              <span className={`absolute -left-[34px] top-4 flex h-5 w-5 items-center justify-center rounded-full ring-4 ring-slate-50 ${c.mode === "FULL" ? "bg-violet-500" : "bg-indigo-500"}`}>
                {c.mode === "FULL" && <Wand2 className="h-3 w-3 text-white" />}
              </span>
              <Card className="p-5">
                <div className="mb-3 flex flex-wrap items-center gap-2">
                  <Badge className="bg-indigo-100 text-indigo-800 ring-indigo-200">Plan v{c.plan_version}</Badge>
                  <Badge>{c.mode === "FULL" ? "Tam çözüm" : "En az değişiklikle yeniden planlama"}</Badge>
                  <span className="text-xs text-slate-400">{formatDate(c.created_at)}</span>
                </div>
                <p className="font-semibold text-slate-800">{c.trigger}</p>
                <p className="mb-3 text-sm text-slate-500">{c.summary}</p>
                {(c.mode === "REPLAN" || c.changes.length > 0) && <ChangeTable changes={c.changes} />}
              </Card>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
