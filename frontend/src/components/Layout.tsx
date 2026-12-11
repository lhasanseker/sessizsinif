import { useQuery } from "@tanstack/react-query";
import {
  Bell,
  Bot,
  CalendarDays,
  Cpu,
  History,
  LayoutDashboard,
  Map,
  PlayCircle,
  Volume2,
  VolumeX,
  Wrench,
} from "lucide-react";
import type { ReactNode } from "react";
import { Link, NavLink } from "react-router-dom";
import { api } from "../api/client";
import { AssistantPanel } from "./AssistantPanel";

const NAV = [
  { to: "/", label: "Gösterge Paneli", icon: LayoutDashboard },
  { to: "/floor-plan", label: "Kat Planı", icon: Map },
  { to: "/schedule", label: "Haftalık Program", icon: CalendarDays },
  { to: "/maintenance", label: "Tadilat ve Arıza", icon: Wrench },
  { to: "/equipment", label: "Ekipman", icon: Cpu },
  { to: "/notifications", label: "Bildirimler", icon: Bell },
  { to: "/changelog", label: "Değişiklik Geçmişi", icon: History },
  { to: "/scenarios", label: "Demo Senaryoları", icon: PlayCircle },
];

export function Layout({ children }: { children: ReactNode }) {
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 15000 });
  const notes = useQuery({ queryKey: ["notifications", "all"], queryFn: () => api.notifications(), refetchInterval: 15000 });
  const unread = notes.data?.unread_count ?? 0;
  const gemini = health.data?.ai_mode === "GEMINI";

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-800">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-slate-200 bg-white lg:flex">
        <Link to="/" className="flex items-center gap-2.5 px-6 py-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow">
            <VolumeX className="h-5 w-5" />
          </div>
          <div>
            <div className="text-lg font-bold tracking-tight text-slate-900">SessizSınıf</div>
            <div className="-mt-0.5 text-[11px] text-slate-400">Gürültü duyarlı planlama</div>
          </div>
        </Link>
        <nav className="flex-1 space-y-0.5 px-3">
          {NAV.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                  isActive ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                }`
              }
            >
              <Icon className="h-[18px] w-[18px]" />
              {label}
              {to === "/notifications" && unread > 0 && (
                <span className="ml-auto rounded-full bg-red-500 px-1.5 text-[11px] font-semibold text-white">{unread}</span>
              )}
            </NavLink>
          ))}
        </nav>
        <div className="m-3 rounded-xl bg-slate-50 p-3 text-[11px] leading-relaxed text-slate-500">
          Mühendislik Fakültesi B Blok · 18 oda · 3 kat
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-slate-200 bg-white/85 px-6 py-3 backdrop-blur">
          <div className="flex items-center gap-2 lg:hidden">
            <VolumeX className="h-5 w-5 text-indigo-600" />
            <span className="font-bold">SessizSınıf</span>
          </div>
          <nav className="flex gap-1 overflow-x-auto lg:hidden">
            {NAV.map(({ to, icon: Icon, label }) => (
              <NavLink key={to} to={to} end={to === "/"} title={label} className={({ isActive }) => `rounded-lg p-2 ${isActive ? "bg-indigo-50 text-indigo-700" : "text-slate-500"}`}>
                <Icon className="h-4 w-4" />
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <span className="hidden items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700 ring-1 ring-indigo-200 sm:inline-flex">
              Plan v{health.data?.plan_version ?? "–"}
            </span>
            <span
              title={gemini ? `Model: ${health.data?.ai_model}` : "GEMINI_API_KEY tanımlı değil; kural tabanlı sınıflandırıcı ve asistan kullanılıyor"}
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ring-1 ${
                gemini ? "bg-violet-50 text-violet-700 ring-violet-200" : "bg-slate-100 text-slate-600 ring-slate-200"
              }`}
            >
              <Bot className="h-3.5 w-3.5" />
              {health.isError ? "Sunucu bağlantısı yok" : gemini ? "AI: Gemini" : "AI: Kural tabanlı mod"}
            </span>
            <Link to="/notifications" className="relative rounded-full p-2 text-slate-500 hover:bg-slate-100" aria-label="Bildirimler">
              <Bell className="h-5 w-5" />
              {unread > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-5 min-w-[20px] items-center justify-center rounded-full bg-red-500 px-1 text-[11px] font-bold text-white">
                  {unread > 99 ? "99+" : unread}
                </span>
              )}
            </Link>
          </div>
        </header>
        {health.isError && (
          <div className="mx-6 mt-4 flex items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-800">
            <Volume2 className="h-4 w-4" /> Backend'e ulaşılamıyor. Sunucunun 8000 portunda çalıştığından emin olun.
          </div>
        )}
        <main className="mx-auto w-full max-w-[1500px] flex-1 px-6 py-6">{children}</main>
      </div>
      <AssistantPanel />
    </div>
  );
}
