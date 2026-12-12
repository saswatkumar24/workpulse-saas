import React, { useEffect, useState } from "react";
import { Check, Copy, Download, Laptop, Monitor, UserPlus } from "lucide-react";
import { api } from "../api";
import type { EmployeeListItem } from "../types";

export const InstallersPage: React.FC = () => {
  const [employees, setEmployees] = useState<EmployeeListItem[]>([]);
  const [meta, setMeta] = useState<{ windows_exe_url: string; macos_dmg_url: string; releases_page: string } | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("Employee@123!");
  const [role, setRole] = useState("employee");
  const [department, setDepartment] = useState("Engineering");
  const [msg, setMsg] = useState<string | null>(null);

  const load = () => {
    api.getEmployees().then(setEmployees).catch(() => {});
    api.getInstallerMetadata().then(setMeta).catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const copyKey = (id: string, key: string) => {
    navigator.clipboard.writeText(key);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.createEmployee({ name, email, password, role, department });
      setName("");
      setEmail("");
      setMsg("Employee created with a unique Agent API Key.");
      load();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Failed to create employee");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Desktop Installers (.exe & .dmg) & Onboarding</h1>
        <p className="text-sm text-slate-400">
          Install WorkPulse on Windows laptops & MacBooks in 60 seconds using native packages
        </p>
      </div>

      {/* Download Native Installers */}
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-xl border border-sky-500/30 bg-slate-900/70 p-5">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-sky-500/15 p-2.5 text-sky-300">
              <Monitor className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-white">Windows Installer (WorkPulseSetup.exe)</h2>
              <p className="text-xs text-slate-400">Windows 10 / 11 & Windows Server (Inno Setup + PyInstaller)</p>
            </div>
          </div>
          <a
            href={meta?.windows_exe_url || "#"}
            target="_blank"
            rel="noreferrer"
            className="mt-4 inline-flex items-center gap-2 rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
          >
            <Download className="h-4 w-4" />
            Download WorkPulseSetup.exe
          </a>
        </div>

        <div className="rounded-xl border border-emerald-500/30 bg-slate-900/70 p-5">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-emerald-500/15 p-2.5 text-emerald-300">
              <Laptop className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-white">macOS Installer (WorkPulseAgent.dmg)</h2>
              <p className="text-xs text-slate-400">Apple Silicon & Intel MacBooks (Drag to Applications)</p>
            </div>
          </div>
          <a
            href={meta?.macos_dmg_url || "#"}
            target="_blank"
            rel="noreferrer"
            className="mt-4 inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
          >
            <Download className="h-4 w-4" />
            Download WorkPulseAgent.dmg
          </a>
        </div>
      </div>

      {/* Add Employee */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
          <UserPlus className="h-4 w-4 text-sky-400" />
          Add Employee & Generate API Key
        </h2>
        <form onSubmit={handleCreate} className="grid gap-2 sm:grid-cols-6">
          <input
            type="text"
            required
            placeholder="Full Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
          />
          <input
            type="email"
            required
            placeholder="Email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
          />
          <input
            type="password"
            required
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
          />
          <input
            type="text"
            required
            placeholder="Department"
            value={department}
            onChange={(e) => setDepartment(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
          />
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
          >
            <option value="employee">Employee</option>
            <option value="manager">Manager</option>
            <option value="admin">Admin</option>
          </select>
          <button
            type="submit"
            className="rounded-lg bg-sky-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
          >
            Add Employee
          </button>
        </form>
        {msg && <p className="mt-2 text-xs text-emerald-300">{msg}</p>}
      </div>

      {/* Employee API Keys & Config Downloads */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">Employee Agent Keys & Pre-Filled Configs</h2>
        <div className="space-y-2 text-xs">
          {employees.map((emp) => (
            <div
              key={emp.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/60 px-4 py-3"
            >
              <div>
                <div className="font-semibold text-white">
                  {emp.name} <span className="font-normal text-slate-400">({emp.email})</span>
                </div>
                <div className="text-slate-400">
                  {emp.department} · {emp.device_os || "No device seen yet"}
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <code className="rounded bg-slate-900 px-2 py-1 font-mono text-sky-300">{emp.api_key}</code>
                <button
                  type="button"
                  onClick={() => copyKey(emp.id, emp.api_key)}
                  className="inline-flex items-center gap-1 rounded border border-slate-700 px-2.5 py-1 text-slate-200 hover:bg-slate-800"
                >
                  {copiedId === emp.id ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                  {copiedId === emp.id ? "Copied" : "Copy Key"}
                </button>
                <button
                  type="button"
                  onClick={() => api.downloadEmployeeConfig(emp.id, emp.name)}
                  className="inline-flex items-center gap-1 rounded bg-slate-800 px-2.5 py-1 text-slate-200 hover:bg-slate-700"
                >
                  <Download className="h-3.5 w-3.5" />
                  config.json
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
