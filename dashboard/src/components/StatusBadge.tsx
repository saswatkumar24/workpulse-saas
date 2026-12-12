import React from "react";

const STYLES: Record<string, string> = {
  ONLINE: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  IDLE: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  OFFLINE: "bg-slate-700/40 text-slate-400 border-slate-600/40",
  CORE: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  NEUTRAL: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  NON_CORE: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  COMPLETED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  ON_TRACK: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  UNDER_HOURS: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  OVERTIME: "bg-violet-500/15 text-violet-300 border-violet-500/30",
  ABSENT: "bg-slate-700/40 text-slate-400 border-slate-600/40",
};

export function formatSecToHm(seconds: number): string {
  const mins = Math.max(0, Math.round(seconds / 60));
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return `${h}h ${m.toString().padStart(2, "0")}m`;
}

export const StatusBadge: React.FC<{ value: string }> = ({ value }) => {
  const cls = STYLES[value] || STYLES.OFFLINE;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${cls}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
      {value.replace("_", " ")}
    </span>
  );
};
