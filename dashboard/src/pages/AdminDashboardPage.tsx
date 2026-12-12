import React, { useCallback, useEffect, useState } from "react";
import { Pause, Play, RefreshCw } from "lucide-react";
import { api } from "../api";
import type { SummaryOut } from "../types";
import { StatusBadge, formatSecToHm } from "../components/StatusBadge";
import { EmployeeDetailDrawer } from "../components/EmployeeDetailDrawer";

export const AdminDashboardPage: React.FC<{ userRole: string }> = ({ userRole }) => {
  const [workDate, setWorkDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [data, setData] = useState<SummaryOut | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [deptFilter, setDeptFilter] = useState("");
  const [error, setError] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    try {
      const res = await api.getSummary(workDate);
      setData(res);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    }
  }, [workDate]);

  useEffect(() => {
    loadSummary();
    if (!autoRefresh) return;
    const t = setInterval(loadSummary, 30000);
    return () => clearInterval(t);
  }, [loadSummary, autoRefresh]);

  const departments = Array.from(new Set((data?.employees || []).map((e) => e.department)));
  const visibleRows = (data?.employees || []).filter((e) => !deptFilter || e.department === deptFilter);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">
            {data?.company_name || "Workforce"} — Live Activity & Core Work
          </h1>
          <p className="text-sm text-slate-400">
            HCL Nippon-inspired Core vs. Non-Core tracking & 8-hour shift adherence
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="date"
            aria-label="Work date"
            value={workDate}
            onChange={(e) => setWorkDate(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white"
          />
          <select
            aria-label="Department filter"
            value={deptFilter}
            onChange={(e) => setDeptFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-white"
          >
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => setAutoRefresh((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 hover:bg-slate-800"
          >
            {autoRefresh ? <Pause className="h-3.5 w-3.5 text-emerald-400" /> : <Play className="h-3.5 w-3.5" />}
            {autoRefresh ? "Auto 30s" : "Paused"}
          </button>
          <button
            type="button"
            onClick={loadSummary}
            className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500/15 px-3 py-1.5 text-xs font-medium text-sky-300 hover:bg-sky-500/25"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs text-slate-400">Team Active Hours</div>
          <div className="mt-1 text-2xl font-bold text-white">{data?.total_active_hours ?? 0}h</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs text-slate-400">Avg Core Work %</div>
          <div className="mt-1 text-2xl font-bold text-emerald-300">{data?.avg_core_pct ?? 0}%</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs text-slate-400">Team Idle Hours</div>
          <div className="mt-1 text-2xl font-bold text-amber-300">{data?.total_idle_hours ?? 0}h</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs text-slate-400">Online / Idle / Offline</div>
          <div className="mt-1 text-lg font-bold text-sky-300">
            {data?.online_count ?? 0} / {data?.idle_count ?? 0} / {data?.offline_count ?? 0}
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs text-slate-400">Meeting Overload</div>
          <div className="mt-1 text-2xl font-bold text-cyan-300">{data?.meeting_overload_count ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs text-slate-400">Burnout Risk (&gt;9h)</div>
          <div className="mt-1 text-2xl font-bold text-violet-300">{data?.burnout_risk_count ?? 0}</div>
        </div>
      </div>

      {error && <div className="rounded-lg bg-rose-500/10 p-3 text-sm text-rose-300">{error}</div>}

      {/* Employee Table */}
      <div
        tabIndex={0}
        role="region"
        aria-labelledby="saas-emp-table"
        className="table-wrapper rounded-xl border border-slate-800 bg-slate-900/60"
      >
        <table className="wp-table wp-table-responsive text-left text-sm">
          <caption id="saas-emp-table" className="sr-only">
            Employee active hours, Core work percentage, and live online status
          </caption>
          <thead className="bg-slate-900 text-xs uppercase tracking-wider text-slate-400">
            <tr>
              <th className="px-4 py-3">Employee</th>
              <th className="px-4 py-3">Role / Dept</th>
              <th className="px-4 py-3">Live Status</th>
              <th className="px-4 py-3">Active Time</th>
              <th className="px-4 py-3">Idle Time</th>
              <th className="px-4 py-3">Core Work %</th>
              <th className="px-4 py-3">Top App</th>
              <th className="px-4 py-3">8h Shift</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {visibleRows.map((emp) => (
              <tr
                key={emp.id}
                onClick={() => setSelectedId(emp.id)}
                className="cursor-pointer transition hover:bg-slate-800/50"
              >
                <th className="px-4 py-3 font-medium text-white">
                  <div>{emp.name}</div>
                  <div className="text-xs font-normal text-slate-400">
                    {emp.device_os || "Desktop"} {emp.hostname ? `· ${emp.hostname}` : ""}
                  </div>
                </th>
                <td data-label="Role / Dept" className="px-4 py-3 text-xs text-slate-300">
                  <div className="capitalize">{emp.role}</div>
                  <div className="text-slate-500">{emp.department}</div>
                </td>
                <td data-label="Live Status" className="px-4 py-3">
                  <StatusBadge value={emp.online_status} />
                </td>
                <td data-label="Active Time" className="px-4 py-3 font-medium text-slate-200">
                  {formatSecToHm(emp.active_sec)}
                </td>
                <td data-label="Idle Time" className="px-4 py-3 text-amber-300">
                  {formatSecToHm(emp.idle_sec)}
                </td>
                <td data-label="Core %" className="px-4 py-3">
                  <span className="font-semibold text-emerald-300">{emp.core_pct}%</span>
                </td>
                <td data-label="Top App" className="px-4 py-3 font-mono text-xs text-slate-200">
                  {emp.top_app}
                </td>
                <td data-label="8h Shift" className="px-4 py-3">
                  <StatusBadge value={emp.compliance_status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <EmployeeDetailDrawer
        employeeId={selectedId}
        workDate={workDate}
        canReclassify={userRole === "admin" || userRole === "manager"}
        onClose={() => setSelectedId(null)}
        onReclassified={loadSummary}
      />
    </div>
  );
};
