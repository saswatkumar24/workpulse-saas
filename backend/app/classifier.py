import re
from typing import Dict, List, Tuple

from app.config import settings

DEFAULT_COMPANY_RULES: List[Tuple[str, str]] = [
    # CORE (Role-primary productive work)
    ("code", "CORE"),
    ("cursor", "CORE"),
    ("antigravity", "CORE"),
    ("terminal", "CORE"),
    ("iterm", "CORE"),
    ("pycharm", "CORE"),
    ("devenv", "CORE"),
    ("excel", "CORE"),
    ("jira", "CORE"),
    ("github", "CORE"),
    ("figma", "CORE"),
    ("postman", "CORE"),
    ("powershell", "CORE"),
    ("winword", "CORE"),
    ("powerpnt", "CORE"),
    ("salesforce", "CORE"),
    ("zoho", "CORE"),
    # NEUTRAL (Meetings, Email, Messaging, System)
    ("teams", "NEUTRAL"),
    ("slack", "NEUTRAL"),
    ("zoom", "NEUTRAL"),
    ("meet", "NEUTRAL"),
    ("outlook", "NEUTRAL"),
    ("mail", "NEUTRAL"),
    ("chrome", "NEUTRAL"),
    ("msedge", "NEUTRAL"),
    ("safari", "NEUTRAL"),
    ("finder", "NEUTRAL"),
    ("explorer", "NEUTRAL"),
    # NON_CORE (Entertainment / Social / Distractions)
    ("youtube", "NON_CORE"),
    ("netflix", "NON_CORE"),
    ("instagram", "NON_CORE"),
    ("facebook", "NON_CORE"),
    ("reddit", "NON_CORE"),
    ("spotify", "NON_CORE"),
    ("hotstar", "NON_CORE"),
]


def sanitize_window_title(title: str) -> str:
    """
    Privacy filter matching WorkPulse SaaS Blueprint:
    Strips sensitive document names/email subjects before '-' or '|', keeping high-level app/site context.
    """
    if not title:
        return ""
    cleaned = title.strip()
    for sep in (" | ", " - ", " — "):
        if sep in cleaned:
            parts = [p.strip() for p in cleaned.split(sep) if p.strip()]
            cleaned = parts[-1] if parts else cleaned
            break
    cleaned = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[redacted]", cleaned)
    return cleaned[:160]


def classify_event(app_name: str, window_title: str, rules_map: Dict[str, str]) -> str:
    """Match app_name + sanitized window_title against company AppRules (NON_CORE > CORE > NEUTRAL)."""
    haystack = f"{app_name} {window_title}".lower()

    # Check longest/most specific patterns first so "github" beats "chrome", "youtube" beats "chrome"
    ordered = sorted(rules_map.items(), key=lambda kv: len(kv[0]), reverse=True)
    for pattern, category in ordered:
        if pattern.lower() in haystack:
            return category
    return "NEUTRAL"


def compute_compliance_status(active_sec: int, target_minutes: int, is_today: bool) -> str:
    active_min = active_sec / 60.0
    if active_min <= 0:
        return "ABSENT"
    if active_min >= settings.DEFAULT_OVERTIME_MINUTES:
        return "OVERTIME"
    if active_min >= target_minutes:
        return "COMPLETED"
    if not is_today:
        return "COMPLETED" if active_min >= (target_minutes - 30) else "UNDER_HOURS"
    return "ON_TRACK"
