import type {
  AppRuleOut,
  EmployeeListItem,
  EmployeeTimelineOut,
  SummaryOut,
  UserOut,
} from "./types";

const BASE_URL = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/+$/, "") || "";
const TOKEN_KEY = "wp_saas_token";
const USER_KEY = "wp_saas_user";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): UserOut | null {
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as UserOut;
  } catch {
    return null;
  }
}

export function setAuthSession(token: string, user: UserOut): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuthSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const resp = await fetch(`${BASE_URL}/api/v1${path}`, { ...init, headers });
  if (resp.status === 401) {
    clearAuthSession();
    throw new Error("Session expired. Please sign in again.");
  }
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new Error(err.detail || "Request failed");
  }
  return (await resp.json()) as T;
}

export const api = {
  login: async (email: string, password: string) => {
    const res = await apiFetch<{ access_token: string; user: UserOut }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setAuthSession(res.access_token, res.user);
    return res.user;
  },

  signup: async (payload: {
    company_name: string;
    admin_name: string;
    admin_email: string;
    password: string;
    seed_demo_data: boolean;
  }) => {
    const res = await apiFetch<{ access_token: string; user: UserOut }>("/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setAuthSession(res.access_token, res.user);
    return res.user;
  },

  getSummary: (dateStr?: string) =>
    apiFetch<SummaryOut>(`/summary${dateStr ? `?date=${dateStr}` : ""}`),

  getEmployeeTimeline: (employeeId: string, dateStr?: string) =>
    apiFetch<EmployeeTimelineOut>(
      `/employee/${employeeId}/timeline${dateStr ? `?date=${dateStr}` : ""}`
    ),

  getRules: () => apiFetch<AppRuleOut[]>("/rules"),

  upsertRule: (app_pattern: string, category: "CORE" | "NEUTRAL" | "NON_CORE") =>
    apiFetch<AppRuleOut>("/rules", {
      method: "POST",
      body: JSON.stringify({ app_pattern, category }),
    }),

  getEmployees: () => apiFetch<EmployeeListItem[]>("/employees"),

  createEmployee: (payload: {
    name: string;
    email: string;
    password: string;
    role: string;
    department: string;
  }) =>
    apiFetch<EmployeeListItem>("/employees", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getInstallerMetadata: () =>
    apiFetch<{ windows_exe_url: string; macos_dmg_url: string; releases_page: string }>(
      "/installers/metadata"
    ),

  downloadEmployeeConfig: async (employeeId: string, name: string) => {
    const token = getStoredToken();
    const serverUrl = BASE_URL || window.location.origin;
    const resp = await fetch(
      `${BASE_URL}/api/v1/installers/config/${employeeId}?server_url=${encodeURIComponent(serverUrl)}`,
      { headers: token ? { Authorization: `Bearer ${token}` } : {} }
    );
    if (!resp.ok) throw new Error("Failed to download config.json");
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `config-${name.toLowerCase().replace(/\s+/g, "_")}.json`;
    a.click();
    URL.revokeObjectURL(url);
  },
};
