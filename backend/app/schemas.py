from datetime import date, datetime
from typing import Any, Dict, List, Optional
from typing_extensions import Annotated

from pydantic import BaseModel, Field, StringConstraints

WorkEmail = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
]


class LoginIn(BaseModel):
    email: WorkEmail
    password: str = Field(..., min_length=6)


class CompanySignupIn(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=120)
    admin_name: str = Field(..., min_length=2, max_length=120)
    admin_email: WorkEmail
    password: str = Field(..., min_length=6)
    seed_demo_data: bool = True


class UserOut(BaseModel):
    id: str
    company_id: str
    company_name: str
    name: str
    email: str
    role: str
    department: str
    api_key: str


class AuthOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class EmployeeCreateIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    email: WorkEmail
    password: str = Field(default="Employee@123!", min_length=6)
    role: str = "employee"
    department: str = "Engineering"


class EmployeeListItem(BaseModel):
    id: str
    name: str
    email: str
    role: str
    department: str
    api_key: str
    device_os: Optional[str] = None
    hostname: Optional[str] = None
    last_seen_at: Optional[datetime] = None


class HeartbeatEventIn(BaseModel):
    timestamp: datetime
    app_name: str = Field(..., max_length=160)
    window_title: str = Field(default="", max_length=240)
    status: str = Field(default="ACTIVE")  # ACTIVE or IDLE
    duration_sec: int = Field(default=10, ge=1, le=300)


class HeartbeatBatchIn(BaseModel):
    device_os: Optional[str] = None
    hostname: Optional[str] = None
    events: List[HeartbeatEventIn] = Field(..., min_length=1, max_length=1000)


class HeartbeatOut(BaseModel):
    accepted: int
    merged: int
    inserted: int
    employee_name: str
    company_name: str


class AppRuleIn(BaseModel):
    app_pattern: str = Field(..., min_length=1, max_length=120)
    category: str = Field(..., pattern="^(CORE|NEUTRAL|NON_CORE)$")


class AppRuleOut(BaseModel):
    id: str
    app_pattern: str
    category: str


class SummaryEmployeeRow(BaseModel):
    id: str
    name: str
    email: str
    role: str
    department: str
    online_status: str  # ONLINE, IDLE, OFFLINE
    device_os: Optional[str] = None
    hostname: Optional[str] = None
    last_seen_at: Optional[datetime] = None
    active_sec: int
    idle_sec: int
    core_sec: int
    neutral_sec: int
    non_core_sec: int
    core_pct: float
    top_app: str
    target_minutes: int
    compliance_status: str


class SummaryOut(BaseModel):
    company_name: str
    work_date: date
    total_active_hours: float
    total_idle_hours: float
    avg_core_pct: float
    online_count: int
    idle_count: int
    offline_count: int
    burnout_risk_count: int
    meeting_overload_count: int
    employees: List[SummaryEmployeeRow]


class TimelineBlock(BaseModel):
    id: int
    timestamp: datetime
    app_name: str
    window_title: str
    category: str
    status: str
    duration_sec: int


class AppUsageBreakdown(BaseModel):
    app_name: str
    category: str
    duration_sec: int
    pct: float


class EmployeeTimelineOut(BaseModel):
    employee: SummaryEmployeeRow
    work_date: date
    category_totals_sec: Dict[str, int]
    app_breakdown: List[AppUsageBreakdown]
    timeline: List[TimelineBlock]
    history_7d: List[Dict[str, Any]]
