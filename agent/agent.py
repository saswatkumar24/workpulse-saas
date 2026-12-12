#!/usr/bin/env python3
"""
WorkPulse SaaS — Unified Cross-Platform Desktop Agent (Windows & macOS)
Polls active app/sanitized title & mouse/keyboard idle time every 10s,
buffers offline in local SQLite, and flushes every 30s to the WorkPulse Cloud API.
"""
import argparse
import json
import os
import platform
import re
import signal
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

APP_DIR = os.path.expanduser("~/.workpulse-saas")
DEFAULT_CONFIG_PATH = os.path.join(APP_DIR, "config.json")
DEFAULT_DB_PATH = os.path.join(APP_DIR, "local_buffer.db")


def sanitize_window_title(raw_title: str) -> str:
    """Privacy filter: strip document/email subjects before '-' or '|'."""
    if not raw_title:
        return ""
    cleaned = raw_title.strip()
    for sep in (" | ", " - ", " — "):
        if sep in cleaned:
            parts = [p.strip() for p in cleaned.split(sep) if p.strip()]
            cleaned = parts[-1] if parts else cleaned
            break
    cleaned = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[redacted]", cleaned)
    return cleaned[:160]


# --- Platform Watchers (adapted from ActivityWatch MPL-2.0 OS patterns) ---
def _poll_windows() -> Tuple[str, str, int]:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    # Idle seconds
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
    idle_sec = 0
    if user32.GetLastInputInfo(ctypes.byref(lii)):
        elapsed_ms = (kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF
        idle_sec = int(elapsed_ms / 1000)

    # Foreground window + process name
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return "idle", "", idle_sec

    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    title = sanitize_window_title(buf.value)

    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    app_name = "unknown"
    if pid.value:
        try:
            import psutil

            app_name = psutil.Process(pid.value).name()
        except Exception:
            app_name = f"pid-{pid.value}"
    return app_name, title, idle_sec


def _poll_macos() -> Tuple[str, str, int]:
    app_name = "unknown"
    # Try native AppKit first, fallback to lsappinfo
    try:
        from AppKit import NSWorkspace  # type: ignore

        front = NSWorkspace.sharedWorkspace().frontmostApplication()
        if front:
            app_name = str(front.localizedName() or "unknown")
    except Exception:
        try:
            asn = subprocess.check_output(["lsappinfo", "front"], stderr=subprocess.DEVNULL, text=True, timeout=2).strip()
            if asn:
                info = subprocess.check_output(
                    ["lsappinfo", "info", "-only", "name", asn], stderr=subprocess.DEVNULL, text=True, timeout=2
                )
                m = re.search(r'"LSDisplayName"="([^"]+)"', info)
                if m:
                    app_name = m.group(1).strip()
        except Exception:
            pass

    # Idle seconds via Quartz CGEventSource or ioreg fallback
    idle_sec = 0
    try:
        import Quartz  # type: ignore

        # kCGAnyInputEventType = ~0, kCGEventSourceStateCombinedSessionState = 0
        secs = Quartz.CGEventSourceSecondsSinceLastEventType(0, 0xFFFFFFFF)
        idle_sec = max(0, int(secs))
    except Exception:
        try:
            out = subprocess.check_output(["ioreg", "-c", "IOHIDSystem"], stderr=subprocess.DEVNULL, text=True, timeout=2)
            m = re.search(r'"HIDIdleTime"\s*=\s*(\d+)', out)
            if m:
                idle_sec = max(0, int(int(m.group(1)) / 1_000_000_000))
        except Exception:
            pass

    return app_name, "", idle_sec


def poll_activity() -> Tuple[str, str, int]:
    sys_name = platform.system()
    if sys_name == "Windows":
        return _poll_windows()
    if sys_name == "Darwin":
        return _poll_macos()
    return "linux-desktop", "", 0


# --- Local SQLite Buffer ---
class LocalBuffer:
    def __init__(self, db_path: str = DEFAULT_DB_PATH) -> None:
        self.db_path = os.path.expanduser(db_path)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS buffer_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    payload_json TEXT NOT NULL
                )
                """
            )

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path, timeout=10)

    def push(self, event: Dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute("INSERT INTO buffer_events (payload_json) VALUES (?)", (json.dumps(event),))
            conn.execute(
                "DELETE FROM buffer_events WHERE id NOT IN (SELECT id FROM buffer_events ORDER BY id DESC LIMIT 10000)"
            )

    def peek_batch(self, limit: int = 100) -> List[Tuple[int, Dict[str, Any]]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT id, payload_json FROM buffer_events ORDER BY id ASC LIMIT ?", (limit,)).fetchall()
        return [(rid, json.loads(raw)) for rid, raw in rows]

    def remove_ids(self, ids: List[int]) -> None:
        if not ids:
            return
        q = ",".join("?" for _ in ids)
        with self._conn() as conn:
            conn.execute(f"DELETE FROM buffer_events WHERE id IN ({q})", ids)


def flush_events(server_url: str, api_key: str, buf: LocalBuffer) -> bool:
    batch = buf.peek_batch(100)
    if not batch:
        return True
    ids = [b[0] for b in batch]
    events = [b[1] for b in batch]

    endpoint = f"{server_url.rstrip('/')}/api/v1/heartbeat"
    body = json.dumps(
        {
            "device_os": f"{platform.system()} {platform.release()}",
            "hostname": socket.gethostname(),
            "events": events,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={"Content-Type": "application/json", "X-API-Key": api_key},
        method="POST",
    )
    handlers = [urllib.request.ProxyHandler({})] if ("127.0.0.1" in endpoint or "localhost" in endpoint) else []
    opener = urllib.request.build_opener(*handlers)
    try:
        with opener.open(req, timeout=10) as resp:
            if resp.status == 200:
                buf.remove_ids(ids)
                return True
    except urllib.error.URLError:
        pass
    except Exception:
        pass
    return False


def install_macos_launch_agent(config_path: str) -> None:
    """Register auto-start LaunchAgent pointing to the packaged .app or python script."""
    if platform.system() != "Darwin":
        return
    plist_dir = os.path.expanduser("~/Library/LaunchAgents")
    log_dir = os.path.join(APP_DIR, "logs")
    os.makedirs(plist_dir, exist_ok=True)
    os.makedirs(log_dir, exist_ok=True)

    if getattr(sys, "frozen", False):
        prog_args = [sys.executable, "--headless", "--config", config_path]
    else:
        prog_args = [sys.executable, os.path.abspath(__file__), "--headless", "--config", config_path]

    args_xml = "\n".join(f"    <string>{a}</string>" for a in prog_args)
    plist_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.workpulse.saas.agent</string>
  <key>ProgramArguments</key>
  <array>
{args_xml}
  </array>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>{log_dir}/agent.out.log</string>
  <key>StandardErrorPath</key>
  <string>{log_dir}/agent.err.log</string>
</dict>
</plist>
"""
    plist_path = os.path.join(plist_dir, "com.workpulse.saas.agent.plist")
    with open(plist_path, "w", encoding="utf-8") as f:
        f.write(plist_content)
    subprocess.run(["launchctl", "unload", plist_path], stderr=subprocess.DEVNULL)
    subprocess.run(["launchctl", "load", plist_path], stderr=subprocess.DEVNULL)


def start_windows_background_agent(config_path: str) -> None:
    if platform.system() != "Windows":
        return
    flags = getattr(subprocess, "DETACHED_PROCESS", 0x00000008) | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    cmd = [sys.executable, "--headless", "--config", config_path] if getattr(sys, "frozen", False) else [
        sys.executable, os.path.abspath(__file__), "--headless", "--config", config_path
    ]
    subprocess.Popen(cmd, creationflags=flags, close_fds=True)


def run_setup_gui(config_path: str) -> Optional[Dict[str, Any]]:
    """Prompt user via native GUI window for Server URL and Employee API Key, then exit cleanly."""
    try:
        import tkinter as tk
    except Exception:
        return None

    existing_cfg: Dict[str, Any] = {}
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                existing_cfg = json.load(f)
        except Exception:
            pass

    result: Dict[str, Any] = {}
    root = tk.Tk()
    root.title("WorkPulse Agent Setup")
    root.geometry("480x290")
    root.resizable(False, False)
    root.configure(bg="#0f172a")

    tk.Label(
        root,
        text="WorkPulse Desktop Setup",
        font=("Helvetica", 15, "bold"),
        fg="#f8fafc",
        bg="#0f172a",
    ).pack(pady=(16, 4))
    tk.Label(
        root,
        text="Paste your WorkPulse Cloud URL and Employee API Key from the Admin portal.",
        font=("Helvetica", 10),
        fg="#94a3b8",
        bg="#0f172a",
    ).pack(pady=(0, 12))

    frame = tk.Frame(root, bg="#0f172a")
    frame.pack(padx=24, fill="x")

    tk.Label(frame, text="Server URL", fg="#cbd5e1", bg="#0f172a", anchor="w").pack(fill="x")
    url_var = tk.StringVar(value=existing_cfg.get("SERVER_URL", "https://workpulse-saas-api.onrender.com"))
    tk.Entry(frame, textvariable=url_var).pack(fill="x", pady=(2, 10))

    tk.Label(frame, text="Employee API Key (X-API-Key)", fg="#cbd5e1", bg="#0f172a", anchor="w").pack(fill="x")
    key_var = tk.StringVar(value=existing_cfg.get("API_KEY", "emp_key_3"))
    tk.Entry(frame, textvariable=key_var).pack(fill="x", pady=(2, 10))

    status_var = tk.StringVar(value="")
    status_lbl = tk.Label(frame, textvariable=status_var, fg="#34d399", bg="#0f172a", font=("Helvetica", 10))
    status_lbl.pack(fill="x", pady=(0, 6))

    def on_save() -> None:
        s_url = url_var.get().strip().rstrip("/")
        a_key = key_var.get().strip()
        if not s_url or not a_key:
            status_lbl.configure(fg="#fb7185")
            status_var.set("Both Server URL and Employee API Key are required.")
            return
        os.makedirs(os.path.dirname(config_path), exist_ok=True)
        cfg = {
            "SERVER_URL": s_url,
            "API_KEY": a_key,
            "POLL_INTERVAL_SECONDS": int(existing_cfg.get("POLL_INTERVAL_SECONDS", 10)),
            "FLUSH_INTERVAL_SECONDS": int(existing_cfg.get("FLUSH_INTERVAL_SECONDS", 30)),
            "IDLE_THRESHOLD_SECONDS": int(existing_cfg.get("IDLE_THRESHOLD_SECONDS", 180)),
        }
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)

        status_lbl.configure(fg="#34d399")
        status_var.set("Saved! Starting background tracker...")
        root.update_idletasks()

        if platform.system() == "Darwin":
            install_macos_launch_agent(config_path)
        elif platform.system() == "Windows":
            start_windows_background_agent(config_path)

        result.update(cfg)
        root.after(450, root.destroy)

    tk.Button(
        root,
        text="Save & Start Background Tracking",
        command=on_save,
        bg="#0ea5e9",
        fg="#020617",
        font=("Helvetica", 11, "bold"),
        padx=14,
        pady=6,
    ).pack(pady=4)

    root.mainloop()
    return result or None


def load_or_setup_config(config_path: str, headless: bool) -> Optional[Dict[str, Any]]:
    # Interactive GUI mode (double-clicking WorkPulseAgent.app / setup shortcut) configures & launches background worker then exits
    if not headless:
        run_setup_gui(config_path)
        return None

    bundled = os.path.join(os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__)), "config.json")
    for candidate in (config_path, bundled):
        if os.path.exists(candidate):
            with open(candidate, "r", encoding="utf-8") as f:
                return json.load(f)
    raise FileNotFoundError(f"Config not found at {config_path}. Launch without --headless to configure.")


def main() -> None:
    parser = argparse.ArgumentParser(description="WorkPulse SaaS Desktop Agent")
    parser.add_argument("--config", default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--headless", action="store_true", help="Run silently without GUI setup")
    parser.add_argument("--once", action="store_true", help="Poll once, flush once, and exit")
    args = parser.parse_args()

    # --once implies headless config loading if config already exists
    cfg = load_or_setup_config(args.config, headless=(args.headless or args.once))
    if cfg is None:
        return
    server_url = cfg["SERVER_URL"]
    api_key = cfg["API_KEY"]
    poll_sec = max(5, int(cfg.get("POLL_INTERVAL_SECONDS", 10)))
    flush_sec = max(10, int(cfg.get("FLUSH_INTERVAL_SECONDS", 30)))
    idle_thresh = max(30, int(cfg.get("IDLE_THRESHOLD_SECONDS", 180)))

    buf = LocalBuffer(cfg.get("LOCAL_DB_PATH", DEFAULT_DB_PATH))
    running = True

    def _stop(_sig: int, _frame: Any) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    last_flush = 0.0
    while running:
        app_name, title, idle_sec = poll_activity()
        status = "IDLE" if idle_sec >= idle_thresh else "ACTIVE"
        buf.push(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "app_name": app_name,
                "window_title": title,
                "status": status,
                "duration_sec": poll_sec,
            }
        )
        now = time.time()
        if args.once or (now - last_flush) >= flush_sec:
            ok = flush_events(server_url, api_key, buf)
            last_flush = now
            print(
                f"[{datetime.now().strftime('%H:%M:%S')}] {status} | App: {app_name} | Idle: {idle_sec}s | Synced: {ok}",
                flush=True,
            )
        if args.once:
            break
        for _ in range(poll_sec):
            if not running:
                break
            time.sleep(1)


if __name__ == "__main__":
    main()
