import React, { useState } from "react";
import { Building2, Lock, Shield } from "lucide-react";
import { api } from "../api";
import type { UserOut } from "../types";

export const LoginSignupPage: React.FC<{ onAuth: (user: UserOut) => void }> = ({ onAuth }) => {
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [email, setEmail] = useState("admin@workpulse.io");
  const [password, setPassword] = useState("Admin@12345!");
  const [companyName, setCompanyName] = useState("");
  const [adminName, setAdminName] = useState("");
  const [seedDemo, setSeedDemo] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (mode === "login") {
        const u = await api.login(email, password);
        onAuth(u);
      } else {
        const u = await api.signup({
          company_name: companyName,
          admin_name: adminName,
          admin_email: email,
          password,
          seed_demo_data: seedDemo,
        });
        onAuth(u);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900/90 p-8 shadow-2xl">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-500/20 text-emerald-400">
            <Shield className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">WorkPulse SaaS</h1>
            <p className="text-xs text-slate-400">Privacy-First Core Work & 8h Analytics</p>
          </div>
        </div>

        <div className="mb-5 grid grid-cols-2 rounded-lg border border-slate-800 bg-slate-950 p-1 text-xs font-medium">
          <button
            type="button"
            onClick={() => setMode("login")}
            className={`rounded-md py-2 ${mode === "login" ? "bg-sky-500 text-slate-950" : "text-slate-400"}`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("signup");
              setEmail("");
              setPassword("");
            }}
            className={`rounded-md py-2 ${mode === "signup" ? "bg-emerald-500 text-slate-950" : "text-slate-400"}`}
          >
            Start Free Trial
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode === "signup" && (
            <>
              <div>
                <label className="mb-1 block text-xs text-slate-300">Company Name</label>
                <input
                  type="text"
                  required
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                  placeholder="e.g. Zenith Digital Pvt Ltd"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-300">Your Full Name</label>
                <input
                  type="text"
                  required
                  value={adminName}
                  onChange={(e) => setAdminName(e.target.value)}
                  placeholder="Admin Name"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                />
              </div>
            </>
          )}

          <div>
            <label className="mb-1 block text-xs text-slate-300">Work Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-300">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
            />
          </div>

          {mode === "signup" && (
            <label className="flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={seedDemo}
                onChange={(e) => setSeedDemo(e.target.checked)}
              />
              Pre-load 3-day sample productivity metrics for instant demo
            </label>
          )}

          {error && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-300">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
          >
            {mode === "login" ? <Lock className="h-4 w-4" /> : <Building2 className="h-4 w-4" />}
            {loading ? "Please wait..." : mode === "login" ? "Sign In" : "Create Company Workspace"}
          </button>
        </form>

        {mode === "login" && (
          <div className="mt-5 rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs">
            <div className="mb-2 font-medium text-slate-300">1-Click Demo Personas (Acme Tech India)</div>
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => {
                  setEmail("admin@workpulse.io");
                  setPassword("Admin@12345!");
                }}
                className="rounded border border-slate-700 px-2 py-1 text-slate-300 hover:border-sky-500"
              >
                Admin
              </button>
              <button
                type="button"
                onClick={() => {
                  setEmail("manager@workpulse.io");
                  setPassword("Manager@12345!");
                }}
                className="rounded border border-slate-700 px-2 py-1 text-slate-300 hover:border-sky-500"
              >
                Manager
              </button>
              <button
                type="button"
                onClick={() => {
                  setEmail("rohan@workpulse.io");
                  setPassword("Employee@123!");
                }}
                className="rounded border border-slate-700 px-2 py-1 text-slate-300 hover:border-sky-500"
              >
                Employee (Buddy)
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
