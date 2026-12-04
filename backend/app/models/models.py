"""
SQLAlchemy Database Models for Intelligent Network Automation Platform
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, Float, Boolean, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


class Workspace(Base):
    __tablename__ = "workspaces"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, index=True, nullable=False)
    owner_username = Column(String(50), default="admin")
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), default="network_engineer")  # admin, network_engineer, viewer
    full_name = Column(String(100), nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Device(Base):
    __tablename__ = "devices"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, index=True, nullable=False)
    ip = Column(String(50), nullable=False)
    port = Column(Integer, default=22)
    role = Column(String(50), default="Access Switch")  # Core Router, Distribution Switch, Access Switch
    platform = Column(String(50), default="cisco_ios")
    group_name = Column(String(50), default="default")
    status = Column(String(20), default="online")  # online, offline, degraded
    last_seen = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    username = Column(String(50), default="admin")
    password_enc = Column(String(255), default="cisco123")  # encrypted reference
    device_type = Column(String(20), default="switch")  # router, switch, pc
    config_options = Column(Text, nullable=True)  # JSON configuration options
    canvas_x = Column(Float, default=150.0)
    canvas_y = Column(Float, default=150.0)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True)

    backups = relationship("ConfigBackup", back_populates="device", cascade="all, delete-orphan")
    golden_configs = relationship("GoldenConfig", back_populates="device", cascade="all, delete-orphan")
    drift_events = relationship("DriftEvent", back_populates="device", cascade="all, delete-orphan")
    telemetry = relationship("TelemetryMetric", back_populates="device", cascade="all, delete-orphan")
    anomalies = relationship("AnomalyEvent", back_populates="device", cascade="all, delete-orphan")
    predictions = relationship("RiskPrediction", back_populates="device", cascade="all, delete-orphan")


class ConfigBackup(Base):
    __tablename__ = "config_backups"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    filename = Column(String(255), nullable=False)
    commit_hash = Column(String(64), nullable=True)
    config_text = Column(Text, nullable=False)

    device = relationship("Device", back_populates="backups")


class GoldenConfig(Base):
    __tablename__ = "golden_configurations"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=True)
    group_name = Column(String(50), nullable=True)
    version = Column(Integer, default=1)
    approved_by = Column(String(50), default="admin")
    approved_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    config_text = Column(Text, nullable=False)

    device = relationship("Device", back_populates="golden_configs")


class DriftEvent(Base):
    __tablename__ = "drift_events"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    detected_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    severity = Column(String(20), default="MEDIUM")  # LOW, MEDIUM, HIGH, CRITICAL
    diff_text = Column(Text, nullable=False)
    added_lines = Column(Integer, default=0)
    removed_lines = Column(Integer, default=0)
    status = Column(String(20), default="DETECTED")  # DETECTED, RESOLVED, REMEDIATED

    device = relationship("Device", back_populates="drift_events")


class ComplianceRule(Base):
    __tablename__ = "compliance_rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    category = Column(String(50), nullable=False)  # NTP, SNMP, VLAN, SECURITY, ACL
    expected_pattern = Column(String(255), nullable=False)
    severity = Column(String(20), default="HIGH")  # LOW, MEDIUM, HIGH
    description = Column(Text, nullable=True)


class ComplianceResult(Base):
    __tablename__ = "compliance_results"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    rule_id = Column(Integer, ForeignKey("compliance_rules.id"), nullable=False)
    status = Column(String(20), nullable=False)  # PASS, FAIL, WARNING, NOT_APPLICABLE
    details = Column(Text, nullable=True)
    checked_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    device = relationship("Device")
    rule = relationship("ComplianceRule")


class TelemetryMetric(Base):
    __tablename__ = "telemetry_metrics"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    cpu_util = Column(Float, default=0.0)
    memory_util = Column(Float, default=0.0)
    interface_errors = Column(Integer, default=0)
    packet_drops = Column(Integer, default=0)
    latency_ms = Column(Float, default=0.0)

    device = relationship("Device", back_populates="telemetry")


class AnomalyEvent(Base):
    __tablename__ = "anomaly_events"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    metric_name = Column(String(50), nullable=False)  # cpu, memory, errors, drops
    value = Column(Float, nullable=False)
    baseline_mean = Column(Float, nullable=False)
    z_score = Column(Float, nullable=False)
    severity = Column(String(20), default="WARNING")  # WARNING, CRITICAL
    message = Column(Text, nullable=False)

    device = relationship("Device", back_populates="anomalies")


class RiskPrediction(Base):
    __tablename__ = "risk_predictions"

    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    risk_score = Column(Integer, default=0)  # 0 to 100
    risk_level = Column(String(20), default="LOW")  # LOW, MEDIUM, HIGH, CRITICAL
    confidence = Column(String(50), default="RULE_STATISTICAL_CONFIRMED")
    factors = Column(Text, nullable=False)  # JSON formatted factors breakdown
    recommendation = Column(Text, nullable=False)

    device = relationship("Device", back_populates="predictions")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_name = Column(String(50), default="system")
    action = Column(String(100), nullable=False)
    target = Column(String(100), nullable=False)
    result = Column(String(20), default="SUCCESS")
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    details = Column(Text, nullable=True)


class TopologyLink(Base):
    __tablename__ = "topology_links"

    id = Column(Integer, primary_key=True, index=True)
    source_device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    source_port = Column(String(50), nullable=False)
    target_device_id = Column(Integer, ForeignKey("devices.id"), nullable=False)
    target_port = Column(String(50), nullable=False)
    cable_type = Column(String(50), default="straight_through")  # straight_through, crossover, serial, fiber
    status = Column(String(20), default="UP")  # UP (Green), WARNING (Amber), ERROR (Red)
    error_reason = Column(Text, nullable=True)
    link_speed = Column(String(20), default="1 Gbps")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    source_device = relationship("Device", foreign_keys=[source_device_id])
    target_device = relationship("Device", foreign_keys=[target_device_id])


class TopologyZone(Base):
    __tablename__ = "topology_zones"

    id = Column(Integer, primary_key=True, index=True)
    label = Column(String(120), nullable=False)
    x = Column(Float, nullable=False)
    y = Column(Float, nullable=False)
    w = Column(Float, nullable=False)
    h = Column(Float, nullable=False)
    color = Column(String(24), default="#38bdf8")
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

