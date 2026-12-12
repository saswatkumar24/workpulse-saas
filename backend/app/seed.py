from datetime import date, datetime, timedelta, timezone
from typing import Dict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.classifier import DEFAULT_COMPANY_RULES
from app.models import ActivityLog, AppRule, Company, DailySummary, Employee
from app.security import hash_password


async def seed_company_rules(db: AsyncSession, company_id: str) -> Dict[str, str]:
    rules_map: Dict[str, str] = {}
    for pattern, cat in DEFAULT_COMPANY_RULES:
        db.add(AppRule(company_id=company_id, app_pattern=pattern, category=cat))
        rules_map[pattern] = cat
    await db.flush()
    return rules_map


async def seed_realistic_history(
    db: AsyncSession,
    *,
    company_id: str,
    employees: list,
    target_minutes: int = 480,
) -> None:
    now = datetime.now(timezone.utc)
    today = now.date()

    profiles = [
        # (active_core_sec, neutral_sec, non_core_sec, idle_sec, apps)
        (18900, 5400, 900, 1800, [("VS Code", "Jira - PROJ-42", "CORE"), ("Slack", "Engineering", "NEUTRAL"), ("Google Chrome", "GitHub", "CORE")]),
        (16200, 9600, 1200, 2100, [("Microsoft Teams", "Daily Standup", "NEUTRAL"), ("Excel", "Q4 Forecast", "CORE"), ("Outlook", "Inbox", "NEUTRAL")]),
        (21600, 3600, 600, 1200, [("Cursor", "workpulse-saas", "CORE"), ("Terminal", "zsh", "CORE"), ("Google Chrome", "YouTube", "NON_CORE")]),
        (10800, 7200, 3600, 3900, [("Google Chrome", "Zoho CRM", "CORE"), ("Google Chrome", "YouTube", "NON_CORE"), ("Slack", "Support", "NEUTRAL")]),
    ]

    for idx, emp in enumerate(employees):
        core_s, neut_s, non_s, idle_s, sample_apps = profiles[idx % len(profiles)]
        for day_offset in range(2, -1, -1):
            w_date = today - timedelta(days=day_offset)
            scale = 0.85 if day_offset == 0 else (1.05 if day_offset == 1 else 0.95)
            c_sec = int(core_s * scale)
            n_sec = int(neut_s * scale)
            nc_sec = int(non_s * scale)
            i_sec = int(idle_s * scale)
            a_sec = c_sec + n_sec + nc_sec
            c_pct = round((c_sec / max(1, a_sec)) * 100.0, 1)

            if day_offset == 0 and a_sec >= 540 * 60:
                comp = "OVERTIME"
            elif a_sec >= target_minutes * 60:
                comp = "COMPLETED"
            elif day_offset == 0:
                comp = "ON_TRACK"
            else:
                comp = "COMPLETED" if a_sec >= (target_minutes - 30) * 60 else "UNDER_HOURS"

            db.add(
                DailySummary(
                    company_id=company_id,
                    employee_id=emp.id,
                    work_date=w_date,
                    active_sec=a_sec,
                    idle_sec=i_sec,
                    core_sec=c_sec,
                    neutral_sec=n_sec,
                    non_core_sec=nc_sec,
                    core_pct=c_pct,
                    compliance_status=comp,
                )
            )

            base_dt = datetime.combine(w_date, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=9)
            for step, (app_name, title, cat) in enumerate(sample_apps):
                seg_dur = c_sec // len(sample_apps) if cat == "CORE" else (n_sec if cat == "NEUTRAL" else nc_sec)
                db.add(
                    ActivityLog(
                        company_id=company_id,
                        employee_id=emp.id,
                        work_date=w_date,
                        timestamp=base_dt + timedelta(hours=step * 2),
                        app_name=app_name,
                        window_title=title,
                        category=cat,
                        status="ACTIVE",
                        duration_sec=max(60, seg_dur),
                    )
                )
            db.add(
                ActivityLog(
                    company_id=company_id,
                    employee_id=emp.id,
                    work_date=w_date,
                    timestamp=base_dt + timedelta(hours=4),
                    app_name="System Idle",
                    window_title="",
                    category="NEUTRAL",
                    status="IDLE",
                    duration_sec=i_sec,
                )
            )


async def seed_demo_data(db: AsyncSession) -> None:
    existing = await db.execute(select(Company.id).limit(1))
    if existing.scalar_one_or_none() is not None:
        return

    company = Company(
        name="Acme Tech India",
        slug="acme-tech-india",
        plan="growth",
        daily_target_minutes=480,
    )
    db.add(company)
    await db.flush()

    await seed_company_rules(db, company.id)

    now = datetime.now(timezone.utc)
    demo_users = [
        Employee(
            company_id=company.id,
            name="Aarav Mehta",
            email="admin@workpulse.io",
            password_hash=hash_password("Admin@12345!"),
            role="admin",
            department="Engineering",
            api_key="emp_key_1",
            device_os="macOS 15",
            hostname="Aaravs-MacBook-Pro",
            last_seen_at=now - timedelta(seconds=20),
        ),
        Employee(
            company_id=company.id,
            name="Priya Nair",
            email="manager@workpulse.io",
            password_hash=hash_password("Manager@12345!"),
            role="manager",
            department="Engineering",
            api_key="emp_key_2",
            device_os="Windows 11",
            hostname="PRIYA-WIN11",
            last_seen_at=now - timedelta(seconds=45),
        ),
        Employee(
            company_id=company.id,
            name="Rohan Sharma",
            email="rohan@workpulse.io",
            password_hash=hash_password("Employee@123!"),
            role="employee",
            department="Engineering",
            api_key="emp_key_3",
            device_os="macOS 15",
            hostname="ROHAN-MACBOOK",
            last_seen_at=now - timedelta(seconds=15),
        ),
        Employee(
            company_id=company.id,
            name="Sneha Kulkarni",
            email="sneha@workpulse.io",
            password_hash=hash_password("Employee@123!"),
            role="employee",
            department="Operations",
            api_key="emp_key_4",
            device_os="Windows 11",
            hostname="SNEHA-LAPTOP",
            last_seen_at=now - timedelta(minutes=12),
        ),
    ]
    db.add_all(demo_users)
    await db.flush()

    await seed_realistic_history(
        db,
        company_id=company.id,
        employees=demo_users,
        target_minutes=company.daily_target_minutes,
    )
    await db.commit()
