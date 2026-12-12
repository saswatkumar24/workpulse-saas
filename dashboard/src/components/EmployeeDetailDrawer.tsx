import React, { useEffect, useRef, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { X } from "lucide-react";
import { api } from "../api";
import type { EmployeeTimelineOut } from "../types";
import { StatusBadge, formatSecToHm } from "./StatusBadge";

interface Props {
  employeeId: string | null;
  workDate: string;
  canReclassify: boolean;
  onClose: () => void;
  onReclassified: () => void;
}

export const EmployeeDetailDrawer: React.FC<Props> = ({
  employeeId,
  workDate,
  canReclassify,
  onClose,
  onReclassified,
}) => {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [data, setData] = useState<EmployeeTimelineOut | null>(null);
  const [loading, setLoading] = useState(false);
  const [updatingApp, setUpdatingApp] = useState<string | null>(null);

  const fetchTimeline = (id: string) => {
    setLoading(true);
    api
      .getEmployeeTimeline(id, workDate)
      .then(setData)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (employeeId) {
      if (!dialog.open) dialog.showModal();
      fetchTimeline(employeeId);
    } else if (dialog.open) {
      dialog.close();
      setData(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [employeeId, workDate]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    const handleClose = () => {
      dialog.returnValue = "";
      onClose();
    };
    dialog.addEventListener("close", handleClose);

    let pressedOutside = false;
    const outside = (e: PointerEvent) => {
      const r = dialog.getBoundingClientRect();
      return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
    };
    const onDown = (e: PointerEvent) => {
      pressedOutside = outside(e);
    };
    const onUp = (e: PointerEvent) => {
      if (pressedOutside && outside(e)) dialog.close();
    };
    if (!("closedBy" in HTMLDialogElement.prototype)) {
      dialog.addEventListener("pointerdown", onDown);
      dialog.addEventListener("pointerup", onUp);
    }
    return () => {
      dialog.removeEventListener("close", handleClose);
      dialog.removeEventListener("pointerdown", onDown);
      dialog.removeEventListener("pointerup", onUp);
    };
  }, [onClose]);

  const handleReclassify = async (appName: string, category: "CORE" | "NEUTRAL" | "NON_CORE") => {
    setUpdatingApp(appName);
    try {
      await api.upsertRule(appName, category);
      if (employeeId) fetchTimeline(employeeId);
      onReclassified();
    } finally {
      setUpdatingApp(null);
    }
  };

  const chartData = data
    ? [
        { name: "Core Work", hours: Number((data.category_totals_sec.CORE / 3600).toFixed(2)) },
        { name: "Neutral", hours: Number((data.category_totals_sec.NEUTRAL / 3600).toFixed(2)) },
        { name: "Non-Core", hours: Number((data.category_totals_sec.NON_CORE / 3600).toFixed(2)) },
        { name: "Idle", hours: Number((data.category_totals_sec.IDLE / 3600).toFixed(2)) },
      ]
    : [];

  return (
    <dialog
      ref={dialogRef}
      className="wp-dialog shadow-2xl"
      aria-labelledby="drawer-emp-title"
      {...({ closedby: "any" } as Record<string, string>)}
    >
      <div className="flex h-full flex-col">
        <div className="flex items-center justify-between border-b border-slate-800 px-6 py-4">
          <div>
            <h1 id="drawer-emp-title" className="text-lg font-semibold text-white">
              {data ? data.employee.name : "Employee Activity Drill-Down"}
            </h1>
            {data && (
              <p className="text-xs text-slate-400">
                {data.employee.department} · {data.employee.device_os || "Desktop"} · {data.work_date}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={() => dialogRef.current?.close()}
            aria-label="Close drawer"
            className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto p-6">
          {loading && <p className="text-sm text-slate-400">Loading timeline...</p>}
          {data && !loading && (
            <>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
                  <div className="text-xs text-slate-400">Active</div>
                  <div className="mt-1 text-base font-bold text-white">{formatSecToHm(data.employee.active_sec)}</div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
                  <div className="text-xs text-slate-400">Core Work %</div>
                  <div className="mt-1 text-base font-bold text-emerald-300">{data.employee.core_pct}%</div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
                  <div className="text-xs text-slate-400">Idle</div>
                  <div className="mt-1 text-base font-bold text-amber-300">{formatSecToHm(data.employee.idle_sec)}</div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3">
                  <div className="text-xs text-slate-400">8h Shift</div>
                  <div className="mt-1">
                    <StatusBadge value={data.employee.compliance_status} />
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
                <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Core vs. Neutral vs. Non-Core vs. Idle (Hours)
                </h2>
                <div className="h-44">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="name" stroke="#94a3b8" fontSize={11} />
                      <YAxis stroke="#94a3b8" fontSize={11} />
                      <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                      <Bar dataKey="hours" fill="#0ea5e9" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div>
                <h2 className="mb-3 text-sm font-semibold text-white">
                  Apps Used & 1-Click Reclassification
                </h2>
                <div className="space-y-2">
                  {data.app_breakdown.map((app) => (
                    <div
                      key={app.app_name}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs"
                    >
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-semibold text-slate-100">{app.app_name}</span>
                          <StatusBadge value={app.category} />
                        </div>
                        <div className="mt-0.5 text-slate-400">
                          {formatSecToHm(app.duration_sec)} ({app.pct}%)
                        </div>
                      </div>

                      {canReclassify && (
                        <div className="flex items-center gap-1">
                          {(["CORE", "NEUTRAL", "NON_CORE"] as const).map((cat) => (
                            <button
                              key={cat}
                              type="button"
                              disabled={updatingApp === app.app_name || app.category === cat}
                              onClick={() => handleReclassify(app.app_name, cat)}
                              className={`rounded px-2 py-1 text-[10px] font-semibold transition ${
                                app.category === cat
                                  ? "bg-slate-800 text-slate-500"
                                  : "border border-slate-700 bg-slate-900 text-slate-300 hover:border-sky-500 hover:text-sky-300"
                              }`}
                            >
                              {cat.replace("_", "-")}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <h2 className="mb-3 text-sm font-semibold text-white">Chronological Activity Blocks</h2>
                <div className="space-y-1.5">
                  {data.timeline
                    .slice(-15)
                    .reverse()
                    .map((block) => (
                      <div
                        key={block.id}
                        className="flex items-center justify-between rounded-lg border border-slate-800/70 px-3 py-2 text-xs"
                      >
                        <div className="flex items-center gap-2">
                          <span className="text-slate-400">{new Date(block.timestamp).toLocaleTimeString()}</span>
                          <StatusBadge value={block.status === "IDLE" ? "IDLE" : block.category} />
                          <span className="font-mono text-slate-200">{block.app_name}</span>
                          {block.window_title && (
                            <span className="hidden text-slate-500 sm:inline">· {block.window_title}</span>
                          )}
                        </div>
                        <span className="text-slate-400">{Math.round(block.duration_sec / 60)}m</span>
                      </div>
                    ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </dialog>
  );
};
