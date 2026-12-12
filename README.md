# WorkPulse SaaS

Privacy-first workforce productivity & 8-hour shift compliance SaaS (HCL Nippon alternative) with native **Windows (`WorkPulseSetup.exe`)** and **macOS (`WorkPulseAgent.dmg`)** installers.

## Project Structure
- `backend/` — Multi-tenant FastAPI + SQLAlchemy async backend (SQLite locally, Supabase PostgreSQL in production).
- `dashboard/` — React + Vite + Tailwind + Recharts SaaS portal (Admin/Manager Team View, Employee "Buddy" Personal View, 1-click app reclassification, and Installer Downloads).
- `agent/` — Unified cross-platform desktop agent (`agent.py`) with setup GUI, privacy title filter, SQLite offline buffer, `.dmg` builder, and Inno Setup `.exe` installer.
- `.github/workflows/build-installers.yml` — Automated builds for `WorkPulseSetup.exe` and `WorkPulseAgent.dmg`.

## Local Quick Start
```bash
# 1. Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8001

# 2. Dashboard (in another terminal)
cd dashboard
npm install && npm run dev

# 3. Build macOS .dmg locally
cd agent && ./build_macos_dmg.sh
```

## Demo Credentials ("Acme Tech India")
- **Admin:** `admin@workpulse.io` / `Admin@12345!`
- **Manager:** `manager@workpulse.io` / `Manager@12345!`
- **Employee (Buddy View):** `rohan@workpulse.io` / `Employee@123!`
