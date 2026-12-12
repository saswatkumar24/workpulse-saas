from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient

from app.classifier import sanitize_window_title


def test_privacy_title_sanitization():
    assert sanitize_window_title("Secret Client Contract - Confidential.docx - Microsoft Word") == "Microsoft Word"
    assert sanitize_window_title("PROJ-102 Bug Fix | Jira") == "Jira"
    assert sanitize_window_title("Message from alice@company.com") == "Message from [redacted]"


@pytest.mark.asyncio
async def test_heartbeat_merge_retroactive_reclassify_and_tenant_isolation(client: AsyncClient):
    # 1. Invalid API key rejected
    bad = await client.post(
        "/api/v1/heartbeat",
        headers={"X-API-Key": "wrong_key"},
        json=[{"timestamp": datetime.now(timezone.utc).isoformat(), "app_name": "Code", "status": "ACTIVE", "duration_sec": 10}],
    )
    assert bad.status_code == 401

    # 2. Send two consecutive events within 60s for same app -> second merges into first
    now = datetime.now(timezone.utc)
    r1 = await client.post(
        "/api/v1/heartbeat",
        headers={"X-API-Key": "emp_key_3"},
        json={
            "device_os": "macOS 15",
            "hostname": "ROHAN-MACBOOK",
            "events": [
                {
                    "timestamp": now.isoformat(),
                    "app_name": "CustomAnalyticsApp",
                    "window_title": "Q4 Revenue Sheet - InternalReport",
                    "status": "ACTIVE",
                    "duration_sec": 10,
                },
                {
                    "timestamp": (now + timedelta(seconds=20)).isoformat(),
                    "app_name": "CustomAnalyticsApp",
                    "window_title": "Q4 Revenue Sheet - InternalReport",
                    "status": "ACTIVE",
                    "duration_sec": 10,
                },
            ],
        },
    )
    assert r1.status_code == 200
    assert r1.json()["merged"] == 1
    assert r1.json()["inserted"] == 1

    # 3. Admin logs in and views summary + employee timeline
    adm_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@workpulse.io", "password": "Admin@12345!"},
    )
    assert adm_login.status_code == 200
    adm_headers = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}

    summary = await client.get("/api/v1/summary", headers=adm_headers)
    assert summary.status_code == 200
    rohan = [e for e in summary.json()["employees"] if e["email"] == "rohan@workpulse.io"][0]

    # 4. Retroactively reclassify CustomAnalyticsApp -> CORE
    rule_resp = await client.post(
        "/api/v1/rules",
        headers=adm_headers,
        json={"app_pattern": "customanalyticsapp", "category": "CORE"},
    )
    assert rule_resp.status_code == 200
    assert rule_resp.json()["category"] == "CORE"

    tl = await client.get(f"/api/v1/employee/{rohan['id']}/timeline", headers=adm_headers)
    assert tl.status_code == 200
    custom_app = [a for a in tl.json()["app_breakdown"] if a["app_name"] == "CustomAnalyticsApp"][0]
    assert custom_app["category"] == "CORE"

    # 5. SaaS Multi-Tenant Signup creates isolated company
    signup = await client.post(
        "/api/v1/auth/signup",
        json={
            "company_name": "Beta Corp",
            "admin_name": "Beta Admin",
            "admin_email": "beta@betacorp.io",
            "password": "BetaPassword123!",
            "seed_demo_data": True,
        },
    )
    assert signup.status_code == 201
    beta_headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}
    beta_sum = await client.get("/api/v1/summary", headers=beta_headers)
    assert beta_sum.status_code == 200
    assert beta_sum.json()["company_name"] == "Beta Corp"
    assert len(beta_sum.json()["employees"]) == 1  # Cannot see Acme Tech India!
