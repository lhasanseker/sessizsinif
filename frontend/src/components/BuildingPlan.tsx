// B Blok kat planı: her katta üstte kuzey odaları, ortada koridor, altta güney
// odaları ve güneyde Kampüs Caddesi. Hem büyük kat planı hem mini önizleme kullanır.
import type { ReactNode } from "react";
import { FLOOR_LABEL } from "../lib/constants";

export interface PlanRoom {
  id: number;
  code: string;
  floor: number;
  grid_x: number;
  grid_y: number; // 0 kuzey, 1 güney
}

interface Props {
  rooms: PlanRoom[];
  colorFor: (id: number) => string;
  contentFor?: (id: number) => ReactNode;
  pulseIds?: Set<number>;
  rippleIds?: Set<number>;
  selectedId?: number | null;
  onHover?: (id: number | null, e?: React.MouseEvent) => void;
  onClick?: (id: number) => void;
  compact?: boolean;
  roadActive?: boolean;
  floors?: number[];
}

export function BuildingPlan({
  rooms,
  colorFor,
  contentFor,
  pulseIds,
  rippleIds,
  selectedId,
  onHover,
  onClick,
  compact = false,
  roadActive = false,
  floors = [2, 1, 0],
}: Props) {
  const byFloor = (f: number, row: number) =>
    rooms.filter((r) => r.floor === f && r.grid_y === row).sort((a, b) => a.grid_x - b.grid_x);

  const roomBox = (r: PlanRoom) => {
    const pulse = pulseIds?.has(r.id);
    const ripple = rippleIds?.has(r.id);
    return (
      <button
        key={r.id}
        type="button"
        onMouseEnter={(e) => onHover?.(r.id, e)}
        onMouseMove={(e) => onHover?.(r.id, e)}
        onMouseLeave={() => onHover?.(null)}
        onClick={() => onClick?.(r.id)}
        className={`relative flex-1 overflow-visible rounded-xl border-2 text-left transition-all duration-300 ${
          compact ? "min-h-[34px] px-1.5 py-1" : "min-h-[92px] px-3 py-2 hover:-translate-y-0.5 hover:shadow-md"
        } ${colorFor(r.id)} ${pulse ? "animate-pulseRed" : ""} ${
          selectedId === r.id ? "ring-4 ring-indigo-400 ring-offset-2" : ""
        } ${onClick ? "cursor-pointer" : "cursor-default"} ${ripple ? "z-10" : ""}`}
      >
        {ripple && (
          <span className="pointer-events-none absolute inset-0 flex items-center justify-center">
            <span className="absolute h-full w-full animate-ripple rounded-full border-4 border-orange-400/70" />
            <span
              className="absolute h-full w-full animate-ripple rounded-full border-4 border-red-400/60"
              style={{ animationDelay: "0.6s" }}
            />
            <span
              className="absolute h-full w-full animate-ripple rounded-full border-4 border-red-300/50"
              style={{ animationDelay: "1.2s" }}
            />
          </span>
        )}
        <span className={`relative block font-bold ${compact ? "text-[11px]" : "text-sm"}`}>{r.code}</span>
        {!compact && contentFor && <span className="relative mt-1 block text-xs leading-snug">{contentFor(r.id)}</span>}
      </button>
    );
  };

  return (
    <div className={compact ? "space-y-2" : "space-y-5"}>
      {floors.map((f) => (
        <div key={f} className={compact ? "" : "rounded-2xl border border-slate-200 bg-slate-50/60 p-4"}>
          <div className={`mb-1.5 flex items-center justify-between ${compact ? "text-[10px]" : "text-xs"} font-semibold uppercase tracking-wide text-slate-500`}>
            <span>{FLOOR_LABEL[f]}</span>
            {!compact && f === floors[0] && <span className="font-normal normal-case text-slate-400">↑ Kuzey cephe</span>}
          </div>
          <div className={`flex ${compact ? "gap-1" : "gap-3"}`}>{byFloor(f, 0).map(roomBox)}</div>
          <div
            className={`my-1.5 flex items-center justify-center rounded-md bg-slate-200/70 font-medium uppercase tracking-[0.3em] text-slate-400 ${
              compact ? "h-3 text-[7px]" : "h-6 text-[10px]"
            }`}
          >
            {!compact && "Koridor"}
          </div>
          <div className={`flex ${compact ? "gap-1" : "gap-3"}`}>{byFloor(f, 1).map(roomBox)}</div>
        </div>
      ))}
      <div
        className={`relative flex items-center justify-center overflow-hidden rounded-xl font-semibold ${
          compact ? "h-5 text-[10px]" : "h-12 text-sm"
        } ${roadActive ? "bg-red-600 text-white" : "bg-slate-700 text-slate-100"}`}
      >
        <span className="absolute inset-x-0 top-1/2 h-0.5 -translate-y-1/2 bg-[repeating-linear-gradient(90deg,#facc15_0_24px,transparent_24px_48px)] opacity-70" />
        <span className={`relative rounded px-2 ${roadActive ? "bg-red-600" : "bg-slate-700"}`}>
          Kampüs Caddesi 🚧 {roadActive && !compact ? "— iş makineleri çalışıyor" : ""}
        </span>
      </div>
    </div>
  );
}

/** Etkilenen odaları gösteren mini kat planı (tadilat önizlemesi ve senaryo sonuçları). */
export function MiniPlan({
  rooms,
  siteIds,
  affectedIds,
  road = false,
}: {
  rooms: PlanRoom[];
  siteIds: number[];
  affectedIds: number[];
  road?: boolean;
}) {
  const site = new Set(siteIds);
  const aff = new Set(affectedIds);
  return (
    <div>
      <BuildingPlan
        compact
        rooms={rooms}
        roadActive={road}
        rippleIds={site}
        colorFor={(id) =>
          site.has(id)
            ? "bg-orange-200 border-orange-500 text-orange-900"
            : aff.has(id)
              ? "bg-red-100 border-red-400 text-red-800"
              : "bg-white border-slate-200 text-slate-400"
        }
      />
      <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-slate-500">
        <span className="flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-sm bg-orange-400" /> Tadilat yapılan</span>
        <span className="flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-sm bg-red-400" /> Gürültüden etkilenen</span>
        <span className="flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-sm border border-slate-300 bg-white" /> Etkilenmeyen</span>
      </div>
    </div>
  );
}
