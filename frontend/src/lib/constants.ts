import type { NoiseLevel, RecipientType, RoomStatus, RoomType } from "../types";

export const DAYS = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma"];
export const DAYS_SHORT = ["Pzt", "Sal", "Çar", "Per", "Cum"];
export const SLOTS = [0, 1, 2, 3, 4, 5, 6, 7];
export const slotLabel = (s: number) => `${String(9 + s).padStart(2, "0")}:00`;
export const rangeLabel = (s: number, d: number) => `${slotLabel(s)}–${String(9 + s + d).padStart(2, "0")}:00`;

export const FLOOR_LABEL = ["Zemin Kat", "1. Kat", "2. Kat"];

export const ROOM_TYPE_LABEL: Record<RoomType, string> = {
  CLASSROOM: "Derslik",
  AMPHI: "Amfi",
  LAB_COMPUTER: "Bilgisayar Lab",
  LAB_ELECTRONICS: "Elektronik Lab",
};

export const EQUIPMENT_LABEL: Record<string, string> = {
  PC: "Bilgisayar",
  DENEY_SETI: "Deney Seti",
  PROJEKTOR: "Projektör",
};

export const NOISE_LABEL: Record<NoiseLevel, string> = {
  SILENT: "Sessiz",
  MEDIUM: "Orta gürültü",
  HIGH: "Yüksek gürültü",
};

export const NOISE_BADGE: Record<NoiseLevel, string> = {
  SILENT: "bg-emerald-100 text-emerald-800 ring-emerald-200",
  MEDIUM: "bg-amber-100 text-amber-800 ring-amber-200",
  HIGH: "bg-red-100 text-red-800 ring-red-200",
};

export const RECIPIENT_LABEL: Record<RecipientType, string> = {
  INSTRUCTOR: "Hoca",
  STUDENTS: "Öğrenciler",
  FACILITY: "Tesis Birimi",
};

// Renk dili: yeşil boş, mavi ders, kırmızı gürültü, turuncu tadilat, sarı ekipman, gri kapalı.
export const STATUS_STYLE: Record<RoomStatus, { box: string; dot: string; label: string }> = {
  FREE: { box: "bg-emerald-50 border-emerald-300 text-emerald-900", dot: "bg-emerald-500", label: "Boş / uygun" },
  OCCUPIED: { box: "bg-blue-50 border-blue-300 text-blue-900", dot: "bg-blue-500", label: "Ders var" },
  NOISE_BLOCKED: { box: "bg-red-50 border-red-400 text-red-900", dot: "bg-red-500", label: "Gürültüden etkilenmiş" },
  MAINTENANCE: { box: "bg-orange-100 border-orange-400 text-orange-900", dot: "bg-orange-500", label: "Tadilat yapılan oda" },
  EQUIPMENT_WARNING: { box: "bg-yellow-50 border-yellow-400 text-yellow-900", dot: "bg-yellow-400", label: "Ekipman uyarısı" },
  CLOSED: { box: "bg-slate-100 border-slate-300 text-slate-500", dot: "bg-slate-400", label: "Kapalı" },
};

export const SOURCE_LABEL: Record<string, string> = {
  GEMINI: "Gemini",
  RULES: "Kural tabanlı",
  MANUAL: "Elle girildi",
};

// Ders kodundan sabit bir renk (programda blokları ayırt etmek için).
const PALETTE = [
  "bg-blue-100 border-blue-300 text-blue-900",
  "bg-indigo-100 border-indigo-300 text-indigo-900",
  "bg-sky-100 border-sky-300 text-sky-900",
  "bg-violet-100 border-violet-300 text-violet-900",
  "bg-cyan-100 border-cyan-300 text-cyan-900",
  "bg-teal-100 border-teal-300 text-teal-900",
  "bg-fuchsia-100 border-fuchsia-300 text-fuchsia-900",
  "bg-slate-100 border-slate-300 text-slate-900",
];
export function courseColor(code: string): string {
  let h = 0;
  for (const ch of code) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return PALETTE[h % PALETTE.length];
}

export function formatDate(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleString("tr-TR", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

/** İşin yapıldığı sınıfın etkin durumu: orta/yüksek gürültüde sınıf her zaman kullanılamaz. */
export function siteStatus(level: NoiseLevel, blocksRoom: boolean): { blocked: boolean; label: string } {
  if (blocksRoom) return { blocked: true, label: "Sınıf kullanılamaz (arıza)" };
  if (level !== "SILENT") return { blocked: true, label: "İş yapılan sınıf kullanılamaz (gürültü)" };
  return { blocked: false, label: "Sınıf kullanılabilir" };
}
