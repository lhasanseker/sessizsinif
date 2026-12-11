// Tipli API istemcisi. Tüm istekler Vite proxy'si üzerinden /api -> :8000'e gider.
import type {
  ChangeLogEntry,
  ChatResponse,
  Classification,
  Course,
  Dashboard,
  EquipmentList,
  EquipmentPatchResponse,
  Explanation,
  Grid,
  Health,
  Instructor,
  MaintenanceCreateResponse,
  MaintenanceInput,
  MaintenanceTask,
  Notification,
  Room,
  RoomDetail,
  ScenarioCard,
  ScenarioResult,
  ScheduleRow,
  SolveResult,
} from "../types";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    });
  } catch {
    throw new ApiError("Sunucuya ulaşılamıyor. Backend (port 8000) çalışıyor mu?", 0);
  }
  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }
  if (!res.ok) {
    const detail = (data as { detail?: unknown } | null)?.detail;
    const msg = typeof detail === "string" ? detail : `İstek başarısız oldu (HTTP ${res.status}).`;
    throw new ApiError(msg, res.status);
  }
  return data as T;
}

const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

function qs(params: Record<string, string | number | undefined | null | boolean>): string {
  const p = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  });
  const s = p.toString();
  return s ? `?${s}` : "";
}

export const api = {
  health: () => request<Health>("/health"),
  dashboard: () => request<Dashboard>("/dashboard"),
  rooms: () => request<Room[]>("/rooms"),
  room: (id: number) => request<RoomDetail>(`/rooms/${id}`),
  courses: () => request<Course[]>("/courses"),
  instructors: () => request<Instructor[]>("/instructors"),
  schedule: (f: { room_id?: number; instructor_id?: number; course_id?: number; day?: number } = {}) =>
    request<ScheduleRow[]>(`/schedule${qs(f)}`),
  grid: (day: number, slot: number) => request<Grid>(`/schedule/grid${qs({ day, slot })}`),
  solve: () => post<SolveResult>("/schedule/solve"),
  replan: () => post<SolveResult>("/schedule/replan", { trigger: "Kullanıcı yeniden planlama istedi" }),
  lock: (id: number) => post<{ id: number; locked: boolean }>(`/schedule/assignments/${id}/lock`),
  unlock: (id: number) => post<{ id: number; locked: boolean }>(`/schedule/assignments/${id}/unlock`),
  explain: (id: number, natural = false) => request<Explanation>(`/schedule/assignments/${id}/explain${qs({ natural })}`),
  classify: (body: { title: string; description: string; location: string }) =>
    post<Classification>("/maintenance/classify", body),
  previewImpact: (body: MaintenanceInput) =>
    post<{
      affected_rooms: { room_id: number; room_code: string; relation: string; text: string }[];
      site_room_ids: number[];
      affected_lessons: { course_code: string; room_code: string; when: string }[];
    }>("/maintenance/preview-impact", body),
  maintenance: () => request<MaintenanceTask[]>("/maintenance"),
  createMaintenance: (body: MaintenanceInput) => post<MaintenanceCreateResponse>("/maintenance", body),
  deleteMaintenance: (id: number) =>
    request<{ deleted_id: number; result: SolveResult }>(`/maintenance/${id}`, { method: "DELETE" }),
  equipment: () => request<EquipmentList>("/equipment"),
  patchEquipment: (id: number, working_count: number) =>
    request<EquipmentPatchResponse>(`/equipment/${id}`, { method: "PATCH", body: JSON.stringify({ working_count }) }),
  notifications: (recipient_type?: string) =>
    request<{ items: Notification[]; unread_count: number }>(`/notifications${qs({ recipient_type })}`),
  readNotification: (id: number) => post<Notification>(`/notifications/${id}/read`),
  readAll: () => post<{ ok: boolean }>("/notifications/read-all"),
  changelog: () => request<ChangeLogEntry[]>("/changelog"),
  scenarios: () => request<ScenarioCard[]>("/scenarios"),
  runScenario: (key: string) => post<ScenarioResult>(`/scenarios/${key}/run`),
  resetScenarios: () => post<SolveResult>("/scenarios/reset"),
  chat: (message: string) => post<ChatResponse>("/assistant/chat", { message }),
};
