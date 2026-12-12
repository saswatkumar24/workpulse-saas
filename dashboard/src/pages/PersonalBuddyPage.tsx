import React, { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { RefreshCw, Sparkles } from "lucide-react";
import { api } from "../api";
import type { EmployeeTimelineOut } from "../types";
import { StatusBadge, formatSecToHm } from "../components/StatusBadge";

export const PersonalBuddyPage: React.FC<{ employeeId: string }> = ({ employeeId }) => {
  const [workDate, setWorkDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [data, setData] = useState<EmployeeTimelineOut | null>(null);

  const load = useCallback(() => {
    api.getEmployeeTimeline(employeeId, workDate).then(setData).catch(() => {});
  }, [employeeId, workDate]);

  useEffect(() => {
    load();
    const t = setInterval(load, 15000);
    return () => clearInterval(t);
  }, [load]);

  const emp = data?.employee;
  const targetSec = (emp?.target_minutes || 480) * 60;
  const pct8h = emp ? Math.min(100, Math.round((emp.active_sec / Math.max(1, targetSec)) * 100)) : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
            <Sparkles className="h-6 w-6 text-emerald-400" />
            My Personal Workday (Buddy View)
          </h1>
          <p className="text-sm text-slate-400">
            Self-coaching analytics: track your own Core Work %, 8-hour goal, and app habits
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input
            type="date"
            aria-label="Select date"
            value={workDate}
            onChange={(e) => setWorkDate(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white"
          />
          <button
            type="button"
            onClick={load}
            className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500/15 px-3 py-1.5 text-xs font-medium text-sky-300"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {data && emp && (
        <>
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="text-xs text-slate-400">Today&apos;s 8-Hour Target Progress</div>
                <div className="mt-1 text-xl font-bold text-white">
                  {formatSecToHm(emp.active_sec)} / {Math.round(emp.target_minutes / 60)}h 00m ({pct8h}%)
                </div>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge value={emp.online_status} />
                <StatusBadge value={emp.compliance_status} />
              </div>
            </div>
            <div className="mt-3 h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
              <div className="h-full rounded-full bg-emerald-500 transition-all" style={{ width: `${pct8h}%` }} />
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg bg-slate-950/60 p-3 text-xs">
                <div className="text-slate-400">Core Work</div>
                <div className="mt-1 text-base font-bold text-emerald-300">
                  {formatSecToHm(emp.core_sec)} ({emp.core_pct}%)
                </div>
              </div>
              <div className="rounded-lg bg-slate-950/60 p-3 text-xs">
                <div className="text-slate-400">Neutral (Meet/Mail)</div>
                <div className="mt-1 text-base font-bold text-sky-300">{formatSecToHm(emp.neutral_sec)}</div>
              </div>
              <div className="rounded-lg bg-slate-950/60 p-3 text-xs">
                <div className="text-slate-400">Non-Core</div>
                <div className="mt-1 text-base font-bold text-rose-300">{formatSecToHm(emp.non_core_sec)}</div>
              </div>
              <div className="rounded-lg bg-slate-950/60 p-3 text-xs">
                <div className="text-slate-400">Idle Breaks</div>
                <div className="mt-1 text-base font-bold text-amber-300">{formatSecToHm(emp.idle_sec)}</div>
              </div>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
              <h2 className="mb-3 text-sm font-semibold text-white">Applications Used ({data.work_date})</h2>
              <div className="space-y-3">
                {data.app_breakdown.length === 0 && (
                  <p className="text-xs text-slate-500">No desktop heartbeats recorded yet today.</p>
                )}
                {data.app_breakdown.map((app) => (
                  <div key={app.app_name} className="space-y-1 text-xs">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-slate-200">{app.app_name}</span>
                        <StatusBadge value={app.category} />
                      </div>
                      <span className="text-slate-300">
                        {formatSecToHm(app.duration_sec)} ({app.pct}%)
                      </span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                      <div className="h-full rounded-full bg-sky-500" style={{ width: `${app.pct}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
              <h2 className="mb-3 text-sm font-semibold text-white">Last 7 Days Core vs. Neutral vs. Idle</h2>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.history_7d}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="work_date" stroke="#94a3b8" fontSize={11} />
                    <YAxis stroke="#94a3b8" fontSize={11} />
                    <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                    <Legend />
                    <Bar dataKey="core_hours" name="Core (h)" stackId="a" fill="#10b981" />
                    <Bar dataKey="neutral_hours" name="Neutral (h)" stackId="a" fill="#0ea5e9" />
                    <Bar dataKey="non_core_hours" name="Non-Core (h)" stackId="a" fill="#f43f5e" />
                    <Bar dataKey="idle_hours" name="Idle (h)" stackId="a" fill="#f59e0b" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
