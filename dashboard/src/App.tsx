import { useState } from "react";
import { Activity, Download, LogOut, Shield, Sparkles } from "lucide-react";
import { clearAuthSession, getStoredToken, getStoredUser } from "./api";
import type { UserOut } from "./types";
import { LoginSignupPage } from "./pages/LoginSignupPage";
import { AdminDashboardPage } from "./pages/AdminDashboardPage";
import { PersonalBuddyPage } from "./pages/PersonalBuddyPage";
import { InstallersPage } from "./pages/InstallersPage";

type Tab = "team" | "buddy" | "installers";

function defaultTab(u: UserOut | null): Tab {
  return u?.role === "employee" ? "buddy" : "team";
}

export default function App() {
  const [user, setUser] = useState<UserOut | null>(() => (getStoredToken() ? getStoredUser() : null));
  const [tab, setTab] = useState<Tab>(() => defaultTab(user));

  if (!user) {
    return (
      <LoginSignupPage
        onAuth={(u) => {
          setUser(u);
          setTab(defaultTab(u));
        }}
      />
    );
  }

  const logout = () => {
    clearAuthSession();
    setUser(null);
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 lg:flex">
      <aside className="flex flex-col border-b border-slate-800 bg-slate-900/75 lg:w-64 lg:shrink-0 lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between gap-3 border-b border-slate-800 px-5 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/20 text-emerald-400">
              <Shield className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold text-white">WorkPulse</div>
              <div className="text-[11px] text-slate-400">{user.company_name}</div>
            </div>
          </div>
          <button
            type="button"
            onClick={logout}
            className="inline-flex items-center gap-1 rounded border border-slate-700 px-2 py-1 text-xs text-slate-300 lg:hidden"
          >
            <LogOut className="h-3.5 w-3.5" />
            Exit
          </button>
        </div>

        <nav className="flex gap-1 overflow-x-auto p-3 lg:flex-1 lg:flex-col">
          <button
            type="button"
            onClick={() => setTab("buddy")}
            className={`flex shrink-0 items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium ${
              tab === "buddy" ? "bg-emerald-500/15 text-emerald-300" : "text-slate-400 hover:bg-slate-800"
            }`}
          >
            <Sparkles className="h-4 w-4" />
            My Workday (Buddy)
          </button>

          {(user.role === "admin" || user.role === "manager") && (
            <button
              type="button"
              onClick={() => setTab("team")}
              className={`flex shrink-0 items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium ${
                tab === "team" ? "bg-sky-500/15 text-sky-300" : "text-slate-400 hover:bg-slate-800"
              }`}
            >
              <Activity className="h-4 w-4" />
              Team Dashboard
            </button>
          )}

          {user.role === "admin" && (
            <button
              type="button"
              onClick={() => setTab("installers")}
              className={`flex shrink-0 items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium ${
                tab === "installers" ? "bg-sky-500/15 text-sky-300" : "text-slate-400 hover:bg-slate-800"
              }`}
            >
              <Download className="h-4 w-4" />
              Installers (.exe / .dmg)
            </button>
          )}
        </nav>

        <div className="hidden border-t border-slate-800 p-4 lg:block">
          <div className="text-xs font-medium text-white">{user.name}</div>
          <div className="text-[11px] text-slate-400">
            {user.role.toUpperCase()} · {user.department}
          </div>
          <button
            type="button"
            onClick={logout}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      <main className="flex-1 p-4 sm:p-6 lg:p-8">
        {tab === "buddy" && <PersonalBuddyPage employeeId={user.id} />}
        {tab === "team" && <AdminDashboardPage userRole={user.role} />}
        {tab === "installers" && <InstallersPage />}
      </main>
    </div>
  );
}
