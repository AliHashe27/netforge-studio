"""
Pydantic Schemas for API Requests & Responses
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


# Auth Schemas
class Token(BaseModel):
    access_token: str
    token_type: str
    username: str
    role: str


class TokenData(BaseModel):
    username: Optional[str] = None
    role: Optional[str] = None


class UserCreate(BaseModel):
    username: str
    password: str
    role: str = "network_engineer"
    full_name: Optional[str] = None


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    full_name: Optional[str] = None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


# Device Schemas
class DeviceBase(BaseModel):
    name: str
    ip: str
    port: int = 22
    role: str
    platform: str = "cisco_ios"
    group_name: str = "default"
    device_type: str = "switch"  # router, switch, pc
    config_options: Optional[str] = None


class DeviceCreate(DeviceBase):
    username: str = "admin"
    password: str = "cisco123"


class DeviceOut(DeviceBase):
    id: int
    status: str
    last_seen: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# Config & Deployment Schemas
class ConfigGenerateRequest(BaseModel):
    template_name: str
    target_group: Optional[str] = None
    device_names: Optional[List[str]] = None
    variables: Dict[str, Any] = Field(default_factory=dict)


class ConfigDeployRequest(BaseModel):
    device_id: int
    config_commands: str
    confirm: bool = False


# Drift & Compliance
class DriftEventOut(BaseModel):
    id: int
    device_id: int
    device_name: Optional[str] = None
    detected_at: datetime
    severity: str
    added_lines: int
    removed_lines: int
    diff_text: str
    status: str

    model_config = ConfigDict(from_attributes=True)


class ComplianceResultOut(BaseModel):
    id: int
    device_name: str
    rule_name: str
    category: str
    status: str
    details: Optional[str] = None
    checked_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Monitoring & Prediction Schemas
class TelemetryOut(BaseModel):
    id: int
    device_id: int
    timestamp: datetime
    cpu_util: float
    memory_util: float
    interface_errors: int
    packet_drops: int
    latency_ms: float

    model_config = ConfigDict(from_attributes=True)


class AnomalyOut(BaseModel):
    id: int
    device_id: int
    device_name: Optional[str] = None
    timestamp: datetime
    metric_name: str
    value: float
    baseline_mean: float
    z_score: float
    severity: str
    message: str

    model_config = ConfigDict(from_attributes=True)


class RiskPredictionOut(BaseModel):
    id: int
    device_id: int
    device_name: Optional[str] = None
    timestamp: datetime
    risk_score: int
    risk_level: str
    confidence: str
    factors: Dict[str, int]
    recommendation: str

    model_config = ConfigDict(from_attributes=True)


# Audit Log Schemas
class AuditLogOut(BaseModel):
    id: int
    user_name: str
    action: str
    target: str
    result: str
    timestamp: datetime
    details: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
