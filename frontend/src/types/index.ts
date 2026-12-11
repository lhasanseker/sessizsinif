// Backend API'sinin döndürdüğü veri tipleri.

export type NoiseLevel = "SILENT" | "MEDIUM" | "HIGH";
export type RoomType = "CLASSROOM" | "LAB_COMPUTER" | "LAB_ELECTRONICS" | "AMPHI";
export type RoomStatus = "FREE" | "OCCUPIED" | "NOISE_BLOCKED" | "MAINTENANCE" | "EQUIPMENT_WARNING" | "CLOSED";
export type RecipientType = "INSTRUCTOR" | "STUDENTS" | "FACILITY";

export interface Health {
  status: string;
  ai_mode: "GEMINI" | "RULES";
  ai_model: string | null;
  plan_version: number;
  last_status: string;
  last_message: string;
}

export interface Equipment {
  id: number;
  room_id: number;
  room_code: string | null;
  room_name: string | null;
  equipment_type: "PC" | "DENEY_SETI" | "PROJEKTOR";
  total_count: number;
  working_count: number;
}

export interface Room {
  id: number;
  code: string;
  name: string;
  floor: number;
  capacity: number;
  room_type: RoomType;
  facade: "SOUTH" | "NORTH";
  faces_road: boolean;
  grid_x: number;
  grid_y: number;
  is_active: boolean;
  equipment: Equipment[];
}

export interface Neighbor {
  room_id: number;
  room_code: string;
  relation: string;
  relation_label: string;
}

export interface ScheduleRow {
  id: number;
  session_id: number;
  session_index: number;
  course_id: number;
  course_code: string;
  course_name: string;
  student_count: number;
  instructor_id: number;
  instructor_name: string;
  room_id: number;
  room_code: string;
  room_floor: number;
  day: number;
  start_slot: number;
  duration: number;
  when: string;
  locked: boolean;
  plan_version: number;
}

export interface RoomDetail extends Room {
  neighbors: Neighbor[];
  schedule: ScheduleRow[];
}

export interface Course {
  id: number;
  code: string;
  name: string;
  instructor_id: number;
  instructor_name: string;
  student_count: number;
  required_room_type: RoomType;
  required_equipment_type: string | null;
  students_per_equipment: number;
  sessions: { id: number; session_index: number; duration: number }[];
}

export interface Instructor {
  id: number;
  name: string;
  email: string;
}

export interface NoiseReason {
  task_id: number | null;
  task_title: string;
  site: string;
  relation: string;
  relation_label: string;
  noise_level: NoiseLevel;
  when: string;
  text: string;
}

export interface AffectedRoom {
  room_id: number;
  room_code: string;
  relation: string;
  text: string;
}

export interface MaintenanceTask {
  id: number;
  title: string;
  description: string;
  location_type: "ROOM" | "FACADE";
  room_id: number | null;
  room_code: string | null;
  facade: "SOUTH" | "NORTH" | null;
  location_label: string;
  noise_level: NoiseLevel;
  noise_label: string;
  blocks_room: boolean;
  duration: number;
  scheduling_mode: "FIXED" | "FLEXIBLE";
  fixed_day: number | null;
  fixed_start_slot: number | null;
  window_days: number[];
  scheduled_day: number | null;
  scheduled_start_slot: number | null;
  effective_day: number | null;
  effective_start_slot: number | null;
  when: string;
  classification_source: "GEMINI" | "RULES" | "MANUAL";
  classification_reason: string;
  status: string;
  created_at: string | null;
  affected_rooms?: AffectedRoom[];
}

export interface GridRoom {
  room_id: number;
  room_code: string;
  room_name: string;
  floor: number;
  facade: "SOUTH" | "NORTH";
  grid_x: number;
  grid_y: number;
  capacity: number;
  room_type: RoomType;
  status: RoomStatus;
  lesson: ScheduleRow | null;
  reasons: NoiseReason[];
  notes: string[];
  equipment_warning: string | null;
}

export interface GridTask extends MaintenanceTask {
  site_room_ids: number[];
  affected_room_ids: number[];
}

export interface Grid {
  day: number;
  slot: number;
  label: string;
  rooms: GridRoom[];
  active_tasks: GridTask[];
}

export interface Change {
  session_id: number;
  course_id: number;
  course_code: string;
  course_name: string;
  instructor: string;
  duration: number;
  old_room: string;
  old_day: number;
  old_slot: number;
  new_room: string;
  new_day: number;
  new_slot: number;
  old_when: string;
  new_when: string;
  room_changed: boolean;
  time_changed: boolean;
  floor_changed: boolean;
  reason_code: string;
  reason: string;
  explanation: string;
}

export interface Notification {
  id: number;
  recipient_type: RecipientType;
  recipient_name: string;
  title: string;
  message: string;
  related_course_id: number | null;
  created_at: string | null;
  read: boolean;
}

export interface DiagnosisRoom {
  room_code: string;
  reason: string;
  category: string;
}

export interface Diagnosis {
  message: string;
  most_constrained: {
    session_id: number;
    course_code: string;
    course_name: string;
    label: string;
    students: number;
    options: number;
    rooms: DiagnosisRoom[];
  }[];
  zero_option_sessions: string[];
  flexible_issue: string | null;
  lock_conflicts: string[];
}

export interface FlexPlacement {
  task_id: number;
  title: string;
  day: number;
  start_slot: number;
  duration: number;
  when: string;
  affected_rooms: string[];
  newly_scheduled: boolean;
}

export interface SolveResult {
  ok: boolean;
  mode: "FULL" | "REPLAN";
  trigger: string;
  status: string;
  solve_time?: number;
  plan_version: number | null;
  message: string;
  diagnosis: Diagnosis | null;
  changes: Change[];
  flexible: FlexPlacement[];
  notifications: Notification[];
  lock_conflicts: string[];
  validation: string[];
}

export interface Classification {
  noise_level: NoiseLevel;
  blocks_room: boolean;
  estimated_duration_slots: number;
  reason: string;
  source: "GEMINI" | "RULES";
  matched_keywords: string[];
}

export interface MaintenanceCreateResponse {
  task: MaintenanceTask | null;
  result: SolveResult;
  classification: Classification | null;
}

export interface EquipmentIssue {
  equipment_id: number;
  room_id: number;
  room_code: string;
  room_name: string;
  equipment_type: string;
  total_count: number;
  working_count: number;
  broken_count: number;
  courses: { course_code: string; students: number; sufficient: boolean }[];
  insufficient: boolean;
}

export interface EquipmentList {
  items: Equipment[];
  issues: EquipmentIssue[];
}

export interface EquipmentPatchResponse {
  equipment: Equipment;
  warnings: string[];
  result: SolveResult | null;
  notifications: Notification[];
}

export interface ChangeLogEntry {
  id: number;
  plan_version: number;
  created_at: string | null;
  trigger: string;
  mode: "FULL" | "REPLAN";
  changes: Change[];
  summary: string;
}

export interface Dashboard {
  plan_version: number;
  last_status: string;
  last_message: string;
  kpis: {
    total_sessions: number;
    used_rooms: number;
    total_rooms: number;
    active_maintenance: number;
    affected_rooms: number;
    moved_this_week: number;
    equipment_warnings: number;
  };
  recent_changes: ChangeLogEntry[];
  active_maintenance: MaintenanceTask[];
  equipment_issues: EquipmentIssue[];
}

export interface ScenarioCard {
  key: string;
  number: number;
  title: string;
  icon: string;
  description: string;
  expected: string;
  preview: string;
  highlight?: { day: number; slot: number };
}

export interface ScenarioResult {
  key: string;
  title: string;
  ok: boolean;
  headline: string;
  silent: boolean;
  classification: Classification | null;
  task: MaintenanceTask | null;
  affected_rooms: AffectedRoom[];
  result: SolveResult;
  changes: Change[];
  notifications: Notification[];
  highlight: { day: number; slot: number } | null;
  equipment: {
    room_code: string;
    before: number;
    after: number;
    total: number;
    students: number;
    warnings: string[];
  } | null;
}

export interface Explanation {
  assignment_id: number;
  course_code: string;
  course_name: string;
  room_code: string;
  when: string;
  summary: string;
  checks: { label: string; ok: boolean; detail: string }[];
  alternatives: { room_code: string; reason: string }[];
  natural_text: string | null;
  natural_source: string | null;
}

export interface ChatResponse {
  answer: string;
  source: "GEMINI" | "RULES";
  tools: { tool: string; result: unknown }[];
}

export interface MaintenanceInput {
  title: string;
  description: string;
  location_type: "ROOM" | "FACADE";
  room_id: number | null;
  facade: "SOUTH" | "NORTH" | null;
  noise_level: NoiseLevel | null;
  blocks_room: boolean;
  duration: number;
  scheduling_mode: "FIXED" | "FLEXIBLE";
  fixed_day: number | null;
  fixed_start_slot: number | null;
  window_days: number[];
  classification_source: "GEMINI" | "RULES" | "MANUAL" | null;
  classification_reason: string;
}
