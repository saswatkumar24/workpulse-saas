import uuid
from datetime import date, datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    plan: Mapped[str] = mapped_column(String(32), default="trial", nullable=False)  # trial, starter, growth
    daily_target_minutes: Mapped[int] = mapped_column(Integer, default=480, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    employees: Mapped[List["Employee"]] = relationship("Employee", back_populates="company", cascade="all, delete-orphan")
    rules: Mapped[List["AppRule"]] = relationship("AppRule", back_populates="company", cascade="all, delete-orphan")


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    company_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="employee", nullable=False)  # admin, manager, employee
    department: Mapped[str] = mapped_column(String(120), default="Engineering", nullable=False, index=True)
    api_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    device_os: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    hostname: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    company: Mapped["Company"] = relationship("Company", back_populates="employees")
    logs: Mapped[List["ActivityLog"]] = relationship("ActivityLog", back_populates="employee", cascade="all, delete-orphan")


class ActivityLog(Base):
    __tablename__ = "activity_logs"
    __table_args__ = (
        Index("ix_activity_comp_emp_ts", "company_id", "employee_id", "timestamp"),
        Index("ix_activity_work_date", "company_id", "work_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    company_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    app_name: Mapped[str] = mapped_column(String(160), nullable=False)
    window_title: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    category: Mapped[str] = mapped_column(String(16), default="NEUTRAL", nullable=False)  # CORE, NEUTRAL, NON_CORE
    status: Mapped[str] = mapped_column(String(16), default="ACTIVE", nullable=False)  # ACTIVE, IDLE
    duration_sec: Mapped[int] = mapped_column(Integer, default=10, nullable=False)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="logs")


class AppRule(Base):
    __tablename__ = "app_rules"
    __table_args__ = (
        UniqueConstraint("company_id", "app_pattern", name="uq_company_app_pattern"),
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    company_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    app_pattern: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(16), nullable=False)  # CORE, NEUTRAL, NON_CORE
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    company: Mapped["Company"] = relationship("Company", back_populates="rules")


class DailySummary(Base):
    __tablename__ = "daily_summaries"
    __table_args__ = (
        UniqueConstraint("employee_id", "work_date", name="uq_emp_work_date"),
    )

    id: Mapped[str] = mapped_column(Uuid(as_uuid=False), primary_key=True, default=_uuid)
    company_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), nullable=False, index=True)
    employee_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    active_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    idle_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    core_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    neutral_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    non_core_sec: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    core_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    compliance_status: Mapped[str] = mapped_column(String(24), default="ON_TRACK", nullable=False)
