export interface UserOut {
  id: string;
  company_id: string;
  company_name: string;
  name: string;
  email: string;
  role: "admin" | "manager" | "employee";
  department: string;
  api_key: string;
}

export interface SummaryEmployeeRow {
  id: string;
  name: string;
  email: string;
  role: string;
  department: string;
  online_status: "ONLINE" | "IDLE" | "OFFLINE";
  device_os?: string | null;
  hostname?: string | null;
  last_seen_at?: string | null;
  active_sec: number;
  idle_sec: number;
  core_sec: number;
  neutral_sec: number;
  non_core_sec: number;
  core_pct: number;
  top_app: string;
  target_minutes: number;
  compliance_status: string;
}

export interface SummaryOut {
  company_name: string;
  work_date: string;
  total_active_hours: number;
  total_idle_hours: number;
  avg_core_pct: number;
  online_count: number;
  idle_count: number;
  offline_count: number;
  burnout_risk_count: number;
  meeting_overload_count: number;
  employees: SummaryEmployeeRow[];
}

export interface EmployeeTimelineOut {
  employee: SummaryEmployeeRow;
  work_date: string;
  category_totals_sec: {
    CORE: number;
    NEUTRAL: number;
    NON_CORE: number;
    IDLE: number;
  };
  app_breakdown: Array<{
    app_name: string;
    category: "CORE" | "NEUTRAL" | "NON_CORE";
    duration_sec: number;
    pct: number;
  }>;
  timeline: Array<{
    id: number;
    timestamp: string;
    app_name: string;
    window_title: string;
    category: string;
    status: string;
    duration_sec: number;
  }>;
  history_7d: Array<{
    work_date: string;
    core_hours: number;
    neutral_hours: number;
    non_core_hours: number;
    idle_hours: number;
    core_pct: number;
    compliance_status: string;
  }>;
}

export interface EmployeeListItem {
  id: string;
  name: string;
  email: string;
  role: string;
  department: string;
  api_key: string;
  device_os?: string | null;
  hostname?: string | null;
  last_seen_at?: string | null;
}

export interface AppRuleOut {
  id: string;
  app_pattern: string;
  category: "CORE" | "NEUTRAL" | "NON_CORE";
}
