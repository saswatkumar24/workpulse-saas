from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.classifier import classify_event, compute_compliance_status, sanitize_window_title
from app.config import settings
from app.database import get_db
from app.models import ActivityLog, AppRule, Company, DailySummary, Employee
from app.schemas import (
    AppRuleIn,
    AppRuleOut,
    AppUsageBreakdown,
    AuthOut,
    CompanySignupIn,
    EmployeeCreateIn,
    EmployeeListItem,
    EmployeeTimelineOut,
    HeartbeatBatchIn,
    HeartbeatEventIn,
    HeartbeatOut,
    LoginIn,
    SummaryEmployeeRow,
    SummaryOut,
    TimelineBlock,
    UserOut,
)
from app.security import create_access_token, decode_token, generate_api_key, hash_password, verify_password
from app.seed import seed_company_rules, seed_realistic_history

router = APIRouter(prefix="/api/v1")
bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> Employee:
    if not creds or not creds.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    payload = decode_token(creds.credentials)
    if not payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    emp = await db.get(Employee, payload.get("sub"))
    if not emp:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return emp


async def get_agent_employee(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    db: AsyncSession = Depends(get_db),
) -> Employee:
    if not x_api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing X-API-Key header")
    res = await db.execute(select(Employee).where(Employee.api_key == x_api_key.strip()))
    emp = res.scalar_one_or_none()
    if not emp:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid X-API-Key")
    return emp


async def _recompute_daily_summary(
    db: AsyncSession, *, company: Company, employee: Employee, work_date: date
) -> DailySummary:
    res = await db.execute(
        select(ActivityLog).where(
            ActivityLog.employee_id == employee.id,
            ActivityLog.work_date == work_date,
        )
    )
    logs = list(res.scalars())
    active_sec = sum(l.duration_sec for l in logs if l.status == "ACTIVE")
    idle_sec = sum(l.duration_sec for l in logs if l.status == "IDLE")
    core_sec = sum(l.duration_sec for l in logs if l.status == "ACTIVE" and l.category == "CORE")
    neutral_sec = sum(l.duration_sec for l in logs if l.status == "ACTIVE" and l.category == "NEUTRAL")
    non_core_sec = sum(l.duration_sec for l in logs if l.status == "ACTIVE" and l.category == "NON_CORE")
    core_pct = round((core_sec / max(1, active_sec)) * 100.0, 1) if active_sec > 0 else 0.0
    is_today = work_date == datetime.now(timezone.utc).date()
    comp_status = compute_compliance_status(active_sec, company.daily_target_minutes, is_today)

    sum_res = await db.execute(
        select(DailySummary).where(
            DailySummary.employee_id == employee.id,
            DailySummary.work_date == work_date,
        )
    )
    summary = sum_res.scalar_one_or_none()
    if summary is None:
        summary = DailySummary(
            company_id=company.id,
            employee_id=employee.id,
            work_date=work_date,
        )
        db.add(summary)

    summary.active_sec = active_sec
    summary.idle_sec = idle_sec
    summary.core_sec = core_sec
    summary.neutral_sec = neutral_sec
    summary.non_core_sec = non_core_sec
    summary.core_pct = core_pct
    summary.compliance_status = comp_status
    return summary


# --- Auth & SaaS Tenant Onboarding ---
@router.post("/auth/login", response_model=AuthOut)
async def login(payload: LoginIn, db: AsyncSession = Depends(get_db)) -> AuthOut:
    res = await db.execute(select(Employee).where(Employee.email == payload.email))
    emp = res.scalar_one_or_none()
    if not emp or not verify_password(payload.password, emp.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    company = await db.get(Company, emp.company_id)
    token = create_access_token(emp.id, emp.company_id, emp.role)
    return AuthOut(
        access_token=token,
        user=UserOut(
            id=emp.id,
            company_id=emp.company_id,
            company_name=company.name if company else "WorkPulse",
            name=emp.name,
            email=emp.email,
            role=emp.role,
            department=emp.department,
            api_key=emp.api_key,
        ),
    )


@router.post("/auth/signup", response_model=AuthOut, status_code=status.HTTP_201_CREATED)
async def signup_company(payload: CompanySignupIn, db: AsyncSession = Depends(get_db)) -> AuthOut:
    existing = await db.execute(select(Employee).where(Employee.email == payload.admin_email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email is already registered")

    base_slug = "".join(c if c.isalnum() else "-" for c in payload.company_name.lower()).strip("-") or "company"
    slug = f"{base_slug}-{generate_api_key('')[:6].lower()}"
    company = Company(name=payload.company_name.strip(), slug=slug, plan="trial", daily_target_minutes=480)
    db.add(company)
    await db.flush()

    await seed_company_rules(db, company.id)

    admin = Employee(
        company_id=company.id,
        name=payload.admin_name.strip(),
        email=payload.admin_email,
        password_hash=hash_password(payload.password),
        role="admin",
        department="Management",
        api_key=generate_api_key("emp"),
    )
    db.add(admin)
    await db.flush()

    if payload.seed_demo_data:
        await seed_realistic_history(db, company_id=company.id, employees=[admin], target_minutes=480)

    await db.commit()
    token = create_access_token(admin.id, company.id, admin.role)
    return AuthOut(
        access_token=token,
        user=UserOut(
            id=admin.id,
            company_id=company.id,
            company_name=company.name,
            name=admin.name,
            email=admin.email,
            role=admin.role,
            department=admin.department,
            api_key=admin.api_key,
        ),
    )


# --- Desktop Agent Ingestion ---
@router.post("/heartbeat", response_model=HeartbeatOut)
async def ingest_heartbeat(
    payload: Any = Body(...),
    emp: Employee = Depends(get_agent_employee),
    db: AsyncSession = Depends(get_db),
) -> HeartbeatOut:
    # Accept both {"device_os": ..., "events": [...]} and raw JSON array [...]
    if isinstance(payload, list):
        events = [HeartbeatEventIn.model_validate(item) for item in payload]
        device_os = None
        hostname = None
    else:
        batch = HeartbeatBatchIn.model_validate(payload)
        events = batch.events
        device_os = batch.device_os
        hostname = batch.hostname

    if device_os:
        emp.device_os = device_os
    if hostname:
        emp.hostname = hostname

    company = await db.get(Company, emp.company_id)
    rules_res = await db.execute(select(AppRule).where(AppRule.company_id == emp.company_id))
    rules_map = {r.app_pattern: r.category for r in rules_res.scalars()}

    merged = 0
    inserted = 0
    touched_dates = set()

    events_sorted = sorted(events, key=lambda e: e.timestamp)
    last_res = await db.execute(
        select(ActivityLog)
        .where(ActivityLog.employee_id == emp.id)
        .order_by(ActivityLog.timestamp.desc())
        .limit(1)
    )
    prev_log = last_res.scalar_one_or_none()

    for ev in events_sorted:
        ts = ev.timestamp if ev.timestamp.tzinfo else ev.timestamp.replace(tzinfo=timezone.utc)
        w_date = ts.date()
        touched_dates.add(w_date)

        clean_title = sanitize_window_title(ev.window_title)
        norm_status = "IDLE" if ev.status.upper() == "IDLE" else "ACTIVE"
        category = classify_event(ev.app_name, clean_title, rules_map)

        can_merge = False
        if prev_log is not None:
            prev_ts = prev_log.timestamp if prev_log.timestamp.tzinfo else prev_log.timestamp.replace(tzinfo=timezone.utc)
            gap_sec = abs((ts - prev_ts).total_seconds())
            if (
                prev_log.work_date == w_date
                and prev_log.app_name == ev.app_name
                and prev_log.status == norm_status
                and gap_sec <= 60
            ):
                can_merge = True

        if can_merge and prev_log is not None:
            prev_log.duration_sec += ev.duration_sec
            prev_log.timestamp = ts
            if clean_title:
                prev_log.window_title = clean_title
            merged += 1
        else:
            new_log = ActivityLog(
                company_id=emp.company_id,
                employee_id=emp.id,
                work_date=w_date,
                timestamp=ts,
                app_name=ev.app_name,
                window_title=clean_title,
                category=category,
                status=norm_status,
                duration_sec=ev.duration_sec,
            )
            db.add(new_log)
            prev_log = new_log
            inserted += 1

        if emp.last_seen_at is None:
            emp.last_seen_at = ts
        else:
            cur_seen = emp.last_seen_at if emp.last_seen_at.tzinfo else emp.last_seen_at.replace(tzinfo=timezone.utc)
            if ts > cur_seen:
                emp.last_seen_at = ts

    await db.flush()
    if company:
        for d in touched_dates:
            await _recompute_daily_summary(db, company=company, employee=emp, work_date=d)

    await db.commit()
    return HeartbeatOut(
        accepted=len(events_sorted),
        merged=merged,
        inserted=inserted,
        employee_name=emp.name,
        company_name=company.name if company else "WorkPulse",
    )


# --- Dashboard Summary & Employee Drill-Down ---
def _build_online_status(last_seen: Optional[datetime], latest_log_status: Optional[str], now: datetime) -> str:
    if last_seen is None:
        return "OFFLINE"
    seen = last_seen if last_seen.tzinfo else last_seen.replace(tzinfo=timezone.utc)
    if (now - seen).total_seconds() > settings.OFFLINE_TIMEOUT_SECONDS:
        return "OFFLINE"
    return "IDLE" if latest_log_status == "IDLE" else "ONLINE"


@router.get("/summary", response_model=SummaryOut)
async def get_summary(
    work_date: Optional[date] = Query(default=None, alias="date"),
    viewer: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SummaryOut:
    now = datetime.now(timezone.utc)
    target_date = work_date or now.date()
    company = await db.get(Company, viewer.company_id)
    target_min = company.daily_target_minutes if company else 480

    emp_stmt = select(Employee).where(Employee.company_id == viewer.company_id)
    if viewer.role == "employee":
        emp_stmt = emp_stmt.where(Employee.id == viewer.id)
    elif viewer.role == "manager":
        emp_stmt = emp_stmt.where(Employee.department == viewer.department)

    employees = list((await db.execute(emp_stmt.order_by(Employee.name))).scalars())
    emp_ids = [e.id for e in employees]

    sum_res = await db.execute(
        select(DailySummary).where(
            DailySummary.company_id == viewer.company_id,
            DailySummary.work_date == target_date,
        )
    )
    summaries = {s.employee_id: s for s in sum_res.scalars()}

    # Top app & latest status per employee for target_date
    logs_res = await db.execute(
        select(ActivityLog)
        .where(
            ActivityLog.company_id == viewer.company_id,
            ActivityLog.work_date == target_date,
            ActivityLog.employee_id.in_(emp_ids) if emp_ids else True,
        )
        .order_by(ActivityLog.timestamp.asc())
    )
    app_sec_by_emp: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    latest_status_by_emp: Dict[str, str] = {}
    for l in logs_res.scalars():
        latest_status_by_emp[l.employee_id] = l.status
        if l.status == "ACTIVE":
            app_sec_by_emp[l.employee_id][l.app_name] += l.duration_sec

    rows: List[SummaryEmployeeRow] = []
    online_n = idle_n = offline_n = burnout_n = meeting_overload_n = 0
    total_active_sec = total_idle_sec = 0

    for emp in employees:
        s = summaries.get(emp.id)
        a_sec = s.active_sec if s else 0
        i_sec = s.idle_sec if s else 0
        c_sec = s.core_sec if s else 0
        n_sec = s.neutral_sec if s else 0
        nc_sec = s.non_core_sec if s else 0
        c_pct = s.core_pct if s else 0.0
        comp_st = s.compliance_status if s else "ABSENT"

        online_st = _build_online_status(emp.last_seen_at, latest_status_by_emp.get(emp.id), now)
        if online_st == "ONLINE":
            online_n += 1
        elif online_st == "IDLE":
            idle_n += 1
        else:
            offline_n += 1

        if comp_st == "OVERTIME":
            burnout_n += 1
        if a_sec > 0 and (n_sec / a_sec) > 0.45:
            meeting_overload_n += 1

        total_active_sec += a_sec
        total_idle_sec += i_sec

        apps = app_sec_by_emp.get(emp.id, {})
        top_app = max(apps.items(), key=lambda kv: kv[1])[0] if apps else "—"

        rows.append(
            SummaryEmployeeRow(
                id=emp.id,
                name=emp.name,
                email=emp.email,
                role=emp.role,
                department=emp.department,
                online_status=online_st,
                device_os=emp.device_os,
                hostname=emp.hostname,
                last_seen_at=emp.last_seen_at,
                active_sec=a_sec,
                idle_sec=i_sec,
                core_sec=c_sec,
                neutral_sec=n_sec,
                non_core_sec=nc_sec,
                core_pct=c_pct,
                top_app=top_app,
                target_minutes=target_min,
                compliance_status=comp_st,
            )
        )

    avg_core = round(sum(r.core_pct for r in rows) / len(rows), 1) if rows else 0.0
    return SummaryOut(
        company_name=company.name if company else "WorkPulse",
        work_date=target_date,
        total_active_hours=round(total_active_sec / 3600.0, 2),
        total_idle_hours=round(total_idle_sec / 3600.0, 2),
        avg_core_pct=avg_core,
        online_count=online_n,
        idle_count=idle_n,
        offline_count=offline_n,
        burnout_risk_count=burnout_n,
        meeting_overload_count=meeting_overload_n,
        employees=rows,
    )


@router.get("/employee/{employee_id}/timeline", response_model=EmployeeTimelineOut)
async def get_employee_timeline(
    employee_id: str,
    work_date: Optional[date] = Query(default=None, alias="date"),
    viewer: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmployeeTimelineOut:
    target_emp = await db.get(Employee, employee_id)
    if not target_emp or target_emp.company_id != viewer.company_id:
        raise HTTPException(status_code=404, detail="Employee not found")
    if viewer.role == "employee" and viewer.id != target_emp.id:
        raise HTTPException(status_code=403, detail="Forbidden")
    if viewer.role == "manager" and viewer.department != target_emp.department:
        raise HTTPException(status_code=403, detail="Forbidden")

    now = datetime.now(timezone.utc)
    target_date = work_date or now.date()
    company = await db.get(Company, viewer.company_id)
    target_min = company.daily_target_minutes if company else 480

    logs = list(
        (
            await db.execute(
                select(ActivityLog)
                .where(
                    ActivityLog.employee_id == target_emp.id,
                    ActivityLog.work_date == target_date,
                )
                .order_by(ActivityLog.timestamp.asc())
            )
        ).scalars()
    )

    sum_res = await db.execute(
        select(DailySummary).where(
            DailySummary.employee_id == target_emp.id,
            DailySummary.work_date == target_date,
        )
    )
    summary = sum_res.scalar_one_or_none()

    app_totals: Dict[str, Dict[str, Any]] = {}
    for l in logs:
        if l.status != "ACTIVE":
            continue
        entry = app_totals.setdefault(l.app_name, {"category": l.category, "duration_sec": 0})
        entry["duration_sec"] += l.duration_sec
        entry["category"] = l.category

    total_app_sec = sum(v["duration_sec"] for v in app_totals.values()) or 1
    app_breakdown = [
        AppUsageBreakdown(
            app_name=app,
            category=info["category"],
            duration_sec=info["duration_sec"],
            pct=round((info["duration_sec"] / total_app_sec) * 100.0, 1),
        )
        for app, info in sorted(app_totals.items(), key=lambda kv: kv[1]["duration_sec"], reverse=True)
    ]

    a_sec = summary.active_sec if summary else 0
    i_sec = summary.idle_sec if summary else 0
    c_sec = summary.core_sec if summary else 0
    n_sec = summary.neutral_sec if summary else 0
    nc_sec = summary.non_core_sec if summary else 0

    latest_st = logs[-1].status if logs else None
    emp_row = SummaryEmployeeRow(
        id=target_emp.id,
        name=target_emp.name,
        email=target_emp.email,
        role=target_emp.role,
        department=target_emp.department,
        online_status=_build_online_status(target_emp.last_seen_at, latest_st, now),
        device_os=target_emp.device_os,
        hostname=target_emp.hostname,
        last_seen_at=target_emp.last_seen_at,
        active_sec=a_sec,
        idle_sec=i_sec,
        core_sec=c_sec,
        neutral_sec=n_sec,
        non_core_sec=nc_sec,
        core_pct=summary.core_pct if summary else 0.0,
        top_app=app_breakdown[0].app_name if app_breakdown else "—",
        target_minutes=target_min,
        compliance_status=summary.compliance_status if summary else "ABSENT",
    )

    hist_start = target_date - timedelta(days=6)
    hist_res = await db.execute(
        select(DailySummary)
        .where(
            DailySummary.employee_id == target_emp.id,
            DailySummary.work_date >= hist_start,
            DailySummary.work_date <= target_date,
        )
        .order_by(DailySummary.work_date.asc())
    )
    history_7d = [
        {
            "work_date": h.work_date.isoformat(),
            "core_hours": round(h.core_sec / 3600.0, 2),
            "neutral_hours": round(h.neutral_sec / 3600.0, 2),
            "non_core_hours": round(h.non_core_sec / 3600.0, 2),
            "idle_hours": round(h.idle_sec / 3600.0, 2),
            "core_pct": h.core_pct,
            "compliance_status": h.compliance_status,
        }
        for h in hist_res.scalars()
    ]

    return EmployeeTimelineOut(
        employee=emp_row,
        work_date=target_date,
        category_totals_sec={"CORE": c_sec, "NEUTRAL": n_sec, "NON_CORE": nc_sec, "IDLE": i_sec},
        app_breakdown=app_breakdown,
        timeline=[
            TimelineBlock(
                id=l.id,
                timestamp=l.timestamp,
                app_name=l.app_name,
                window_title=l.window_title,
                category=l.category,
                status=l.status,
                duration_sec=l.duration_sec,
            )
            for l in logs[-80:]
        ],
        history_7d=history_7d,
    )


# --- App Rules & Retroactive Reclassification ---
@router.get("/rules", response_model=List[AppRuleOut])
async def list_rules(
    viewer: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[AppRuleOut]:
    res = await db.execute(
        select(AppRule)
        .where(AppRule.company_id == viewer.company_id)
        .order_by(AppRule.category, AppRule.app_pattern)
    )
    return [AppRuleOut(id=r.id, app_pattern=r.app_pattern, category=r.category) for r in res.scalars()]


@router.post("/rules", response_model=AppRuleOut)
async def upsert_rule_and_reclassify(
    payload: AppRuleIn,
    viewer: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AppRuleOut:
    if viewer.role not in ("admin", "manager"):
        raise HTTPException(status_code=403, detail="Only admins or managers can update app rules")

    pattern = payload.app_pattern.strip().lower()
    res = await db.execute(
        select(AppRule).where(
            AppRule.company_id == viewer.company_id,
            AppRule.app_pattern == pattern,
        )
    )
    rule = res.scalar_one_or_none()
    if rule:
        rule.category = payload.category
    else:
        rule = AppRule(company_id=viewer.company_id, app_pattern=pattern, category=payload.category)
        db.add(rule)
    await db.flush()

    # Retroactively update today's activity logs matching pattern & recompute summaries
    today = datetime.now(timezone.utc).date()
    logs_res = await db.execute(
        select(ActivityLog).where(
            ActivityLog.company_id == viewer.company_id,
            ActivityLog.work_date == today,
        )
    )
    affected_emp_ids = set()
    for log in logs_res.scalars():
        haystack = f"{log.app_name} {log.window_title}".lower()
        if pattern in haystack:
            log.category = payload.category
            affected_emp_ids.add(log.employee_id)

    company = await db.get(Company, viewer.company_id)
    if company and affected_emp_ids:
        for eid in affected_emp_ids:
            emp = await db.get(Employee, eid)
            if emp:
                await _recompute_daily_summary(db, company=company, employee=emp, work_date=today)

    await db.commit()
    await db.refresh(rule)
    return AppRuleOut(id=rule.id, app_pattern=rule.app_pattern, category=rule.category)


# --- Employees & Installer Links ---
@router.get("/employees", response_model=List[EmployeeListItem])
async def list_employees(
    viewer: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[EmployeeListItem]:
    if viewer.role not in ("admin", "manager"):
        raise HTTPException(status_code=403, detail="Forbidden")
    stmt = select(Employee).where(Employee.company_id == viewer.company_id)
    if viewer.role == "manager":
        stmt = stmt.where(Employee.department == viewer.department)
    emps = (await db.execute(stmt.order_by(Employee.name))).scalars()
    return [
        EmployeeListItem(
            id=e.id,
            name=e.name,
            email=e.email,
            role=e.role,
            department=e.department,
            api_key=e.api_key,
            device_os=e.device_os,
            hostname=e.hostname,
            last_seen_at=e.last_seen_at,
        )
        for e in emps
    ]


@router.post("/employees", response_model=EmployeeListItem, status_code=status.HTTP_201_CREATED)
async def create_employee(
    payload: EmployeeCreateIn,
    viewer: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmployeeListItem:
    if viewer.role != "admin":
        raise HTTPException(status_code=403, detail="Only company admins can create employees")
    existing = await db.execute(select(Employee).where(Employee.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already exists")
    emp = Employee(
        company_id=viewer.company_id,
        name=payload.name.strip(),
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        department=payload.department,
        api_key=generate_api_key("emp"),
    )
    db.add(emp)
    await db.commit()
    await db.refresh(emp)
    return EmployeeListItem(
        id=emp.id,
        name=emp.name,
        email=emp.email,
        role=emp.role,
        department=emp.department,
        api_key=emp.api_key,
        device_os=emp.device_os,
        hostname=emp.hostname,
        last_seen_at=emp.last_seen_at,
    )


@router.get("/installers/config/{employee_id}")
async def download_employee_agent_config(
    employee_id: str,
    request: Request,
    server_url: Optional[str] = Query(default=None),
    viewer: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    target_emp = await db.get(Employee, employee_id)
    if not target_emp or target_emp.company_id != viewer.company_id:
        raise HTTPException(status_code=404, detail="Employee not found")
    if viewer.role == "employee" and viewer.id != target_emp.id:
        raise HTTPException(status_code=403, detail="Forbidden")

    resolved_server = (server_url or str(request.base_url)).rstrip("/")
    cfg = {
        "SERVER_URL": resolved_server,
        "API_KEY": target_emp.api_key,
        "EMPLOYEE_NAME": target_emp.name,
        "POLL_INTERVAL_SECONDS": 10,
        "FLUSH_INTERVAL_SECONDS": 30,
        "IDLE_THRESHOLD_SECONDS": 180,
    }
    return JSONResponse(
        content=cfg,
        headers={"Content-Disposition": f'attachment; filename="config-{target_emp.name.lower().replace(" ", "_")}.json"'},
    )


@router.get("/installers/metadata")
async def installer_metadata(viewer: Employee = Depends(get_current_user)):
    base = settings.GITHUB_RELEASES_URL.rstrip("/")
    return {
        "windows_exe_url": f"{base}/download/WorkPulseSetup.exe",
        "macos_dmg_url": f"{base}/download/WorkPulseAgent.dmg",
        "releases_page": base,
    }
